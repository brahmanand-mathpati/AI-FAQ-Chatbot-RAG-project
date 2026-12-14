"""Read PDF, Word, HTML, Markdown, text and FAQ sheets (CSV, Excel) into titled sections."""

import csv
import io
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

SUPPORTED = {".pdf", ".docx", ".html", ".htm", ".md", ".txt", ".csv", ".xlsx"}
MAX_CHUNK_CHARS = 900
UPDATED = re.compile(r"^last updated:?\s*(.+)$", re.I)


@dataclass
class Section:
    heading: str
    paragraphs: list[str] = field(default_factory=list)
    page: int | None = None


@dataclass
class Doc:
    file: str
    title: str
    updated: str
    sections: list[Section]


def _is_heading(line: str, following: str | None) -> bool:
    """PDF text has no styles, so treat a short line without end punctuation as a heading."""
    return (
        len(line) <= 70
        and line[:1].isupper()
        and line[-1] not in ".,;:!"
        and bool(following)
        and len(line.split()) <= 10
        and not re.search(r"\d{4}", line)
    )


def _read_pdf(path: Path) -> tuple[str, list[tuple[str, str, int | None]]]:
    from pypdf import PdfReader

    reader = PdfReader(path)
    meta_title = (reader.metadata.title if reader.metadata else None) or ""
    lines = [
        (line.strip(), number)
        for number, page in enumerate(reader.pages, 1)
        for line in (page.extract_text() or "").splitlines()
        if line.strip()
    ]
    if not lines:
        raise ValueError("no readable text. If it is a scan, run OCR on it first.")
    blocks: list[tuple[str, str, int | None]] = []
    buffer: list[str] = []
    buffer_page = None

    def flush():
        if buffer:
            blocks.append(("p", " ".join(buffer), buffer_page))
            buffer.clear()

    for i, (line, page) in enumerate(lines):
        following = lines[i + 1][0] if i + 1 < len(lines) else None
        sentence_open = bool(buffer) and buffer[-1][-1] not in ".!?:"
        if UPDATED.match(line):
            flush()
            blocks.append(("p", line, page))
        elif not sentence_open and _is_heading(line, following):
            flush()
            blocks.append(("h", line, page))
        else:
            if not buffer:
                buffer_page = page
            buffer.append(line)
    flush()
    return meta_title.strip(), blocks


def _read_docx(path: Path):
    from docx import Document

    title, blocks = "", []
    doc = Document(str(path))
    for p in doc.paragraphs:
        text = p.text.strip()
        if not text:
            continue
        style = p.style.name or ""
        if style == "Title":
            title = text
        else:
            blocks.append(("h" if style.startswith("Heading") else "p", text, None))
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                blocks.append(("p", " | ".join(cells), None))
    return title, blocks


def _read_html(path: Path):
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(path.read_text(encoding="utf-8", errors="replace"), "html.parser")
    for tag in soup(["script", "style", "nav", "header", "footer", "aside", "form"]):
        tag.decompose()
    root = soup.find("main") or soup.find("article") or soup.body or soup
    h1 = root.find("h1") or soup.find("title")
    title = h1.get_text(" ", strip=True) if h1 else ""
    blocks = []
    for tag in root.find_all(["h2", "h3", "h4", "p", "li", "tr"]):
        if tag.find_parent(["li", "tr"]):
            continue
        text = tag.get_text(" ", strip=True)
        if text:
            blocks.append(("h" if tag.name[0] == "h" else "p", text, None))
    return title, blocks


def _read_text(path: Path):
    title, blocks = "", []
    for block in re.split(r"\n\s*\n", path.read_text(encoding="utf-8-sig", errors="replace")):
        text = block.strip()
        if not text:
            continue
        match = re.match(r"^(#{1,6})\s+(.+)", text)
        if match:
            first, _, rest = text.partition("\n")
            heading = first.lstrip("#").strip()
            if len(match.group(1)) == 1 and not title:
                title = heading
            else:
                blocks.append(("h", heading, None))
            text = rest.strip()
            if not text:
                continue
        blocks.append(("p", re.sub(r"\s*\n\s*", " ", text), None))
    return title, blocks


