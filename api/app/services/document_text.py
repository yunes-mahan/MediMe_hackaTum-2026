"""Plain text from uploaded documents (.pdf, .docx, .pptx, .csv, .txt), in memory only.

With images=True, pictures in .docx/.pptx/.pdf are returned too, and an
"[IMAGE n]" line marks where each one appeared, so a question like "describe
the plot below" can be matched to its image.
"""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field

from docx import Document
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pypdf import PdfReader
from pypdf.errors import PdfReadError

MAX_BYTES = 10 * 1024 * 1024
# Enough for long interview notes; keeps the extraction prompt bounded.
MAX_CHARS = 60_000
MAX_IMAGES = 20  # pictures after this are ignored (no marker)


class UnsupportedDocument(ValueError):
    """The file can't be read; the message is safe to show to the user."""


@dataclass
class DocumentText:
    text: str
    truncated: bool
    images: list[bytes] = field(default_factory=list)  # images[n - 1] is "[IMAGE n]"


class _Images:
    """Collects pictures in document order and returns the marker line for each."""

    def __init__(self, enabled: bool) -> None:
        self.enabled = enabled
        self.items: list[bytes] = []

    def add(self, blob: bytes) -> str:
        if not self.enabled or len(self.items) >= MAX_IMAGES:
            return ""
        self.items.append(blob)
        return f"[IMAGE {len(self.items)}]"


def _pdf(data: bytes, images: _Images) -> str:
    if not data.startswith(b"%PDF"):
        raise UnsupportedDocument("This is not a valid PDF file.")
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise UnsupportedDocument("Password-protected PDFs are not supported.")
        pages: list[str] = []
        for page in reader.pages:
            pages.append(page.extract_text() or "")
            if images.enabled:
                # Position inside the page is unknown; the markers follow the page text.
                for picture in _safe(lambda: page.images):
                    pages.append(images.add(picture.data))
        return "\n".join(pages)
    except PdfReadError as exc:
        raise UnsupportedDocument("The PDF could not be read.") from exc


def _safe(get):
    """Unusual embedded images make the libraries raise; skip them, keep the text."""
    try:
        return list(get())
    except Exception:  # noqa: BLE001 - library-specific errors, the text still matters
        return []


def _docx(data: bytes, images: _Images) -> str:
    if not data.startswith(b"PK\x03\x04"):
        raise UnsupportedDocument("This is not a valid Word (.docx) file.")
    try:
        doc = Document(io.BytesIO(data))
    except Exception as exc:  # python-docx raises several low-level types
        raise UnsupportedDocument("The Word file could not be read.") from exc
    lines: list[str] = []
    for paragraph in doc.paragraphs:
        lines.append(paragraph.text)
        if images.enabled:
            for blip in paragraph._p.xpath(".//a:blip/@r:embed"):
                part = doc.part.related_parts.get(blip)
                if part is not None and getattr(part, "blob", None):
                    lines.append(images.add(part.blob))
    for table in doc.tables:
        for row in table.rows:
            lines.append(" | ".join(cell.text for cell in row.cells))
    return "\n".join(lines)


def _pptx(data: bytes, images: _Images) -> str:
    if not data.startswith(b"PK\x03\x04"):
        raise UnsupportedDocument("This is not a valid PowerPoint (.pptx) file.")
    try:
        deck = Presentation(io.BytesIO(data))
    except Exception as exc:  # python-pptx raises several low-level types
        raise UnsupportedDocument("The PowerPoint file could not be read.") from exc
    lines: list[str] = []
    for number, slide in enumerate(deck.slides, start=1):
        lines.append(f"[Slide {number}]")
        for shape in slide.shapes:
            if shape.has_text_frame:
                lines.append(shape.text_frame.text)
            if images.enabled and shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                lines.append(images.add(shape.image.blob))
            if getattr(shape, "has_table", False) and shape.has_table:
                for row in shape.table.rows:
                    lines.append(" | ".join(cell.text for cell in row.cells))
        if slide.has_notes_slide:
            lines.append(slide.notes_slide.notes_text_frame.text)
    return "\n".join(lines)


def _decode(data: bytes, images: _Images | None = None) -> str:
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise UnsupportedDocument("The file's text encoding is not supported.")


def _csv(data: bytes, images: _Images | None = None) -> str:
    text = _decode(data)
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    return "\n".join(" | ".join(row) for row in csv.reader(io.StringIO(text), dialect))


_READERS = {".pdf": _pdf, ".docx": _docx, ".pptx": _pptx, ".csv": _csv, ".txt": _decode}
SUPPORTED_EXTENSIONS = tuple(_READERS)


def extract_text(filename: str, data: bytes, *, images: bool = False) -> DocumentText:
    if len(data) > MAX_BYTES:
        raise UnsupportedDocument("The file is larger than 10 MB.")
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    reader = _READERS.get(ext)
    if reader is None:
        raise UnsupportedDocument(f"Upload one of these file types: {', '.join(SUPPORTED_EXTENSIONS)}.")

    found = _Images(images)
    # Keep leading whitespace: indentation is meaning in code (e.g. Python).
    text = "\n".join(line.rstrip() for line in reader(data, found).splitlines() if line.strip())
    if not text:
        # Typically a scanned PDF: images only, no text layer.
        raise UnsupportedDocument(
            "No text found in this file. Scanned documents are not supported yet."
        )
    return DocumentText(text=text[:MAX_CHARS], truncated=len(text) > MAX_CHARS, images=found.items)
