
"""AI processing service for uploaded resumes."""

import logging

from sqlalchemy.orm import Session

from app.agents.resume_agent import parse_resume
from app.core.config import settings
from app.models import Candidate, ParseStatus, Resume, ResumeParsedData

logger = logging.getLogger(__name__)

PROCESSING_ERROR = "AI could not process this resume. Please try again."


def process_resume(db: Session, resume_id: int, llm=None):
    """Parse one uploaded resume and save its structured information."""

    # 1. Find resume
    resume = db.get(Resume, resume_id)

    if resume is None:
        raise ValueError("Resume not found.")

      # 2. OCR must be completed before AI processing.
    if resume.parse_status == ParseStatus.NEEDS_OCR.value:
        raise ValueError("This resume requires OCR before AI processing.")

    # 3. Get extracted text
    parsed_data = (
        db.query(ResumeParsedData)
        .filter(ResumeParsedData.resume_id == resume_id)
        .first()
    )

    if parsed_data is None:
        raise ValueError("No extracted text available for this resume.")

    if resume.parse_status == ParseStatus.PARSED.value:
        if parsed_data.structured_data:
            return parsed_data.structured_data
        raise ValueError("Resume is marked parsed but structured data is missing.")

    if resume.parse_status not in {
        ParseStatus.TEXT_EXTRACTED.value,
        ParseStatus.FAILED.value,
    }:
        raise ValueError("Resume is not ready for AI processing.")

    # 3. Run AI parsing
    try:
        result = parse_resume(parsed_data.raw_text, llm=llm)

    except Exception as exc:
        db.rollback()

        logger.error(
            "Resume AI processing failed for resume %s (%s)",
            resume_id,
            type(exc).__name__,
        )

        # Preserve original resume and extracted text.
        resume = db.get(Resume, resume_id)
        if resume is not None:
            resume.parse_status = ParseStatus.FAILED.value
            resume.parse_error = PROCESSING_ERROR
            db.commit()

        raise

    # 4. Save structured result
    parsed_data = (
        db.query(ResumeParsedData)
        .filter(ResumeParsedData.resume_id == resume_id)
        .first()
    )
    resume = db.get(Resume, resume_id)

    parsed_data.structured_data = result.model_dump(mode="json")
    parsed_data.llm_model_used = settings.llm_model
    # Save extracted candidate name without overwriting an existing name.
    candidate = db.get(Candidate, resume.candidate_id)
    if result.full_name and candidate and not candidate.full_name:
        candidate.full_name = result.full_name
    resume.parse_status = ParseStatus.PARSED.value
    resume.parse_error = None

    db.commit()

    return parsed_data.structured_data
