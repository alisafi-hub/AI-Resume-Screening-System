
"""Skill names written in different ways -> one standard name."""

import re

_ALIASES = {
    "python": ["python3"],
    "javascript": ["js", "ecmascript", "java script"],
    "typescript": [],
    "node.js": ["nodejs", "node js"],
    "react": ["reactjs", "react.js", "react js"],
    "postgresql": ["postgres", "postgre sql"],
    "mysql": ["my sql"],
    "mongodb": ["mongo", "mongo db"],
    "sql": ["structured query language"],
    "machine learning": ["ml"],
    "natural language processing": ["nlp"],
    "amazon web services": ["aws"],
    "google cloud platform": ["gcp", "google cloud"],
    "microsoft azure": ["azure"],
    "kubernetes": ["k8s"],
    "rest api": [
        "restful api",
        "restful apis",
        "rest apis",
        "restful web services",
    ],
    "ci/cd": ["cicd", "ci cd"],
    "scikit-learn": ["sklearn", "scikit learn"],
    "c++": ["cpp"],
    "c#": ["csharp", "c sharp"],
    "html": ["html5"],
    "css": ["css3"],
    "pytorch": ["torch"],
}

_ALIAS_TO_CANON = {
    alias: canon
    for canon, aliases in _ALIASES.items()
    for alias in aliases
}


def _clean(skill: str) -> str:
    text = re.sub(r"\(.*?\)", "", (skill or "").lower())
    text = re.sub(r"[\s_]+", " ", text).strip(" .,;:-")
    return text


def normalize_skill(skill: str) -> str:
    cleaned = _clean(skill)
    return _ALIAS_TO_CANON.get(cleaned, cleaned)


def skill_forms(skill: str) -> set[str]:
    """Return all known written forms of a skill."""
    canon = normalize_skill(skill)
    forms = {canon, _clean(skill), *_ALIASES.get(canon, [])}
    return {form for form in forms if form}



