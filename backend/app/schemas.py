"""
Pydantic schemas: the shapes of data going in and out of the API.

Every endpoint answers in the same envelope (PROJECT_CONTEXT.md, Section 8):
    { "success": true, "data": ..., "error": null, "meta": ... }

Later steps add more schemas to this same file.
"""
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
