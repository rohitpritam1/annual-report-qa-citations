"""Turn the three raw 10-K files into ordered, citable text chunks.

PDF files are read page by page (the page number is kept). The Word file is
read in document order, paragraphs and tables interleaved (no page numbers).
Tables become one line per row with cells joined by " | ", and the line just
above a table (its caption) stays in the same chunk as the first rows.

The documents are treated as data only. Nothing in them is ever executed or
followed as an instruction.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from .fetch import FILINGS, RAW_DIR

INDEX_DIR = Path(__file__).resolve().parent.parent / "data" / "index"
CHUNKS_PATH = INDEX_DIR / "chunks.jsonl"

TARGET_WORDS = 250  # flush a chunk once it reaches this many words
MAX_WORDS = 320  # never grow a chunk past this (unless one unit is bigger)
OVERLAP_WORDS = 40  # whole trailing lines repeated at the start of the next chunk

# Standard 10-K item titles (same wording for every company, so sections look alike).
ITEM_TITLES = {
    "1": "Business",
    "1A": "Risk Factors",
    "1B": "Unresolved Staff Comments",
    "1C": "Cybersecurity",
    "2": "Properties",
    "3": "Legal Proceedings",
    "4": "Mine Safety Disclosures",
    "5": "Market for Registrant's Common Equity, Related Stockholder Matters and Issuer Purchases of Equity Securities",
    "6": "[Reserved]",
    "7": "Management's Discussion and Analysis of Financial Condition and Results of Operations",
    "7A": "Quantitative and Qualitative Disclosures About Market Risk",
    "8": "Financial Statements and Supplementary Data",
    "9": "Changes in and Disagreements with Accountants on Accounting and Financial Disclosure",
    "9A": "Controls and Procedures",
    "9B": "Other Information",
    "9C": "Disclosure Regarding Foreign Jurisdictions that Prevent Inspections",
    "10": "Directors, Executive Officers and Corporate Governance",
    "11": "Executive Compensation",
    "12": "Security Ownership of Certain Beneficial Owners and Management and Related Stockholder Matters",
    "13": "Certain Relationships and Related Transactions, and Director Independence",
    "14": "Principal Accountant Fees and Services",
    "15": "Exhibits and Financial Statement Schedules",
    "16": "Form 10-K Summary",
}
ITEM_ORDER = {k: i for i, k in enumerate(ITEM_TITLES)}

ITEM_RE = re.compile(r"^item\s*(\d{1,2}[abc]?)\s*[.:\-–—]", re.I)
NOTE_RE = re.compile(r"^note\s+(\d{1,2})\s*[–—\-:.]\s*(.+)$", re.I)
NUM_CELL = r"(?:\$\s*)?\(?-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?\)?%?"
CELL_RE = re.compile(rf"^(?:{NUM_CELL}|—|–|-)$")
FOOTER_RE = re.compile(r"^(?:\d{1,3}|.{0,40}form 10-k\s*\|\s*\d+|.{0,10}\|\s*\d{4} form 10-k.*)$", re.I)


@dataclass
class Unit:
    """One indivisible piece of text (a paragraph, a PDF line or a table row)."""

    text: str
    section: str
    page: int | None
    kind: str = "text"  # "text" or "row"
    keep_next: bool = False  # caption lines stay with the first table row
    header: str | None = None  # header row text, repeated when a table is split
    table_id: int = -1

    @property
    def words(self) -> int:
        return len(self.text.split())


def clean(text: str) -> str:
    text = re.sub(r"[      ​]", " ", text)
    return re.sub(r"[ \t]+", " ", text).strip()


def canonical_section(item: str, note: str | None) -> str:
    base = f"Item {item}. {ITEM_TITLES[item]}"
    return f"{base} > Note {note}" if note else base


class SectionTracker:
    """Follows the current 10-K item (and note) while reading a document in order."""

    def __init__(self) -> None:
        self.item = ""
        self.note: str | None = None

    @property
    def section(self) -> str:
        if not self.item:
            return "Cover page and front matter"
        return canonical_section(self.item, self.note)

    def feed(self, line: str) -> None:
        line = clean(line)
        if len(line) > 140:
            return
        m = ITEM_RE.match(line)
        if m and not re.search(r"\s\d{1,3}$", line):  # skip table-of-contents lines ending in a page number
            key = m.group(1).upper()
            if key in ITEM_ORDER and (not self.item or ITEM_ORDER[key] >= ITEM_ORDER[self.item]):
                if key != self.item:
                    self.item, self.note = key, None
                return
        m = NOTE_RE.match(line)
        if m and self.item == "8" and not re.search(r"\s\d{1,3}$", line):
            self.note = f"{m.group(1)} - {m.group(2).strip()[:70]}"


def split_cells(line: str) -> list[str] | None:
    """Split a PDF text line into [label, value, value...] when it looks like a table row."""
    tokens = line.split()
    cells: list[str] = []
    i = len(tokens)
    while i > 0:
        tok = tokens[i - 1]
        if tok == "$" and cells:  # attach a detached dollar sign to the value on its right
            cells[0] = "$ " + cells[0]
            i -= 1
        elif tok in (")", "%", ")%") and i > 1 and CELL_RE.match(tokens[i - 2] + tok):
            cells.insert(0, tokens[i - 2] + tok)
            i -= 2
        elif CELL_RE.match(tok):
            cells.insert(0, tok)
            i -= 1
        else:
            break
    # a stray "$" left at the end of the label belongs to the first value
    label = " ".join(tokens[:i])
    if label.endswith("$") and cells:
        label = label[:-1].strip()
        cells[0] = "$ " + cells[0]
    if len(cells) < 2:
        return None
    # glue "$" + number cells that were split into two tokens, e.g. "$" "27,062"
    return ([label] if label else []) + cells


def dedupe_row(cells: list[str]) -> list[str]:
    out: list[str] = []
    for c in cells:
        c = clean(c)
        if not c:
            continue
        if out and c in (")", "%", ")%"):
            out[-1] += c
        elif out and out[-1] == "$":
            out[-1] = "$ " + c
        else:
            out.append(c)
    return out


# ---------------------------------------------------------------- PDF


def parse_pdf(path: Path) -> list[Unit]:
    import pdfplumber

    units: list[Unit] = []
    tracker = SectionTracker()
    table_id = 0
    with pdfplumber.open(path) as pdf:
        for page_no, page in enumerate(pdf.pages, start=1):
            text = page.extract_text() or ""
            in_table = False
            header = None
            prev_text_unit: Unit | None = None
            for raw in text.split("\n"):
                line = clean(raw)
                if not line or FOOTER_RE.match(line):
                    continue
                tracker.feed(line)
                cells = split_cells(line)
                if cells:
                    row = " | ".join(cells)
                    if not in_table:
                        in_table = True
                        table_id += 1
                        header = row
                        if prev_text_unit is not None:
                            prev_text_unit.keep_next = True
                    units.append(Unit(row, tracker.section, page_no, "row", header=header, table_id=table_id))
                    prev_text_unit = None
                else:
                    in_table = False
                    u = Unit(line, tracker.section, page_no)
                    units.append(u)
                    prev_text_unit = u
    return units


# ---------------------------------------------------------------- DOCX


def iter_docx_blocks(doc):
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    for child in doc.element.body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            yield Paragraph(child, doc)
        elif tag == "tbl":
            yield Table(child, doc)


def parse_docx(path: Path) -> list[Unit]:
    import docx

    doc = docx.Document(str(path))
    units: list[Unit] = []
    tracker = SectionTracker()
    table_id = 0
    prev_text_unit: Unit | None = None
    for block in iter_docx_blocks(doc):
        if hasattr(block, "rows"):  # table
            rows: list[str] = []
            for row in block.rows:
                seen, texts = set(), []
                for cell in row.cells:
                    if id(cell._tc) in seen:
                        continue
                    seen.add(id(cell._tc))
                    texts.append(cell.text.replace("\n", " "))
                cells = dedupe_row(texts)
                if cells:
                    rows.append(" | ".join(cells))
            if not rows:
                continue
            table_id += 1
            if prev_text_unit is not None:
                prev_text_unit.keep_next = True
            for r in rows:
                units.append(Unit(r, tracker.section, None, "row", header=rows[0], table_id=table_id))
            prev_text_unit = None
        else:
            line = clean(block.text)
            if not line:
                continue
            tracker.feed(line)
            u = Unit(line, tracker.section, None)
            units.append(u)
            prev_text_unit = u
    return units


# ---------------------------------------------------------------- chunking


def split_long_text(unit: Unit) -> list[Unit]:
    """A single paragraph longer than MAX_WORDS is cut at sentence ends."""
    if unit.kind != "text" or unit.words <= MAX_WORDS:
        return [unit]
    sentences = re.split(r"(?<=[.;!?])\s+", unit.text)
    parts: list[Unit] = []
    buf: list[str] = []
    for s in sentences:
        if buf and sum(len(x.split()) for x in buf) + len(s.split()) > TARGET_WORDS:
            parts.append(Unit(" ".join(buf), unit.section, unit.page))
            buf = []
        buf.append(s)
    if buf:
        parts.append(Unit(" ".join(buf), unit.section, unit.page))
    return parts


def build_chunks(units: list[Unit]) -> list[list[Unit]]:
    flat: list[Unit] = []
    for u in units:
        flat.extend(split_long_text(u))

    chunks: list[list[Unit]] = []
    cur: list[Unit] = []
    cur_words = 0
    i = 0
    while i < len(flat):
        u = flat[i]
        section_changed = bool(cur) and u.section != cur[-1].section
        # a caption line must stay with the table row that follows it
        glued = u.words + (flat[i + 1].words if u.keep_next and i + 1 < len(flat) else 0)
        too_big = cur_words + glued > MAX_WORDS
        if cur and (section_changed or too_big or cur_words >= TARGET_WORDS) and not cur[-1].keep_next:
            chunks.append(cur)
            if section_changed:
                cur, cur_words = [], 0
            else:
                cur = overlap_tail(cur)
                in_same_table = u.kind == "row" and bool(cur) and cur[-1].table_id == u.table_id
                if u.kind == "row" and not in_same_table:
                    cur = []  # overlap only carries over within prose or inside one table
                # continuing a split table: repeat its header row first
                if u.kind == "row" and u.header and u.text != u.header and not (cur and cur[0].text == u.header):
                    cur.insert(0, Unit(u.header, u.section, u.page, "row", header=u.header, table_id=u.table_id))
                cur_words = sum(x.words for x in cur)
                if cur_words + glued > MAX_WORDS:
                    cur, cur_words = [], 0  # avoid an endless loop on oversized units
            continue
        cur.append(u)
        cur_words += u.words
        i += 1
    if cur:
        chunks.append(cur)
    return chunks


def overlap_tail(units: list[Unit]) -> list[Unit]:
    """Whole trailing units (never half a table row) worth about OVERLAP_WORDS words."""
    tail: list[Unit] = []
    words = 0
    for u in reversed(units):
        if words + u.words > OVERLAP_WORDS and tail:
            break
        if u.words > OVERLAP_WORDS * 2:
            break
        tail.insert(0, u)
        words += u.words
    return tail


def chunk_text(units: list[Unit]) -> str:
    return "\n".join(u.text for u in units)


def parse_all() -> list[dict]:
    records: list[dict] = []
    for key, name, fy, filename, _url in FILINGS:
        path = RAW_DIR / filename
        if not path.exists():
            raise FileNotFoundError(f"{path} is missing. Run: python run.py setup")
        units = parse_pdf(path) if filename.lower().endswith(".pdf") else parse_docx(path)
        for n, chunk in enumerate(build_chunks(units)):
            pages = [u.page for u in chunk if u.page is not None]
            rec = {
                "id": f"{key}-{n:04d}",
                "company": key,
                "company_name": name,
                "fiscal_year": fy,
                "section": chunk[0].section,
                "page": pages[0] if pages else None,
                "text": chunk_text(chunk),
            }
            if pages and pages[-1] != pages[0]:
                rec["page_end"] = pages[-1]
            records.append(rec)
    return records


def build_index() -> list[dict]:
    records = parse_all()
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    with CHUNKS_PATH.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return records


def load_chunks() -> list[dict]:
    if not CHUNKS_PATH.exists():
        raise FileNotFoundError("No index found. Run: python run.py setup")
    with CHUNKS_PATH.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


if __name__ == "__main__":
    recs = build_index()
    print(f"{len(recs)} chunks written to {CHUNKS_PATH}")
