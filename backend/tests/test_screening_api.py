
from app.models import (
    Candidate,
    Job,
    JdAnalysisStatus,
    ParseStatus,
    Resume,
    ResumeParsedData,
    ResultStatus,
    ScreeningResult,
    SessionStatus,
    HRDecision,
    AIRecommendation,
)
from app.schemas import MatchAnalysis
from app.agents.matching_agent import MatchEvidence, SkillMatch


def create_screening_job(db):
    job = Job(
        title="Python Developer",
        raw_description="Looking for a Python backend developer.",
        jd_analysis_status=JdAnalysisStatus.DONE.value,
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


def create_screening_resume(db, job_id):
    candidate = Candidate(email="candidate@example.com")
    db.add(candidate)
    db.flush()

    resume = Resume(
        candidate_id=candidate.id,
        job_id=job_id,
        original_filename="candidate.pdf",
        stored_filename="candidate_test.pdf",
        file_type="pdf",
        file_size_bytes=100,
        file_hash="a" * 64,
        parse_status=ParseStatus.PARSED.value,
    )
    db.add(resume)
    db.flush()

    db.add(
        ResumeParsedData(
            resume_id=resume.id,
            raw_text="Python backend developer.",
            structured_data={
                "full_name": "Test Candidate",
                "technical_skills": ["Python"],
            },
        )
    )
    db.commit()
    return resume.id


def fake_match_candidate(jd, parsed, llm=None):
    return MatchEvidence(
        required=[
            SkillMatch(
                skill="Python",
                match_type="exact",
                credit=1.0,
                evidence="Python listed in technical skills",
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
            strengths=["Python experience"],
            potential_gaps=[],
        ),
    )


def test_screening_api_success(api_env, monkeypatch):
    monkeypatch.setattr(
        "app.services.screening_service.match_candidate",
        fake_match_candidate,
    )

    with api_env.SessionLocal() as db:
        job_id = create_screening_job(db)
        resume_id = create_screening_resume(db, job_id)

    response = api_env.client.post(
        "/api/screening/run",
        data={"job_id": str(job_id)},
    )

    assert response.status_code == 200

    data = response.json()["data"]

    assert response.json()["success"] is True
    assert data["job_id"] == job_id
    assert data["status"] == SessionStatus.AWAITING_HR_REVIEW.value
    assert data["total"] == 1
    assert data["processed"] == 1
    assert data["failed"] == 0
    assert data["skipped"] == 0

    with api_env.SessionLocal() as db:
        result = db.query(ScreeningResult).filter_by(
            resume_id=resume_id
        ).one()

        assert result.status == ResultStatus.COMPLETED.value
        assert result.rank == 1


def test_screening_api_rejects_unknown_job(api_env):
    response = api_env.client.post(
        "/api/screening/run",
        data={"job_id": "999999"},
    )

    assert response.status_code == 404
    body = response.json()

    assert body["success"] is False
    assert body["data"] is None
    assert body["error"]["code"] == "JOB_NOT_FOUND"

def test_screening_api_rejects_unanalyzed_job(api_env):
    with api_env.SessionLocal() as db:
        job = Job(
            title="Python Developer",
            raw_description="Python developer required.",
            jd_analysis_status=JdAnalysisStatus.PENDING.value,
        )
        db.add(job)
        db.commit()
        job_id = job.id

    response = api_env.client.post(
        "/api/screening/run",
        data={"job_id": str(job_id)},
    )

    assert response.status_code == 409
    body = response.json()

    assert body["success"] is False
    assert body["data"] is None
    assert body["error"]["code"] == "SCREENING_NOT_READY"





def test_screening_results_api_success(api_env, monkeypatch):
    monkeypatch.setattr(
        "app.services.screening_service.match_candidate",
        fake_match_candidate,
    )

    with api_env.SessionLocal() as db:
        job_id = create_screening_job(db)
        create_screening_resume(db, job_id)

    run_response = api_env.client.post(
        "/api/screening/run",
        data={"job_id": str(job_id)},
    )

    assert run_response.status_code == 200

    session_id = run_response.json()["data"]["session_id"]

    response = api_env.client.get(
        f"/api/screening/{session_id}/results"
    )

    assert response.status_code == 200

    body = response.json()
    assert body["success"] is True

    data = body["data"]

    assert data["session_id"] == session_id
    assert data["job_id"] == job_id
    assert len(data["results"]) == 1

    candidate = data["results"][0]

    assert candidate["candidate_name"] == "Test Candidate"
    assert candidate["rank"] == 1
    assert candidate["status"] == ResultStatus.COMPLETED.value
    assert candidate["scores"]["overall_score"] >= 0
    assert candidate["hr_decision"] is None

    # Private contact details and raw resume text must not be exposed.
    assert "email" not in candidate
    assert "phone" not in candidate
    assert "raw_text" not in candidate


def test_screening_results_api_rejects_unknown_session(api_env):
    response = api_env.client.get(
        "/api/screening/999999/results"
    )

    assert response.status_code == 404

    body = response.json()

    assert body["success"] is False
    assert body["data"] is None
    assert body["error"]["code"] == "SESSION_NOT_FOUND"


def test_hr_decision_api_success_and_history(api_env, monkeypatch):
    monkeypatch.setattr(
        "app.services.screening_service.match_candidate",
        fake_match_candidate,
    )

    with api_env.SessionLocal() as db:
        job_id = create_screening_job(db)
        create_screening_resume(db, job_id)

    run_response = api_env.client.post(
        "/api/screening/run",
        data={"job_id": str(job_id)},
    )

    assert run_response.status_code == 200

    session_id = run_response.json()["data"]["session_id"]

    with api_env.SessionLocal() as db:
        result = db.query(ScreeningResult).filter_by(
            session_id=session_id
        ).one()

        # Set a known AI recommendation for predictable override testing.
        result.ai_recommendation = AIRecommendation.RECOMMENDED.value
        result_id = result.id
        db.commit()

    # HR agrees with the AI recommendation.
    approval_response = api_env.client.post(
        f"/api/screening/results/{result_id}/decision",
        json={
            "decision": "approved",
            "comment": "Meets the job requirements.",
        },
    )

    assert approval_response.status_code == 200

    approval = approval_response.json()["data"]

    assert approval["decision"] == "approved"
    assert approval["is_override"] is False
    assert approval["comment"] == "Meets the job requirements."

    # HR changes the decision, overriding the AI recommendation.
    rejection_response = api_env.client.post(
        f"/api/screening/results/{result_id}/decision",
        json={
            "decision": "rejected",
            "comment": "Not suitable after manual review.",
        },
    )

    assert rejection_response.status_code == 200

    rejection = rejection_response.json()["data"]

    assert rejection["decision"] == "rejected"
    assert rejection["is_override"] is True

    # Both decisions must remain in the database.
    with api_env.SessionLocal() as db:
        decisions = (
            db.query(HRDecision)
            .filter_by(screening_result_id=result_id)
            .order_by(HRDecision.id.asc())
            .all()
        )

        assert len(decisions) == 2
        assert decisions[0].decision == "approved"
        assert decisions[1].decision == "rejected"


def test_hr_decision_api_rejects_unknown_result(api_env):
    response = api_env.client.post(
        "/api/screening/results/999999/decision",
        json={"decision": "approved"},
    )

    assert response.status_code == 404

    body = response.json()

    assert body["success"] is False
    assert body["data"] is None
    assert body["error"]["code"] == "SCREENING_RESULT_NOT_FOUND"



def test_screening_result_detail_api_success(api_env, monkeypatch):
    monkeypatch.setattr(
        "app.services.screening_service.match_candidate",
        fake_match_candidate,
    )

    with api_env.SessionLocal() as db:
        job_id = create_screening_job(db)
        resume_id = create_screening_resume(db, job_id)

    run_response = api_env.client.post(
        "/api/screening/run",
        data={"job_id": str(job_id)},
    )
    assert run_response.status_code == 200

    with api_env.SessionLocal() as db:
        result = db.query(ScreeningResult).filter_by(
            resume_id=resume_id
        ).one()
        result_id = result.id

    response = api_env.client.get(
        f"/api/screening/results/{result_id}"
    )

    assert response.status_code == 200

    body = response.json()
    assert body["success"] is True

    data = body["data"]
    assert data["result_id"] == result_id
    assert data["candidate_name"] == "Test Candidate"
    assert data["rank"] == 1
    assert data["scores"]["overall_score"] >= 0

    # Private information must not be exposed.
    assert "email" not in data
    assert "phone" not in data
    assert "raw_text" not in data


def test_screening_result_detail_api_rejects_unknown_result(api_env):
    response = api_env.client.get(
        "/api/screening/results/999999"
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "SCREENING_RESULT_NOT_FOUND"


def test_screening_result_detail_api_hides_deleted_candidate(
    api_env, monkeypatch
):
    monkeypatch.setattr(
        "app.services.screening_service.match_candidate",
        fake_match_candidate,
    )

    with api_env.SessionLocal() as db:
        job_id = create_screening_job(db)
        resume_id = create_screening_resume(db, job_id)

    run_response = api_env.client.post(
        "/api/screening/run",
        data={"job_id": str(job_id)},
    )
    assert run_response.status_code == 200

    with api_env.SessionLocal() as db:
        result = db.query(ScreeningResult).filter_by(
            resume_id=resume_id
        ).one()

        result_id = result.id
        result.candidate.is_deleted = True
        db.commit()

    response = api_env.client.get(
        f"/api/screening/results/{result_id}"
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "SCREENING_RESULT_NOT_FOUND"


    