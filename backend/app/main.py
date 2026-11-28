"""
FastAPI entry point.

Step 1.2 only has the app, CORS and GET /health.
Routers for jobs, resumes, etc. are added in later steps.
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings

app = FastAPI(
    title="AI HR Resume Screening API",
    version="0.1.0",
    description="Decision-support tool. Final hiring decisions are made by HR.",
)

# Only the React frontend address from .env may call this API from a browser.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def check_database() -> bool:
    """
    Placeholder. There is no database yet (it is created in Step 1.3),
    so this honestly returns False. Step 1.3 replaces it with a real check.
    """
    return False


@app.get("/health", tags=["Health"])
def health() -> dict:
    """
    Reports what is ready. Only True/False values are returned,
    never the key or password itself.
    """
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