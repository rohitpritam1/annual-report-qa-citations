"""Download the three annual reports (Form 10-K) this demo answers questions about.

The reports are public documents, taken from each company's own investor
relations site. The list is frozen so that the test questions in
eval/questions.jsonl always refer to the same text.
"""
from __future__ import annotations

import hashlib
import time
import urllib.request
from pathlib import Path

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"

# company key, display name, fiscal year label, file name, source URL
FILINGS = [
    (
        "MSFT",
        "Microsoft",
        "fiscal year ended June 30, 2026",
        "MSFT_FY2026_10K.docx",
        "https://cdn-dynmedia-1.microsoft.com/is/content/microsoftcorp/MSFT_FY26Q4_10K.docx",
    ),
    (
        "AAPL",
        "Apple",
        "fiscal year ended September 26, 2026",
        "AAPL_FY2026_10K.pdf",
        "https://s2.q4cdn.com/470004039/files/doc_earnings/2026/q4/filing/10K-Q4-2026-as-filed.pdf",
    ),
    (
        "NKE",
        "Nike",
        "fiscal year ended May 31, 2026",
        "NKE_FY2026_10K.pdf",
        "https://investors.nike.com/_assets/_fd285a47a22845f82bd5c8769d62cefc/nike/db/950/9550/annual_report/Nike-Inc-2026-10K.pdf",
    ),
]

# SHA-256 of the exact files the test questions were written against. A file that does not match is
# rejected: companies sometimes re-issue a document under the same URL.
SHA256 = {
    "MSFT_FY2026_10K.docx": "55b3613c22faaa1c99377003cf1d56a0d8a65c1e25f649d82b2fd03c3bd1996a",
    "AAPL_FY2026_10K.pdf": "f9a3e5b32cb7cbf2c44dc2faadc0edc9946ff0189499a2a543e6eaec2158bf5e",
    "NKE_FY2026_10K.pdf": "6e0e3096ccf9d8f8514c8067dc2e2b26605b5364612918ba3373b70e2b59c93b",
}

USER_AGENT = "Mozilla/5.0 (compatible; filing-qa-demo/0.1)"


def sha256_of(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fetch_all(force: bool = False) -> list[Path]:
    from .llm import trust_system_certificates

    trust_system_certificates()

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    paths = []
    for _key, name, _fy, filename, url in FILINGS:
        out = RAW_DIR / filename
        paths.append(out)
        if out.exists() and out.stat().st_size > 100_000 and not force:
            if sha256_of(out.read_bytes()) != SHA256[filename]:
                raise RuntimeError(f"{filename} does not match the expected SHA-256. Delete it and run setup again.")
            print(f"[fetch] {name}: already downloaded and checksum ok ({out.stat().st_size / 1e6:.1f} MB)")
            continue
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=180) as resp:
            data = resp.read()
        if len(data) < 100_000:
            raise RuntimeError(f"{name}: download looks too small ({len(data)} bytes) from {url}")
        if sha256_of(data) != SHA256[filename]:
            raise RuntimeError(
                f"{name}: the downloaded file does not match the expected SHA-256 ({sha256_of(data)}). "
                "The company may have re-issued the document. The test questions refer to the original file."
            )
        out.write_bytes(data)
        print(f"[fetch] {name}: saved {len(data) / 1e6:.1f} MB from {url}")
        time.sleep(1)
    return paths


if __name__ == "__main__":
    fetch_all()
