
"""Screening orchestration: matching, scoring, persistence and ranking."""

import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.agents.matching_agent import match_candidate
from app.core.config import settings
from app.models import (
    AIRecommendation,
    Job,
    Candidate,
    CandidateScore,
    JdAnalysisStatus,
    ParseStatus,
    ResultStatus,
    Resume,
    ScreeningResult,
    ScreeningSession,
    SessionStatus,
)
from app.schemas import ParsedResume, StructuredJD
from app.services.scoring_service import (
    DEFAULT_WEIGHTS,
    calculate_scores,
)

logger = logging.getLogger(__name__)

RESULT_ERROR = "AI could not evaluate this resume. Please try again."

RECOMMENDED_THRESHOLD = 75.0
REVIEW_THRESHOLD = 50.0


def _recommendation(
    score: float,
    weights_used: dict,
    flags: list[str],
) -> str:
    """Generate a preliminary recommendation, never an HR decision."""
    if not weights_used or any(
        flag.endswith("_not_assessed") for flag in flags
    ):
        return AIRecommendation.NEEDS_REVIEW.value

    if score >= RECOMMENDED_THRESHOLD:
        return AIRecommendation.RECOMMENDED.value

    if score >= REVIEW_THRESHOLD:
        return AIRecommendation.NEEDS_REVIEW.value

    return AIRecommendation.LOW_ALIGNMENT.value


def _skill_payload(items):
    """Convert skill evidence into JSON-compatible dictionaries."""
    return [
        {
            "skill": item.skill,
            "match_type": item.match_type,
            "credit": item.credit,
            "evidence": item.evidence,
        }
        for item in items
    ]


def _education_alignment(jd, evidence) -> str | None:
    """Create a short education assessment without inventing evidence."""
    has_requirement = bool(
        jd.education_requirement
        or (jd.education_level and jd.education_level != "none")
    )

    if not has_requirement:
        return None

    relevant = evidence.analysis.education_field_relevant

    if relevant is True:
        return "Education field assessed as relevant."

    if relevant is False:
        return "Education field assessed as not relevant."

    return "Education requirement could not be fully assessed."


def _save_candidate_result(
    db: Session,
    result: ScreeningResult,
    jd: StructuredJD,
    parsed: ParsedResume,
    llm=None,
) -> None:
    """Match, score and persist one candidate's screening result."""

    evidence = match_candidate(jd, parsed, llm=llm)
    scores = calculate_scores(jd, parsed, evidence)

    result.matched_skills = (
        _skill_payload(
            [item for item in evidence.required if item.credit > 0]
        )
        + _skill_payload(
            [item for item in evidence.preferred if item.credit > 0]
        )
    )

    result.missing_required_skills = _skill_payload(
        [item for item in evidence.required if item.credit == 0]
    )

    result.missing_preferred_skills = _skill_payload(
        [item for item in evidence.preferred if item.credit == 0]
    )

    result.relevant_experience = [
        parsed.experience[index].model_dump(mode="json")
        for index in evidence.relevant_indices
    ]

    result.relevant_projects = evidence.analysis.relevant_projects
    result.education_alignment = _education_alignment(jd, evidence)
    result.strengths = evidence.analysis.strengths
    result.potential_gaps = evidence.analysis.potential_gaps

    result.explanation = (
        f"Overall alignment score: {scores['overall_score']}/100. "
        f"Required skills: {scores['required_skills_score']}/100. "
        f"Experience: {scores['experience_score']}/100. "
        f"Education: {scores['education_score']}/100. "
        f"Responsibilities: {scores['responsibilities_score']}/100. "
        f"Preferred skills: {scores['preferred_skills_score']}/100."
    )

    result.ai_recommendation = _recommendation(
        scores["overall_score"],
        scores["weights_used"],
        scores["flags"],
    )

    db.add(
        CandidateScore(
            screening_result_id=result.id,
            required_skills_score=scores["required_skills_score"],
            experience_score=scores["experience_score"],
            education_score=scores["education_score"],
            responsibilities_score=scores["responsibilities_score"],
            preferred_skills_score=scores["preferred_skills_score"],
            overall_score=scores["overall_score"],
            weights_used=scores["weights_used"],
            flags=list(dict.fromkeys(evidence.flags + scores["flags"])),
        )
    )

    result.status = ResultStatus.COMPLETED.value
    result.error_message = None


