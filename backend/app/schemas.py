"""
Pydantic schemas: the shapes of data going in and out of the API.

Every endpoint answers in the same envelope (PROJECT_CONTEXT.md, Section 8):
    { "success": true, "data": ..., "error": null, "meta": ... }

Later steps add more schemas to this same file.
"""
import re
from datetime import datetime
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, field_validator

T = TypeVar("T")


# ---------------------------------------------------------------- response envelope
class ApiError(BaseModel):
    code: str
    message: str


class Meta(BaseModel):
    page: int
    page_size: int
    total: int


class ApiResponse(BaseModel, Generic[T]):
    success: bool = True
    data: T | None = None
    error: ApiError | None = None
    meta: Meta | None = None


# ---------------------------------------------------------------- jobs
def _clean_list(values: list[str], *, max_items: int, max_length: int, label: str) -> list[str]:
    """Trim spaces, drop empty items, remove duplicates (ignoring upper/lower case)."""
    cleaned: list[str] = []
    seen: set[str] = set()
    for value in values:
        item = " ".join(value.split())  # also collapses repeated spaces inside the text
        if not item:
            continue
        if len(item) > max_length:
            raise ValueError(f"each {label} must be at most {max_length} characters")
        key = item.lower()
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(item)
    if len(cleaned) > max_items:
        raise ValueError(f"at most {max_items} {label} items are allowed")
    return cleaned


class JobCreate(BaseModel):
    """What HR sends when creating a job."""

    # forbid = unknown field names are rejected, so typos are caught instead of ignored
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    title: str = Field(min_length=1, max_length=255)
    raw_description: str = Field(min_length=20, max_length=20000)
    required_skills_input: list[str] = Field(default_factory=list)
    preferred_skills_input: list[str] = Field(default_factory=list)
    min_experience_years: float | None = Field(default=None, ge=0, le=50)
    education_requirement: str | None = Field(default=None, max_length=255)
    responsibilities_input: list[str] = Field(default_factory=list)

    @field_validator("required_skills_input", "preferred_skills_input")
    @classmethod
    def _clean_skills(cls, values: list[str]) -> list[str]:
        return _clean_list(values, max_items=50, max_length=100, label="skill")

    @field_validator("responsibilities_input")
    @classmethod
    def _clean_responsibilities(cls, values: list[str]) -> list[str]:
        return _clean_list(values, max_items=30, max_length=300, label="responsibility")

    @field_validator("education_requirement")
    @classmethod
    def _empty_education_is_none(cls, value: str | None) -> str | None:
        return value or None


class JobListItem(BaseModel):
    """A short version of a job, for the jobs table."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    min_experience_years: float | None
    education_requirement: str | None
    jd_analysis_status: str
    created_at: datetime


class JobDetail(BaseModel):
    """Everything about one job."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    raw_description: str
    required_skills_input: list[str]
    preferred_skills_input: list[str]
    min_experience_years: float | None
    education_requirement: str | None
    responsibilities_input: list[str]
    structured_jd: dict | None      # stays null until the JD analysis runs (Phase 2)
    jd_analysis_status: str         # pending / done / failed
    jd_error: str | None
    created_at: datetime
    updated_at: datetime



# ---------------------------------------------------------------- resumes (Step 1.6)
class UploadFileResult(BaseModel):
    """What happened to ONE uploaded file."""

    filename: str                                           # display name only, never a disk path
    status: Literal["accepted", "duplicate", "rejected"]
    resume_id: int | None = None
    parse_status: str | None = None                         # text_extracted / needs_ocr
    error_code: str | None = None
    message: str | None = None


class UploadSummary(BaseModel):
    accepted: int
    duplicate: int
    rejected: int


class UploadResponseData(BaseModel):
    job_id: int
    summary: UploadSummary
    files: list[UploadFileResult]
class ResumeProcessingSummary(BaseModel):
    job_id: int
    total: int
    processed: int
    failed: int
    skipped: int


class ScreeningRunSummary(BaseModel):
    job_id: int
    session_id: int
    status: str
    total: int
    processed: int
    failed: int
    skipped: int

class CandidateScoreBreakdown(BaseModel):
    required_skills_score: float
    experience_score: float | None = None
    education_score: float | None = None
    responsibilities_score: float | None = None
    preferred_skills_score: float
    overall_score: float
    flags: list[str] = Field(default_factory=list)


