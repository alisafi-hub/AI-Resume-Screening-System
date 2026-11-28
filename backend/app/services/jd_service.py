
"""Job description analysis and persistence service."""

import logging
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.agents.jd_agent import analyze_jd
from app.models import JdAnalysisStatus, Job

logger = logging.getLogger(__name__)


@dataclass
class JDAnalysisOutcome:
    """Simple result returned to the API or calling code."""

    ok: bool
    message: str
    job_id: int | None = None


def analyze_job(db: Session, job_id: int, llm=None) -> JDAnalysisOutcome:
    """
    Analyze one saved job description, merge HR-entered fields,
    and save the structured result and analysis status.
    """
    job = db.get(Job, job_id)

    if job is None:
        return JDAnalysisOutcome(
            ok=False,
            message=f"Job with ID {job_id} was not found.",
            job_id=job_id,
        )

    # HR-provided values are preserved and take precedence over AI guesses.
    hr_fields = {
        "required_skills": job.required_skills_input or [],
        "preferred_skills": job.preferred_skills_input or [],
        "min_experience_years": job.min_experience_years,
        "education_requirement": job.education_requirement,
        "responsibilities": job.responsibilities_input or [],
    }

    try:
        result = analyze_jd(
            title=job.title,
            raw_description=job.raw_description,
            hr_fields=hr_fields,
            llm=llm,
        )

        # Save the validated Pydantic model as JSON-compatible data.
        job.structured_jd = result.model_dump(mode="json")
        job.jd_analysis_status = JdAnalysisStatus.DONE.value
        job.jd_error = None

        db.commit()

        return JDAnalysisOutcome(
            ok=True,
            message="Job description analyzed successfully.",
            job_id=job.id,
        )

    except Exception as exc:
        db.rollback()

        # Re-fetch after rollback so the failure status can be persisted.
        job = db.get(Job, job_id)
        if job is not None:
            job.structured_jd = None
            job.jd_analysis_status = JdAnalysisStatus.FAILED.value
            job.jd_error = str(exc)[:2000]

            try:
                db.commit()
            except Exception:
                db.rollback()
                logger.exception("Could not save JD analysis failure status")

        logger.error("JD analysis failed (%s)", type(exc).__name__)

        return JDAnalysisOutcome(
            ok=False,
            message=str(exc),
            job_id=job_id,
        )





