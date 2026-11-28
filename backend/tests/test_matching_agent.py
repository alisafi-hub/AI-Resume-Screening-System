
import json
from types import SimpleNamespace

import pytest

from app.agents.matching_agent import (
    match_candidate,
    relevant_months,
)
from app.schemas import (
    StructuredJD,
    ParsedResume,
    ExperienceItem,
)


class FakeLLM:
    def invoke(self, messages):
        response = {
            "skill_judgments": [
                {
                    "skill": "Docker",
                    "supported": False,
                    "evidence": None
                },
                {
                    "skill": "PostgreSQL",
                    "supported": False,
                    "evidence": None
                }
            ],
            "relevant_experience_indices": [0],
            "role_relevance": 80,
            "education_field_relevant": None,
            "responsibility_judgments": [
                {
                    "index": 0,
                    "alignment": "strong",
                    "justification": "Experience includes REST API development."
                }
            ],
            "relevant_projects": [],
            "strengths": ["Python experience"],
            "potential_gaps": ["Docker experience not demonstrated"]
        }

        return SimpleNamespace(content=json.dumps(response))


@pytest.fixture
def sample_jd():
    return StructuredJD(
        job_title="Python Backend Developer",
        required_skills=["Python", "Docker"],
        preferred_skills=["PostgreSQL"],
        min_experience_years=1,
        responsibilities=["Develop REST APIs"]
    )


@pytest.fixture
def sample_resume():
    return ParsedResume(
        full_name="Test Candidate",
        technical_skills=["Python"],
        experience=[
            ExperienceItem(
                title="Backend Developer",
                company="Test Company",
                start_date="2024-01",
                end_date="2025-12",
                description=[
                    "Built REST APIs using Python and FastAPI."
                ]
            )
        ]
    )


def test_matching_agent_returns_match_evidence(sample_jd, sample_resume):
    result = match_candidate(
        sample_jd,
        sample_resume,
        llm=FakeLLM()
    )

    assert result.required
    assert result.analysis.role_relevance == 80
    assert result.relevant_indices == [0]


def test_exact_skill_match_gets_full_credit(sample_jd, sample_resume):
    result = match_candidate(sample_jd, sample_resume, llm=FakeLLM())

    python_match = next(
        item for item in result.required
        if item.skill == "Python"
    )

    assert python_match.match_type == "exact"
    assert python_match.credit == 1.0


def test_unsupported_skill_gets_no_credit(sample_jd, sample_resume):
    result = match_candidate(sample_jd, sample_resume, llm=FakeLLM())

    docker_match = next(
        item for item in result.required
        if item.skill == "Docker"
    )

    assert docker_match.match_type == "not_evidenced"
    assert docker_match.credit == 0.0

def test_relevant_months_are_inclusive():
    resume = ParsedResume(
        experience=[
            ExperienceItem(
                title="Developer",
                start_date="2024-01",
                end_date="2025-12",
                description=[]
            )
        ]
    )

    assert relevant_months(resume.experience, [0]) == 24

def test_empty_experience_returns_none():
    resume = ParsedResume()

    assert relevant_months(resume.experience, []) is None

def test_matching_agent_rejects_invalid_jd_type(sample_resume):
    with pytest.raises(Exception):
        match_candidate(
            {"job_title": "Developer"},
            sample_resume,
            llm=FakeLLM()
        )




