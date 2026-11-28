
"""LangGraph workflow for AI-powered resume screening."""

from typing import TypedDict
from sqlalchemy.orm import Session
from langgraph.graph import END, StateGraph
from app.services.screening_service import run_screening

from app.models import Job, JdAnalysisStatus, Candidate, ParseStatus, Resume


class ScreeningState(TypedDict):
    """State shared between screening workflow nodes."""

    job_id: int
    session_id: int | None

    jd: dict | None
    eligible_resume_ids: list[int]

    processed: int
    failed: int
    skipped: int

    current_step: str
    error: str | None
    total: int
    status: str | None


def init_node(state: ScreeningState, db: Session) -> dict:
    """Validate that the job exists and initialize workflow state."""

    job = db.get(Job, state["job_id"])

    if job is None:
        return {
            "error": "Job not found.",
            "current_step": "Initialization failed",
        }

    return {
        "session_id": None,
        "jd": None,
        "eligible_resume_ids": [],
        "processed": 0,
        "failed": 0,
        "skipped": 0,
        "total": 0,
        "status": None,
        "current_step": "Initialization completed",
        "error": None,
    }


def parse_resumes_node(state: ScreeningState, db: Session) -> dict:
    """Collect resumes that are already successfully parsed."""

    resumes = (
        db.query(Resume)
        .join(Candidate, Candidate.id == Resume.candidate_id)
        .filter(
            Resume.job_id == state["job_id"],
            Candidate.is_deleted.is_(False),
        )
        .order_by(Resume.id)
        .all()
    )

    eligible_ids = [
        resume.id
        for resume in resumes
        if resume.parse_status == ParseStatus.PARSED.value
        and resume.parsed_data is not None
        and resume.parsed_data.structured_data is not None
    ]

    return {
        "eligible_resume_ids": eligible_ids,
        "skipped": len(resumes) - len(eligible_ids),
        "current_step": "Resume selection completed",
    }


def analyze_jd_node(state: ScreeningState, db: Session) -> dict:
    """Load and validate the structured job description."""

    job = db.get(Job, state["job_id"])

    if (
        job is None
        or job.jd_analysis_status != JdAnalysisStatus.DONE.value
        or not job.structured_jd
    ):
        return {
            "error": "Analyze the job description successfully before screening.",
            "current_step": "JD analysis validation failed",
        }

    return {
        "jd": job.structured_jd,
        "current_step": "JD analysis verified",
        "error": None,
    }


def execute_screening_node(
    state: ScreeningState,
    db: Session,
    llm=None,
) -> dict:
    """Execute existing matching, scoring and ranking service."""

    result = run_screening(
        db=db,
        job_id=state["job_id"],
        llm=llm,
    )

    return {
        "session_id": result["session_id"],
        "total": result["total"],
        "status": result["status"],
        "processed": result["processed"],
        "failed": result["failed"],
        "skipped": result["skipped"],
        "current_step": "Matching, scoring and ranking completed",
        "error": None,
    }


def route_on_error(state: ScreeningState) -> str:
    """Stop the workflow if an earlier node reports an error."""

    if state.get("error"):
        return "stop"

    return "continue"


def build_screening_graph(db: Session, llm=None):
    """Build and compile the resume screening workflow."""

    graph = StateGraph(ScreeningState)

    graph.add_node(
        "init",
        lambda state: init_node(state, db),
    )

    graph.add_node(
        "analyze_jd",
        lambda state: analyze_jd_node(state, db),
    )

    graph.add_node(
        "parse_resumes",
        lambda state: parse_resumes_node(state, db),
    )

    graph.add_node(
        "execute_screening",
        lambda state: execute_screening_node(state, db, llm),
    )

    graph.set_entry_point("init")

    graph.add_conditional_edges(
        "init",
        route_on_error,
        {
            "continue": "analyze_jd",
            "stop": END,
        },
    )

    graph.add_conditional_edges(
        "analyze_jd",
        route_on_error,
        {
            "continue": "parse_resumes",
            "stop": END,
        },
    )

    graph.add_edge("parse_resumes", "execute_screening")
    graph.add_edge("execute_screening", END)

    return graph.compile()
def run_screening_graph(
    db: Session,
    job_id: int,
    llm=None,
) -> dict:
    """Execute the complete LangGraph screening workflow."""

    graph = build_screening_graph(db, llm)

    initial_state: ScreeningState = {
        "job_id": job_id,
        "session_id": None,
        "jd": None,
        "eligible_resume_ids": [],
        "processed": 0,
        "failed": 0,
        "skipped": 0,
        "total": 0,
        "status": None,
        "current_step": "Starting screening",
        "error": None,
    }

    final_state = graph.invoke(initial_state)

    if final_state.get("error"):
        raise ValueError(final_state["error"])

    return {
        "job_id": job_id,
        "session_id": final_state["session_id"],
        "status": final_state["status"],
        "total": final_state["total"],
        "processed": final_state["processed"],
        "failed": final_state["failed"],
        "skipped": final_state["skipped"],
    }


