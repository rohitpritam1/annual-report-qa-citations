"""Single entry point.

  python run.py setup        download the reports if missing, parse them, build the index
  python run.py eval [...]   run one system on one question file (flags: --questions --system tuned|plain|nodocs
                             --limit --no-baseline --out)
  python run.py compare      run all three systems on both question files and write results/comparison.md
  python run.py app          open the Streamlit screen
  python run.py all          setup, then eval
"""
from __future__ import annotations

import os
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def check_model() -> bool:
    """Say clearly if the chosen model cannot be reached. Returns True when it is usable."""
    from filingqa.llm import resolve

    provider, model = resolve()
    if provider == "anthropic":
        if not os.environ.get("ANTHROPIC_API_KEY"):
            print("FILINGQA_PROVIDER=anthropic but ANTHROPIC_API_KEY is not set.")
            return False
        return True
    if provider == "claude-cli":
        import shutil

        if not shutil.which("claude"):
            print("FILINGQA_PROVIDER=claude-cli but the 'claude' command was not found.")
            return False
        return True
    try:
        import ollama

        listed = ollama.Client(timeout=10).list()
        names = [getattr(m, "model", None) or m.get("model") or m.get("name") for m in listed["models"]]
    except Exception as err:
        print(f"Cannot reach Ollama ({type(err).__name__}). Start it (open the Ollama app or run 'ollama serve') and try again.")
        return False
    if not any(n == model or n == f"{model}:latest" for n in names):
        print(f"Ollama is running but model '{model}' is not installed. Run: ollama pull {model}")
        print(f"Installed: {', '.join(names) or 'none'}")
        return False
    return True


def setup() -> None:
    from filingqa.fetch import fetch_all
    from filingqa.parse import build_index

    fetch_all()
    records = build_index()
    counts = Counter(r["company"] for r in records)
    print(f"[setup] {len(records)} chunks: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))


def evaluate(args: list[str]) -> int:
    from filingqa import parse

    if not parse.CHUNKS_PATH.exists():
        print("No index yet, running setup first.")
        setup()
    if not check_model():
        return 1
    from filingqa.evaluate import main as eval_main

    eval_main(args)
    return 0


def compare() -> int:
    from filingqa import parse

    if not parse.CHUNKS_PATH.exists():
        setup()
    if not check_model():
        return 1
    from filingqa.compare import main as compare_main

    compare_main()
    return 0


def app() -> int:
    from filingqa import parse

    if not parse.CHUNKS_PATH.exists():
        setup()
    from streamlit.web import cli as stcli

    sys.argv = ["streamlit", "run", str(ROOT / "app.py")]
    return stcli.main()


def main() -> int:
    cmd, rest = (sys.argv[1] if len(sys.argv) > 1 else ""), sys.argv[2:]
    if cmd == "setup":
        setup()
    elif cmd == "eval":
        return evaluate(rest)
    elif cmd == "compare":
        return compare()
    elif cmd == "app":
        return app() or 0
    elif cmd == "all":
        setup()
        return evaluate(rest)
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
