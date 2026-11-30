"""Download the three annual reports (Form 10-K) this demo answers questions about.

The reports are public documents, taken from each company's own investor
relations site. The list is frozen so that the test questions in
eval/questions.jsonl always refer to the same text.
"""
from __future__ import annotations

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

USER_AGENT = "Mozilla/5.0 (compatible; filing-qa-demo/0.1)"


def fetch_all(force: bool = False) -> list[Path]:
    try:  # use the Windows certificate store when available (corporate / antivirus TLS inspection)
        import truststore

        truststore.inject_into_ssl()
    except Exception:
        pass

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    paths = []
    for _key, name, _fy, filename, url in FILINGS:
        out = RAW_DIR / filename
        paths.append(out)
        if out.exists() and out.stat().st_size > 100_000 and not force:
            print(f"[fetch] {name}: already downloaded ({out.stat().st_size / 1e6:.1f} MB)")
            continue
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=180) as resp:
            data = resp.read()
        if len(data) < 100_000:
            raise RuntimeError(f"{name}: download looks too small ({len(data)} bytes) from {url}")
        out.write_bytes(data)
        print(f"[fetch] {name}: saved {len(data) / 1e6:.1f} MB from {url}")
        time.sleep(1)
    return paths


if __name__ == "__main__":
    fetch_all()
