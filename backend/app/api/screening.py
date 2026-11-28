
"""Screening endpoints for running candidate evaluation."""

from fastapi import APIRouter, Depends, Form, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import (
    Candidate,
    Job,
    ScreeningSession,
    ScreeningResult,
    HRDecision,
    HRDecisionType,
    AIRecommendation,

)
from app.schemas import (
    ApiResponse,
    ScreeningRunSummary,
    ScreeningResultsData,
    ScreeningResultItem,
    CandidateScoreBreakdown,
    HRDecisionCreate,
    HRDecisionResponse,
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



@router.get(
    "/results/{result_id}",
    response_model=ApiResponse[ScreeningResultItem],
)
def get_screening_result_detail(
    result_id: int,
    db: Session = Depends(get_db),
):
    """Retrieve one screening result for HR review."""

    result = (
        db.query(ScreeningResult)
        .join(Candidate, Candidate.id == ScreeningResult.candidate_id)
        .filter(
            ScreeningResult.id == result_id,
            Candidate.is_deleted.is_(False),
        )
        .first()
    )

    if result is None:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "SCREENING_RESULT_NOT_FOUND",
                "message": "Screening result was not found.",
            },
        )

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

    item = ScreeningResultItem(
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

    return ApiResponse[ScreeningResultItem](data=item)

@router.post(
    "/results/{result_id}/decision",
    response_model=ApiResponse[HRDecisionResponse],
)
def create_hr_decision(
    result_id: int,
    payload: HRDecisionCreate,
    db: Session = Depends(get_db),
):
    """Save an HR decision for a screening result."""

    result = (
        db.query(ScreeningResult)
        .join(Candidate, Candidate.id == ScreeningResult.candidate_id)
        .filter(
            ScreeningResult.id == result_id,
            Candidate.is_deleted.is_(False),
        )
        .first()
    )

    if result is None:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "SCREENING_RESULT_NOT_FOUND",
                "message": "Screening result was not found.",
            },
        )

    if result.status != "completed":
        raise HTTPException(
            status_code=409,
            detail={
                "code": "RESULT_NOT_READY",
                "message": "HR decisions require a completed screening result.",
            },
        )

    expected_decisions = {
        AIRecommendation.RECOMMENDED.value: HRDecisionType.APPROVED.value,
        AIRecommendation.LOW_ALIGNMENT.value: HRDecisionType.REJECTED.value,
        AIRecommendation.NEEDS_REVIEW.value: HRDecisionType.NEEDS_MORE_REVIEW.value,
    }

    expected_decision = expected_decisions.get(result.ai_recommendation)

    is_override = (
        expected_decision is not None
        and payload.decision != expected_decision
    )

    decision = HRDecision(
        screening_result_id=result.id,
        decision=payload.decision,
        is_override=is_override,
        comment=payload.comment,
    )

    db.add(decision)
    db.commit()
    db.refresh(decision)

    return ApiResponse[HRDecisionResponse](
        data=HRDecisionResponse(
            decision_id=decision.id,
            screening_result_id=decision.screening_result_id,
            decision=decision.decision,
            is_override=decision.is_override,
            comment=decision.comment,
            decided_by=decision.decided_by,
            decided_at=decision.decided_at,
        )
    )