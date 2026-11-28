"""
Small helper functions used by the upload and parsing code.

Nothing here touches the database or the LLM.
"""
import hashlib
import re
import uuid
from dataclasses import dataclass

# Only these file types are accepted.
ALLOWED_EXTENSIONS = {".pdf": "pdf", ".docx": "docx"}
MAX_FILENAME_LENGTH = 255

# Error codes (same style as the API error format in PROJECT_CONTEXT.md, Section 8)
INVALID_FILE_TYPE = "INVALID_FILE_TYPE"
EMPTY_FILE = "EMPTY_FILE"
FILE_TOO_LARGE = "FILE_TOO_LARGE"


@dataclass
class ValidationResult:
    ok: bool
    file_type: str | None = None      # "pdf" or "docx" when ok
    error_code: str | None = None
    message: str | None = None


def get_file_type(filename: str) -> str | None:
    """Return 'pdf' or 'docx' from the file extension, or None if not allowed."""
    name = (filename or "").lower().strip()
    for extension, file_type in ALLOWED_EXTENSIONS.items():
        if name.endswith(extension):
            return file_type
    return None


def has_valid_signature(content: bytes, file_type: str) -> bool:
    """
    Check the first bytes of the file ("magic bytes"), not just the extension.
    This catches a text file that was simply renamed to .pdf.
    - PDF files contain '%PDF-' near the start.
    - DOCX files are ZIP files and start with 'PK\\x03\\x04'.
    """
    if file_type == "pdf":
        return b"%PDF-" in content[:1024]
    if file_type == "docx":
        return content.startswith(b"PK\x03\x04")
    return False


def validate_file(filename: str, content: bytes, max_size_bytes: int) -> ValidationResult:
    """Run every upload check in order. The first problem found is returned."""
    file_type = get_file_type(filename)
    if file_type is None:
        return ValidationResult(False, None, INVALID_FILE_TYPE, "Only PDF and DOCX files are allowed.")

    if len(content) == 0:
        return ValidationResult(False, file_type, EMPTY_FILE, "The file is empty.")

    if len(content) > max_size_bytes:
        limit_mb = max_size_bytes / (1024 * 1024)
        return ValidationResult(False, file_type, FILE_TOO_LARGE, f"The file is larger than {limit_mb:.1f} MB.")

    if not has_valid_signature(content, file_type):
        return ValidationResult(
            False,
            file_type,
            INVALID_FILE_TYPE,
            f"The file content is not a real {file_type.upper()} file (it may be renamed or damaged).",
        )

    return ValidationResult(True, file_type)


def sha256_bytes(content: bytes) -> str:
    """SHA-256 fingerprint of the file. Same file content always gives the same hash (duplicate detection)."""
    return hashlib.sha256(content).hexdigest()


def make_stored_filename(file_type: str) -> str:
    """Random name used on disk. The uploaded filename is never used as a path (prevents path tricks)."""
    return f"{uuid.uuid4().hex}.{file_type}"


def safe_display_filename(filename: str) -> str:
    """Clean version of the uploaded filename, for showing in the UI only. Never used as a disk path."""
    name = re.split(r"[\\/]", filename or "")[-1]          # drop any folder part
    name = re.sub(r"[\x00-\x1f\x7f]", "", name).strip()     # drop control characters
    return name[:MAX_FILENAME_LENGTH] or "unnamed"


def clean_text(text: str) -> str:
    """Tidy extracted text: remove odd characters, extra spaces and extra blank lines."""
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [re.sub(r"[ \t\u00a0]+", " ", line).strip() for line in text.split("\n")]
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
