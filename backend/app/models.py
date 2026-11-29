"""
All 9 database tables (approved schema, PROJECT_CONTEXT.md Section 7).

Rules kept here:
- AI results (screening_results, candidate_scores) and HR decisions (hr_decisions)
  are SEPARATE tables. HR decisions never overwrite AI results.
- hr_decisions is append-only. The latest row is the current decision.
- Statuses are plain strings. The allowed values are the enums below.
"""
from datetime import datetime, timezone
from enum import StrEnum

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


# ---------------------------------------------------------------- allowed values
class JdAnalysisStatus(StrEnum):
    PENDING = "pending"
    DONE = "done"
    FAILED = "failed"


class FileType(StrEnum):
    PDF = "pdf"
    DOCX = "docx"


class ParseStatus(StrEnum):
    TEXT_EXTRACTED = "text_extracted"
    NEEDS_OCR = "needs_ocr"
    FAILED = "failed"
    PARSED = "parsed"


class SessionStatus(StrEnum):
    CREATED = "created"
    RUNNING = "running"
    AWAITING_HR_REVIEW = "awaiting_hr_review"
    FAILED = "failed"


class ResultStatus(StrEnum):
    PENDING = "pending"
    COMPLETED = "completed"
    FAILED = "failed"


class AIRecommendation(StrEnum):
    RECOMMENDED = "recommended"
    NEEDS_REVIEW = "needs_review"
    LOW_ALIGNMENT = "low_alignment"


class HRDecisionType(StrEnum):
    APPROVED = "approved"
    REJECTED = "rejected"
    NEEDS_MORE_REVIEW = "needs_more_review"


class EmailType(StrEnum):
    SELECTION = "selection"
    REJECTION = "rejection"


class EmailStatus(StrEnum):
    SENT = "sent"
    FAILED = "failed"


# ---------------------------------------------------------------- shared columns
def _now() -> datetime:
    return datetime.now(timezone.utc)


class TimestampMixin:
    """Every table gets an id and created/updated times."""

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now, onupdate=_now)


# ---------------------------------------------------------------- 1. jobs
class Job(TimestampMixin, Base):
    __tablename__ = "jobs"

    title: Mapped[str] = mapped_column(String(255))
    raw_description: Mapped[str] = mapped_column(Text)
    required_skills_input: Mapped[list] = mapped_column(JSON, default=list)
    preferred_skills_input: Mapped[list] = mapped_column(JSON, default=list)
    min_experience_years: Mapped[float | None] = mapped_column(Float, nullable=True)
    education_requirement: Mapped[str | None] = mapped_column(String(255), nullable=True)
    responsibilities_input: Mapped[list] = mapped_column(JSON, default=list)
    structured_jd: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    jd_analysis_status: Mapped[str] = mapped_column(String(20), default=JdAnalysisStatus.PENDING.value)
    jd_error: Mapped[str | None] = mapped_column(Text, nullable=True)

    resumes: Mapped[list["Resume"]] = relationship(back_populates="job", cascade="all, delete-orphan")
    sessions: Mapped[list["ScreeningSession"]] = relationship(back_populates="job", cascade="all, delete-orphan")


# ---------------------------------------------------------------- 2. candidates
class Candidate(TimestampMixin, Base):
    __tablename__ = "candidates"

    full_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False)

    resumes: Mapped[list["Resume"]] = relationship(back_populates="candidate", cascade="all, delete-orphan")