def run_screening(db: Session, job_id: int, llm=None) -> dict:
    """Run a new screening session for all eligible resumes of one job."""

    job = db.get(Job, job_id)

    if job is None:
        raise ValueError("Job not found.")

    if (
        job.jd_analysis_status != JdAnalysisStatus.DONE.value
        or not job.structured_jd
    ):
        raise ValueError(
            "Analyze the job description successfully before screening."
        )

    jd = StructuredJD.model_validate(job.structured_jd)

    resumes = (
        db.query(Resume)
        .join(Candidate, Candidate.id == Resume.candidate_id)
        .filter(
            Resume.job_id == job_id,
            Candidate.is_deleted.is_(False),
        )
        .order_by(Resume.id)
        .all()
    )

    eligible = [
        resume
        for resume in resumes
        if resume.parse_status == ParseStatus.PARSED.value
        and resume.parsed_data is not None
        and resume.parsed_data.structured_data is not None
    ]

    skipped = len(resumes) - len(eligible)

    session = ScreeningSession(
        job_id=job_id,
        status=SessionStatus.RUNNING.value,
        total_resumes=len(resumes),
        processed_count=0,
        failed_count=0,
        current_step="Matching and scoring candidates",
        weights_snapshot=DEFAULT_WEIGHTS.copy(),
        llm_model_used=settings.llm_model or None,
        started_at=datetime.now(timezone.utc),
    )

    db.add(session)
    db.commit()
    db.refresh(session)

    processed = 0
    failed = 0

    for resume in eligible:
        result = ScreeningResult(
            session_id=session.id,
            resume_id=resume.id,
            candidate_id=resume.candidate_id,
            status=ResultStatus.PENDING.value,
        )

        db.add(result)
        db.commit()
        db.refresh(result)

        try:
            parsed = ParsedResume.model_validate(
                resume.parsed_data.structured_data
            )

            _save_candidate_result(
                db=db,
                result=result,
                jd=jd,
                parsed=parsed,
                llm=llm,
            )

            db.commit()
            processed += 1

        except Exception as exc:
            db.rollback()

            logger.error(
                "Screening failed for resume %s (%s)",
                resume.id,
                type(exc).__name__,
            )

            result = db.get(ScreeningResult, result.id)

            if result is not None:
                result.status = ResultStatus.FAILED.value
                result.error_message = RESULT_ERROR
                db.commit()

            failed += 1

    # Rank only successfully completed candidates.
    ranked_results = (
        db.query(ScreeningResult)
        .join(
            CandidateScore,
            CandidateScore.screening_result_id == ScreeningResult.id,
        )
        .filter(
            ScreeningResult.session_id == session.id,
            ScreeningResult.status == ResultStatus.COMPLETED.value,
        )
        .order_by(
            CandidateScore.overall_score.desc(),
            ScreeningResult.id.asc(),
        )
        .all()
    )

    for rank, result in enumerate(ranked_results, start=1):
        result.rank = rank

    session = db.get(ScreeningSession, session.id)

    session.processed_count = processed
    session.failed_count = failed
    session.current_step = "Screening completed"
    session.finished_at = datetime.now(timezone.utc)

    if processed > 0:
        session.status = SessionStatus.AWAITING_HR_REVIEW.value
    else:
        session.status = SessionStatus.FAILED.value
        session.error_message = (
            "No candidates could be successfully screened."
        )

    db.commit()
    db.refresh(session)

    return {
        "job_id": job_id,
        "session_id": session.id,
        "status": session.status,
        "total": len(resumes),
        "processed": processed,
        "failed": failed,
        "skipped": skipped,
    }


