
"""Evidence-based candidate matching.

Uses exact/alias matching, optional semantic similarity for review
prioritization, and one LLM call per candidate.

Privacy note:
Direct identifiers and known organization names are redacted where
possible. This is not guaranteed complete anonymization.
"""

import logging
import re
from dataclasses import dataclass, field
from datetime import date

from app.parsers.regex_extractors import _looks_like_years
from app.prompts import MATCH_SYSTEM_PROMPT, build_match_user_prompt
from app.schemas import MatchAnalysis, ParsedResume, StructuredJD
from app.services import embedding_service
from app.services.llm_service import structured_call
from app.skill_aliases import normalize_skill, skill_forms

logger = logging.getLogger(__name__)

# Starting values. These require evaluation on real resumes.
MAX_OPEN_SKILLS = 20

RESPONSIBILITY_VALUE = {
    "strong": 1.0,
    "partial": 0.5,
    "none": 0.0,
}

# ------------------------------------------------------------
# Result objects
# ------------------------------------------------------------


@dataclass
class SkillMatch:
    skill: str
    match_type: str
    # exact | alias | alias_text | llm_judged
    # not_evidenced | review_required
    credit: float
    evidence: str | None = None


@dataclass
class MatchEvidence:
    required: list[SkillMatch]
    preferred: list[SkillMatch]
    analysis: MatchAnalysis
    responsibility_scores: list[float | None] = field(default_factory=list)
    relevant_indices: list[int] = field(default_factory=list)
    relevant_months: int | None = None
    flags: list[str] = field(default_factory=list)


# ------------------------------------------------------------
# De-identification
# ------------------------------------------------------------

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_PHONE = re.compile(r"\+?\d[\d\s().-]{8,}\d")
_URL = re.compile(r"https?://\S+|www\.\S+")

_DATE_PATTERNS = [
    re.compile(r"\b(?:19|20)\d{2}[-/]\d{1,2}\b"),
    re.compile(r"\b\d{1,2}[-/]\d{4}\b"),
    re.compile(
        r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)"
        r"[a-z]*\.?\s+\d{4}\b",
        re.IGNORECASE,
    ),
    re.compile(r"\b(?:19|20)\d{2}\b"),
    re.compile(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b"),
]


def _phone_sub(match: re.Match) -> str:
    digits = re.sub(r"\D", "", match.group(0))

    if 10 <= len(digits) <= 15 and not _looks_like_years(match.group(0)):
        return "[removed]"

    return match.group(0)


def _redaction_values(parsed: ParsedResume) -> list[str]:
    """Known candidate and organization names that can be redacted."""

    values = []

    if parsed.full_name:
        values.append(parsed.full_name)

    for item in parsed.education:
        if item.institution:
            values.append(item.institution)

    for item in parsed.experience:
        if item.company:
            values.append(item.company)

    # Longer names first to avoid partial replacements.
    return sorted(
        {v.strip() for v in values if v and len(v.strip()) >= 3},
        key=len,
        reverse=True,
    )


def _scrub(text: str | None, redaction_values: list[str]) -> str | None:
    if not text:
        return text

    text = _EMAIL.sub("[removed]", text)
    text = _URL.sub("[removed]", text)
    text = _PHONE.sub(_phone_sub, text)

    for value in redaction_values:
        text = re.sub(
            rf"(?<!\w){re.escape(value)}(?!\w)",
            "[removed]",
            text,
            flags=re.IGNORECASE,
        )

    for pattern in _DATE_PATTERNS:
        text = pattern.sub("[date removed]", text)

    return text


def deidentify_resume(parsed: ParsedResume) -> dict:
    """Remove known direct identifiers and structured organization/date fields.

    This is a best-effort reduction of identifiable information,
    not guaranteed complete anonymization.
    """

    values = _redaction_values(parsed)

    def clean(value):
        return _scrub(value, values)

    return {
        "technical_skills": [
            clean(s) for s in parsed.technical_skills
        ],
        "soft_skills": [
            clean(s) for s in parsed.soft_skills
        ],
        "technologies": [
            clean(s) for s in parsed.technologies
        ],
        "education": [
            {
                "degree": clean(e.degree),
                "field": clean(e.field),
                "level": e.level,
            }
            for e in parsed.education
        ],
        "experience": [
            {
                "index": i,
                "title": clean(e.title),
                "description": [
                    clean(d) for d in e.description
                ],
            }
            for i, e in enumerate(parsed.experience)
        ],
        "projects": [
            {
                "name": clean(p.name),
                "description": clean(p.description),
                "technologies": [
                    clean(t) for t in p.technologies
                ],
            }
            for p in parsed.projects
        ],
        "certifications": [
            clean(c) for c in parsed.certifications
        ],
        "achievements": [
            clean(a) for a in parsed.achievements
        ],
    }


# ------------------------------------------------------------
# Experience duration
# ------------------------------------------------------------

_MONTHS = {
    m: i
    for i, m in enumerate(
        [
            "jan", "feb", "mar", "apr", "may", "jun",
            "jul", "aug", "sep", "oct", "nov", "dec",
        ],
        1,
    )
}