class SkillMatchItem(BaseModel):
    skill: str
    match_type: str
    credit: float
    evidence: str | None = None

class ScreeningResultItem(BaseModel):
    result_id: int
    candidate_id: int
    candidate_name: str | None
    resume_id: int
    original_filename: str

    rank: int | None
    status: str
    ai_recommendation: str | None

    scores: CandidateScoreBreakdown | None

    matched_skills: list[SkillMatchItem]
    missing_required_skills: list[SkillMatchItem]
    missing_preferred_skills: list[SkillMatchItem]

    relevant_experience: list
    relevant_projects: list
    education_alignment: str | None

    strengths: list[str]
    potential_gaps: list[str]
    explanation: str | None

    hr_decision: str | None


class ScreeningResultsData(BaseModel):
    session_id: int
    job_id: int
    status: str
    total_resumes: int
    processed_count: int
    failed_count: int
    results: list[ScreeningResultItem]
    

class ResumeListItem(BaseModel):
    """
    One row of the resume list. Deliberately limited (privacy):
    no raw text, no storage name or path, no file hash, no email, no phone.
    """

    id: int
    job_id: int
    candidate_id: int
    candidate_name: str | None      # stays null until the AI extraction in Phase 2
    original_filename: str
    file_type: str
    file_size_bytes: int
    parse_status: str
    parse_error: str | None         # only our own safe messages
    uploaded_at: datetime


# ===================== Phase 2: LLM output schemas =====================

def _clean_llm_list(values: list[str]) -> list[str]:
    """Normalize and deduplicate LLM-generated list values."""
    seen: set[str] = set()
    result: list[str] = []

    for value in values or []:
        if isinstance(value, dict):
            parts = [
                str(value[key]).strip()
                for key in ("name", "title", "certificate", "certification", "issuer", "status")
                if value.get(key)
            ]
            item = " — ".join(parts)
        else:
            item = str(value).strip()

        if item and item.lower() not in seen:
            seen.add(item.lower())
            result.append(item)

    return result


class StructuredJD(BaseModel):
    """Structured information extracted from a Job Description."""

    model_config = ConfigDict(extra="ignore")

    job_title: str | None = None
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    min_experience_years: float | None = Field(default=None, ge=0, le=60)
    education_requirement: str | None = None
    education_level: Literal[
        "none", "diploma", "bachelor", "master", "phd"
    ] | None = None
    responsibilities: list[str] = Field(default_factory=list)

    @field_validator(
        "required_skills",
        "preferred_skills",
        "responsibilities",
        mode="after",
    )
    @classmethod
    def _tidy_lists(cls, value: list[str]) -> list[str]:
        return _clean_llm_list(value)

    @field_validator("job_title", "education_requirement", mode="after")
    @classmethod
    def _tidy_text(cls, value: str | None) -> str | None:
        value = (value or "").strip()
        return value or None
    


    # ===================== Phase 2 / Batch 2: ParsedResume and MatchAnalysis =====================
import re


def _normalize_level(value):
    """Turn free text like 'Bachelor of Science' or 'MBA' into diploma/bachelor/master/phd, else None."""
    if value is None:
        return None
    tokens = set(re.findall(r"[a-z]+", str(value).lower()))
    if tokens & {"phd", "doctorate", "doctoral", "dphil"}:
        return "phd"
    if tokens & {"master", "masters", "msc", "ms", "mba", "mphil", "meng", "ma"}:
        return "master"
    if tokens & {"bachelor", "bachelors", "bsc", "bs", "ba", "be", "btech", "beng", "bba"}:
        return "bachelor"
    if tokens & {"diploma", "associate"}:
        return "diploma"
    return None


def _none_to_empty(value):
    return [] if value is None else value


class EducationItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    degree: str | None = None
    field: str | None = None
    institution: str | None = None
    level: Literal["diploma", "bachelor", "master", "phd"] | None = None

    @field_validator("level", mode="before")
    @classmethod
    def _level(cls, value):
        return _normalize_level(value)


class ExperienceItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    title: str | None = None
    company: str | None = None
    start_date: str | None = None  # "YYYY-MM", "YYYY" or null
    end_date: str | None = None
    is_current: bool | None = None
    description: list[str] = Field(default_factory=list)

    @field_validator("start_date", "end_date", mode="before")
    @classmethod
    def _dates_as_text(cls, value):
        return None if value is None else str(value)

    @field_validator("description", mode="before")
    @classmethod
    def _description(cls, value):
        if value is None:
            return []
        return [value] if isinstance(value, str) else value


class ProjectItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    name: str | None = None
    description: str | None = None
    technologies: list[str] = Field(default_factory=list)

    @field_validator("technologies", mode="before")
    @classmethod
    def _tech_none(cls, value):
        return _none_to_empty(value)

    @field_validator("technologies", mode="after")
    @classmethod
    def _tech_tidy(cls, value):
       return _clean_llm_list(value)


class ParsedResume(BaseModel):
    """Structured resume. Unknown values are null or []. Nothing is guessed."""

    model_config = ConfigDict(extra="ignore")

    full_name: str | None = None
    summary: str | None = None
    technical_skills: list[str] = Field(default_factory=list)
    soft_skills: list[str] = Field(default_factory=list)
    education: list[EducationItem] = Field(default_factory=list)
    experience: list[ExperienceItem] = Field(default_factory=list)
    years_of_experience: float | None = Field(default=None, ge=0, le=70)  # only if the text states it
    certifications: list[str] = Field(default_factory=list)
    projects: list[ProjectItem] = Field(default_factory=list)
    technologies: list[str] = Field(default_factory=list)
    achievements: list[str] = Field(default_factory=list)

    @field_validator(
        "technical_skills", "soft_skills", "education", "experience",
        "certifications", "projects", "technologies", "achievements",
        mode="before",
    )
    @classmethod
    def _lists_none(cls, value):
        return _none_to_empty(value)

    @field_validator(
        "technical_skills", "soft_skills", "certifications", "technologies", "achievements", mode="after"
    )
    @classmethod
    def _lists_tidy(cls, value):
       return _clean_llm_list(value)


class SkillJudgment(BaseModel):
    model_config = ConfigDict(extra="ignore")

    skill: str
    supported: bool = False
    evidence: str | None = None


class ResponsibilityJudgment(BaseModel):
    model_config = ConfigDict(extra="ignore")

    index: int
    alignment: Literal["strong", "partial", "none"] = "none"
    justification: str | None = None


class MatchAnalysis(BaseModel):
    """The ONE LLM call per candidate. It only ever sees de-identified data."""

    model_config = ConfigDict(extra="ignore")

    skill_judgments: list[SkillJudgment] = Field(default_factory=list)
    relevant_experience_indices: list[int] = Field(default_factory=list)
    role_relevance: int | None = Field(default=None, ge=0, le=100)
    education_field_relevant: bool | None = None
    responsibility_judgments: list[ResponsibilityJudgment] = Field(default_factory=list)
    relevant_projects: list[str] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    potential_gaps: list[str] = Field(default_factory=list)

    @field_validator(
        "skill_judgments", "relevant_experience_indices", "responsibility_judgments",
        "relevant_projects", "strengths", "potential_gaps",
        mode="before",
    )
    @classmethod
    def _lists_none(cls, value):
        return _none_to_empty(value)


class HRDecisionCreate(BaseModel):
    decision: Literal[
        "approved",
        "rejected",
        "needs_more_review",
    ]
    comment: str | None = Field(
        default=None,
        max_length=2000,
    )


class HRDecisionResponse(BaseModel):
    decision_id: int
    screening_result_id: int
    decision: str
    is_override: bool
    comment: str | None
    decided_by: str
    decided_at: datetime

class DashboardStats(BaseModel):
    """Summary statistics displayed on the HR dashboard."""

    total_jobs: int
    total_candidates: int
    total_resumes: int
    total_screening_sessions: int
    approved_count: int
    rejected_count: int
    needs_more_review_count: int
    pending_review_count: int
    average_screening_score: float


class RecentScreeningActivityItem(BaseModel):
    """One recent screening session displayed on the HR dashboard."""

    session_id: int
    job_id: int
    job_title: str
    status: str
    total_resumes: int
    processed_count: int
    failed_count: int
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


