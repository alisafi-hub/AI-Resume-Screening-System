import hashlib
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.utils import (
    INVALID_FILE_TYPE,
    EMPTY_FILE,
    FILE_TOO_LARGE,
    get_file_type,
    has_valid_signature,
    validate_file,
    sha256_bytes,
    make_stored_filename,
    safe_display_filename,
    clean_text,
)

from app.parsers import document_parser

from app.parsers.document_parser import (
    extract_text,
    extract_pdf_text,
    extract_docx_text,
    CORRUPT,
    EMPTY,
    NEEDS_OCR,
)

from app.parsers.regex_extractors import (
    extract_email,
    extract_phone,
)


# ============================================================
# 1. FILE TYPE DETECTION
# ============================================================

@pytest.mark.parametrize(
    "filename, expected",
    [
        ("resume.pdf", "pdf"),
        ("resume.PDF", "pdf"),
        ("resume.docx", "docx"),
        ("resume.DOCX", "docx"),
        ("resume.txt", None),
        ("resume.doc", None),
        ("resume", None),
        ("resume.pdf.exe", None),
        ("", None),
        (None, None),
    ],
)
def test_file_type_detection(filename, expected):
    assert get_file_type(filename) == expected


# ============================================================
# 2. FILE SIGNATURE VALIDATION
# ============================================================

def test_valid_pdf_signature():
    assert has_valid_signature(b"%PDF-1.4\nsample", "pdf")


def test_valid_docx_signature():
    assert has_valid_signature(b"PK\x03\x04sample", "docx")


@pytest.mark.parametrize(
    "filename, content, expected_error",
    [
        ("resume.txt", b"some content", INVALID_FILE_TYPE),
        ("resume.doc", b"some content", INVALID_FILE_TYPE),
        ("resume.pdf", b"", EMPTY_FILE),
        ("resume.pdf", b"not a PDF", INVALID_FILE_TYPE),
        ("resume.docx", b"not a ZIP file", INVALID_FILE_TYPE),
        ("resume.pdf", b"%PDF-1.4", FILE_TOO_LARGE),
    ],
)
def test_invalid_file_validation(filename, content, expected_error):
    result = validate_file(
        filename,
        content,
        max_size_bytes=7 if expected_error == FILE_TOO_LARGE else 1024,
    )

    assert result.ok is False
    assert result.error_code == expected_error


def test_exact_size_limit_is_accepted():
    content = b"%PDF-1.4"

    result = validate_file(
        "resume.pdf",
        content,
        max_size_bytes=len(content),
    )

    assert result.ok is True
    assert result.file_type == "pdf"


def test_one_byte_over_size_limit_is_rejected():
    content = b"%PDF-1.4"

    result = validate_file(
        "resume.pdf",
        content,
        max_size_bytes=len(content) - 1,
    )

    assert result.ok is False
    assert result.error_code == FILE_TOO_LARGE


# ============================================================
# 3. HASHING AND STORED FILENAMES
# ============================================================

def test_sha256_known_value():
    expected = hashlib.sha256(b"abc").hexdigest()

    assert sha256_bytes(b"abc") == expected


def test_same_content_produces_same_hash():
    assert sha256_bytes(b"resume data") == sha256_bytes(b"resume data")


def test_stored_filename_format():
    filename = make_stored_filename("pdf")

    assert re.fullmatch(r"[0-9a-f]{32}\.pdf", filename)


def test_stored_filenames_are_unique():
    filenames = {
        make_stored_filename("pdf")
        for _ in range(100)
    }

    assert len(filenames) == 100


# ============================================================
# 4. SAFE DISPLAY FILENAMES
# ============================================================

@pytest.mark.parametrize(
    "filename, expected",
    [
        ("../../resume.pdf", "resume.pdf"),
        (r"C:\Users\Ali\resume.pdf", "resume.pdf"),
        ("folder/resume.pdf", "resume.pdf"),
        ("resume\x00.pdf", "resume.pdf"),
        ("", "unnamed"),
        ("   ", "unnamed"),
    ],
)
def test_safe_display_filename(filename, expected):
    assert safe_display_filename(filename) == expected


def test_display_filename_maximum_length():
    filename = "a" * 300 + ".pdf"

    cleaned = safe_display_filename(filename)

    assert len(cleaned) == 255


# ============================================================
# 5. TEXT CLEANING
# ============================================================

def test_clean_text_removes_extra_spaces_and_blank_lines():
    text = "  Hello\t  world\r\n\r\n\r\nNext\u00a0line\x00  "

    result = clean_text(text)

    assert result == "Hello world\n\nNext line"


# ============================================================
# 6. REAL SAMPLE PDF EXTRACTION
# ============================================================

@pytest.mark.parametrize(
    "filename",
    [
        "daniel_brooks.pdf",
        "omar_siddiqui.pdf",
    ],
)
def test_sample_pdf_extraction(sample_resume_paths, filename):
    result = extract_pdf_text(sample_resume_paths[filename])

    assert result.ok is True
    assert len(result.text) >= 50
    assert result.page_count >= 1
    assert result.error_code is None


# ============================================================
# 7. REAL SAMPLE DOCX EXTRACTION
# ============================================================

@pytest.mark.parametrize(
    "filename",
    [
        "priya_nair.docx",
        "sara_malik.docx",
    ],
)
def test_sample_docx_extraction(sample_resume_paths, filename):
    result = extract_docx_text(sample_resume_paths[filename])

    assert result.ok is True
    assert len(result.text) >= 50
    assert result.error_code is None


