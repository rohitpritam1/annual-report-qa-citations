"""One function that asks a language model for a JSON object.

Provider is chosen with the FILINGQA_PROVIDER environment variable:
  ollama     (default) a local model, no key needed
  anthropic  Claude through the Anthropic API (needs ANTHROPIC_API_KEY)
  claude-cli Claude through a signed-in Claude Code command line tool (no key needed)
"""
from __future__ import annotations

import json
import os
import re

DEFAULT_OLLAMA_MODEL = "qwen2.5-coder:14b"
DEFAULT_ANTHROPIC_MODEL = "claude-sonnet-5-5"


def _trust_system_certificates() -> None:
    try:  # use the Windows certificate store (helps behind antivirus / corporate TLS inspection)
        import truststore

        truststore.inject_into_ssl()
    except Exception:
        pass


def resolve(provider: str | None = None, model: str | None = None) -> tuple[str, str]:
    provider = (provider or os.environ.get("FILINGQA_PROVIDER") or "ollama").lower()
    if provider == "ollama":
        model = model or os.environ.get("FILINGQA_OLLAMA_MODEL") or DEFAULT_OLLAMA_MODEL
    elif provider == "anthropic":
        model = model or os.environ.get("FILINGQA_ANTHROPIC_MODEL") or DEFAULT_ANTHROPIC_MODEL
    elif provider == "claude-cli":
        model = model or os.environ.get("FILINGQA_ANTHROPIC_MODEL") or DEFAULT_ANTHROPIC_MODEL
    else:
        raise ValueError(f"Unknown FILINGQA_PROVIDER '{provider}'. Use 'ollama', 'anthropic' or 'claude-cli'.")
    return provider, model


def extract_json(text: str) -> dict:
    """Pull the first JSON object out of a model reply (handles code fences and chatter)."""
    text = text.strip()
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S)
    if fenced:
        text = fenced.group(1)
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass
    start = text.find("{")
    while start != -1:  # scan for a balanced object, respecting strings
        depth, in_str, esc = 0, False, False
        for i in range(start, len(text)):
            ch = text[i]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
            elif ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    try:
                        obj = json.loads(text[start : i + 1])
                        if isinstance(obj, dict):
                            return obj
                    except json.JSONDecodeError:
                        pass
                    break
        start = text.find("{", start + 1)
    raise ValueError("no JSON object found in model reply")


def _call_ollama(system: str, user: str, model: str) -> str:
    import ollama

    client = ollama.Client(timeout=float(os.environ.get("FILINGQA_TIMEOUT", "600")))
    resp = client.chat(
        model=model,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        format="json",
        options={"temperature": 0, "num_ctx": int(os.environ.get("FILINGQA_NUM_CTX", "12288"))},
    )
    return resp["message"]["content"]


def _call_anthropic(system: str, user: str, model: str) -> str:
    import anthropic

    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise RuntimeError("ANTHROPIC_API_KEY is not set (needed when FILINGQA_PROVIDER=anthropic).")
    client = anthropic.Anthropic(api_key=key)
    kwargs = dict(
        model=model,
        max_tokens=4096,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    try:
        resp = client.messages.create(temperature=0, **kwargs)
    except anthropic.BadRequestError as err:
        # Newer Claude models reject explicit sampling settings; retry with the model default.
        if "temperature" not in str(err).lower():
            raise
        resp = client.messages.create(**kwargs)
    return "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")


def _call_claude_cli(system: str, user: str, model: str) -> str:
    """Run one question through the Claude Code command line tool, with no tools and no saved settings."""
    import shutil
    import subprocess
    import tempfile

    exe = shutil.which("claude")
    if not exe:
        raise RuntimeError("The 'claude' command was not found (needed when FILINGQA_PROVIDER=claude-cli).")
    with tempfile.TemporaryDirectory() as tmp:
        sys_file = os.path.join(tmp, "system.txt")
        with open(sys_file, "w", encoding="utf-8") as fh:
            fh.write(system)
        cmd = [
            exe, "-p", "--model", model, "--system-prompt-file", sys_file, "--tools", "",
            "--strict-mcp-config", "--setting-sources", "", "--no-session-persistence", "--output-format", "json",
        ]
        proc = subprocess.run(
            cmd, input=user, capture_output=True, text=True, encoding="utf-8", cwd=tmp,
            timeout=float(os.environ.get("FILINGQA_TIMEOUT", "600")),
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    try:
        out = json.loads(proc.stdout)
    except json.JSONDecodeError:
        raise RuntimeError(f"claude command failed: {(proc.stderr or proc.stdout)[:500]}")
    if out.get("is_error"):
        raise RuntimeError(f"claude command reported an error: {str(out.get('result'))[:500]}")
    return str(out.get("result") or "")


def complete_json(system: str, user: str, *, provider: str | None = None, model: str | None = None) -> dict:
    """Ask the model for a JSON object. Retries once if the reply is not valid JSON."""
    provider, model = resolve(provider, model)
    _trust_system_certificates()
    call = {"ollama": _call_ollama, "anthropic": _call_anthropic, "claude-cli": _call_claude_cli}[provider]
    last_err: Exception | None = None
    for attempt in range(2):
        prompt = user if attempt == 0 else user + "\n\nYour previous reply was not valid JSON. Reply with one JSON object only."
        reply = call(system, prompt, model)
        try:
            return extract_json(reply)
        except ValueError as err:
            last_err = err
    raise ValueError(f"model did not return valid JSON after 2 attempts: {last_err}")
