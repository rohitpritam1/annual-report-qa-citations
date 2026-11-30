"""BM25 retrieval over the chunks, written with numpy only.

If the question names one or more of the three companies, the search is
restricted to those companies and each one gets a fair share of the top-k.

Three things make plain BM25 work on financial reports:
- the section title is indexed with the passage, so "income statement" style
  wording in a heading counts;
- two-word phrases ("net income", "property equipment") are scored as well as
  single words, so a passage with the exact phrase beats one that merely
  repeats "income";
- words that carry no search signal in this corpus (the company name once the
  search is already restricted to it, "fiscal", "millions", "dollars") are
  dropped from the question, and questions asking for a figure give a mild
  preference to passages that are mostly table rows.
"""
from __future__ import annotations

import re
from collections import Counter

import numpy as np

from .parse import load_chunks

K1 = 1.5
B = 0.75

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "did", "do", "does", "for", "from", "had", "has", "have",
    "how", "in", "is", "it", "its", "of", "on", "or", "that", "the", "their", "this", "to", "was", "were",
    "what", "which", "who", "with", "than", "many", "much", "per", "about", "between",
}

# Question words that say how to express the answer, not what to look for.
QUERY_NOISE = {
    "fiscal", "year", "us", "usd", "dollar", "dollars", "million", "millions", "billion", "billions",
    "percent", "percentage", "approximately", "end", "during", "came", "come", "more", "most",
}
PHRASE_WEIGHT = 1.5   # weight of a two-word phrase match relative to a single word
TITLE_REPEAT = 2      # how many times the section title is counted in a passage
TABLE_PREFERENCE = 0.6  # extra weight for table-heavy passages on "how much" questions
FIGURE_QUESTION_RE = re.compile(
    r"\b(how much|how many|what (was|were)|by how much|what percentage|by what percentage|what share)\b", re.I
)

COMPANY_ALIASES = {
    "MSFT": ["microsoft", "msft"],
    "AAPL": ["apple", "aapl"],
    "NKE": ["nike", "nke"],
}

# words, numbers with commas/decimals (281,724  3.5), and joined tokens such as 10-K, R&D, 401(k)-style pieces
TOKEN_RE = re.compile(r"[a-z0-9]+(?:[.,&'\-][a-z0-9]+)*")


def tokenize(text: str) -> list[str]:
    text = text.lower().replace("’", "'").replace("–", "-").replace("—", "-")
    tokens: list[str] = []
    for tok in TOKEN_RE.findall(text):
        tok = tok.replace("'s", "") if tok.endswith("'s") else tok
        if tok.replace(",", "").replace(".", "").isdigit():
            tokens.append(tok)
            plain = tok.replace(",", "")
            if plain != tok:
                tokens.append(plain)  # 281,724 also matches 281724
            continue
        parts = re.split(r"[.,&'\-]", tok)
        if len(parts) > 1:
            tokens.append(tok)  # whole token: 10-k, r&d
            tokens.append("".join(parts))  # joined: 10k, rd
            tokens.extend(p for p in parts if len(p) > 1 and p not in STOPWORDS)
        else:
            tokens.append(tok)
    out = []
    for t in tokens:
        if t in STOPWORDS:
            continue
        if len(t) > 3 and t.endswith("s") and not t.endswith("ss") and t.isalpha():
            t = t[:-1]  # crude plural strip so "segments" matches "segment"
        out.append(t)
    return out


def detect_companies(question: str) -> list[str]:
    q = question.lower()
    found = []
    for key, aliases in COMPANY_ALIASES.items():
        if any(re.search(rf"\b{re.escape(a)}\b", q) for a in aliases):
            found.append(key)
    return found


def phrases(tokens: list[str]) -> list[str]:
    """Adjacent word pairs, skipping pure numbers."""
    out = []
    for a, b in zip(tokens, tokens[1:]):
        if a[0].isdigit() or b[0].isdigit():
            continue
        out.append(a + "_" + b)
    return out


