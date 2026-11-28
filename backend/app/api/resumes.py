"""
Resume endpoints (Step 1.6, Stage 2).

  POST /api/resumes/upload        upload many files for one job (each file handled on its own)
  GET  /api/resumes               list resumes (privacy-limited fields only)
  GET  /api/resumes/{id}/file     download the original resume for HR review

Routes only receive the request and return the answer. The logic is in services/resume_service.py.
"""
import logging

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.models import Candidate, Job, ParseStatus, Resume
from app.schemas import (
    ApiResponse,
    Meta,
    ResumeListItem,
    ResumeProcessingSummary,
    UploadFileResult,
    UploadResponseData,
)
from app.services import resume_processing_service, resume_service
from app.utils import safe_display_filename

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/resumes", tags=["Resumes"])

MEDIA_TYPES = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def _process_one(
    db: Session, job_id: int, upload: UploadFile, upload_dir, max_size_bytes: int
) -> UploadFileResult:
    """Handle ONE uploaded file. Whatever goes wrong here, the other files are not affected."""
    name = safe_display_filename(upload.filename or "")
    try:
        # Bounded read: never load more than the limit + 1 byte into memory.
        # The extra byte lets validate_file() notice "too large" without reading the whole file.
        content = upload.file.read(max_size_bytes + 1)
        return resume_service.save_resume(db, job_id, upload.filename, content, upload_dir, max_size_bytes)
    except Exception as exc:
        db.rollback()
        logger.error("Upload failed for one file (%s)", type(exc).__name__)  # error type only
        return UploadFileResult(
            filename=name,
            status="rejected",
            error_code=resume_service.UPLOAD_FAILED,
            message="This file could not be processed. Please try again.",
        )
    finally:
        try:
            upload.file.close()
        except Exception:
            pass


@router.post("/upload", response_model=ApiResponse[UploadResponseData])
def upload_resumes(
    job_id: int = Form(...),
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
):
    """Upload one or more PDF/DOCX resumes for a job. Returns one result per file."""
    # 1. The job must exist before anything is processed.
    if db.get(Job, job_id) is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "JOB_NOT_FOUND", "message": f"Job {job_id} was not found."},
        )

    # 2. Request-level limits (the whole request is refused, nothing is saved).
    if len(files) == 0:
        raise HTTPException(status_code=400, detail={"code": "NO_FILES", "message": "No files were uploaded."})
    if len(files) > settings.max_files_per_upload:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "TOO_MANY_FILES",
                "message": f"At most {settings.max_files_per_upload} files can be uploaded at once.",
            },
        )

    max_size_bytes = settings.max_file_size_mb * 1024 * 1024
    upload_dir = resume_service.get_upload_dir()

    # 3. One file at a time, each completely on its own.
    results = [_process_one(db, job_id, upload, upload_dir, max_size_bytes) for upload in files]

    return ApiResponse[UploadResponseData](
        data=UploadResponseData(
            job_id=job_id,
            summary=resume_service.summarize(results),
            files=results,
        )
    )

@router.post("/process", response_model=ApiResponse[ResumeProcessingSummary])
def process_job_resumes(
    job_id: int = Form(...),
    db: Session = Depends(get_db),
):
    """Process all eligible resumes for one job using AI."""

    # 1. Verify job
    if db.get(Job, job_id) is None:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "JOB_NOT_FOUND",
                "message": f"Job {job_id} was not found.",
            },
        )

    # 2. Get all resumes for this job
    resumes = db.execute(
        select(Resume.id)
        .join(Candidate, Candidate.id == Resume.candidate_id)
        .where(
            Resume.job_id == job_id,
            Candidate.is_deleted.is_(False),
        )
        .order_by(Resume.id)
    ).scalars().all()

    processed = 0
    failed = 0
    skipped = 0

    # 3. Process each resume independently
    for resume_id in resumes:
        resume = db.get(Resume, resume_id)

        if resume is None:
            skipped += 1
            continue

        if resume.parse_status == ParseStatus.PARSED.value:
            skipped += 1
            continue

        if resume.parse_status == ParseStatus.NEEDS_OCR.value:
            skipped += 1
            continue

        if resume.parse_status not in {
            ParseStatus.TEXT_EXTRACTED.value,
            ParseStatus.FAILED.value,
        }:
            skipped += 1
            continue

        try:
            resume_processing_service.process_resume(db, resume_id)
            processed += 1

        except Exception:
            failed += 1
            logger.warning(
                "Resume processing failed for resume %s",
                resume_id,
            )

    # 4. Return summary
    return ApiResponse[ResumeProcessingSummary](
        data=ResumeProcessingSummary(
            job_id=job_id,
            total=len(resumes),
            processed=processed,
            failed=failed,
            skipped=skipped,
        )
    )
@router.get("", response_model=ApiResponse[list[ResumeListItem]])
def list_resumes(
    job_id: int | None = Query(None, ge=1),
    parse_status: ParseStatus | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """
    List resumes, newest first. Privacy: no raw text, no storage name or path,
    no file hash, and no email or phone number are ever returned here.
    """
    conditions = [Candidate.is_deleted.is_(False)]
    if job_id is not None:
        conditions.append(Resume.job_id == job_id)
    if parse_status is not None:
        conditions.append(Resume.parse_status == parse_status.value)

    total = (
        db.scalar(
            select(func.count()).select_from(Resume).join(Candidate, Candidate.id == Resume.candidate_id).where(*conditions)
        )
        or 0
    )
    rows = db.execute(
        select(Resume, Candidate.full_name)
        .join(Candidate, Candidate.id == Resume.candidate_id)
        .where(*conditions)
        .order_by(Resume.created_at.desc(), Resume.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    items = [
        ResumeListItem(
            id=resume.id,
            job_id=resume.job_id,
            candidate_id=resume.candidate_id,
            candidate_name=full_name,
            original_filename=resume.original_filename,
            file_type=resume.file_type,
            file_size_bytes=resume.file_size_bytes,
            parse_status=resume.parse_status,
            parse_error=resume.parse_error,
            uploaded_at=resume.created_at,
        )
        for resume, full_name in rows
    ]
    return ApiResponse[list[ResumeListItem]](
        data=items,
        meta=Meta(page=page, page_size=page_size, total=total),
    )


@router.get("/{resume_id}/file")
def download_resume(resume_id: int, db: Session = Depends(get_db)):
    """Original resume file, for HR review. Found by database ID only; the user never supplies a path."""
    resume = db.get(Resume, resume_id)
    candidate = db.get(Candidate, resume.candidate_id) if resume is not None else None
    if resume is None or candidate is None or candidate.is_deleted:
        raise HTTPException(
            status_code=404,
            detail={"code": "RESUME_NOT_FOUND", "message": f"Resume {resume_id} was not found."},
        )

    path = resume_service.get_resume_file_path(resume.stored_filename, resume_service.get_upload_dir())
    if path is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "FILE_NOT_FOUND", "message": "The stored file is missing."},
        )

    return FileResponse(
        path,
        media_type=MEDIA_TYPES.get(resume.file_type, "application/octet-stream"),
        filename=resume.original_filename,
        content_disposition_type="inline" if resume.file_type == "pdf" else "attachment",
        headers={"X-Content-Type-Options": "nosniff"},
    )



