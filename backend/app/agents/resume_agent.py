"""Resume text -> ParsedResume (LLM). Does not touch the database."""

from app.prompts import RESUME_SYSTEM_PROMPT, build_resume_user_prompt
from app.schemas import ParsedResume
from app.services.llm_service import structured_call, trim_text

MAX_RESUME_CHARS = 12000



def parse_resume(raw_text: str, llm=None) -> ParsedResume:
    if not raw_text or not raw_text.strip():
        raise ValueError("Resume text cannot be empty.")

    text = trim_text(raw_text, MAX_RESUME_CHARS)

    return structured_call(
        ParsedResume,
        RESUME_SYSTEM_PROMPT,
        build_resume_user_prompt(text),
        llm=llm,
    )



