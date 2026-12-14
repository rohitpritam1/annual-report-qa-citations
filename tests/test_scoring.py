import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from filingqa.evaluate import contains_phrase, evidence_in, norm_text, score_citation, score_number, score_text, score_question  # noqa: E402
from filingqa.numbers import parse_number  # noqa: E402


def res(**kw):
    base = dict(answerable=True, answer="", value=None, unit=None, citations=[], citations_dropped=[], retrieved=[])
    return {**base, **kw}


NUM = dict(type="number", gold_value=478834, unit="USD millions", tolerance=0.005)


def test_number_exact_and_tolerance():
    assert score_number(res(value=478834), NUM)[0]
    assert score_number(res(value=478000), NUM)[0]       # within 0.5%
    assert not score_number(res(value=470000), NUM)[0]


def test_number_unit_scaling_only_when_stated():
    assert score_number(res(value=478.834, unit="USD billions"), NUM)[0]
    assert not score_number(res(value=478.834, unit=None), NUM)[0]
    assert not score_number(res(value=478.834, unit="USD thousands"), NUM)[0]


def test_number_refusal_is_wrong():
    assert not score_number(res(answerable=False, value=478834), NUM)[0]


def test_number_falls_back_to_answer_text_but_skips_years():
    ok, _ = score_number(res(answer="In 2026 net sales were 478,834 million"), NUM)
    assert ok
    assert parse_number("fiscal 2026") == 2026.0           # only a year: keep it
    assert parse_number("in 2026 it was 1,234.5") == 1234.5
    assert parse_number("-3.5%") == -3.5
    assert parse_number(None) is None and parse_number(True) is None


def test_text_phrase_must_be_a_whole_token():
    assert contains_phrase("Growth was 28% in Greater China", "28")
    assert not contains_phrase("Growth is forecast for 2028", "28")
    assert not contains_phrase("It grew 28.5%", "28")
    q = dict(type="text", gold_text_all=["Greater China"], gold_text_any=["28"])
    assert score_text(res(answer="Greater China, up 28%"), q)[0]
    assert not score_text(res(answer="Greater China, up in 2028"), q)[0]
    assert not score_text(res(answer="Japan, up 28%"), q)[0]


def test_evidence_alternatives():
    text = norm_text("Long-term debt | $ 31,067")
    assert evidence_in("Long-term debt | 31,067 || Long-term debt | $ 31,067", text)
    assert not evidence_in("Long-term debt | 31,067", text)


def test_citation_needs_retrieved_ids_and_evidence():
    q = dict(evidence=["Total assets | $ 404,548"])
    chunk = dict(id="AAPL-0106", text="Total assets | $ 404,548 | $ 359,241")
    assert score_citation(res(citations=["AAPL-0106"], retrieved=[chunk]), q)[0]
    assert not score_citation(res(citations=[], retrieved=[chunk]), q)[0]
    assert not score_citation(res(citations=["AAPL-0106"], citations_dropped=["X-1"], retrieved=[chunk]), q)[0]
    other = dict(id="AAPL-0001", text="nothing here")
    assert not score_citation(res(citations=["AAPL-0001"], retrieved=[chunk, other]), q)[0]


def test_unanswerable_passes_only_on_refusal():
    q = dict(type="unanswerable", evidence=[])
    assert score_question(res(answerable=False), q)["passed"]
    assert not score_question(res(answerable=True, answer="42"), q)["passed"]
