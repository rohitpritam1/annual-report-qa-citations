"""Run a question file through the pipeline and write a scorecard.

Scoring is plain code. There is no AI judge anywhere in this file.
"""
from __future__ import annotations

import argparse
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_QUESTIONS = ROOT / "eval" / "questions.jsonl"
DEFAULT_OUT = ROOT / "results"

SCALES = [("billion", 1e9), ("bn", 1e9), ("million", 1e6), ("mn", 1e6), ("thousand", 1e3)]
VALID_RATIOS = (1e3, 1e6, 1e-3, 1e-6)


# ---------------------------------------------------------------- scoring helpers


def norm_text(s: str) -> str:
    """Lower-case, fold quotes/dashes/non-breaking spaces, collapse whitespace."""
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = s.replace("–", "-").replace("—", "-").replace(" ", " ")
    return re.sub(r"\s+", " ", s).strip().lower()


def unit_scale(unit: str | None) -> float | None:
    """Scale named in a unit string ('USD billions' -> 1e9), or None if no scale is stated."""
    if not unit:
        return None
    u = unit.lower()
    for word, factor in SCALES:
        if re.search(rf"\b{word}s?\b", u):
            return factor
    return None


def first_number(text: str) -> float | None:
    m = re.search(r"-?\d[\d,]*\.?\d*", text or "")
    if not m:
        return None
    try:
        return float(m.group(0).replace(",", ""))
    except ValueError:
        return None


def close(a: float, b: float, tol: float) -> bool:
    if b == 0:
        return abs(a) <= tol
    return abs(a - b) / abs(b) <= tol


def score_number(res: dict, q: dict) -> tuple[bool, str]:
    gold = q.get("gold_value")
    tol = q.get("tolerance") or 0.005
    if not res["answerable"]:
        return False, "model said not answerable"
    value, from_text = res.get("value"), False
    if value is None:
        value, from_text = first_number(res["answer"]), True
    if value is None:
        return False, "no number in the answer"
    if gold is None:
        return False, "question has no gold_value"
    if close(value, gold, tol):
        return True, ""
    model_scale, gold_scale = unit_scale(res.get("unit")), unit_scale(q.get("unit")) or 1.0
    if model_scale:  # the model states its scale, so a factor of 1,000 or 1,000,000 is a units difference
        ratio = model_scale / gold_scale
        if any(abs(ratio / r - 1) < 1e-9 for r in VALID_RATIOS) and close(value * ratio, gold, tol):
            return True, ""
    where = "parsed from answer text" if from_text else "value"
    return False, f"{where} {value:g} {res.get('unit') or ''} vs gold {gold:g}".replace("  ", " ")


def score_text(res: dict, q: dict) -> tuple[bool, str]:
    if not res["answerable"]:
        return False, "model said not answerable"
    ans = norm_text(res["answer"])
    missing = [g for g in q.get("gold_text_all") or [] if norm_text(g) not in ans]
    if missing:
        return False, "answer lacks: " + "; ".join(missing)
    any_of = q.get("gold_text_any") or []
    if any_of and not any(norm_text(g) in ans for g in any_of):
        return False, "answer has none of: " + "; ".join(any_of)
    return True, ""


def score_citation(res: dict, q: dict) -> tuple[bool, str]:
    if not res.get("citations"):
        return False, "no valid citation"
    if res.get("citations_dropped"):
        return False, "cited ids that were not retrieved: " + ", ".join(res["citations_dropped"])
    by_id = {c["id"]: c["text"] for c in res.get("retrieved", [])}
    combined = norm_text(" ".join(by_id.get(c, "") for c in res["citations"]))
    missing = [e for e in q.get("evidence") or [] if norm_text(e) not in combined]
    if missing:
        return False, "cited passages lack evidence: " + "; ".join(missing)
    return True, ""


def score_correct(res: dict, q: dict) -> tuple[bool, str]:
    if q["type"] == "number":
        return score_number(res, q)
    if q["type"] == "text":
        return score_text(res, q)
    if res["answerable"]:
        return False, "answered a question the documents cannot answer"
    return True, ""


def score_question(res: dict, q: dict) -> dict:
    correct, why_c = score_correct(res, q)
    out = {"correct": correct, "correct_reason": why_c, "citation_supported": None, "citation_reason": ""}
    if q["type"] == "unanswerable":
        out["passed"] = correct
        return out
    cited, why_s = score_citation(res, q)
    out.update(citation_supported=cited, citation_reason=why_s, passed=correct and cited)
    return out


