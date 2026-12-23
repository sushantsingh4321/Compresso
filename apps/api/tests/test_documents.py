from __future__ import annotations

import io
import zipfile

import docx
import pytest
from httpx import AsyncClient
from pypdf import PdfWriter

from app.modules.documents.extract import DocumentFormat, ExtractionError, extract


def make_pdf(pages: list[str]) -> bytes:
    """A minimal, valid PDF with one line of Helvetica text per page."""
    objects: list[bytes] = []
    kids = []
    font_id = 3
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(b"")  # pages, filled in below
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    for text in pages:
        stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode() if text else b""
        content_id = len(objects) + 1
        objects.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
        page_id = len(objects) + 1
        objects.append(
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents %d 0 R "
            b"/Resources << /Font << /F1 %d 0 R >> >> >>" % (content_id, font_id)
        )
        kids.append(page_id)
    objects[1] = b"<< /Type /Pages /Kids [%s] /Count %d >>" % (
        b" ".join(b"%d 0 R" % k for k in kids),
        len(kids),
    )
    out = io.BytesIO()
    out.write(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objects, start=1):
        offsets.append(out.tell())
        out.write(b"%d 0 obj\n" % i + body + b"\nendobj\n")
    xref = out.tell()
    out.write(b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1))
    for off in offsets:
        out.write(b"%010d 00000 n \n" % off)
    out.write(
        b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, xref)
    )
    return out.getvalue()


def make_docx() -> bytes:
    document = docx.Document()
    document.add_paragraph("In order to finish the report, we met on 5 March 2026.")
    document.add_paragraph("We cannot wait.")
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Owner"
    table.cell(0, 1).text = "Alice"
    table.cell(1, 0).text = "Budget"
    table.cell(1, 1).text = "$1,000"
    out = io.BytesIO()
    document.save(out)
    return out.getvalue()


def test_text_and_markdown() -> None:
    r = extract("notes.md", b"# Title\r\n\r\n\r\n\r\nBody   \r\n")
    assert r.format is DocumentFormat.MARKDOWN
    assert r.text == "# Title\n\nBody"
    assert extract("a.txt", "\ufeffhé 👋".encode()).text == "hé 👋"
    assert extract("a.txt", "hi".encode("utf-16")).text == "hi"


def test_docx_paragraphs_and_tables() -> None:
    r = extract("report.docx", make_docx())
    assert r.format is DocumentFormat.DOCX
    assert r.text.splitlines() == [
        "In order to finish the report, we met on 5 March 2026.",
        "We cannot wait.",
        "Owner | Alice",
        "Budget | $1,000",
    ]


def test_pdf_text_and_scanned_pages() -> None:
    r = extract("doc.pdf", make_pdf(["Hello from page one", "", "Page three"]))
    assert r.format is DocumentFormat.PDF
    assert r.pages == 3
    assert "Hello from page one" in r.text and "Page three" in r.text
    assert any("No text on page 2" in w for w in r.warnings)


@pytest.mark.parametrize(
    ("name", "data", "code"),
    [
        ("empty.txt", b"", "empty"),
        ("a.txt", b"\x00\x01\x02binary", "not_text"),
        ("a.txt", "café".encode("latin-1"), "not_utf8"),
        ("a.doc", b"\xd0\xcf\x11\xe0legacy", "unsupported_format"),
        ("a.odt", b"PK\x03\x04rest", "unsupported_format"),
        ("a.docx", b"not a zip", "format_mismatch"),
        ("a.exe", b"MZ", "unsupported_format"),
        ("a.txt", b"%PDF-1.4 fake", "format_mismatch"),
    ],
)
def test_rejections(name: str, data: bytes, code: str) -> None:
    with pytest.raises(ExtractionError) as info:
        extract(name, data)
    assert info.value.code == code


def test_pdf_rejections() -> None:
    blank = PdfWriter()
    blank.add_blank_page(612, 792)
    out = io.BytesIO()
    blank.write(out)
    with pytest.raises(ExtractionError) as info:
        extract("scan.pdf", out.getvalue())
    assert info.value.code == "no_text"

    locked = PdfWriter(clone_from=io.BytesIO(make_pdf(["secret"])))
    locked.encrypt("pw")
    out = io.BytesIO()
    locked.write(out)
    with pytest.raises(ExtractionError) as info:
        extract("locked.pdf", out.getvalue())
    assert info.value.code == "encrypted"

    with pytest.raises(ExtractionError) as info:
        extract("broken.pdf", b"%PDF-1.4\ngarbage")
    assert info.value.code == "unreadable"


def test_docx_zip_bomb_is_refused() -> None:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", b"0" * (60 * 1024 * 1024))
    with pytest.raises(ExtractionError) as info:
        extract("bomb.docx", out.getvalue())
    assert info.value.code == "document_too_complex"


async def test_upload_endpoint(authed: AsyncClient, client: AsyncClient) -> None:
    files = {"file": ("report.docx", make_docx(), "application/octet-stream")}
    r = await authed.post("/api/v1/documents/extract", files=files)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["format"] == "docx"
    assert body["filename"] == "report.docx"
    assert body["characters"] == len(body["text"])
    assert body["text"].startswith("In order to finish the report")

    r = await authed.post("/api/v1/documents/extract", files={"file": ("a.exe", b"MZ", "x")})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "unsupported_format"


async def test_upload_limits(authed: AsyncClient) -> None:
    app = authed._transport.app  # type: ignore[attr-defined]
    app.state.settings.document_max_bytes = 10
    r = await authed.post(
        "/api/v1/documents/extract", files={"file": ("a.txt", b"x" * 11, "text/plain")}
    )
    assert r.status_code == 413
    app.state.settings.document_max_bytes = 1000
    app.state.settings.analyze_max_chars = 5
    r = await authed.post(
        "/api/v1/documents/extract", files={"file": ("a.txt", b"x" * 6, "text/plain")}
    )
    assert r.status_code == 413
    assert r.json()["error"]["details"]["characters"] == 6


async def test_upload_requires_sign_in(client: AsyncClient) -> None:
    r = await client.post(
        "/api/v1/documents/extract", files={"file": ("a.txt", b"hi", "text/plain")}
    )
    assert r.status_code == 401
