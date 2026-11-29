"""
Jobs endpoints (Step 1.5). No AI yet: the JD analysis is added in Phase 2,
so new jobs are saved with jd_analysis_status = "pending".

Rule: routes only receive the request, talk to the database and return the answer.
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import JdAnalysisStatus, Job
from app.schemas import ApiResponse, JobCreate, JobDetail, JobListItem, Meta
from app.services.jd_service import analyze_job

router = APIRouter(prefix="/api/jobs", tags=["Jobs"])


@router.post("", status_code=201, response_model=ApiResponse[JobDetail])
def create_job(payload: JobCreate, db: Session = Depends(get_db)):
    """Create a job from the Job Description that HR typed in."""
    job = Job(
        title=payload.title,
        raw_description=payload.raw_description,
        required_skills_input=payload.required_skills_input,
        preferred_skills_input=payload.preferred_skills_input,
        min_experience_years=payload.min_experience_years,
        education_requirement=payload.education_requirement,
        responsibilities_input=payload.responsibilities_input,
        jd_analysis_status=JdAnalysisStatus.PENDING.value,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return ApiResponse[JobDetail](data=JobDetail.model_validate(job))


@router.get("", response_model=ApiResponse[list[JobListItem]])
def list_jobs(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """List jobs, newest first, one page at a time."""
    total = db.scalar(select(func.count()).select_from(Job)) or 0
    rows = db.scalars(
        select(Job)
        .order_by(Job.created_at.desc(), Job.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return ApiResponse[list[JobListItem]](
        data=[JobListItem.model_validate(row) for row in rows],
        meta=Meta(page=page, page_size=page_size, total=total),
    )


@router.get("/{job_id}", response_model=ApiResponse[JobDetail])
def get_job(job_id: int, db: Session = Depends(get_db)):
    """One job with all its details."""
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "JOB_NOT_FOUND", "message": f"Job {job_id} was not found."},
        )
    return ApiResponse[JobDetail](data=JobDetail.model_validate(job))

@router.post(
    "/{job_id}/analyze",
    response_model=ApiResponse[JobDetail],
)
def analyze_job_description(
    job_id: int,
    db: Session = Depends(get_db),
):
    """Analyze and save the structured job description."""
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "JOB_NOT_FOUND",
                "message": f"Job {job_id} was not found.",
            },
        )

    outcome = analyze_job(db, job_id)
    if not outcome.ok:
        raise HTTPException(
            status_code=502,
            detail={
                "code": "JD_ANALYSIS_FAILED",
                "message": outcome.message,
            },
        )

    db.refresh(job)
    return ApiResponse[JobDetail](
        data=JobDetail.model_validate(job)
    )

