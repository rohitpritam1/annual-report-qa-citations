"""Every evidence string of every answerable question must appear in a passage of the right company."""
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
CHUNKS = ROOT / "data" / "index" / "chunks.jsonl"
pytestmark = pytest.mark.skipif(not CHUNKS.exists(), reason="run `python run.py setup` first")


@pytest.mark.parametrize("name", ["questions.jsonl", "heldout_questions.jsonl"])
def test_evidence_present(name):
    chunks = [json.loads(line) for line in CHUNKS.open(encoding="utf-8")]
    for line in (ROOT / "eval" / name).open(encoding="utf-8"):
        q = json.loads(line)
        if q["type"] == "unanswerable":
            continue
        for item in q["evidence"]:
            alts = item.split(" || ")
            found = any(
                a.lower() in " ".join(c["text"].split()).lower()
                for c in chunks if not q["company"] or c["company"] in q["company"] for a in alts
            )
            assert found, (q["id"], item)
