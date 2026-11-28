
"""Screening endpoints for running candidate evaluation."""

from fastapi import APIRouter, Depends, Form, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import Job
from app.schemas import ApiResponse, ScreeningRunSummary
from app.services.screening_graph import run_screening_graph

router = APIRouter(prefix="/api/screening", tags=["Screening"])


@router.post("/run", response_model=ApiResponse[ScreeningRunSummary])
def start_screening(
    job_id: int = Form(...),
    db: Session = Depends(get_db),
):
    """Run AI screening for all eligible resumes belonging to a job."""

    job = db.get(Job, job_id)

    if job is None:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "JOB_NOT_FOUND",
                "message": f"Job {job_id} was not found.",
            },
        )

    try:
       result = run_screening_graph(db, job_id)

    except ValueError as exc:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "SCREENING_NOT_READY",
                "message": str(exc),
            },
        ) from exc

    return ApiResponse[ScreeningRunSummary](
        data=ScreeningRunSummary(**result)
    )



