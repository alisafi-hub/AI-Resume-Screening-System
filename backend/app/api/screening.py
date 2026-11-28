
"""Screening endpoints for running candidate evaluation."""

from fastapi import APIRouter, Depends, Form, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import (
    Candidate,
    Job,
    ScreeningSession,
    ScreeningResult,
)
from app.schemas import (
    ApiResponse,
    ScreeningRunSummary,
    ScreeningResultsData,
    ScreeningResultItem,
    CandidateScoreBreakdown,
)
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
@router.get(
    "/{session_id}/results",
    response_model=ApiResponse[ScreeningResultsData],
)
def get_screening_results(
    session_id: int,
    db: Session = Depends(get_db),
):
    """Retrieve ranked screening results for HR review."""

    session = db.get(ScreeningSession, session_id)

    if session is None:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "SESSION_NOT_FOUND",
                "message": "Screening session was not found.",
            },
        )

    results = (
        db.query(ScreeningResult)
        .join(Candidate, Candidate.id == ScreeningResult.candidate_id)
        .filter(
            ScreeningResult.session_id == session_id,
            Candidate.is_deleted.is_(False),
        )
        .order_by(
            ScreeningResult.rank.asc().nullslast(),
            ScreeningResult.id.asc(),
        )
        .all()
    )

    result_items = []

    for result in results:
        structured_data = (
            result.resume.parsed_data.structured_data
            if result.resume.parsed_data
            else {}
        )

        candidate_name = (
            structured_data.get("full_name")
            or result.candidate.full_name
        )

        score_data = None

        if result.score:
            score_data = CandidateScoreBreakdown(
                required_skills_score=result.score.required_skills_score,
                experience_score=result.score.experience_score,
                education_score=result.score.education_score,
                responsibilities_score=result.score.responsibilities_score,
                preferred_skills_score=result.score.preferred_skills_score,
                overall_score=result.score.overall_score,
                flags=result.score.flags or [],
            )

        latest_decision = (
            max(result.decisions, key=lambda item: item.decided_at)
            if result.decisions
            else None
        )

        result_items.append(
            ScreeningResultItem(
                result_id=result.id,
                candidate_id=result.candidate_id,
                candidate_name=candidate_name,
                resume_id=result.resume_id,
                original_filename=result.resume.original_filename,
                rank=result.rank,
                status=result.status,
                ai_recommendation=result.ai_recommendation,
                scores=score_data,
                matched_skills=result.matched_skills or [],
                missing_required_skills=result.missing_required_skills or [],
                missing_preferred_skills=result.missing_preferred_skills or [],
                relevant_experience=result.relevant_experience or [],
                relevant_projects=result.relevant_projects or [],
                education_alignment=result.education_alignment,
                strengths=result.strengths or [],
                potential_gaps=result.potential_gaps or [],
                explanation=result.explanation,
                hr_decision=latest_decision.decision if latest_decision else None,
            )
        )

    return ApiResponse[ScreeningResultsData](
        data=ScreeningResultsData(
            session_id=session.id,
            job_id=session.job_id,
            status=session.status,
            total_resumes=session.total_resumes,
            processed_count=session.processed_count,
            failed_count=session.failed_count,
            results=result_items,
        )
    )


