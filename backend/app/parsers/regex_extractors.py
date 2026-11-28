"""
Basic information finders (regular expressions).

These give quick "hints" (email, phone). The LLM step later fills in the rest.
If nothing is found they return None. Nothing is ever invented.
"""
import re

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}")

# Digits that may be separated by spaces, dots, dashes or brackets. Optional leading +.
_PHONE_RE = re.compile(r"(?<![\w+])\+?\(?\d[\d \t().\-]{7,18}\d(?!\w)")


def extract_email(text: str) -> str | None:
    """First email address found, in lower case."""
    match = _EMAIL_RE.search(text or "")
    return match.group(0).lower() if match else None


def _looks_like_years(candidate: str) -> bool:
    """True for things like '2018 2019 2020', which are dates and not phone numbers."""
    tokens = re.findall(r"\d+", candidate)
    return bool(tokens) and all(len(t) == 4 and 1950 <= int(t) <= 2100 for t in tokens)


def extract_phone(text: str) -> str | None:
    """First plausible phone number (10 to 15 digits). Year lists are ignored."""
    for match in _PHONE_RE.finditer(text or ""):
        candidate = match.group(0)
        digit_count = len(re.sub(r"\D", "", candidate))
        if not 10 <= digit_count <= 15:
            continue
        if _looks_like_years(candidate):
            continue
        return re.sub(r"\s+", " ", candidate).strip(" -.")
    return None


