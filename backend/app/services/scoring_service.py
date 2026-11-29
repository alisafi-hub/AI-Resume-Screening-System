
"""Transparent candidate scoring for resume screening."""

from app.agents.matching_agent import MatchEvidence
from app.schemas import ParsedResume, StructuredJD


# Initial MVP weights. These are configurable starting values.
DEFAULT_WEIGHTS = {
    "required_skills": 0.40,
    "experience": 0.20,
    "education": 0.10,
    "responsibilities": 0.20,
    "preferred_skills": 0.10,
}

EDUCATION_LEVELS = {
    "diploma": 1,
    "bachelor": 2,
    "master": 3,
    "phd": 4,
}


def _average(values: list[float]) -> float | None:
    """Return an average, or None when no evidence is available."""
    return sum(values) / len(values) if values else None


def _education_score(
    jd: StructuredJD,
    resume: ParsedResume,
    evidence: MatchEvidence,
) -> float | None:
    scores = []

    # Compare the required education level, when specified.
    required_level = jd.education_level

    if required_level and required_level != "none":
        candidate_levels = [
            EDUCATION_LEVELS[item.level]
            for item in resume.education
            if item.level in EDUCATION_LEVELS
        ]

        if candidate_levels:
            candidate_level = max(candidate_levels)
            required_rank = EDUCATION_LEVELS[required_level]
            difference = candidate_level - required_rank

            if difference >= 0:
                scores.append(100.0)
            elif difference == -1:
                scores.append(60.0)
            else:
                scores.append(0.0)

    # Compare education field relevance, when assessed by the matching agent.
    if jd.education_requirement:
        field_relevant = evidence.analysis.education_field_relevant

        if field_relevant is not None:
            scores.append(100.0 if field_relevant else 0.0)

    return _average(scores)


def calculate_scores(
    jd: StructuredJD,
    resume: ParsedResume,
    evidence: MatchEvidence,
) -> dict:
    """Calculate transparent component scores and a weighted overall score."""

    component_scores = {
        "required_skills": _average(
            [item.credit * 100 for item in evidence.required]
        ) if jd.required_skills else None,

        "experience": None,

        "education": _education_score(jd, resume, evidence),

        "responsibilities": _average(
            [
                score * 100
                for score in evidence.responsibility_scores
                if score is not None
            ]
        ) if jd.responsibilities else None,

        "preferred_skills": _average(
            [item.credit * 100 for item in evidence.preferred]
        ) if jd.preferred_skills else None,
    }

    # Experience is scored only when the JD specifies a minimum.
    minimum_years = jd.min_experience_years

    if minimum_years is not None and minimum_years > 0:
        candidate_years = resume.years_of_experience

        if candidate_years is None and evidence.relevant_months is not None:
            candidate_years = evidence.relevant_months / 12

        if candidate_years is not None:
            component_scores["experience"] = min(
                100.0,
                (candidate_years / minimum_years) * 100,
            )

    # Exclude dimensions that cannot be assessed.
    applicable_weights = {
        name: weight
        for name, weight in DEFAULT_WEIGHTS.items()
        if component_scores[name] is not None
    }

    total_weight = sum(applicable_weights.values())

    if total_weight == 0:
        overall_score = 0.0
        weights_used = {}
    else:
        weights_used = {
            name: weight / total_weight
            for name, weight in applicable_weights.items()
        }

        overall_score = sum(
            component_scores[name] * weights_used[name]
            for name in weights_used
        )

    applicable_dimensions = {
        "required_skills": bool(jd.required_skills),
        "experience": minimum_years is not None and minimum_years > 0,
        "education": bool(
            jd.education_requirement
            or (jd.education_level and jd.education_level != "none")
        ),
        "responsibilities": bool(jd.responsibilities),
        "preferred_skills": bool(jd.preferred_skills),
    }

    flags = [
        f"{name}_not_assessed"
        for name, is_applicable in applicable_dimensions.items()
        if is_applicable and component_scores[name] is None
    ]

    return {
        "required_skills_score": component_scores["required_skills"] or 0.0,
        "experience_score": component_scores["experience"] or 0.0,
        "education_score": component_scores["education"] or 0.0,
        "responsibilities_score": component_scores["responsibilities"] or 0.0,
        "preferred_skills_score": component_scores["preferred_skills"] or 0.0,
        "overall_score": round(overall_score, 2),
        "weights_used": weights_used,
        "flags": flags,
    }





