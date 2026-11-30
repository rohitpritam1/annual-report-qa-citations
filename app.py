"""Streamlit screen: ask questions and see the scorecard."""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

SCORECARD = ROOT / "results" / "scorecard.json"
SAMPLES = [
    "What were Apple's total net sales in fiscal 2026?",
    "How does Microsoft's research and development expense compare with Nike's?",
    "What does Nike say about tariffs?",
    "What is Microsoft's plan for acquiring a stadium in 2030?",
]

st.set_page_config(page_title="Annual Report Q&A with Source Citations", layout="wide")
st.title("Annual Report Q&A with Source Citations")
st.caption(
    "Personal demonstration project. Documents: public FY2026 annual reports (Form 10-K) "
    "from Microsoft, Apple and Nike."
)


def highlight(text: str, quote: str) -> str:
    """Escape the passage and wrap the quote in <mark> when it appears (whitespace-insensitive)."""
    safe = html.escape(text)
    q = quote.strip()
    if q:
        pattern = r"\s+".join(re.escape(html.escape(w)) for w in q.split())
        safe, n = re.subn(pattern, lambda m: f"<mark>{m.group(0)}</mark>", safe, count=1, flags=re.I)
    return safe.replace("$", "&#36;").replace("\n", "<br>")


def plain(text: str) -> str:
    """Stop Streamlit from reading dollar amounts as maths."""
    return text.replace("$", "\\$")


def where(c: dict) -> str:
    page = ""
    if c.get("page"):
        page = f", page {c['page']}" + (f"-{c['page_end']}" if c.get("page_end") else "")
    return f"{c['company_name']} ({c['id']}) | {c['section']}{page}"


def show_passage(c: dict, quote: str = "") -> None:
    st.markdown(f"**{where(c)}**")
    st.markdown(
        f"<div style='font-size:0.9rem;line-height:1.5;border-left:3px solid #999;padding:0.4rem 0.8rem;"
        f"margin-bottom:1rem'>{highlight(c['text'], quote)}</div>",
        unsafe_allow_html=True,
    )


@st.cache_resource
def ready() -> str | None:
    """Return an error message if the index or the model is not ready."""
    from filingqa import parse

    if not parse.CHUNKS_PATH.exists():
        return "The index is missing. Run: python run.py setup"
    return None


def ask_tab() -> None:
    if "q" not in st.session_state:
        st.session_state.q = ""
    cols = st.columns(len(SAMPLES))
    for col, sample in zip(cols, SAMPLES):
        if col.button(sample, use_container_width=True):
            st.session_state.q = sample
    question = st.text_area("Question", key="q", height=80, placeholder="Ask about Microsoft, Apple or Nike")
    if not st.button("Ask", type="primary") or not question.strip():
        return
    problem = ready()
    if problem:
        st.error(problem)
        return
    from filingqa.answer import answer_question

    with st.spinner("Searching the reports and answering"):
        try:
            res = answer_question(question.strip())
        except Exception as err:
            st.error(f"The model could not be reached or failed: {err}")
            return

    st.caption(f"Answered by {res['model']} ({res['provider']})")
    if res["answerable"]:
        st.subheader(plain(res["answer"]))
        if res["value"] is not None:
            label = f"Value ({res['unit']})" if res.get("unit") else "Value"
            st.metric(label, f"{res['value']:,.4g}" if abs(res["value"]) < 1e4 else f"{res['value']:,.0f}")
    else:
        st.warning("Not in these documents")
        if res["answer"]:
            st.write(plain(res["answer"]))

    cited = [c for c in res["retrieved"] if c["id"] in res["citations"]]
    others = [c for c in res["retrieved"] if c["id"] not in res["citations"]]
    if cited:
        st.markdown("#### Source passages")
        if res["quote"] and not res.get("quote_verified"):
            st.caption("The quoted text could not be found word for word in the cited passages.")
        for c in cited:
            show_passage(c, res["quote"])
    elif res["answerable"]:
        st.caption("The model gave no valid citation for this answer, so treat it as unverified.")
    if others:
        with st.expander(f"Other retrieved passages ({len(others)})"):
            for c in others:
                show_passage(c)


def scorecard_tab() -> None:
    if not SCORECARD.exists():
        st.info("No scorecard yet. Run `python run.py eval` to create one.")
        return
    data = json.loads(SCORECARD.read_text(encoding="utf-8"))
    s, records = data["summary"], data["records"]
    st.caption(f"Model: {data['model']} ({data['provider']}). Run at {data['timestamp']}. Questions: {data['questions_file']}")
    a, b, c, d, e = st.columns(5)
    a.metric("Passed", f"{s['passed']}/{s['questions']}")
    b.metric("Answers correct", f"{s['answer_correct']}/{s['answerable_questions']}")
    c.metric("Citations supported", f"{s['citation_supported']}/{s['answerable_questions']}")
    d.metric("Correct refusals", f"{s['correct_refusals']}/{s['unanswerable_questions']}")
    if "baseline_correct" in s:
        e.metric("Same model, no documents", f"{s['baseline_correct']}/{s['questions']}")
        with_docs = sum(r["correct"] for r in records)
        chart = pd.DataFrame(
            {"Correct answers": [with_docs, s["baseline_correct"]]},
            index=["With documents", "Without documents"],
        )
        st.markdown("#### Correct answers, with and without the documents")
        st.bar_chart(chart, horizontal=True, height=190)
    st.markdown("#### Every question")
    rows = [
        {
            "id": r["id"], "difficulty": r["difficulty"], "type": r["type"],
            "result": "pass" if r["passed"] else "MISS",
            "why": "; ".join(x for x in (r["correct_reason"], r["citation_reason"]) if x),
            "question": r["question"], "model answer": r["answer"],
            "without documents": ("correct" if r.get("baseline_correct") else "wrong") if "baseline_correct" in r else "",
        }
        for r in records
    ]
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)


tab_ask, tab_score = st.tabs(["Ask", "Scorecard"])
with tab_ask:
    ask_tab()
with tab_score:
    scorecard_tab()
