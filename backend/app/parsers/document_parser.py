"""
Extract plain text from resume files.

- PDF  -> pypdf (from pypdf import PdfReader)
- DOCX -> python-docx

This file knows nothing about the database or the LLM.
It returns an ExtractionResult: either the text, or a typed error.

How the error codes map to resumes.parse_status later (Step 1.6):
  needs_ocr        -> "needs_ocr"
  empty / corrupt  -> "failed" (with the message saved in parse_error)
"""
import logging
from dataclasses import dataclass
from pathlib import Path

from docx import Document
from pypdf import PdfReader

from app.utils import clean_text

logger = logging.getLogger(__name__)

# Typed error codes
EMPTY = "empty"
CORRUPT = "corrupt"
NEEDS_OCR = "needs_ocr"

MIN_TEXT_CHARS = 50   # less text than this = "no usable text"
MAX_PDF_PAGES = 30    # resumes are short; this stops huge files from slowing the system


@dataclass
class ExtractionResult:
    ok: bool
    text: str = ""
    error_code: str | None = None
    message: str | None = None
    page_count: int | None = None


def _fail(code: str, message: str, page_count: int | None = None) -> ExtractionResult:
    return ExtractionResult(ok=False, text="", error_code=code, message=message, page_count=page_count)


def extract_pdf_text(path: Path) -> ExtractionResult:
    try:
        reader = PdfReader(str(path))

        if reader.is_encrypted:
            return _fail(CORRUPT, "This PDF is password-protected and cannot be read.")

        total_pages = len(reader.pages)
        if total_pages == 0:
            return _fail(CORRUPT, "The PDF has no pages.")

        pages_to_read = min(total_pages, MAX_PDF_PAGES)
        parts: list[str] = []
        page_errors = 0
        for index in range(pages_to_read):
            try:
                parts.append(reader.pages[index].extract_text() or "")
            except Exception as exc:  # one bad page must not stop the others
                page_errors += 1
                logger.warning("PDF page %s could not be read (%s)", index, type(exc).__name__)
    except Exception as exc:
        logger.warning("PDF could not be opened (%s)", type(exc).__name__)
        return _fail(CORRUPT, "The PDF file is damaged or could not be read.")

    text = clean_text("\n".join(parts))

    if len(text) < MIN_TEXT_CHARS:
        if page_errors == pages_to_read:
            return _fail(CORRUPT, "The PDF file is damaged or could not be read.", total_pages)
        return _fail(
            NEEDS_OCR,
            "This PDF has almost no selectable text (it may be a scanned image). OCR is not available yet.",
            total_pages,
        )

    return ExtractionResult(ok=True, text=text, page_count=total_pages)


def extract_docx_text(path: Path) -> ExtractionResult:
    try:
        document = Document(str(path))

        parts = [paragraph.text for paragraph in document.paragraphs]

        # Many resumes use tables for layout, so read table cells too.
        for table in document.tables:
            for row in table.rows:
                cells: list[str] = []
                for cell in row.cells:
                    cell_text = cell.text.strip()
                    if cell_text and cell_text not in cells:  # merged cells repeat their text
                        cells.append(cell_text)
                if cells:
                    parts.append(" | ".join(cells))
    except Exception as exc:
        logger.warning("DOCX could not be opened (%s)", type(exc).__name__)
        return _fail(CORRUPT, "The DOCX file is damaged or could not be read.")

    text = clean_text("\n".join(parts))

    if len(text) < MIN_TEXT_CHARS:
        return _fail(EMPTY, "The document contains little or no readable text.")

    return ExtractionResult(ok=True, text=text)


def extract_text(path: Path, file_type: str) -> ExtractionResult:
    """Pick the right reader. file_type is 'pdf' or 'docx' (already validated by utils.validate_file)."""
    if file_type == "pdf":
        return extract_pdf_text(path)
    if file_type == "docx":
        return extract_docx_text(path)
    raise ValueError(f"Unsupported file type: {file_type}")



