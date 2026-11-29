
import json
from types import SimpleNamespace

import pytest
import app.agents.matching_agent as matching_agent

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


def test_embedding_unavailable_does_not_stop_matching(
    sample_jd, sample_resume, monkeypatch
):
    monkeypatch.setattr(
        matching_agent.embedding_service,
        "similarity_matrix",
        lambda first, second: None,
    )

    result = match_candidate(
        sample_jd,
        sample_resume,
        llm=FakeLLM(),
    )

    assert "semantic_similarity_unavailable" in result.flags
    assert result.required
    assert result.analysis is not None


def test_similarity_prioritizes_unresolved_skills(
    sample_jd, sample_resume, monkeypatch
):
    reviewed_skills = []

    class FakeRow(list):
        def max(self):
            return max(self)

    monkeypatch.setattr(
        matching_agent.embedding_service,
        "similarity_matrix",
        lambda first, second: [
            FakeRow([0.0]),
            FakeRow([0.1]),
            FakeRow([0.9]),
        ],
    )

    def fake_judge_match(jd, resume, skills, llm=None):
        reviewed_skills.extend(skills)
        return SimpleNamespace(
            skill_judgments=[],
            relevant_experience_indices=[],
            responsibility_judgments=[],
        )

    monkeypatch.setattr(
        matching_agent,
        "judge_match",
        fake_judge_match,
    )

    match_candidate(sample_jd, sample_resume)

    assert reviewed_skills == ["PostgreSQL", "Docker"]


def test_skills_over_review_limit_are_marked_for_review(monkeypatch):
    skills = [f"SpecialSkill{i}" for i in range(22)]

    jd = StructuredJD(
        job_title="Test Developer",
        required_skills=skills,
    )

    resume = ParsedResume()
    reviewed_skills = []

    def fake_judge_match(jd, resume, skills, llm=None):
        reviewed_skills.extend(skills)

        return SimpleNamespace(
            skill_judgments=[],
            relevant_experience_indices=[],
            responsibility_judgments=[],
        )

    monkeypatch.setattr(
        matching_agent,
        "judge_match",
        fake_judge_match,
    )

    result = match_candidate(jd, resume)

    assert len(reviewed_skills) == 20

    review_required = [
        item for item in result.required
        if item.match_type == "review_required"
    ]

    assert len(review_required) == 2
    assert "skill_review_limit_reached" in result.flags
    assert all(item.credit == 0.0 for item in review_required)
