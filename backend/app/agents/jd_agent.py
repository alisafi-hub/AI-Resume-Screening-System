
"""JD text + HR fields -> StructuredJD. HR-entered values always win over the AI's guesses."""

from app.prompts import JD_SYSTEM_PROMPT, build_jd_user_prompt
from app.schemas import StructuredJD, _clean_llm_list
from app.services.llm_service import structured_call, trim_text

MAX_JD_CHARS = 8000


def analyze_jd(
    title: str | None,
    raw_description: str,
    hr_fields: dict | None = None,
    llm=None,
) -> StructuredJD:
    """Analyze a job description and merge HR-provided fields."""
    description = trim_text(raw_description, MAX_JD_CHARS)

    result = structured_call(
        StructuredJD,
        JD_SYSTEM_PROMPT,
        build_jd_user_prompt(title, description),
        llm=llm,
    )

    return merge_hr_fields(result, hr_fields or {})


def merge_hr_fields(result: StructuredJD, hr: dict) -> StructuredJD:
    """HR lists come first, AI-found extras are added. HR single values replace the AI's."""

    data = result.model_dump()

    data["required_skills"] = _clean_llm_list(
        (hr.get("required_skills") or []) + data["required_skills"]
    )

    data["preferred_skills"] = _clean_llm_list(
        (hr.get("preferred_skills") or []) + data["preferred_skills"]
    )

    data["responsibilities"] = _clean_llm_list(
        (hr.get("responsibilities") or []) + data["responsibilities"]
    )

    if hr.get("min_experience_years") is not None:
        data["min_experience_years"] = hr["min_experience_years"]

    if (hr.get("education_requirement") or "").strip():
        data["education_requirement"] = hr["education_requirement"].strip()

    return StructuredJD.model_validate(data)
