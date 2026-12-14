import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from filingqa import llm  # noqa: E402
from filingqa.baseline import PlainBM25, words  # noqa: E402
from filingqa.retrieve import BM25Index, detect_companies, tokenize  # noqa: E402

CHUNKS = [
    dict(id="AAPL-0001", company="AAPL", section="Item 8", text="Total net sales | 478,834 | 416,161\nOperating income | 158,063"),
    dict(id="MSFT-0001", company="MSFT", section="Item 8", text="Total revenue | 331,839 | 281,724\nOperating income | 155,237"),
    dict(id="NKE-0001", company="NKE", section="Item 1", text="NIKE designs athletic footwear and apparel in Beaverton, Oregon."),
]


def test_tokenize_numbers_and_plurals():
    toks = tokenize("Segments grew to 281,724 and R&D")
    assert "segment" in toks and "281,724" in toks and "281724" in toks and "r&d" in toks and "rd" in toks


def test_detect_companies():
    assert detect_companies("Microsoft net income vs Apple") == ["MSFT", "AAPL"]
    assert detect_companies("What is a 10-K?") == []


def test_tuned_index_ranks_the_right_passage():
    idx = BM25Index(CHUNKS)
    s = idx.scores("What was the operating income?")
    assert s[0] > 0 and s[2] == 0
    assert np.argmax(idx.scores("Where is the athletic footwear company headquartered, Beaverton?")) == 2


def test_plain_bm25_ranks_and_ignores_empty_matches():
    idx = PlainBM25(CHUNKS)
    s = idx.scores("Beaverton Oregon")
    assert np.argmax(s) == 2 and s[0] == 0
    assert words("R&D 281,724") == ["r", "d", "281", "724"]
    assert idx.scores("zzzz").sum() == 0


def test_extract_json_variants():
    assert llm.extract_json('{"a": 1}') == {"a": 1}
    assert llm.extract_json('Sure!\n```json\n{"a": {"b": "}"}}\n```') == {"a": {"b": "}"}}
    assert llm.extract_json('text before {"a": 2} text after') == {"a": 2}
    try:
        llm.extract_json("no json here")
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")


def test_cache_makes_a_repeat_free(tmp_path, monkeypatch):
    monkeypatch.setattr(llm, "CACHE_DIR", tmp_path)
    calls = []

    def fake(system, user, model):
        calls.append(user)
        return '{"answer": "x"}', {"cost_usd": 0.01, "models": ["m-1"]}

    monkeypatch.setitem(llm.__dict__, "_call_claude_cli", fake)
    llm.reset_usage()
    assert llm.complete_json("s", "u", provider="claude-cli", model="m") == {"answer": "x"}
    assert llm.complete_json("s", "u", provider="claude-cli", model="m") == {"answer": "x"}
    assert len(calls) == 1
    snap = llm.usage_snapshot()
    assert snap["calls"] == 1 and snap["cache_hits"] == 1 and snap["models"] == ["m-1"]
    assert snap["cost_usd"] == 0.01 and snap["cost_usd_incl_cached"] == 0.02
    assert len(list(tmp_path.glob("*.json"))) == 1


def test_normalise_keeps_only_retrieved_citations():
    from filingqa.answer import format_passages, normalise

    raw = {"answerable": "true", "answer": " ok ", "value": "1,234.5", "unit": "USD millions",
           "citations": ["[AAPL-0001]", "AAPL-9999", "AAPL-0001"], "quote": "q"}
    out = normalise(raw, {"AAPL-0001"})
    assert out["answerable"] is True and out["value"] == 1234.5
    assert out["citations"] == ["AAPL-0001"] and out["citations_dropped"] == ["AAPL-9999"]
    block = format_passages([dict(CHUNKS[0], company_name="Apple", fiscal_year="2026", page=3)])
    assert block.startswith("[AAPL-0001] Apple, 2026, Item 8, page 3")