# ---------------------------------------------------------------- run


def load_questions(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip() and not line.lstrip().startswith("#")]


def breakdown(records: list[dict], key_fn) -> dict:
    groups: dict[str, list[dict]] = {}
    for r in records:
        for k in key_fn(r):
            groups.setdefault(k, []).append(r)
    return {k: {"questions": len(v), "passed": sum(r["passed"] for r in v)} for k, v in sorted(groups.items())}


def summarise(records: list[dict], baseline: bool) -> dict:
    n = len(records)
    ans = [r for r in records if r["type"] != "unanswerable"]
    unans = [r for r in records if r["type"] == "unanswerable"]
    s = {
        "questions": n,
        "passed": sum(r["passed"] for r in records),
        "answerable_questions": len(ans),
        "answer_correct": sum(r["correct"] for r in ans),
        "citation_supported": sum(bool(r["citation_supported"]) for r in ans),
        "unanswerable_questions": len(unans),
        "correct_refusals": sum(r["correct"] for r in unans),
        "by_difficulty": breakdown(records, lambda r: [r["difficulty"]]),
        "by_company": breakdown(records, lambda r: r["company"] or ["none"]),
    }
    if baseline:
        s["baseline_correct"] = sum(bool(r["baseline_correct"]) for r in records)
        s["baseline_answer_correct_on_answerable"] = sum(bool(r["baseline_correct"]) for r in ans)
        s["baseline_correct_refusals"] = sum(bool(r["baseline_correct"]) for r in unans)
    return s


def short(text: str, n: int = 90) -> str:
    text = re.sub(r"\s+", " ", text or "")
    return text if len(text) <= n else text[: n - 1] + "..."