# ============================================================
# 8. DOCX TABLE EXTRACTION
# ============================================================

def test_docx_table_content_is_extracted(tmp_path, make_docx):
    path = make_docx(
        tmp_path / "table_resume.docx",
        paragraphs=["Professional Experience"],
        table_rows=[
            ["Company", "Position"],
            ["ABC Technologies", "Cloud Migration Engineer"],
            ["XYZ Software", "Python Backend Developer"],
        ],
    )

    result = extract_docx_text(path)

    assert result.ok is True
    assert "ABC Technologies" in result.text
    assert "Cloud Migration Engineer" in result.text
    assert "Python Backend Developer" in result.text


# ============================================================
# 9. BLANK / SCANNED PDF
# ============================================================

def test_blank_pdf_returns_needs_ocr(tmp_path, make_blank_pdf):
    path = make_blank_pdf(tmp_path / "blank.pdf")

    result = extract_pdf_text(path)

    assert result.ok is False
    assert result.error_code == NEEDS_OCR
    assert result.page_count == 1


# ============================================================
# 10. CORRUPTED PDF
# ============================================================

def test_corrupted_pdf_returns_corrupt(tmp_path):
    path = tmp_path / "corrupted.pdf"
    path.write_bytes(b"This is not a valid PDF file.")

    result = extract_pdf_text(path)

    assert result.ok is False
    assert result.error_code == CORRUPT


# ============================================================
# 11. EMPTY DOCX
# ============================================================

def test_empty_docx_returns_empty(tmp_path, make_docx):
    path = make_docx(tmp_path / "empty.docx")

    result = extract_docx_text(path)

    assert result.ok is False
    assert result.error_code == EMPTY


# ============================================================
# 12. CORRUPTED DOCX
# ============================================================

def test_corrupted_docx_returns_corrupt(tmp_path):
    path = tmp_path / "corrupted.docx"
    path.write_bytes(b"This is not a valid DOCX file.")

    result = extract_docx_text(path)

    assert result.ok is False
    assert result.error_code == CORRUPT


# ============================================================
# 13. UNSUPPORTED PARSER TYPE
# ============================================================

def test_unsupported_extraction_type_raises_value_error(tmp_path):
    path = tmp_path / "sample.txt"
    path.write_text("Some text", encoding="utf-8")

    with pytest.raises(ValueError, match="Unsupported file type"):
        extract_text(path, "txt")


# ============================================================
# 14. PASSWORD-PROTECTED PDF
# ============================================================

def test_password_protected_pdf_with_pypdf(tmp_path):
    from pypdf import PdfWriter

    path = tmp_path / "encrypted.pdf"

    try:
        writer = PdfWriter()
        writer.add_blank_page(width=612, height=792)
        writer.encrypt(user_password="test-password")

        with path.open("wb") as output:
            writer.write(output)

    except Exception as exc:
        pytest.skip(
            f"Installed pypdf could not create encrypted PDF: {type(exc).__name__}"
        )

    result = extract_pdf_text(path)

    assert result.ok is False
    assert result.error_code == CORRUPT
    assert "password-protected" in result.message.lower()


def test_simulated_encrypted_pdf_path(tmp_path, monkeypatch):
    class FakeEncryptedReader:
        def __init__(self, path):
            self.is_encrypted = True

    monkeypatch.setattr(
        document_parser,
        "PdfReader",
        FakeEncryptedReader,
    )

    result = extract_pdf_text(tmp_path / "simulated.pdf")

    assert result.ok is False
    assert result.error_code == CORRUPT
    assert "password-protected" in result.message.lower()


# ============================================================
# 15. EMAIL EXTRACTION
# ============================================================

@pytest.mark.parametrize(
    "text, expected",
    [
        ("Contact: ali@example.com", "ali@example.com"),
        ("ALI@EXAMPLE.COM", "ali@example.com"),
        ("Email: ali@example.com.", "ali@example.com"),
        ("Contact ali+jobs@example.com", "ali+jobs@example.com"),
        (
            "First: first@example.com Second: second@example.com",
            "first@example.com",
        ),
    ],
)
def test_email_extraction(text, expected):
    assert extract_email(text) == expected


def test_email_not_found():
    assert extract_email("No email is present here.") is None


# ============================================================
# 16. PHONE EXTRACTION
# ============================================================

@pytest.mark.parametrize(
    "text, expected",
    [
        ("Phone: +92 300 1234567", "+92 300 1234567"),
        ("Call (415) 555-2671", "(415) 555-2671"),
        ("Mobile: 0300-123-4567", "0300-123-4567"),
        ("Contact: +1 415.555.2671", "+1 415.555.2671"),
    ],
)
def test_phone_extraction_formats(text, expected):
    assert extract_phone(text) == expected


def test_phone_years_are_not_extracted():
    assert extract_phone("Graduation years: 2018 2019 2020") is None


def test_phone_too_short_is_ignored():
    assert extract_phone("Phone: 123-4567") is None


def test_phone_not_found():
    assert extract_phone("No phone number here.") is None


def test_first_valid_phone_is_returned():
    text = "Call 0300-123-4567 or 0312-987-6543"

    assert extract_phone(text) == "0300-123-4567"



    