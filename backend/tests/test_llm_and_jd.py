
"""Phase 2 / Batch 1 tests. The LLM is always faked here: no key and no internet needed."""

import json
from types import SimpleNamespace

import pytest

from app.agents.jd_agent import analyze_jd
from app.models import Job
from app.schemas import StructuredJD
from app.services import llm_service
from app.services.jd_service import analyze_job
from app.services.llm_service import (
    LLMNotConfiguredError,
    LLMOutputError,
    LLMUnavailableError,
    get_llm,
    structured_call,
)

GOOD = json.dumps(
    {
        "job_title": "Python Developer",
        "required_skills": ["python", "SQL", "Python", " "],
        "preferred_skills": ["Docker"],
        "min_experience_years": 3,
        "education_requirement": "Bachelor's in CS",
        "education_level": "bachelor",
        "responsibilities": ["Build REST APIs"],
    }
)


class FakeLLM:
    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = []

    def invoke(self, messages):
        self.calls.append(list(messages))
        reply = self.replies.pop(0)

        if isinstance(reply, Exception):
            raise reply

        return SimpleNamespace(content=reply)


class HttpError(Exception):
    def __init__(self, status):
        self.status_code = status


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr(llm_service, "_sleep", lambda _s: None)


@pytest.fixture
def db(api_env):
    with api_env.SessionLocal() as session:
        yield session


def make_job(db, **extra):
    job = Job(
        title="Python Developer",
        raw_description="We need a Python developer with SQL.",
        **extra,
    )
    db.add(job)
    db.commit()
    return job


# ---- configuration ---------------------------------------------------------

def test_missing_key_is_a_clear_error(monkeypatch):
    monkeypatch.setattr(llm_service.settings, "groq_api_key", "")

    with pytest.raises(LLMNotConfiguredError) as error:
        get_llm()

    assert "GROQ_API_KEY" in str(error.value)


def test_missing_model_is_a_clear_error(monkeypatch):
    monkeypatch.setattr(
        llm_service.settings,
        "groq_api_key",
        "dummy-not-a-real-key",
    )
    monkeypatch.setattr(llm_service.settings, "llm_model", "")

    with pytest.raises(LLMNotConfiguredError) as error:
        get_llm()

    assert "LLM_MODEL" in str(error.value)


# ---- structured_call -------------------------------------------------------

def test_valid_json_is_parsed_and_cleaned():
    result = structured_call(
        StructuredJD,
        "sys",
        "user",
        llm=FakeLLM(GOOD),
    )

    assert result.required_skills == ["python", "SQL"]
    assert result.min_experience_years == 3


def test_json_inside_code_fence_is_accepted():
    result = structured_call(
        StructuredJD,
        "sys",
        "user",
        llm=FakeLLM(f"```json\n{GOOD}\n```"),
    )

    assert result.job_title == "Python Developer"


def test_invalid_first_reply_is_retried_with_the_error():
    llm = FakeLLM('{"min_experience_years": 999}', GOOD)

    result = structured_call(
        StructuredJD,
        "sys",
        "user",
        llm=llm,
    )

    assert result.job_title == "Python Developer"
    assert len(llm.calls) == 2
    assert "not valid" in llm.calls[1][-1].content


def test_invalid_twice_raises_output_error():
    with pytest.raises(LLMOutputError):
        structured_call(
            StructuredJD,
            "sys",
            "user",
            llm=FakeLLM("not json", "still not json"),
        )


def test_transient_error_is_retried():
    llm = FakeLLM(HttpError(429), GOOD)

    result = structured_call(
        StructuredJD,
        "sys",
        "user",
        llm=llm,
    )

    assert result.job_title == "Python Developer"
    assert len(llm.calls) == 2


def test_auth_error_is_not_retried():
    llm = FakeLLM(HttpError(401), GOOD)

    with pytest.raises(LLMUnavailableError) as error:
        structured_call(
            StructuredJD,
            "sys",
            "user",
            llm=llm,
        )

    assert len(llm.calls) == 1
    assert "API key" in str(error.value)


def test_all_retries_fail_gives_unavailable():
    llm = FakeLLM(
        HttpError(503),
        HttpError(503),
        HttpError(503),
    )

    with pytest.raises(LLMUnavailableError):
        structured_call(
            StructuredJD,
            "sys",
            "user",
            llm=llm,
        )

    assert len(llm.calls) == 3


# ---- JD agent and service --------------------------------------------------

def test_hr_fields_win_over_ai_values():
    hr = {
        "required_skills": ["Python", "FastAPI"],
        "min_experience_years": 5,
        "education_requirement": "BSc",
    }

    result = analyze_jd(
        "Python Developer",
        "text",
        hr,
        llm=FakeLLM(GOOD),
    )

    assert result.required_skills == ["Python", "FastAPI", "SQL"]
    assert result.min_experience_years == 5
    assert result.education_requirement == "BSc"


def test_analyze_job_saves_structured_jd(db):
    job = make_job(db)

    outcome = analyze_job(
        db,
        job.id,
        llm=FakeLLM(GOOD),
    )

    assert outcome.ok

    db.refresh(job)

    assert job.jd_analysis_status == "done"
    assert job.jd_error is None
    assert job.structured_jd["education_level"] == "bachelor"


def test_analyze_job_failure_is_recorded_not_raised(db):
    job = make_job(db)

    outcome = analyze_job(
        db,
        job.id,
        llm=FakeLLM(HttpError(401)),
    )

    assert not outcome.ok

    db.refresh(job)

    assert job.jd_analysis_status == "failed"
    assert "API key" in job.jd_error
    assert job.structured_jd is None


def test_analyze_job_without_key_fails_clearly(db, monkeypatch):
    monkeypatch.setattr(llm_service.settings, "groq_api_key", "")

    job = make_job(db)
    outcome = analyze_job(db, job.id)

    assert not outcome.ok
    assert "GROQ_API_KEY" in outcome.message

    db.refresh(job)

    assert job.jd_analysis_status == "failed"


def test_analyze_unknown_job(db):
    outcome = analyze_job(
        db,
        999999,
        llm=FakeLLM(GOOD),
    )

    assert not outcome.ok