_PRESENT = {
    "present", "current", "now", "ongoing",
    "till date", "to date",
}


def _month_index(value: str | None, today: date) -> int | None:
    """Convert a supported date format into a calendar-month index."""

    if not value:
        return None

    text = value.strip().lower()
    if text in _PRESENT:
        return today.year * 12 + today.month - 1

    year = month = None

    if m := re.fullmatch(r"(\d{4})-(\d{1,2})", text):
        year, month = int(m[1]), int(m[2])

    elif m := re.fullmatch(r"(\d{1,2})/(\d{4})", text):
        year, month = int(m[2]), int(m[1])

    elif m := re.fullmatch(r"([a-z]{3})[a-z]*\.? (\d{4})", text):
        year, month = int(m[2]), _MONTHS.get(m[1], 0)

    elif m := re.fullmatch(r"(\d{4})", text):
        year, month = int(m[1]), 6

    if (
        year is None
        or not 1 <= month <= 12
        or not 1950 <= year <= today.year + 1
    ):
        return None

    return year * 12 + month - 1


def relevant_months(
    experience,
    indices: list[int],
    today: date | None = None,
) -> int | None:
    """Count inclusive calendar months, avoiding overlapping periods."""

    today = today or date.today()
    spans = []

    for i in indices:
        if not 0 <= i < len(experience):
            continue

        item = experience[i]

        start = _month_index(item.start_date, today)

        end_value = (
            "present"
            if item.is_current and not item.end_date
            else item.end_date
        )

        end = _month_index(end_value, today)

        if start is None or end is None or end < start:
            continue

        spans.append((start, end))

    if not spans:
        return None

    spans.sort()
    merged = [list(spans[0])]

    for start, end in spans[1:]:
        if start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])

    # +1 makes the calculation inclusive.
    return sum(end - start + 1 for start, end in merged)


# ------------------------------------------------------------
# Skills and resume evidence
# ------------------------------------------------------------


def _skill_pool(parsed: ParsedResume) -> list[str]:
    seen = set()
    pool = []

    project_tech = [
        t
        for p in parsed.projects
        for t in p.technologies
    ]

    for skill in (
        parsed.technical_skills
        + parsed.technologies
        + project_tech
    ):
        key = normalize_skill(skill)

        if key and key not in seen:
            seen.add(key)
            pool.append(skill.strip())

    return pool


def _corpus(parsed: ParsedResume) -> list[str]:
    texts = []

    for item in parsed.experience:
        texts.extend(item.description)

    texts.extend(
        p.description
        for p in parsed.projects
        if p.description
    )

    texts.extend(parsed.achievements)
    texts.extend(parsed.certifications)

    return [
        t.strip()
        for t in texts
        if t and t.strip()
    ]


def _find_in_text(
    forms: set[str],
    texts: list[str],
) -> str | None:
    for text in texts:
        low = text.lower()

        for form in sorted(forms, key=len, reverse=True):
            if re.search(
                rf"(?<![a-z0-9+#]){re.escape(form)}(?![a-z0-9+#])",
                low,
            ):
                return text.strip()[:140]

    return None


def _evidence_is_grounded(
    evidence: str | None,
    pool: list[str],
    corpus: list[str],
) -> bool:
    """Accept evidence only when it quotes supplied resume text."""

    if not evidence or not evidence.strip():
        return False

    quote = " ".join(evidence.lower().split())

    sources = pool + corpus

    return any(
        quote in " ".join(source.lower().split())
        for source in sources
    )


# ------------------------------------------------------------
# Optional semantic similarity
# ------------------------------------------------------------


def _safe_similarity(
    first: list[str],
    second: list[str],
    flags: list[str],
):
    if not first or not second:
        return None

    try:
        result = embedding_service.similarity_matrix(first, second)

        if result is None:
            flags.append("semantic_similarity_unavailable")

        return result

    except Exception as exc:
        logger.warning(
            "Embedding problem: %s",
            type(exc).__name__,
        )
        flags.append("semantic_similarity_unavailable")
        return None


def _similarity_priority(sim, row_index: int) -> float:
    """Similarity is used only to prioritize LLM review."""

    if sim is None:
        return -1.0

    try:
        return float(sim[row_index].max())
    except (IndexError, ValueError, TypeError):
        return -1.0


# ------------------------------------------------------------
# Skill matching
# ------------------------------------------------------------


def _match_skills(
    skills: list[str],
    pool: list[str],
    corpus: list[str],
) -> list[SkillMatch | None]:
    """None means that the skill needs LLM evidence review."""

    pool_by_norm = {
        normalize_skill(p): p
        for p in pool
    }

    results = []

    for skill in skills:
        listed = pool_by_norm.get(normalize_skill(skill))

        if listed:
            kind = (
                "exact"
                if listed.lower() == skill.strip().lower()
                else "alias"
            )

            results.append(
                SkillMatch(
                    skill=skill,
                    match_type=kind,
                    credit=1.0,
                    evidence=f"Listed in resume skills as '{listed}'",
                )
            )
            continue

        snippet = _find_in_text(skill_forms(skill), corpus)

        if snippet:
            results.append(
                SkillMatch(
                    skill=skill,
                    match_type="alias_text",
                    credit=1.0,
                    evidence=snippet,
                )
            )
            continue

        # Do not assign credit from semantic similarity alone.
        # LLM must verify the actual resume evidence.
        results.append(None)

    return results


