"""
FastAPI entry point.

Step 1.5: adds the Jobs router and makes every error use the frozen error format:
    { "success": false, "data": null, "error": {"code": "...", "message": "..."}, "meta": null }
Routers for resumes, screening, etc. are added in later steps.
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api import candidates, dashboard, jobs, resumes, screening
from app.core.config import settings
from app.core.database import check_database, init_db

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()  # create tables if they do not exist
    yield


app = FastAPI(
    title="AI HR Resume Screening API",
    version="0.1.0",
    description="Decision-support tool. Final hiring decisions are made by HR.",
    lifespan=lifespan,
)

# Only the React frontend address from .env may call this API from a browser.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(jobs.router)
app.include_router(resumes.router)
app.include_router(screening.router)
app.include_router(dashboard.router)
app.include_router(candidates.router)



# ---------------------------------------------------------------- consistent errors
def error_response(status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"success": False, "data": None, "error": {"code": code, "message": message}, "meta": None},
    )


@app.exception_handler(StarletteHTTPException)
async def http_error_handler(_request, exc: StarletteHTTPException):
    """404 (not found), 405 (wrong method) and errors we raise ourselves."""
    detail = exc.detail
    if isinstance(detail, dict) and "code" in detail:
        return error_response(exc.status_code, detail["code"], detail.get("message", ""))
    code = "NOT_FOUND" if exc.status_code == 404 else f"HTTP_{exc.status_code}"
    return error_response(exc.status_code, code, str(detail))


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_request, exc: RequestValidationError):
    """Bad input. The message names the field and the problem, but never repeats what was typed."""
    problems = []
    for error in exc.errors():
        location = [str(part) for part in error["loc"] if part not in ("body", "query", "path")]
        field = ".".join(location) or "request"
        problems.append(f"{field}: {error['msg']}")
    return error_response(422, "VALIDATION_ERROR", "; ".join(problems[:5]))


@app.exception_handler(Exception)
async def unexpected_error_handler(_request, exc: Exception):
    """Anything unexpected. Details go to the server log only, never to the client."""
    logger.exception("Unhandled error")
    return error_response(500, "INTERNAL_ERROR", "Something went wrong on the server. Please try again.")


# ---------------------------------------------------------------- health
@app.get("/health", tags=["Health"])
def health() -> dict:
    """Only True/False values are returned, never a key or password."""
    return {
        "success": True,
        "data": {
            "api": True,
            "database": check_database(),
            "groq_key_present": settings.groq_key_present,
            "smtp_configured": settings.smtp_configured,
        },
        "error": None,
        "meta": None,
    }