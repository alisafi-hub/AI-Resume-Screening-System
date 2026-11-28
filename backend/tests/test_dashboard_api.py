
from datetime import datetime, timezone

from app.models import (
    Candidate,
    CandidateScore,
    HRDecision,
    Job,
    Resume,
    ScreeningResult,
    ScreeningSession,
)


def test_dashboard_stats_api_counts_latest_hr_decisions(api_env):
    with api_env.SessionLocal() as db:
        # One job and one screening session.
        job = Job(
            title="Python Developer",
            raw_description="Python backend developer required.",
        )
        db.add(job)
        db.flush()

        session = ScreeningSession(job_id=job.id)
        db.add(session)
        db.flush()

        results = []

        # Three active candidates and one soft-deleted candidate.
        for index in range(4):
            candidate = Candidate(
                full_name=f"Candidate {index + 1}",
                is_deleted=(index == 3),
            )
            db.add(candidate)
            db.flush()

            resume = Resume(
                candidate_id=candidate.id,
                job_id=job.id,
                original_filename=f"resume_{index + 1}.pdf",
                stored_filename=f"stored_{index + 1}.pdf",
                file_type="pdf",
                file_size_bytes=1024,
                file_hash=f"{index + 1:064d}",
            )
            db.add(resume)
            db.flush()

            result = ScreeningResult(
                session_id=session.id,
                resume_id=resume.id,
                candidate_id=candidate.id,
                status="completed",
            )
            db.add(result)
            db.flush()

            results.append(result)

        # Scores for active candidates: average = 80.
        for result, score in zip(results, [80, 60, 100, 0]):
            db.add(
                CandidateScore(
                    screening_result_id=result.id,
                    overall_score=score,
                )
            )

        # Candidate 1: first approved, then rejected.
        # The latest decision must count.
        db.add_all([
            HRDecision(
                screening_result_id=results[0].id,
                decision="approved",
                decided_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            ),
            HRDecision(
                screening_result_id=results[0].id,
                decision="rejected",
                decided_at=datetime(2026, 1, 2, tzinfo=timezone.utc),
            ),
            # Candidate 2: latest decision is approved.
            HRDecision(
                screening_result_id=results[1].id,
                decision="approved",
                decided_at=datetime(2026, 1, 3, tzinfo=timezone.utc),
            ),
            # Deleted candidate's decision must not count.
            HRDecision(
                screening_result_id=results[3].id,
                decision="approved",
                decided_at=datetime(2026, 1, 4, tzinfo=timezone.utc),
            ),
        ])

        db.commit()

    response = api_env.client.get("/api/dashboard/stats")

    assert response.status_code == 200

    body = response.json()

    assert body["success"] is True

    stats = body["data"]

    assert stats["total_jobs"] == 1
    assert stats["total_candidates"] == 3
    assert stats["total_resumes"] == 3
    assert stats["total_screening_sessions"] == 1

    assert stats["approved_count"] == 1
    assert stats["rejected_count"] == 1
    assert stats["needs_more_review_count"] == 0
    assert stats["pending_review_count"] == 1

    assert stats["average_screening_score"] == 80.0


def test_dashboard_stats_api_empty_database(api_env):
    response = api_env.client.get("/api/dashboard/stats")

    assert response.status_code == 200
    assert response.json()["success"] is True

    stats = response.json()["data"]

    assert stats["total_jobs"] == 0
    assert stats["total_candidates"] == 0
    assert stats["total_resumes"] == 0
    assert stats["total_screening_sessions"] == 0
    assert stats["approved_count"] == 0
    assert stats["rejected_count"] == 0
    assert stats["needs_more_review_count"] == 0
    assert stats["pending_review_count"] == 0
    assert stats["average_screening_score"] == 0.0