def _read_sheet(path: Path):
    """An FAQ sheet: one question and answer per row, in columns named Question and Answer."""
    if path.suffix.lower() == ".xlsx":
        from openpyxl import load_workbook
        book = load_workbook(path, read_only=True, data_only=True)
        rows = [["" if c is None else str(c).strip() for c in row] for row in book.worksheets[0].iter_rows(values_only=True)]
        book.close()
    else:
        raw = path.read_bytes()
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp1252", errors="replace")  # what Excel writes on Windows
        rows = [[c.strip() for c in row] for row in csv.reader(io.StringIO(text))]
    rows = [row for row in rows if any(row)]
    names = [c.lower() for c in rows[0]] if rows else []
    if "question" not in names or "answer" not in names:
        raise ValueError("the first row needs a column called Question and a column called Answer")
    q, a = names.index("question"), names.index("answer")
    blocks = []
    for row in rows[1:]:
        row += [""] * (len(names) - len(row))
        if row[q] and row[a]:
            blocks += [("h", row[q], None), ("p", row[a], None)]
    return "", blocks


def read_document(path: Path) -> Doc:
    reader = {
        ".pdf": _read_pdf, ".docx": _read_docx, ".html": _read_html, ".htm": _read_html,
        ".csv": _read_sheet, ".xlsx": _read_sheet,
    }.get(path.suffix.lower(), _read_text)
    title, blocks = reader(path)
    title = title or path.stem.replace("-", " ").replace("_", " ").capitalize()
    updated = ""
    sections: list[Section] = []
    for kind, text, page in blocks:
        stamp = UPDATED.match(text)
        if stamp:
            updated = updated or stamp.group(1).strip()
        elif kind == "h":
            if text != title:
                sections.append(Section(text, page=page))
        else:
            if not sections:
                sections.append(Section(title, page=page))
            sections[-1].paragraphs.append(text)
    sections = [s for s in sections if s.paragraphs]
    if not sections:
        raise ValueError("no readable text found")
    if not updated:
        modified = datetime.fromtimestamp(path.stat().st_mtime)
        updated = f"{modified.day} {modified:%B %Y}"
    return Doc(path.name, title, updated, sections)


def load_documents(folder: Path) -> tuple[list[Doc], list[str]]:
    """Return the readable documents, plus a plain message for each file that was skipped."""
    docs, problems = [], []
    for path in sorted(folder.iterdir()):
        if path.name.startswith((".", "~$")) or not path.is_file():
            continue
        if path.suffix.lower() not in SUPPORTED:
            problems.append(f"{path.name}: this file type is not supported")
            continue
        try:
            docs.append(read_document(path))
        except Exception as error:
            problems.append(f"{path.name}: {error}")
    return docs, problems


def to_chunks(docs: list[Doc]) -> list[dict]:
    """One chunk per section, split at paragraph then sentence boundaries when a section is long."""
    chunks = []
    for doc in docs:
        for number, section in enumerate(doc.sections):
            pieces, current = [], ""
            for paragraph in section.paragraphs:
                parts = [paragraph]
                if len(paragraph) > MAX_CHUNK_CHARS:
                    parts = re.split(r"(?<=[.!?])\s+", paragraph)
                for part in parts:
                    if current and len(current) + len(part) > MAX_CHUNK_CHARS:
                        pieces.append(current)
                        current = ""
                    current = f"{current} {part}".strip()
            pieces.append(current)
            for text in pieces:
                chunks.append({
                    "file": doc.file, "title": doc.title, "updated": doc.updated,
                    "section": number, "heading": section.heading, "page": section.page,
                    "text": text,
                })
    return chunks


def to_dict(doc: Doc) -> dict:
    return asdict(doc)
