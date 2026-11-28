
import sys
from pathlib import Path

# Add backend directory to Python import path
BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.agents.jd_agent import analyze_jd

job_title = "Python Backend Developer"

job_description = """
We are looking for a Python Backend Developer.

Requirements:
- 2+ years of Python experience.
- Strong knowledge of FastAPI and REST APIs.
- Experience with PostgreSQL and SQL.
- Knowledge of Docker is preferred.
- Bachelor's degree in Computer Science or IT.

Responsibilities:
- Develop and maintain REST APIs.
- Design database models.
- Collaborate with frontend developers.
"""


if __name__ == "__main__":
    try:
        result = analyze_jd(
            title=job_title,
            raw_description=job_description,
        )

        print("\n========== GROQ LLM RESULT ==========")
        print(result.model_dump_json(indent=2))
        print("\n========== TEST SUCCESSFUL ==========")

    except Exception as exc:
        print("\n========== TEST FAILED ==========")
        print(f"Error: {type(exc).__name__}: {exc}")




