"""In-memory document parser for PDF, DOCX, and TXT resumes.

Privacy guarantee: resumes are read strictly from in-memory bytes (`BytesIO`)
and are never written to disk or logged.
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass
from typing import Literal

from docx import Document
from pypdf import PdfReader

MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB
MIN_PDF_TEXT_CHARS = 100
MAX_RESUME_CHARS = 10_000  # ~2,500 tokens safe budget
MAX_JD_CHARS = 6_000       # ~1,500 tokens safe budget

SupportedExtension = Literal["pdf", "docx", "txt"]


class ResumeParseError(Exception):
    """Base error for resume parsing issues with user-friendly messages."""


class UnsupportedFileError(ResumeParseError):
    """Raised when the uploaded file type or size is unsupported."""


class ScannedPDFError(ResumeParseError):
    """Raised when a PDF yields fewer than 100 characters (likely a scanned image)."""


class EmptyDocumentError(ResumeParseError):
    """Raised when an uploaded or pasted document contains no usable text."""


@dataclass
class ParsedTextResult:
    """Result of parsing and cleaning a resume or job description."""

    text: str
    was_truncated: bool = False
    original_char_count: int = 0
    warning: str | None = None


def clean_text(raw_text: str) -> str:
    """Normalize whitespace and strip odd control characters while keeping structure."""
    if not raw_text:
        return ""

    # Remove null bytes and non-printable control characters except newline and tab
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]", " ", raw_text)
    # Normalize common bullet characters to a clean hyphen or bullet
    cleaned = cleaned.replace("\u2022", "•").replace("\uf0b7", "•")
    # Collapse multiple spaces/tabs on a line into a single space
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    # Collapse 3+ consecutive newlines into 2 newlines
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    # Trim trailing spaces on each line
    lines = [line.strip() for line in cleaned.splitlines()]
    return "\n".join(lines).strip()


def truncate_safely(text: str, max_chars: int = MAX_RESUME_CHARS, label: str = "Resume") -> ParsedTextResult:
    """Truncate text at a clean word/line boundary if it exceeds the token budget."""
    original_len = len(text)
    if original_len <= max_chars:
        return ParsedTextResult(text=text, was_truncated=False, original_char_count=original_len)

    # Prefer cutting at a newline or space near max_chars
    cutoff = text.rfind("\n", 0, max_chars)
    if cutoff < int(max_chars * 0.7):
        cutoff = text.rfind(" ", 0, max_chars)
    if cutoff <= 0:
        cutoff = max_chars

    truncated = text[:cutoff].rstrip()
    warning = (
        f"{label} exceeded {max_chars:,} characters ({original_len:,} chars) and was "
        f"safely truncated to fit the AI context budget."
    )
    return ParsedTextResult(
        text=truncated,
        was_truncated=True,
        original_char_count=original_len,
        warning=warning,
    )


def _extract_pdf_text(file_bytes: bytes) -> str:
    """Extract text from PDF bytes in memory using pypdf."""
    try:
        reader = PdfReader(io.BytesIO(file_bytes))
    except Exception as exc:
        raise UnsupportedFileError(
            "Could not read this PDF file. Please make sure it is not password-protected or corrupted."
        ) from exc

    pages_text: list[str] = []
    for page in reader.pages:
        extracted = page.extract_text() or ""
        if extracted.strip():
            pages_text.append(extracted)

    combined = clean_text("\n\n".join(pages_text))
    if len(combined) < MIN_PDF_TEXT_CHARS:
        raise ScannedPDFError(
            "This PDF appears to be a scanned image or contains very little selectable text "
            f"(only {len(combined)} characters extracted). Please upload a text-based PDF "
            "or paste your resume text directly."
        )
    return combined


def _extract_docx_text(file_bytes: bytes) -> str:
    """Extract text from DOCX bytes in memory using python-docx (paragraphs + tables)."""
    try:
        doc = Document(io.BytesIO(file_bytes))
    except Exception as exc:
        raise UnsupportedFileError(
            "Could not read this DOCX file. Please verify it is a valid Word document."
        ) from exc

    parts: list[str] = []
    for paragraph in doc.paragraphs:
        if paragraph.text.strip():
            parts.append(paragraph.text)

    for table in doc.tables:
        for row in table.rows:
            row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if row_cells:
                parts.append(" | ".join(row_cells))

    combined = clean_text("\n".join(parts))
    if not combined:
        raise EmptyDocumentError("The uploaded DOCX file appears to be empty.")
    return combined


def _extract_txt_text(file_bytes: bytes) -> str:
    """Decode plain text bytes with UTF-8 and latin-1 fallback."""
    try:
        decoded = file_bytes.decode("utf-8")
    except UnicodeDecodeError:
        decoded = file_bytes.decode("latin-1", errors="replace")

    combined = clean_text(decoded)
    if not combined:
        raise EmptyDocumentError("The uploaded TXT file appears to be empty.")
    return combined


def parse_resume_bytes(file_bytes: bytes, filename: str) -> ParsedTextResult:
    """Parse an uploaded resume (PDF, DOCX, or TXT) strictly in memory.

    Args:
        file_bytes: Raw file bytes from the uploader.
        filename: Original filename (used only to inspect the extension).

    Returns:
        ParsedTextResult with cleaned text and truncation metadata.
    """
    if len(file_bytes) > MAX_FILE_SIZE_BYTES:
        size_mb = len(file_bytes) / (1024 * 1024)
        raise UnsupportedFileError(
            f"File is too large ({size_mb:.1f} MB). Maximum allowed size is 5 MB."
        )

    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext == "pdf":
        text = _extract_pdf_text(file_bytes)
    elif ext == "docx":
        text = _extract_docx_text(file_bytes)
    elif ext == "txt":
        text = _extract_txt_text(file_bytes)
    else:
        raise UnsupportedFileError(
            f"Unsupported file type '.{ext}'. Please upload a PDF, DOCX, or TXT file."
        )

    return truncate_safely(text, max_chars=MAX_RESUME_CHARS, label="Resume")


def parse_pasted_text(raw_text: str, label: str = "Resume", max_chars: int = MAX_RESUME_CHARS) -> ParsedTextResult:
    """Clean and safely truncate pasted resume or job description text."""
    cleaned = clean_text(raw_text)
    if not cleaned:
        raise EmptyDocumentError(f"Please provide your {label.lower()} text before continuing.")
    return truncate_safely(cleaned, max_chars=max_chars, label=label)
