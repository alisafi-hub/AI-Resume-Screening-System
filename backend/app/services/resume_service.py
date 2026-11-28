"""
Resume upload logic (Step 1.6).

save_resume() handles ONE file completely on its own. A problem with one file
never affects the others, because the API calls it once per file.

Per file it does:
  validate -> hash -> duplicate check -> save to disk -> extract text
  -> create candidate + resume + parsed text (ONE transaction) -> report

Safety rules kept here:
- Duplicates (same file hash for the same job) create NO new rows and NO new files.
- If anything fails after the file was written, the file is deleted again (no orphan files).
- If the database rejects the insert (for example two uploads racing), everything is rolled back,
  so no half-created candidate or resume rows remain.
- Logs contain only the error TYPE, never resume text, emails or SQL parameters.
"""
import logging
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import BACKEND_DIR, settings
from app.models import Candidate, ParseStatus, Resume, ResumeParsedData
from app.parsers.document_parser import CORRUPT, NEEDS_OCR, extract_text
from app.parsers.regex_extractors import extract_email, extract_phone
from app.schemas import UploadFileResult, UploadSummary
from app.utils import make_stored_filename, safe_display_filename, sha256_bytes, validate_file

logger = logging.getLogger(__name__)

# Error codes added in Step 1.6 (the others come from utils.py)
CORRUPT_FILE = "CORRUPT_FILE"        # damaged or password-protected
NO_TEXT_FOUND = "NO_TEXT_FOUND"      # a readable DOCX with almost no text
UPLOAD_FAILED = "UPLOAD_FAILED"      # unexpected problem while saving this file


def get_upload_dir() -> Path:
    """
    Absolute path of the uploads folder. A relative value such as ./storage/uploads is resolved
    from the backend folder, so the same folder is used no matter where the server is started.
    """
    path = Path(settings.upload_dir)
    if not path.is_absolute():
        path = BACKEND_DIR / path
    path = path.resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_resume_file_path(stored_filename: str, upload_dir: Path) -> Path | None:
    """
    Safe path of a stored resume, or None if the file is missing or the name looks wrong.
    The name always comes from our own database (a random UUID), never from the user.
    """
    base = upload_dir.resolve()
    path = (base / stored_filename).resolve()
    if path.parent != base or not path.is_file():
        return None
    return path


def _find_duplicate(db: Session, job_id: int, file_hash: str):
    """Row (id, parse_status) of an existing resume with this hash for this job, or None."""
    return db.execute(
        select(Resume.id, Resume.parse_status).where(Resume.job_id == job_id, Resume.file_hash == file_hash)
    ).first()


def _remove_file(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError as exc:
        logger.warning("Could not delete a file during cleanup (%s)", type(exc).__name__)


def _rejected(filename: str, code: str | None, message: str | None) -> UploadFileResult:
    return UploadFileResult(filename=filename, status="rejected", error_code=code, message=message)


def _duplicate(filename: str, existing) -> UploadFileResult:
    return UploadFileResult(
        filename=filename,
        status="duplicate",
        resume_id=existing.id,
        parse_status=existing.parse_status,
        message="This file was already uploaded for this job.",
    )


def save_resume(
    db: Session,
    job_id: int,
    filename: str | None,
    content: bytes,
    upload_dir: Path,
    max_size_bytes: int,
) -> UploadFileResult:
    """Process one uploaded file. Never raises for file problems; it returns a result instead."""
    display_name = safe_display_filename(filename or "")

    # 1. Basic checks: extension, empty, size, real file signature
    validation = validate_file(filename or "", content, max_size_bytes)
    if not validation.ok:
        return _rejected(display_name, validation.error_code, validation.message)

    file_type = validation.file_type
    file_hash = sha256_bytes(content)

    # 2. Duplicate? Nothing is saved at all in that case.
    existing = _find_duplicate(db, job_id, file_hash)
    if existing is not None:
        return _duplicate(display_name, existing)

    # 3. Save to disk under a random name, then read it
    stored_name = make_stored_filename(file_type)
    path = upload_dir / stored_name
    created = False  # becomes True only once WE created the file, so cleanup never deletes anything else

    try:
        with open(path, "xb") as handle:  # "x" = fail instead of overwriting an existing file
            created = True
            handle.write(content)

        extraction = extract_text(path, file_type)

        # Unreadable (corrupt, or a DOCX with no text): reject and delete the saved file
        if not extraction.ok and extraction.error_code != NEEDS_OCR:
            _remove_file(path)
            code = CORRUPT_FILE if extraction.error_code == CORRUPT else NO_TEXT_FOUND
            return _rejected(display_name, code, extraction.message or "The file could not be read.")

        # A scanned PDF is kept (HR can still open it) and marked needs_ocr
        needs_ocr = not extraction.ok
        text = extraction.text

        email = extract_email(text)
        if email and len(email) > 255:   # does not fit the database column
            email = None

        # 4. Database rows, saved together in ONE transaction
        candidate = Candidate(email=email, phone=extract_phone(text))  # name stays null (never invented)
        db.add(candidate)
        db.flush()  # gives the candidate an id

        parse_status = ParseStatus.NEEDS_OCR.value if needs_ocr else ParseStatus.TEXT_EXTRACTED.value
        resume = Resume(
            candidate_id=candidate.id,
            job_id=job_id,
            original_filename=display_name,
            stored_filename=stored_name,
            file_type=file_type,
            file_size_bytes=len(content),
            file_hash=file_hash,
            parse_status=parse_status,
            parse_error=extraction.message if needs_ocr else None,
        )
        db.add(resume)
        db.flush()  # the database uniqueness rule is checked here

        if not needs_ocr:  # no text means no parsed-data row (raw_text cannot be empty)
            db.add(ResumeParsedData(resume_id=resume.id, raw_text=text, structured_data=None))

        resume_id = resume.id  # read before commit
        db.commit()

    except IntegrityError:
        # Most likely: another upload saved the same file at the same moment. Undo everything.
        db.rollback()
        if created:
            _remove_file(path)
        existing = _find_duplicate(db, job_id, file_hash)
        if existing is not None:
            return _duplicate(display_name, existing)
        logger.error("Upload failed: database constraint error")
        return _rejected(display_name, UPLOAD_FAILED, "This file could not be saved. Please try again.")

    except Exception as exc:
        db.rollback()
        if created:
            _remove_file(path)
        logger.error("Upload failed (%s)", type(exc).__name__)  # type only: no resume text in logs
        return _rejected(display_name, UPLOAD_FAILED, "This file could not be saved. Please try again.")

    return UploadFileResult(
        filename=display_name,
        status="accepted",
        resume_id=resume_id,
        parse_status=parse_status,
        message=extraction.message if needs_ocr else None,
    )


def summarize(results: list[UploadFileResult]) -> UploadSummary:
    return UploadSummary(
        accepted=sum(1 for r in results if r.status == "accepted"),
        duplicate=sum(1 for r in results if r.status == "duplicate"),
        rejected=sum(1 for r in results if r.status == "rejected"),
    )



