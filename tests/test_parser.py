"""Unit tests for in-memory resume parsing (TXT, DOCX, PDF, empty, scanned, oversized)."""

from __future__ import annotations

import io
import pytest
from docx import Document
from pypdf import PdfWriter

from core.parser import (
    MAX_FILE_SIZE_BYTES,
    EmptyDocumentError,
    ScannedPDFError,
    UnsupportedFileError,
    parse_pasted_text,
    parse_resume_bytes,
    truncate_safely,
)


def _make_docx_bytes(paragraphs: list[str]) -> bytes:
    """Create a valid in-memory DOCX file for testing."""
    doc = Document()
    for p in paragraphs:
        doc.add_paragraph(p)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _make_blank_pdf_bytes() -> bytes:
    """Create a valid 1-page PDF with no selectable text (simulating a scanned PDF)."""
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def test_parse_txt_success() -> None:
    raw = b"Jane Doe\nSoftware Engineer\n\nSkills:\tPython,   FastAPI,   PostgreSQL"
    result = parse_resume_bytes(raw, "resume.txt")
    assert "Jane Doe" in result.text
    assert "Python, FastAPI, PostgreSQL" in result.text
    assert result.was_truncated is False


def test_parse_txt_empty_raises() -> None:
    with pytest.raises(EmptyDocumentError):
        parse_resume_bytes(b"   \n\t  ", "empty.txt")


def test_parse_docx_success() -> None:
    content = _make_docx_bytes(
        [
            "Alex Chen",
            "Senior Python Developer with 4 years of FastAPI and AWS experience.",
        ]
    )
    result = parse_resume_bytes(content, "resume.docx")
    assert "Alex Chen" in result.text
    assert "FastAPI" in result.text


def test_parse_docx_empty_raises() -> None:
    content = _make_docx_bytes([])
    with pytest.raises(EmptyDocumentError):
        parse_resume_bytes(content, "empty.docx")


def test_parse_scanned_pdf_raises() -> None:
    blank_pdf = _make_blank_pdf_bytes()
    with pytest.raises(ScannedPDFError):
        parse_resume_bytes(blank_pdf, "scanned.pdf")


def test_parse_unsupported_extension_raises() -> None:
    with pytest.raises(UnsupportedFileError):
        parse_resume_bytes(b"hello", "resume.rtf")


def test_parse_oversized_file_raises() -> None:
    oversized = b"a" * (MAX_FILE_SIZE_BYTES + 1)
    with pytest.raises(UnsupportedFileError):
        parse_resume_bytes(oversized, "big.txt")


def test_truncate_safely_warns_and_cuts_cleanly() -> None:
    long_text = ("Python backend engineer experience. " * 20).strip()
    result = truncate_safely(long_text, max_chars=120, label="Resume")
    assert result.was_truncated is True
    assert len(result.text) <= 120
    assert result.warning is not None
    assert "truncated" in result.warning.lower()


def test_parse_pasted_text_empty_raises() -> None:
    with pytest.raises(EmptyDocumentError):
        parse_pasted_text("   \n  ", label="Resume")
