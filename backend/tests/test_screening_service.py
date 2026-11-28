
import pytest

from app.agents.matching_agent import MatchEvidence, SkillMatch
from app.models import (
    AIRecommendation,
    Candidate,
    CandidateScore,
    Job,
    JdAnalysisStatus,
    ParseStatus,
    Resume,
    ResumeParsedData,
    ResultStatus,
    ScreeningResult,
    ScreeningSession,
    SessionStatus,
)
from app.schemas import MatchAnalysis
from app.services.screening_service import run_screening


def create_job(db, jd_status=JdAnalysisStatus.DONE.value):
    job = Job(
        title="Python Developer",
        raw_description="Looking for a Python developer.",
        jd_analysis_status=jd_status,
        structured_jd={
            "job_title": "Python Developer",
            "required_skills": ["Python"],
            "preferred_skills": [],
            "min_experience_years": None,
            "education_requirement": None,
            "education_level": None,
            "responsibilities": [],
        },
    )
    db.add(job)
    db.flush()
    return job.id


def create_resume(db, job_id, email, name, skills=None,
                  status=ParseStatus.PARSED.value):
    candidate = Candidate(email=email)
    db.add(candidate)
    db.flush()

    resume = Resume(
        candidate_id=candidate.id,
        job_id=job_id,
        original_filename=f"{name}.pdf",
        stored_filename=f"{name}_test.pdf",
        file_type="pdf",
        file_size_bytes=100,
        file_hash=(str(candidate.id) * 64)[:64],
        parse_status=status,
    )
    db.add(resume)
    db.flush()

    if status == ParseStatus.PARSED.value:
        db.add(
            ResumeParsedData(
                resume_id=resume.id,
                raw_text=f"{name} resume text",
                structured_data={
                    "full_name": name,
                    "technical_skills": skills or [],
                },
            )
        )

    db.flush()
    return resume.id


def fake_match_candidate(jd, parsed, llm=None):
    has_python = "Python" in parsed.technical_skills

    return MatchEvidence(
        required=[
            SkillMatch(
                skill="Python",
                match_type="exact" if has_python else "not_evidenced",
                credit=1.0 if has_python else 0.0,
                evidence="Python listed in technical skills" if has_python else None,
            )
        ],
        preferred=[],
        analysis=MatchAnalysis(
            skill_judgments=[],
            relevant_experience_indices=[],
            role_relevance=None,
            education_field_relevant=None,
            responsibility_judgments=[],
            relevant_projects=[],
            strengths=[],
            potential_gaps=[],
        ),
    )


def test_run_screening_scores_and_ranks_candidates(api_env, monkeypatch):
    monkeypatch.setattr(
        "app.services.screening_service.match_candidate",
        fake_match_candidate,
    )

    with api_env.SessionLocal() as db:
        job_id = create_job(db)

        top_resume_id = create_resume(
            db, job_id, "ali@example.com", "Ali", ["Python"]
        )
        lower_resume_id = create_resume(
            db, job_id, "ahmed@example.com", "Ahmed", ["Java"]
        )

        # This resume is not yet AI-parsed, so screening must skip it.
        create_resume(
            db,
            job_id,
            "sara@example.com",
            "Sara",
            status=ParseStatus.TEXT_EXTRACTED.value,
        )

        db.commit()

        summary = run_screening(db, job_id)

        assert summary["total"] == 3
        assert summary["processed"] == 2
        assert summary["failed"] == 0
        assert summary["skipped"] == 1
        assert summary["status"] == SessionStatus.AWAITING_HR_REVIEW.value

        session = db.get(ScreeningSession, summary["session_id"])
        assert session is not None
        assert session.processed_count == 2

        top_result = db.query(ScreeningResult).filter_by(
            session_id=session.id,
            resume_id=top_resume_id,
        ).one()

        lower_result = db.query(ScreeningResult).filter_by(
            session_id=session.id,
            resume_id=lower_resume_id,
        ).one()

        assert top_result.status == ResultStatus.COMPLETED.value
        assert lower_result.status == ResultStatus.COMPLETED.value
        assert top_result.rank == 1
        assert lower_result.rank == 2
        assert top_result.ai_recommendation == AIRecommendation.RECOMMENDED.value

        top_score = db.query(CandidateScore).filter_by(
            screening_result_id=top_result.id
        ).one()

        assert top_score.overall_score == 100.0


def test_run_screening_continues_after_candidate_failure(
    api_env, monkeypatch
):
    def sometimes_fail(jd, parsed, llm=None):
        if parsed.full_name == "Ali":
            raise ValueError("Simulated matching failure")
        return fake_match_candidate(jd, parsed, llm=llm)

    monkeypatch.setattr(
        "app.services.screening_service.match_candidate",
        sometimes_fail,
    )

    with api_env.SessionLocal() as db:
        job_id = create_job(db)

        failed_resume_id = create_resume(
            db, job_id, "ali@example.com", "Ali", ["Python"]
        )
        successful_resume_id = create_resume(
            db, job_id, "ahmed@example.com", "Ahmed", ["Python"]
        )

        db.commit()

        summary = run_screening(db, job_id)

        assert summary["total"] == 2
        assert summary["processed"] == 1
        assert summary["failed"] == 1
        assert summary["skipped"] == 0

        failed_result = db.query(ScreeningResult).filter_by(
            session_id=summary["session_id"],
            resume_id=failed_resume_id,
        ).one()

        successful_result = db.query(ScreeningResult).filter_by(
            session_id=summary["session_id"],
            resume_id=successful_resume_id,
        ).one()

        assert failed_result.status == ResultStatus.FAILED.value
        assert failed_result.error_message is not None
        assert successful_result.status == ResultStatus.COMPLETED.value
        assert successful_result.rank == 1


def test_run_screening_rejects_unknown_job(api_env):
    with api_env.SessionLocal() as db:
        with pytest.raises(ValueError, match="Job not found"):
            run_screening(db, 999999)


def test_run_screening_requires_analyzed_job(api_env):
    with api_env.SessionLocal() as db:
        job_id = create_job(
            db,
            jd_status=JdAnalysisStatus.PENDING.value,
        )
        db.commit()

        with pytest.raises(ValueError, match="Analyze the job description"):
            run_screening(db, job_id)




