
"""Shared Groq LLM service with structured Pydantic output validation."""

import json
import logging
import re
import time
from typing import TypeVar

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_groq import ChatGroq
from pydantic import BaseModel, ValidationError

from app.core.config import settings

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

MAX_ATTEMPTS = 3
MAX_OUTPUT_ATTEMPTS = 2
_sleep = time.sleep


class LLMNotConfiguredError(RuntimeError):
    """Raised when required LLM configuration is missing."""


class LLMUnavailableError(RuntimeError):
    """Raised when the LLM provider cannot complete a request."""


class LLMOutputError(RuntimeError):
    """Raised when the model repeatedly returns invalid structured output."""


def trim_text(value: str | None, max_chars: int) -> str:
    """Trim input text safely to a maximum character count."""
    return (value or "").strip()[:max_chars]


def get_llm():
    """Create a Groq chat model using environment-backed settings."""
    api_key = settings.groq_api_key.strip()
    model = settings.llm_model.strip()

    if not api_key:
        raise LLMNotConfiguredError(
            "GROQ_API_KEY is missing. Add it to your backend .env file."
        )

    if not model:
        raise LLMNotConfiguredError(
            "LLM_MODEL is missing. Add it to your backend .env file."
        )

    try:
        return ChatGroq(
            api_key=api_key,
            model=model,
            temperature=0,
            max_tokens=3072,
            max_retries=0,
        )
    except Exception as exc:
        logger.error("Could not initialize Groq (%s)", type(exc).__name__)
        raise LLMUnavailableError(
            "The Groq model could not be initialized."
        ) from exc


def _response_text(response) -> str:
    """Extract text from a LangChain response."""
    content = getattr(response, "content", response)

    if isinstance(content, str):
        return content.strip()

    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and isinstance(item.get("text"), str):
                parts.append(item["text"])
        return "\n".join(parts).strip()

    return str(content).strip()


def _extract_json(text: str):
    """Accept plain JSON or JSON surrounded by Markdown code fences."""
    cleaned = text.strip()

    fenced = re.fullmatch(
        r"```(?:json)?\s*(.*?)\s*```",
        cleaned,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if fenced:
        cleaned = fenced.group(1).strip()

    return json.loads(cleaned)


def _status_code(exc: Exception) -> int | None:
    """Read an HTTP status code from common provider exception shapes."""
    response = getattr(exc, "response", None)
    response_status = getattr(response, "status_code", None)

    status = (
        getattr(exc, "status_code", None)
        or getattr(exc, "status", None)
        or response_status
    )

    try:
        return int(status) if status is not None else None
    except (TypeError, ValueError):
        return None


def _is_retryable(exc: Exception) -> bool:
    """Only retry transient HTTP/provider failures."""
    status = _status_code(exc)

    if status is not None:
        return status in (408, 409, 429) or 500 <= status <= 599

    # Network/time-out errors may not contain an HTTP status.
    name = type(exc).__name__.lower()
    message = str(exc).lower()

    transient_terms = (
        "timeout",
        "timed out",
        "connection",
        "temporarily unavailable",
        "service unavailable",
    )
    return any(term in name or term in message for term in transient_terms)


def _provider_error(exc: Exception) -> LLMUnavailableError:
    """Convert provider exceptions into safe, understandable errors."""
    status = _status_code(exc)

    if status in (401, 403):
        return LLMUnavailableError(
            "Groq authentication failed. Please check your API key (GROQ_API_KEY)."
        )

    if status == 429:
        return LLMUnavailableError(
            "Groq rate limit reached. Please try again later."
        )

    return LLMUnavailableError(
        "The AI service is temporarily unavailable. Please try again."
    )


def structured_call(
    schema: type[T],
    system_prompt: str,
    user_prompt: str,
    llm=None,
) -> T:
    """
    Ask the model for structured JSON and validate it with a Pydantic schema.

    Invalid model output gets one repair attempt. Temporary provider errors
    are retried up to MAX_ATTEMPTS.
    """
    model = llm if llm is not None else get_llm()

    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=user_prompt),
    ]

    last_output_error = None

    for attempt in range(MAX_ATTEMPTS):
        try:
            response = model.invoke(messages)
        except Exception as exc:
            status = _status_code(exc)

            if status in (401, 403):
                raise _provider_error(exc) from exc

            if _is_retryable(exc):
                if attempt < MAX_ATTEMPTS - 1:
                    _sleep(min(2 ** attempt, 4))
                    continue
                raise _provider_error(exc) from exc

            logger.error("LLM request failed (%s)", type(exc).__name__)
            raise _provider_error(exc) from exc

        raw_text = _response_text(response)

        try:
            data = _extract_json(raw_text)
            if not isinstance(data, dict):
                raise ValueError("The model output must be a JSON object.")

            return schema.model_validate(data)

        except (json.JSONDecodeError, ValidationError, ValueError, TypeError) as exc:
            last_output_error = exc

            if attempt >= MAX_OUTPUT_ATTEMPTS - 1:
               break

            messages.append(AIMessage(content=raw_text))
            messages.append(
                HumanMessage(
                    content=(
                        "Your previous response was not valid for the required "
                        "JSON schema. Please correct the errors and return only "
                        "a valid JSON object. Do not add Markdown fences. "
                        f"Validation error: {str(exc)[:1000]}"
                    )
                )
            )

    logger.warning("LLM returned invalid structured output for schema %s: %s", schema.__name__, str(last_output_error)[:1500])
    raise LLMOutputError(
        "The AI returned output that was not valid for the required schema."
    ) from last_output_error








