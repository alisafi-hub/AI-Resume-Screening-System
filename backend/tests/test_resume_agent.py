
import json
from types import SimpleNamespace

import pytest

from app.agents.resume_agent import parse_resume
from app.schemas import ParsedResume


class FakeLLM:
    def invoke(self, messages):
        response = {
            "full_name": "Ali",
            "summary": "Python backend developer",
            "technical_skills": ["Python", "FastAPI", "Python"],
            "soft_skills": ["Communication"],
            "education": [],
            "experience": [],
            "years_of_experience": None,
            "certifications": [],
            "projects": [],
            "technologies": ["Python"],
            "achievements": []
        }
        return SimpleNamespace(content=json.dumps(response))


def test_parse_resume_returns_parsed_resume():
    result = parse_resume(
        "Ali is a Python developer with FastAPI experience.",
        llm=FakeLLM()
    )

    assert isinstance(result, ParsedResume)
    assert result.full_name == "Ali"
    assert "Python" in result.technical_skills


def test_parse_resume_removes_duplicate_skills():
    result = parse_resume(
        "Ali has Python and FastAPI skills.",
        llm=FakeLLM()
    )

    assert result.technical_skills == ["Python", "FastAPI"]


def test_parse_resume_rejects_empty_invalid_llm_output():
    class InvalidLLM:
        def invoke(self, messages):
            return SimpleNamespace(content="not valid JSON")

    with pytest.raises(Exception):
        parse_resume("Sample resume text", llm=InvalidLLM())



def test_parse_resume_rejects_empty_input():
    with pytest.raises(ValueError, match="Resume text cannot be empty"):
        parse_resume("", llm=FakeLLM())
