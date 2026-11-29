
import json

import pytest

from app.models import (
    Candidate,
    Job,
    ParseStatus,
    Resume,
    ResumeParsedData,
)
from app.services.resume_processing_service import process_resume


class FakeLLM:
    def invoke(self, messages):
        response = {
            "full_name": "Ali",
            "summary": "Python backend developer",
            "technical_skills": ["Python", "FastAPI"],
            "soft_skills": ["Communication"],
            "education": [],
            "experience": [],
            "years_of_experience": None,
            "certifications": [],
            "projects": [],
            "technologies": ["Python"],
            "achievements": [],
        }
        return type("Response", (), {"content": json.dumps(response)})()


def create_test_resume(db, status=ParseStatus.TEXT_EXTRACTED.value,
                       add_parsed_data=True):
    job = Job(
        title="Python Developer",
        raw_description="Looking for a Python developer.",
    )
    candidate = Candidate(email="test@example.com")

    db.add_all([job, candidate])
    db.flush()

    resume = Resume(
        candidate_id=candidate.id,
        job_id=job.id,
        original_filename="test_resume.pdf",
        stored_filename="test_resume_uuid.pdf",
        file_type="pdf",
        file_size_bytes=100,
        file_hash="a" * 64,
        parse_status=status,
    )
    db.add(resume)
    db.flush()

    if add_parsed_data:
        db.add(
            ResumeParsedData(
                resume_id=resume.id,
                raw_text="Ali is a Python developer with FastAPI experience.",
                structured_data=None,
            )
        )

    db.commit()
    return resume.id


def test_process_resume_saves_structured_data(api_env):
    with api_env.SessionLocal() as db:
        resume_id = create_test_resume(db)

        result = process_resume(db, resume_id, llm=FakeLLM())

        resume = db.get(Resume, resume_id)
        candidate = db.get(Candidate, resume.candidate_id)
        parsed = db.query(ResumeParsedData).filter_by(
            resume_id=resume_id
        ).first()

        assert resume.parse_status == ParseStatus.PARSED.value
        assert resume.parse_error is None
        assert parsed.structured_data["full_name"] == "Ali"
        assert candidate.full_name == "Ali"
        assert parsed.structured_data["technical_skills"] == [
            "Python", "FastAPI"
        ]
        assert result == parsed.structured_data
        assert parsed.llm_model_used is not None


def test_process_resume_preserves_raw_text_on_failure(
    api_env, monkeypatch
):
    def fail_parse(*args, **kwargs):
        raise ValueError("Simulated AI failure")

    monkeypatch.setattr(
        "app.services.resume_processing_service.parse_resume",
        fail_parse,
    )

    with api_env.SessionLocal() as db:
        resume_id = create_test_resume(db)

        with pytest.raises(ValueError, match="Simulated AI failure"):
            process_resume(db, resume_id)

        resume = db.get(Resume, resume_id)
        parsed = db.query(ResumeParsedData).filter_by(
            resume_id=resume_id
        ).first()

        assert resume.parse_status == ParseStatus.FAILED.value
        assert resume.parse_error is not None
        assert parsed.raw_text == (
            "Ali is a Python developer with FastAPI experience."
        )
        assert parsed.structured_data is None


def test_process_resume_rejects_unknown_id(api_env):
    with api_env.SessionLocal() as db:
        with pytest.raises(ValueError, match="Resume not found"):
            process_resume(db, 999999, llm=FakeLLM())


def test_process_resume_rejects_ocr_required_resume(api_env):
    with api_env.SessionLocal() as db:
        resume_id = create_test_resume(
            db,
            status=ParseStatus.NEEDS_OCR.value,
            add_parsed_data=False,
        )

        with pytest.raises(ValueError, match="requires OCR"):
            process_resume(db, resume_id, llm=FakeLLM())

        resume = db.get(Resume, resume_id)
        assert resume.parse_status == ParseStatus.NEEDS_OCR.value


def test_already_parsed_resume_is_not_processed_again(api_env):
    with api_env.SessionLocal() as db:
        resume_id = create_test_resume(db)

        parsed = db.query(ResumeParsedData).filter_by(
            resume_id=resume_id
        ).first()

        parsed.structured_data = {
            "full_name": "Ali",
            "technical_skills": ["Python"],
        }

        resume = db.get(Resume, resume_id)
        resume.parse_status = ParseStatus.PARSED.value
        db.commit()

        result = process_resume(db, resume_id, llm=FakeLLM())

        assert result["full_name"] == "Ali"
        assert result["technical_skills"] == ["Python"]