# ---------------------------------------------------------------- 3. resumes
class Resume(TimestampMixin, Base):
    __tablename__ = "resumes"
    __table_args__ = (
        # Same file (same hash) cannot be uploaded twice for the same job = duplicate detection.
        UniqueConstraint("job_id", "file_hash", name="uq_resume_job_filehash"),
    )

    candidate_id: Mapped[int] = mapped_column(ForeignKey("candidates.id", ondelete="CASCADE"), index=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    original_filename: Mapped[str] = mapped_column(String(255))
    stored_filename: Mapped[str] = mapped_column(String(255), unique=True)  # random UUID name on disk
    file_type: Mapped[str] = mapped_column(String(10))
    file_size_bytes: Mapped[int] = mapped_column(Integer)
    file_hash: Mapped[str] = mapped_column(String(64))  # SHA-256
    parse_status: Mapped[str] = mapped_column(String(20), default=ParseStatus.TEXT_EXTRACTED.value, index=True)
    parse_error: Mapped[str | None] = mapped_column(Text, nullable=True)

    candidate: Mapped["Candidate"] = relationship(back_populates="resumes")
    job: Mapped["Job"] = relationship(back_populates="resumes")
    parsed_data: Mapped["ResumeParsedData | None"] = relationship(
        back_populates="resume", uselist=False, cascade="all, delete-orphan"
    )
    results: Mapped[list["ScreeningResult"]] = relationship(back_populates="resume", cascade="all, delete-orphan")


# ---------------------------------------------------------------- 4. resume_parsed_data
class ResumeParsedData(TimestampMixin, Base):
    __tablename__ = "resume_parsed_data"

    resume_id: Mapped[int] = mapped_column(ForeignKey("resumes.id", ondelete="CASCADE"), unique=True)
    raw_text: Mapped[str] = mapped_column(Text)  # never returned by list endpoints
    structured_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # validated ParsedResume
    llm_model_used: Mapped[str | None] = mapped_column(String(100), nullable=True)

    resume: Mapped["Resume"] = relationship(back_populates="parsed_data")


# ---------------------------------------------------------------- 5. screening_sessions
class ScreeningSession(TimestampMixin, Base):
    __tablename__ = "screening_sessions"

    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(30), default=SessionStatus.CREATED.value)
    total_resumes: Mapped[int] = mapped_column(Integer, default=0)
    processed_count: Mapped[int] = mapped_column(Integer, default=0)
    failed_count: Mapped[int] = mapped_column(Integer, default=0)
    current_step: Mapped[str | None] = mapped_column(String(255), nullable=True)
    weights_snapshot: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    llm_model_used: Mapped[str | None] = mapped_column(String(100), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    job: Mapped["Job"] = relationship(back_populates="sessions")
    results: Mapped[list["ScreeningResult"]] = relationship(back_populates="session", cascade="all, delete-orphan")


# ---------------------------------------------------------------- 6. screening_results (AI output)
class ScreeningResult(TimestampMixin, Base):
    __tablename__ = "screening_results"
    __table_args__ = (
        UniqueConstraint("session_id", "resume_id", name="uq_result_session_resume"),
        Index("ix_results_session_rank", "session_id", "rank"),
    )

    session_id: Mapped[int] = mapped_column(ForeignKey("screening_sessions.id", ondelete="CASCADE"))
    resume_id: Mapped[int] = mapped_column(ForeignKey("resumes.id", ondelete="CASCADE"), index=True)
    candidate_id: Mapped[int] = mapped_column(ForeignKey("candidates.id", ondelete="CASCADE"), index=True)
    rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ai_recommendation: Mapped[str | None] = mapped_column(String(20), nullable=True)
    matched_skills: Mapped[list] = mapped_column(JSON, default=list)
    missing_required_skills: Mapped[list] = mapped_column(JSON, default=list)  # "not evidenced"
    missing_preferred_skills: Mapped[list] = mapped_column(JSON, default=list)
    relevant_experience: Mapped[list] = mapped_column(JSON, default=list)
    relevant_projects: Mapped[list] = mapped_column(JSON, default=list)
    education_alignment: Mapped[str | None] = mapped_column(Text, nullable=True)
    strengths: Mapped[list] = mapped_column(JSON, default=list)
    potential_gaps: Mapped[list] = mapped_column(JSON, default=list)
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default=ResultStatus.PENDING.value)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    session: Mapped["ScreeningSession"] = relationship(back_populates="results")
    resume: Mapped["Resume"] = relationship(back_populates="results")
    candidate: Mapped["Candidate"] = relationship()
    score: Mapped["CandidateScore | None"] = relationship(
        back_populates="result", uselist=False, cascade="all, delete-orphan"
    )
    decisions: Mapped[list["HRDecision"]] = relationship(
        back_populates="result", cascade="all, delete-orphan", order_by="HRDecision.decided_at"
    )
    email_logs: Mapped[list["EmailLog"]] = relationship(back_populates="result", passive_deletes=True)


# ---------------------------------------------------------------- 7. candidate_scores
class CandidateScore(TimestampMixin, Base):
    __tablename__ = "candidate_scores"

    screening_result_id: Mapped[int] = mapped_column(
        ForeignKey("screening_results.id", ondelete="CASCADE"), unique=True
    )
    required_skills_score: Mapped[float] = mapped_column(Float, default=0.0)
    experience_score: Mapped[float | None] = mapped_column(Float, nullable=True, default=None)
    education_score: Mapped[float | None] = mapped_column(Float, nullable=True, default=None)
    responsibilities_score: Mapped[float | None] = mapped_column(Float, nullable=True, default=None)
    preferred_skills_score: Mapped[float] = mapped_column(Float, default=0.0)
    overall_score: Mapped[float] = mapped_column(Float, default=0.0, index=True)
    weights_used: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    flags: Mapped[list] = mapped_column(JSON, default=list)  # e.g. "experience_not_evidenced"

    result: Mapped["ScreeningResult"] = relationship(back_populates="score")


# ---------------------------------------------------------------- 8. hr_decisions (append-only)
class HRDecision(TimestampMixin, Base):
    __tablename__ = "hr_decisions"
    __table_args__ = (Index("ix_decisions_result_time", "screening_result_id", "decided_at"),)

    screening_result_id: Mapped[int] = mapped_column(ForeignKey("screening_results.id", ondelete="CASCADE"))
    decision: Mapped[str] = mapped_column(String(20))
    is_override: Mapped[bool] = mapped_column(Boolean, default=False)  # set by the server, not the client
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)  # internal only, never emailed
    decided_by: Mapped[str] = mapped_column(String(100), default="hr_user")
    decided_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    result: Mapped["ScreeningResult"] = relationship(back_populates="decisions")


# ---------------------------------------------------------------- 9. email_logs
class EmailLog(TimestampMixin, Base):
    __tablename__ = "email_logs"

    # SET NULL (not CASCADE): when a candidate is deleted we keep the log row but lose the link.
    screening_result_id: Mapped[int | None] = mapped_column(
        ForeignKey("screening_results.id", ondelete="SET NULL"), nullable=True, index=True
    )
    candidate_id: Mapped[int | None] = mapped_column(
        ForeignKey("candidates.id", ondelete="SET NULL"), nullable=True, index=True
    )
    email_type: Mapped[str] = mapped_column(String(20))
    to_address: Mapped[str] = mapped_column(String(255))
    subject: Mapped[str] = mapped_column(String(255))
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), index=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)  # only after SMTP success
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    result: Mapped["ScreeningResult | None"] = relationship(back_populates="email_logs")

    