def table_share(text: str) -> float:
    lines = [ln for ln in text.split("\n") if ln.strip()]
    if not lines:
        return 0.0
    return sum(1 for ln in lines if " | " in ln) / len(lines)


class BM25Index:
    def __init__(self, chunks: list[dict]) -> None:
        self.chunks = chunks
        n = len(chunks)
        self.postings: dict[str, tuple[np.ndarray, np.ndarray]] = {}
        doc_len = np.zeros(n, dtype=np.float32)
        acc: dict[str, list[tuple[int, int]]] = {}
        for i, c in enumerate(chunks):
            title = (c.get("section") or "") + "\n"
            toks = tokenize(title * TITLE_REPEAT + c["text"])
            doc_len[i] = len(toks)
            counts = Counter(toks)
            counts.update(phrases(toks))
            for t, k in counts.items():
                acc.setdefault(t, []).append((i, k))
        for t, plist in acc.items():
            self.postings[t] = (
                np.array([d for d, _ in plist], dtype=np.int32),
                np.array([k for _, k in plist], dtype=np.float32),
            )
        self.n = n
        self.doc_len = doc_len
        self.avg_len = float(doc_len.mean())
        self.company = np.array([c["company"] for c in chunks])
        self.table_share = np.array([table_share(c["text"]) for c in chunks], dtype=np.float32)

    def _term(self, s: np.ndarray, term: str, weight: float) -> None:
        post = self.postings.get(term)
        if post is None:
            return
        docs, tf = post
        idf = np.log(1 + (self.n - len(docs) + 0.5) / (len(docs) + 0.5))
        denom = tf + K1 * (1 - B + B * self.doc_len[docs] / self.avg_len)
        s[docs] += weight * idf * tf * (K1 + 1) / denom

    def scores(self, question: str, drop: set[str] | None = None) -> np.ndarray:
        drop = (drop or set()) | QUERY_NOISE
        toks = [t for t in tokenize(question) if t not in drop]
        s = np.zeros(self.n, dtype=np.float32)
        for t in set(toks):
            self._term(s, t, 1.0)
        for ph in set(phrases(toks)):
            self._term(s, ph, PHRASE_WEIGHT)
        if FIGURE_QUESTION_RE.search(question):
            s *= 1 + TABLE_PREFERENCE * self.table_share
        return s


_INDEX: BM25Index | None = None


def get_index() -> BM25Index:
    global _INDEX
    if _INDEX is None:
        _INDEX = BM25Index(load_chunks())
    return _INDEX


def retrieve(question: str, top_k: int = 8) -> list[dict]:
    """Return up to top_k chunk dicts (with a "score" field), best first."""
    idx = get_index()
    companies = detect_companies(question)
    # once the search is restricted to a company, its name is no longer a useful search word
    drop = {a for c in companies for a in COMPANY_ALIASES[c]}
    scores = idx.scores(question, drop=drop)

    if not companies:
        order = np.argsort(-scores)[:top_k]
        picked = [int(i) for i in order if scores[i] > 0]
    else:
        ranked = {}
        for c in companies:
            mask = idx.company == c
            cand = np.where(mask)[0]
            ranked[c] = [int(i) for i in cand[np.argsort(-scores[cand])] if scores[i] > 0]
        share = max(1, top_k // len(companies))
        picked = []
        for c in companies:
            picked.extend(ranked[c][:share])
        leftovers = sorted(
            (i for c in companies for i in ranked[c][share:]), key=lambda i: -scores[i]
        )
        picked.extend(leftovers[: max(0, top_k - len(picked))])

    picked.sort(key=lambda i: -scores[i])
    return [{**idx.chunks[i], "score": round(float(scores[i]), 4)} for i in picked[:top_k]]


if __name__ == "__main__":
    import sys

    for r in retrieve(" ".join(sys.argv[1:]) or "total net sales"):
        print(r["id"], r["score"], r["text"][:120].replace("\n", " / "))
