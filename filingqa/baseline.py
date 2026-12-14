"""The comparison retriever: plain BM25 on passage text, the first thing a team would try.

No section titles, no two-word phrases, no query clean-up, no table preference, no company filter. It
splits words on letters and digits, lower-cases them and ranks passages with the same BM25 formula
(k1 = 1.5, b = 0.75) over the same passages. The model and the prompt are the same as for the tuned
retriever, so the only difference between the two systems is which eight passages the model is shown.
"""
from __future__ import annotations

import re
from collections import Counter

import numpy as np

from .parse import load_chunks

K1 = 1.5
B = 0.75
WORD_RE = re.compile(r"[a-z0-9]+")


def words(text: str) -> list[str]:
    return WORD_RE.findall(text.lower())


class PlainBM25:
    def __init__(self, chunks: list[dict]) -> None:
        self.chunks = chunks
        self.n = len(chunks)
        postings: dict[str, list[tuple[int, int]]] = {}
        lengths = np.zeros(self.n, dtype=np.float32)
        for i, c in enumerate(chunks):
            toks = words(c["text"])
            lengths[i] = len(toks)
            for t, k in Counter(toks).items():
                postings.setdefault(t, []).append((i, k))
        self.postings = {
            t: (np.array([d for d, _ in p], dtype=np.int32), np.array([k for _, k in p], dtype=np.float32))
            for t, p in postings.items()
        }
        self.doc_len = lengths
        self.avg_len = float(lengths.mean())

    def scores(self, question: str) -> np.ndarray:
        s = np.zeros(self.n, dtype=np.float32)
        for t in set(words(question)):
            post = self.postings.get(t)
            if post is None:
                continue
            docs, tf = post
            idf = np.log(1 + (self.n - len(docs) + 0.5) / (len(docs) + 0.5))
            denom = tf + K1 * (1 - B + B * self.doc_len[docs] / self.avg_len)
            s[docs] += idf * tf * (K1 + 1) / denom
        return s


_INDEX: PlainBM25 | None = None


def retrieve_plain(question: str, top_k: int = 8) -> list[dict]:
    """Top-k passages by plain BM25 over all three reports, best first."""
    global _INDEX
    if _INDEX is None:
        _INDEX = PlainBM25(load_chunks())
    s = _INDEX.scores(question)
    order = [int(i) for i in np.argsort(-s)[:top_k] if s[i] > 0]
    return [{**_INDEX.chunks[i], "score": round(float(s[i]), 4)} for i in order]
