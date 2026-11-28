"""
Candidate management endpoints.

DELETE /api/candidates/{candidate_id}
Soft-delete a candidate while preserving screening history.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import Candidate
from app.schemas import ApiResponse

router = APIRouter(prefix="/api/candidates", tags=["Candidates"])


@router.delete("/{candidate_id}", response_model=ApiResponse[dict])
def delete_candidate(
    candidate_id: int,
    db: Session = Depends(get_db),
):
    """Soft-delete a candidate without removing historical records."""

    candidate = db.get(Candidate, candidate_id)

    if candidate is None or candidate.is_deleted:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "CANDIDATE_NOT_FOUND",
                "message": f"Candidate {candidate_id} was not found.",
            },
        )

    candidate.is_deleted = True
    db.commit()

    return ApiResponse[dict](
        data={
            "candidate_id": candidate_id,
            "deleted": True,
            "message": "Candidate successfully deleted.",
        }
    )