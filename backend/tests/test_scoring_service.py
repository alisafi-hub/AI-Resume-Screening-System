
import pytest

from app.agents.matching_agent import MatchEvidence, SkillMatch
from app.schemas import (
    EducationItem,
    MatchAnalysis,
    ParsedResume,
    StructuredJD,
)
from app.services.scoring_service import calculate_scores


def test_required_and_preferred_skill_scores():
    jd = StructuredJD(
        required_skills=["Python", "FastAPI"],
        preferred_skills=["Docker", "AWS"],
    )

    resume = ParsedResume(
        technical_skills=["Python", "FastAPI", "Docker"],
    )

    evidence = MatchEvidence(
        required=[
            SkillMatch("Python", "exact", 1.0),
            SkillMatch("FastAPI", "exact", 1.0),
        ],
        preferred=[
            SkillMatch("Docker", "exact", 1.0),
            SkillMatch("AWS", "not_evidenced", 0.0),
        ],
        analysis=MatchAnalysis(),
    )

    result = calculate_scores(jd, resume, evidence)

    assert result["required_skills_score"] == 100.0
    assert result["preferred_skills_score"] == 50.0


def test_experience_score():
    jd = StructuredJD(min_experience_years=2)

    resume = ParsedResume(years_of_experience=1)

    evidence = MatchEvidence(
        required=[],
        preferred=[],
        analysis=MatchAnalysis(),
    )

    result = calculate_scores(jd, resume, evidence)

    assert result["experience_score"] == 50.0


def test_education_score():
    jd = StructuredJD(
        education_level="bachelor",
        education_requirement="Relevant bachelor's degree",
    )

    resume = ParsedResume(
        education=[
            EducationItem(
                degree="Bachelor of Science",
                level="bachelor",
                field="Information Technology",
            )
        ]
    )

    evidence = MatchEvidence(
        required=[],
        preferred=[],
        analysis=MatchAnalysis(
            education_field_relevant=True,
        ),
    )

    result = calculate_scores(jd, resume, evidence)

    assert result["education_score"] == 100.0


def test_unavailable_dimensions_are_excluded():
    jd = StructuredJD()

    resume = ParsedResume()

    evidence = MatchEvidence(
        required=[],
        preferred=[],
        analysis=MatchAnalysis(),
    )

    result = calculate_scores(jd, resume, evidence)

    assert result["overall_score"] == 0.0
    assert result["weights_used"] == {}
    assert result["flags"] == []



def test_overall_score_uses_available_weights():
    jd = StructuredJD(
        required_skills=["Python"],
        preferred_skills=["Docker"],
    )

    resume = ParsedResume()

    evidence = MatchEvidence(
        required=[
            SkillMatch("Python", "exact", 1.0),
        ],
        preferred=[
            SkillMatch("Docker", "not_evidenced", 0.0),
        ],
        analysis=MatchAnalysis(),
    )

    result = calculate_scores(jd, resume, evidence)

    # Required skills: 100 (40% original weight)
    # Preferred skills: 0 (10% original weight)
    # Redistributed total: 50% / 50%
    assert result["overall_score"] == 80.0








def test_applicable_but_unavailable_dimensions_are_flagged():
    jd = StructuredJD(
        min_experience_years=2,
        education_level="bachelor",
        education_requirement="Bachelor's degree",
    )

    resume = ParsedResume()

    evidence = MatchEvidence(
        required=[],
        preferred=[],
        analysis=MatchAnalysis(),
    )

    result = calculate_scores(jd, resume, evidence)

    assert "experience_not_assessed" in result["flags"]
    assert "education_not_assessed" in result["flags"]

def test_unassessed_dimensions_return_none():
    jd = StructuredJD(
        min_experience_years=2,
        education_level="bachelor",
        education_requirement="Bachelor's degree",
    )

    resume = ParsedResume()

    evidence = MatchEvidence(
        required=[],
        preferred=[],
        analysis=MatchAnalysis(),
    )

    result = calculate_scores(jd, resume, evidence)

    assert result["experience_score"] is None
    assert result["education_score"] is None
    assert result["responsibilities_score"] is None