# ------------------------------------------------------------
# LLM judgment
# ------------------------------------------------------------


def judge_match(
    jd: StructuredJD,
    deidentified: dict,
    open_skills: list[str],
    llm=None,
) -> MatchAnalysis:

    return structured_call(
        MatchAnalysis,
        MATCH_SYSTEM_PROMPT,
        build_match_user_prompt(
            jd.model_dump(),
            deidentified,
            open_skills,
        ),
        llm=llm,
    )


def _responsibility_scores(
    jd: StructuredJD,
    analysis: MatchAnalysis,
) -> list[float | None]:

    judged = {
        item.index: item
        for item in analysis.responsibility_judgments
    }

    scores = []

    for i in range(len(jd.responsibilities)):
        judgment = judged.get(i)

        if judgment is None:
            scores.append(None)
        else:
            scores.append(
                RESPONSIBILITY_VALUE[judgment.alignment]
            )

    return scores


# ------------------------------------------------------------
# Main matching function
# ------------------------------------------------------------


def match_candidate(
    jd: StructuredJD,
    parsed: ParsedResume,
    llm=None,
) -> MatchEvidence:

    flags = []

    pool = _skill_pool(parsed)
    corpus = _corpus(parsed)

    all_skills = (
        jd.required_skills
        + jd.preferred_skills
    )

    n_required = len(jd.required_skills)

    # Optional embeddings only help prioritize unresolved skills.
    sim = _safe_similarity(
        all_skills,
        pool,
        flags,
    )

    required = _match_skills(
        jd.required_skills,
        pool,
        corpus,
    )

    preferred = _match_skills(
        jd.preferred_skills,
        pool,
        corpus,
    )

    # Collect unresolved skills with their original row indices.
    open_refs = []

    for results, offset, skills in (
        (required, 0, jd.required_skills),
        (preferred, n_required, jd.preferred_skills),
    ):
        for i, item in enumerate(results):
            if item is None:
                global_index = offset + i

                open_refs.append(
                    (
                        results,
                        i,
                        skills[i],
                        _similarity_priority(sim, global_index),
                    )
                )

    # Review the most semantically similar unresolved skills first.
    open_refs.sort(
        key=lambda item: item[3],
        reverse=True,
    )

    sent = open_refs[:MAX_OPEN_SKILLS]
    dropped = open_refs[MAX_OPEN_SKILLS:]

    # Unreviewed does not mean unsupported.
    for results, i, skill, _ in dropped:
        results[i] = SkillMatch(
            skill=skill,
            match_type="review_required",
            credit=0.0,
            evidence=None,
        )

        flags.append("skill_review_limit_reached")

    deidentified = deidentify_resume(parsed)

    analysis = judge_match(
        jd,
        deidentified,
        [skill for _, _, skill, _ in sent],
        llm=llm,
    )

    logger.info(
        "Match diagnostics: responsibilities=%d, judgments=%d, "
        "strong=%d, partial=%d, none=%d, strengths=%d, gaps=%d",
        len(jd.responsibilities),
        len(analysis.responsibility_judgments),
        sum(x.alignment == "strong" for x in analysis.responsibility_judgments),
        sum(x.alignment == "partial" for x in analysis.responsibility_judgments),
        sum(x.alignment == "none" for x in analysis.responsibility_judgments),
        len(getattr(analysis, 'strengths', [])),
        len(getattr(analysis, 'potential_gaps', [])),
    )
    # Normalize returned skill names for reliable lookup.
    judgments = {
        normalize_skill(j.skill): j
        for j in analysis.skill_judgments
    }

    for results, i, skill, _ in sent:
        judgment = judgments.get(normalize_skill(skill))

        if (
            judgment
            and judgment.supported
            and _evidence_is_grounded(
                judgment.evidence,
                pool,
                corpus,
            )
        ):
            results[i] = SkillMatch(
                skill=skill,
                match_type="llm_judged",
                credit=0.5,
                evidence=judgment.evidence.strip()[:200],
            )

        else:
            results[i] = SkillMatch(
                skill=skill,
                match_type="not_evidenced",
                credit=0.0,
                evidence=None,
            )

            if judgment and judgment.supported:
                flags.append("llm_evidence_not_grounded")

    # Only valid experience indices are accepted.
    indices = sorted(
        {
            i
            for i in analysis.relevant_experience_indices
            if isinstance(i, int)
            and 0 <= i < len(parsed.experience)
        }
    )

    return MatchEvidence(
        required=required,
        preferred=preferred,
        analysis=analysis,
        responsibility_scores=_responsibility_scores(
            jd,
            analysis,
        ),
        relevant_indices=indices,
        relevant_months=relevant_months(
            parsed.experience,
            indices,
        ),
        flags=list(dict.fromkeys(flags)),
    )