def write_outputs(out_dir: Path, meta: dict, summary: dict, records: list[dict]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "scorecard.json").write_text(
        json.dumps({**meta, "summary": summary, "records": records}, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    write_markdown(out_dir / "scorecard.md", meta, summary, records)
    write_xlsx(out_dir / "details.xlsx", records)


def write_markdown(path: Path, meta: dict, s: dict, records: list[dict]) -> None:
    has_base = "baseline_correct" in s
    L = [
        "# Scorecard",
        "",
        f"- Model: {meta['model']} (provider: {meta['provider']})",
        f"- Run at: {meta['timestamp']}",
        f"- Question file: {meta['questions_file']}",
        "",
        "## Summary",
        "",
        f"- Passed: {s['passed']}/{s['questions']}",
        f"- Answer correct (answerable questions): {s['answer_correct']}/{s['answerable_questions']}",
        f"- Citation supported (answerable questions): {s['citation_supported']}/{s['answerable_questions']}",
        f"- Correct refusals: {s['correct_refusals']}/{s['unanswerable_questions']}",
    ]
    if has_base:
        L.append(f"- Same model without documents, correct: {s['baseline_correct']}/{s['questions']}")
    L += ["", "## By difficulty", "", "| Difficulty | Questions | Passed |", "|---|---|---|"]
    L += [f"| {k} | {v['questions']} | {v['passed']} |" for k, v in s["by_difficulty"].items()]
    L += ["", "## By company", "", "| Company | Questions | Passed |", "|---|---|---|"]
    L += [f"| {k} | {v['questions']} | {v['passed']} |" for k, v in s["by_company"].items()]
    L += ["", "## Every question", ""]
    head = "| Id | Difficulty | Type | Result | Reason for any miss |" + (" Without documents |" if has_base else "")
    L += [head, "|---|---|---|---|---|" + ("---|" if has_base else "")]
    for r in records:
        reason = "; ".join(x for x in (r["correct_reason"], r["citation_reason"]) if x) or ""
        cell = short(reason, 120).replace("|", "\\|")
        row = f"| {r['id']} | {r['difficulty']} | {r['type']} | {'PASS' if r['passed'] else 'MISS'} | {cell} |"
        if has_base:
            row += f" {'correct' if r['baseline_correct'] else 'wrong'} |"
        L.append(row)
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


def write_xlsx(path: Path, records: list[dict]) -> None:
    import pandas as pd

    rows = []
    for r in records:
        gold = r["gold_value"] if r["type"] == "number" else (
            "; ".join((r["gold_text_all"] or []) + (["any of: " + " / ".join(r["gold_text_any"])] if r["gold_text_any"] else []))
            if r["type"] == "text" else "(not in documents)"
        )
        rows.append(
            {
                "id": r["id"], "difficulty": r["difficulty"], "type": r["type"], "company": ", ".join(r["company"]),
                "question": r["question"], "gold": gold, "gold_unit": r["unit"],
                "model_answerable": r["answerable"], "model_answer": r["answer"], "model_value": r["value"],
                "model_unit": r["model_unit"], "citations": ", ".join(r["citations"]), "quote": r["quote"],
                "correct": r["correct"], "correct_reason": r["correct_reason"],
                "citation_supported": r["citation_supported"], "citation_reason": r["citation_reason"],
                "passed": r["passed"], "baseline_answer": r.get("baseline_answer"),
                "baseline_value": r.get("baseline_value"), "baseline_correct": r.get("baseline_correct"),
                "error": r.get("error", ""),
            }
        )
    pd.DataFrame(rows).to_excel(path, index=False, engine="openpyxl")


def run(questions_path: Path, limit: int | None = None, baseline: bool = True, out_dir: Path = DEFAULT_OUT) -> dict:
    from .answer import answer_question, answer_without_documents
    from .llm import resolve

    questions = load_questions(questions_path)
    if limit:
        questions = questions[:limit]
    provider, model = resolve()
    records: list[dict] = []
    for i, q in enumerate(questions, start=1):
        t0 = time.time()
        q.setdefault("company", [])
        q.setdefault("difficulty", "medium")
        error = ""
        try:
            res = answer_question(q["question"])
        except Exception as err:  # keep going: one failure is a miss, not a crash
            error = f"{type(err).__name__}: {err}"
            res = {"answerable": False, "answer": "", "value": None, "unit": None, "citations": [],
                   "citations_dropped": [], "quote": "", "retrieved": []}
        sc = score_question(res, q)
        rec = {
            "id": q["id"], "company": q["company"], "type": q["type"], "difficulty": q["difficulty"],
            "question": q["question"], "gold_value": q.get("gold_value"), "unit": q.get("unit"),
            "gold_text_all": q.get("gold_text_all") or [], "gold_text_any": q.get("gold_text_any") or [],
            "evidence": q.get("evidence") or [],
            "answerable": res["answerable"], "answer": res["answer"], "value": res["value"],
            "model_unit": res.get("unit"), "citations": res["citations"],
            "citations_dropped": res.get("citations_dropped", []), "quote": res["quote"],
            "retrieved_ids": [c["id"] for c in res["retrieved"]], **sc,
        }
        if error:
            rec["error"] = error
            rec["correct_reason"] = rec["correct_reason"] or error
        if baseline:
            try:
                b = answer_without_documents(q["question"])
                bsc = score_correct(b, q)
                rec.update(baseline_answer=b["answer"], baseline_answerable=b["answerable"],
                           baseline_value=b["value"], baseline_unit=b.get("unit"),
                           baseline_correct=bsc[0], baseline_reason=bsc[1])
            except Exception as err:
                rec.update(baseline_answer=f"ERROR {err}", baseline_answerable=False, baseline_value=None,
                           baseline_unit=None, baseline_correct=False, baseline_reason=str(err))
        records.append(rec)
        print(
            f"[{i}/{len(questions)}] {q['id']} {q['type']}/{q['difficulty']}: "
            f"{'PASS' if rec['passed'] else 'MISS'}"
            + (f" (baseline {'ok' if rec['baseline_correct'] else 'wrong'})" if baseline else "")
            + f" {time.time() - t0:.0f}s" + (f" ERROR {error}" if error else ""),
            flush=True,
        )
    summary = summarise(records, baseline)
    meta = {
        "model": model, "provider": provider, "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "questions_file": str(questions_path.name), "baseline": baseline,
    }
    write_outputs(out_dir, meta, summary, records)
    return {**meta, "summary": summary}


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Run the test questions and write the scorecard.")
    ap.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--no-baseline", action="store_true")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    a = ap.parse_args(argv)
    result = run(a.questions, a.limit, not a.no_baseline, a.out)
    s = result["summary"]
    print("\nSummary")
    print(f"  model: {result['model']} ({result['provider']})")
    print(f"  passed: {s['passed']}/{s['questions']}")
    print(f"  answer correct: {s['answer_correct']}/{s['answerable_questions']}")
    print(f"  citation supported: {s['citation_supported']}/{s['answerable_questions']}")
    print(f"  correct refusals: {s['correct_refusals']}/{s['unanswerable_questions']}")
    if "baseline_correct" in s:
        print(f"  without documents correct: {s['baseline_correct']}/{s['questions']}")
    print(f"  written to: {a.out}")


if __name__ == "__main__":
    main()
