"""Second, looser look at citations on the held-out runs (a diagnostic, not the headline score).

The headline citation check wants the evidence written the way the table row reads, for example
"Effective tax rate | 20.3%". A model that cites a sentence of the discussion section ("the effective tax rate
was 20.3%") fails that check although the cited passage supports the answer. This script re-checks only the
answers that were correct but failed the citation check, asking whether the number itself is in a cited passage.
It writes results/heldout_citation_audit.md. It never changes a scorecard.
"""
from __future__ import annotations

import json
import re

from .evaluate import DEFAULT_OUT, norm_text
from .parse import load_chunks

NUM = re.compile(r"\d[\d,]*\.?\d*")


def numbers_in(item: str) -> list[str]:
    return [n.rstrip(".") for alt in item.split(" || ") for n in NUM.findall(alt)][:1] or [item]


def main() -> None:
    by_id = {c["id"]: c["text"] for c in load_chunks()}
    lines = ["# Held-out citation audit (looser check)", "",
             "Answers that were correct but failed the strict citation check. 'Number in cited passages' asks only",
             "whether each figure appears somewhere in a passage the model cited. It is a diagnostic. The headline",
             "scores use the strict check.", "",
             "| System | Question | Cited | Number in cited passages |", "|---|---|---|---|"]
    totals = {}
    for system in ("tuned", "plain"):
        card = json.loads((DEFAULT_OUT / "runs" / f"heldout_questions_{system}" / "scorecard.json").read_text(encoding="utf-8"))
        n_fail = n_loose = 0
        for r in card["records"]:
            if r["type"] == "unanswerable" or not r["correct"] or r["citation_supported"]:
                continue
            n_fail += 1
            cited = norm_text(" ".join(by_id.get(c, "") for c in r["citations"]))
            ok = bool(r["citations"]) and all(any(norm_text(n) in cited for n in numbers_in(e)) for e in r["evidence"])
            n_loose += ok
            lines.append(f"| {system} | {r['id']} | {', '.join(r['citations']) or 'none'} | {'yes' if ok else 'no'} |")
        totals[system] = (n_fail, n_loose)
    lines += [""] + [f"- {s}: {a} correct answers failed the strict citation check, {b} of them cite a passage that holds the number."
                     for s, (a, b) in totals.items()]
    (DEFAULT_OUT / "heldout_citation_audit.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
