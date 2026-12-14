"""Run every system on both question files and write results/comparison.md and results/comparison.json.

Each run goes to results/runs/<question file>_<system>/. The dev-set rows for the tuned search and for no documents
come from the original final run kept in results/history/ (Anthropic API), so only the plain-search dev run is new. A run that already exists is read, not repeated, so the
command is safe to run again. Model replies are cached, so a repeat costs nothing.
"""
from __future__ import annotations

import json
from pathlib import Path

from .evaluate import DEFAULT_OUT, ROOT, run

SETS = [("heldout", ROOT / "eval" / "heldout_questions.jsonl"), ("dev", ROOT / "eval" / "questions.jsonl")]
SYSTEMS = [("tuned", "Tuned search (ours)"), ("plain", "Plain BM25 search"), ("nodocs", "No documents (context only)")]


RUN4 = DEFAULT_OUT / "history" / "run4_anthropic_api_scorecard.json"


def run4_view(system: str) -> dict:
    """Dev-set rows from the original final run (Anthropic API), which also holds the no-documents answers.
    Whether the evidence was in the retrieved passages is recomputed here (search only, no model call)."""
    from .evaluate import evidence_retrieved, load_questions, summarise
    from .retrieve import retrieve

    c = json.loads(RUN4.read_text(encoding="utf-8"))
    questions = {q["id"]: q for q in load_questions(ROOT / "eval" / "questions.jsonl")}
    recs = []
    for r in c["records"]:
        if system == "nodocs":
            r = dict(r, correct=r["baseline_correct"], answerable=r["baseline_answerable"], citation_supported=None,
                     passed=bool(r["baseline_correct"]) and r["type"] == "unanswerable", evidence_retrieved=None)
        else:
            r = dict(r, evidence_retrieved=evidence_retrieved(questions[r["id"]], retrieve(r["question"])))
        recs.append(r)
    return {**c, "system": system, "model_ids_reported": [c["model"]], "llm_usage": {}, "records": recs,
            "summary": summarise(recs, False)}


def load_or_run(name: str, path: Path, system: str) -> dict:
    if name == "dev" and system in ("tuned", "nodocs"):
        return run4_view(system)
    out = DEFAULT_OUT / "runs" / f"{path.stem}_{system}"
    card = out / "scorecard.json"
    if not card.exists():
        run(path, baseline=False, out_dir=out, system=system)
    return json.loads(card.read_text(encoding="utf-8"))


def row(label: str, c: dict) -> str:
    s = c["summary"]
    ev = "n/a" if c["system"] == "nodocs" else f"{s['evidence_retrieved']}/{s['answerable_questions']}"
    cite = "n/a" if c["system"] == "nodocs" else f"{s['citation_supported']}/{s['answerable_questions']}"
    passed = s["answer_correct"] + s["correct_refusals"] if c["system"] == "nodocs" else s["passed"]  # no citation without documents
    return (f"| {label} | {passed}/{s['questions']} | {s['answer_correct']}/{s['answerable_questions']} | {cite} | "
            f"{s['correct_refusals']}/{s['unanswerable_questions']} | {ev} |")


def main() -> None:
    results: dict = {}
    lines = ["# Comparison of systems", "",
             "Same model and prompt in every row. Only the passages shown to the model differ.", ""]
    for name, path in SETS:
        cards = {sys_: load_or_run(name, path, sys_) for sys_, _ in SYSTEMS}
        results[name] = {k: {"model_ids": v["model_ids_reported"], "summary": v["summary"], "llm_usage": v["llm_usage"]}
                         for k, v in cards.items()}
        title = "Held-out set (written after the search code was frozen)" if name == "heldout" else "Dev set (the search was tuned on these)"
        lines += [f"## {title}", "",
                  "| System | Passed | Answers correct | Citations supported | Correct refusals | Evidence in retrieved passages |",
                  "|---|---|---|---|---|---|"]
        lines += [row(label, cards[sys_]) for sys_, label in SYSTEMS]
        t = {r["id"]: r["passed"] for r in cards["tuned"]["records"]}
        pl = {r["id"]: r["passed"] for r in cards["plain"]["records"]}
        only_t = sorted(k for k in t if t[k] and not pl[k])
        only_p = sorted(k for k in t if pl[k] and not t[k])
        lines += ["", f"Passed by tuned search only: {len(only_t)} ({', '.join(only_t) or 'none'}). "
                      f"Passed by plain search only: {len(only_p)} ({', '.join(only_p) or 'none'}).", ""]
        results[name]["only_tuned_passed"], results[name]["only_plain_passed"] = only_t, only_p
    (DEFAULT_OUT / "comparison.md").write_text("\n".join(lines), encoding="utf-8")
    (DEFAULT_OUT / "comparison.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
