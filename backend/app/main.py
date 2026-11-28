"""
FastAPI entry point.

Step 1.3: the database tables are created at startup and /health reports the real database status.
Routers for jobs, resumes, etc. are added in later steps.
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import check_database, init_db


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