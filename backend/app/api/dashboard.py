
from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import (
    Candidate,
    CandidateScore,
    HRDecision,
    HRDecisionType,
    Job,
    Resume,
    ScreeningResult,
    ScreeningSession,
    ResultStatus,
)
from app.schemas import (
    ApiResponse,
    DashboardStats,
    RecentScreeningActivityItem,
)

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])




@router.get("/stats", response_model=ApiResponse[DashboardStats])
def get_dashboard_stats(db: Session = Depends(get_db)):
    """Return aggregated statistics for the HR dashboard."""

    # Basic totals
    total_jobs = db.scalar(
        select(func.count()).select_from(Job)
    ) or 0

    total_candidates = db.scalar(
        select(func.count())
        .select_from(Candidate)
        .where(Candidate.is_deleted.is_(False))
    ) or 0

    total_resumes = db.scalar(
        select(func.count())
        .select_from(Resume)
        .join(Candidate, Candidate.id == Resume.candidate_id)
        .where(Candidate.is_deleted.is_(False))
    ) or 0

    total_screening_sessions = db.scalar(
        select(func.count()).select_from(ScreeningSession)
    ) or 0

    # Latest HR decision for each screening result.
    # decided_at determines recency; id breaks timestamp ties.
    latest_decisions = (
        select(
            HRDecision.screening_result_id.label("result_id"),
            HRDecision.decision.label("decision"),
            func.row_number().over(
                partition_by=HRDecision.screening_result_id,
                order_by=(
                    HRDecision.decided_at.desc(),
                    HRDecision.id.desc(),
                ),
            ).label("row_num"),
        )
        .join(
            ScreeningResult,
            ScreeningResult.id == HRDecision.screening_result_id,
        )
        .join(
            Candidate,
            Candidate.id == ScreeningResult.candidate_id,
        )
        .where(Candidate.is_deleted.is_(False))
        .subquery()
    )

    decision_rows = db.execute(
        select(
            latest_decisions.c.decision,
            func.count(),
        )
        .where(latest_decisions.c.row_num == 1)
        .group_by(latest_decisions.c.decision)
    ).all()

    decision_counts = {
        decision: count
        for decision, count in decision_rows
    }

    approved_count = decision_counts.get(
        HRDecisionType.APPROVED.value, 0
    )
    rejected_count = decision_counts.get(
        HRDecisionType.REJECTED.value, 0
    )
    needs_more_review_count = decision_counts.get(
        HRDecisionType.NEEDS_MORE_REVIEW.value, 0
    )

    # Completed results with no HR decision yet.
    pending_review_count = db.scalar(
        select(func.count())
        .select_from(ScreeningResult)
        .join(
            Candidate,
            Candidate.id == ScreeningResult.candidate_id,
        )
        .where(
            ScreeningResult.status == ResultStatus.COMPLETED.value,
            Candidate.is_deleted.is_(False),
            ~select(HRDecision.id)
            .where(
                HRDecision.screening_result_id == ScreeningResult.id
            )
            .exists(),
        )
    ) or 0

    # Average score across completed results.
    average_score = db.scalar(
        select(func.avg(CandidateScore.overall_score))
        .select_from(CandidateScore)
        .join(
            ScreeningResult,
            ScreeningResult.id == CandidateScore.screening_result_id,
        )
        .join(
            Candidate,
            Candidate.id == ScreeningResult.candidate_id,
        )
        .where(
            ScreeningResult.status == ResultStatus.COMPLETED.value,
            Candidate.is_deleted.is_(False),
        )
    )

    return ApiResponse[DashboardStats](
        data=DashboardStats(
            total_jobs=total_jobs,
            total_candidates=total_candidates,
            total_resumes=total_resumes,
            total_screening_sessions=total_screening_sessions,
            approved_count=approved_count,
            rejected_count=rejected_count,
            needs_more_review_count=needs_more_review_count,
            pending_review_count=pending_review_count,
            average_screening_score=round(average_score or 0.0, 2),
        )
    )



@router.get(
    "/recent-activity",
    response_model=ApiResponse[list[RecentScreeningActivityItem]],
)
def get_recent_screening_activity(db: Session = Depends(get_db)):
    """Return the 5 most recent screening sessions."""

    statement = (
        select(
            ScreeningSession.id.label("session_id"),
            ScreeningSession.job_id,
            Job.title.label("job_title"),
            ScreeningSession.status,
            ScreeningSession.total_resumes,
            ScreeningSession.processed_count,
            ScreeningSession.failed_count,
            ScreeningSession.created_at,
            ScreeningSession.started_at,
            ScreeningSession.finished_at,
        )
        .join(Job, Job.id == ScreeningSession.job_id)
        .order_by(ScreeningSession.created_at.desc())
        .limit(5)
    )

    rows = db.execute(statement).mappings().all()

    activity = [
        RecentScreeningActivityItem(**row)
        for row in rows
    ]

    return ApiResponse(
        success=True,
        data=activity,
    )
