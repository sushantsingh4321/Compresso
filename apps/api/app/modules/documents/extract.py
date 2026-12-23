"""Extract plain text from TXT, Markdown, Word (.docx) and PDF files.

Extraction runs in memory and keeps nothing. Each format is identified by its content,
not only its name, and guarded against files built to exhaust memory or time
(compressed-size bombs in .docx, page bombs in PDF).
"""

from __future__ import annotations

import enum
import io
import zipfile
from dataclasses import dataclass, field

import regex


class DocumentFormat(enum.StrEnum):
    TEXT = "text"
    MARKDOWN = "markdown"
    DOCX = "docx"
    PDF = "pdf"


class ExtractionError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class Extracted:
    format: DocumentFormat
    text: str
    pages: int | None = None
    warnings: list[str] = field(default_factory=list)


MAX_PDF_PAGES = 500
MAX_DOCX_UNCOMPRESSED = 50 * 1024 * 1024
MAX_DOCX_RATIO = 200

_TEXT_EXT = {
    ".txt": DocumentFormat.TEXT,
    ".text": DocumentFormat.TEXT,
    ".md": DocumentFormat.MARKDOWN,
    ".markdown": DocumentFormat.MARKDOWN,
}


def _ext(filename: str) -> str:
    dot = filename.rfind(".")
    return filename[dot:].lower() if dot != -1 else ""


def detect(filename: str, data: bytes) -> DocumentFormat:
    ext = _ext(filename)
    if data.startswith(b"%PDF-"):
        if ext not in ("", ".pdf"):
            raise ExtractionError("format_mismatch", "The file's name and contents don't match.")
        return DocumentFormat.PDF
    if data.startswith(b"PK\x03\x04"):
        if ext == ".docx":
            return DocumentFormat.DOCX
        raise ExtractionError(
            "unsupported_format",
            "Only .docx is supported among zipped formats (not .doc, .odt or .pages).",
        )
    if ext in _TEXT_EXT:
        return _TEXT_EXT[ext]
    if ext in ("", ".pdf", ".docx"):
        raise ExtractionError(
            "format_mismatch", "The file's contents are not a valid document of that type."
        )
    raise ExtractionError("unsupported_format", "Supported files: .txt, .md, .docx and .pdf.")


def _normalize(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    text = regex.sub(r"[ \t]+\n", "\n", text)
    text = regex.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _text(data: bytes) -> str:
    if b"\x00" in data[:4096] and not data.startswith((b"\xff\xfe", b"\xfe\xff")):
        raise ExtractionError("not_text", "This file is not text.")
    for encoding in ("utf-8-sig", "utf-16"):
        try:
            if encoding == "utf-16" and not data.startswith((b"\xff\xfe", b"\xfe\xff")):
                continue
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ExtractionError(
        "not_utf8", "The text is not UTF-8 encoded. Save it as UTF-8 and try again."
    )


def _docx(data: bytes) -> Extracted:
    import docx  # imported lazily: lxml is heavy

    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            total = sum(i.file_size for i in zf.infolist())
            packed = sum(i.compress_size for i in zf.infolist()) or 1
            if total > MAX_DOCX_UNCOMPRESSED or total / packed > MAX_DOCX_RATIO:
                raise ExtractionError(
                    "document_too_complex",
                    "This document expands to more data than Compresso accepts.",
                )
            if "word/document.xml" not in zf.namelist():
                raise ExtractionError("format_mismatch", "This is not a Word document.")
        document = docx.Document(io.BytesIO(data))
    except ExtractionError:
        raise
    except Exception as exc:
        raise ExtractionError("unreadable", "This Word document could not be read.") from exc

    parts: list[str] = []
    warnings: list[str] = []
    for block in document.element.body.iterchildren():
        tag = block.tag.rsplit("}", 1)[-1]
        if tag == "p":
            parts.append("".join(t.text or "" for t in block.iter() if t.tag.endswith("}t")))
        elif tag == "tbl":
            for row in block.iter():
                if not row.tag.endswith("}tr"):
                    continue
                cells = []
                for cell in row.iterchildren():
                    if cell.tag.endswith("}tc"):
                        cells.append(
                            " ".join(
                                "".join(t.text or "" for t in p.iter() if t.tag.endswith("}t"))
                                for p in cell.iter()
                                if p.tag.endswith("}p")
                            ).strip()
                        )
                parts.append(" | ".join(cells))
    if document.inline_shapes:
        warnings.append(
            f"{len(document.inline_shapes)} images were skipped; only text is extracted."
        )
    return Extracted(DocumentFormat.DOCX, "\n".join(parts), warnings=warnings)


def _pdf(data: bytes) -> Extracted:
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError

    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise ExtractionError("encrypted", "This PDF is password-protected.")
        count = len(reader.pages)
    except ExtractionError:
        raise
    except (PdfReadError, ValueError, KeyError, OSError) as exc:
        raise ExtractionError("unreadable", "This PDF could not be read.") from exc
    if count > MAX_PDF_PAGES:
        raise ExtractionError(
            "too_many_pages", f"PDFs can have up to {MAX_PDF_PAGES} pages; this one has {count}."
        )

    pages: list[str] = []
    empty: list[int] = []
    for number, page in enumerate(reader.pages, start=1):
        try:
            text = page.extract_text() or ""
        except Exception:
            text = ""
        if not text.strip():
            empty.append(number)
        pages.append(text)
    warnings: list[str] = []
    if empty and len(empty) == count:
        raise ExtractionError(
            "no_text",
            "This PDF has no extractable text. It may be scanned; Compresso does not do OCR.",
        )
    if empty:
        listed = ", ".join(map(str, empty[:10])) + ("…" if len(empty) > 10 else "")
        warnings.append(
            f"No text on page {listed}: probably scanned images, which are not read (no OCR)."
        )
    warnings.append(
        "PDF layout (columns, headers, footers) may not survive extraction; check the text."
    )
    return Extracted(DocumentFormat.PDF, "\n\n".join(pages), pages=count, warnings=warnings)


def extract(filename: str, data: bytes) -> Extracted:
    if not data:
        raise ExtractionError("empty", "The file is empty.")
    fmt = detect(filename, data)
    if fmt is DocumentFormat.PDF:
        result = _pdf(data)
    elif fmt is DocumentFormat.DOCX:
        result = _docx(data)
    else:
        result = Extracted(fmt, _text(data))
    result.text = _normalize(result.text)
    if not result.text:
        raise ExtractionError("no_text", "No text was found in this file.")
    return result
