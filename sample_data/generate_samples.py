"""
Creates SYNTHETIC sample data for testing. Every person here is fictional.
Emails use example.com, a domain reserved for examples.

Run from the project root:
    python sample_data\\generate_samples.py

Creates:
    sample_data/sample_job_description.txt
    sample_data/resumes/   -> 2 DOCX + 2 PDF
    sample_data/bad_files/ -> 3 files that must be rejected or fail cleanly
"""
import textwrap
from pathlib import Path

from docx import Document

HERE = Path(__file__).resolve().parent
RESUME_DIR = HERE / "resumes"
BAD_DIR = HERE / "bad_files"

JOB_DESCRIPTION = """Job Title: Python Developer
Company: Example Company (sample data)

About the role
We are looking for a Python developer to build and maintain backend services
and APIs for our internal HR tools.

Required skills
- Python
- FastAPI
- SQL
- REST APIs

Preferred skills
- LangChain
- LangGraph
- Docker

Minimum experience
2 years of professional Python development experience.

Education
Bachelor's degree in Computer Science or a related field.

Responsibilities
- Design, build and maintain REST APIs using Python and FastAPI.
- Write and optimise SQL queries and database schemas.
- Write automated tests and clear technical documentation.
- Work with the team to review code and ship features.
- Integrate language-model based features into backend services.
"""

RESUMES = [
    {
        "file": "sara_malik.docx",
        "name": "Sara Malik",
        "title": "Backend Developer (Python)",
        "contact": "sara.malik@example.com | +92 300 1234567",
        "summary": "Backend developer with 5 years of experience building REST APIs and data services in "
                   "Python. Comfortable with FastAPI, SQL databases and containerised deployments.",
        "skills": ["Languages: Python, SQL, JavaScript",
                   "Frameworks: FastAPI, Flask, Pydantic, SQLAlchemy",
                   "Tools: Docker, Git, PostgreSQL, pytest",
                   "AI: LangChain (prototype assistants)"],
        "experience": [
            ("Backend Developer, Nova Tech Solutions", "2023 - Present", [
                "Built and maintained 12 REST APIs with FastAPI used by internal dashboards.",
                "Designed PostgreSQL schemas and optimised slow SQL queries, cutting report time by 40%.",
                "Containerised services with Docker and added automated tests with pytest.",
                "Prototyped a document question-answering assistant using LangChain."]),
            ("Junior Python Developer, ByteWorks", "2021 - 2023", [
                "Wrote data-import scripts in Python and SQL.",
                "Fixed bugs and added features to a Flask web application."]),
        ],
        "education": ["BS Computer Science, Example University, 2021"],
        "projects": ["Inventory API: FastAPI and PostgreSQL service with token login, deployed with Docker."],
    },
    {
        "file": "daniel_brooks.pdf",
        "name": "Daniel Brooks",
        "title": "Python Developer",
        "contact": "daniel.brooks@example.com | +1 (212) 555-0142",
        "summary": "Python developer with 2 years of experience building web back ends with Django and Flask.",
        "skills": ["Languages: Python, SQL",
                   "Frameworks: Django, Django REST Framework, Flask",
                   "Tools: Git, MySQL, Postman"],
        "experience": [
            ("Python Developer, Greenfield Software", "2024 - Present", [
                "Developed REST APIs using Django REST Framework for a customer portal.",
                "Wrote SQL queries and reports in MySQL.",
                "Maintained a Flask microservice that sends email notifications."]),
        ],
        "education": ["BSc Information Technology, Example Institute, 2024"],
        "projects": [],
    },
    {
        "file": "priya_nair.docx",
        "name": "Priya Nair",
        "title": "Junior Frontend Developer",
        "contact": "priya.nair@example.com | +91 98765 43210",
        "summary": "Frontend developer with 1 year of experience building responsive interfaces with React.",
        "skills": ["Languages: JavaScript, HTML, CSS",
                   "Frameworks: React, Tailwind CSS",
                   "Tools: Git, Figma",
                   "Other: Python (university coursework)"],
        "experience": [
            ("Junior Frontend Developer, Pixel Studio", "2025 - Present", [
                "Built reusable React components for a marketing website.",
                "Connected the interface to REST APIs built by the backend team.",
                "Improved page load time by optimising images and bundles."]),
        ],
        "education": ["BS Software Engineering, Example University, 2025"],
        "projects": ["Quiz app: a small Python command-line quiz made for a course."],
    },
    {
        "file": "omar_siddiqui.pdf",
        "name": "Omar Siddiqui",
        "title": "Data Analyst",
        "contact": "omar.siddiqui@example.com | 0300-1234567",
        "summary": "Data analyst with 3 years of experience who also builds small web services for sharing results.",
        "skills": ["Languages: Python",
                   "Libraries: pandas, NumPy, Flask",
                   "Tools: PostgreSQL, Excel, Tableau, Git"],
        "experience": [
            ("Data Analyst, Insight Metrics", "2023 - Present", [
                "Built RESTful services with Flask that give analytics results to other teams.",
                "Designed relational database tables in PostgreSQL and wrote complex queries and reports.",
                "Automated weekly reporting pipelines using Python and pandas."]),
        ],
        "education": ["MSc Data Science, Example University, 2023"],
        "projects": [],
    },
]


def build_items(resume: dict) -> list[tuple[str, str]]:
    """Turn one resume into a list of (kind, text) items used by both writers."""
    items = [("name", resume["name"]), ("title", resume["title"]), ("contact", resume["contact"]),
             ("heading", "SUMMARY"), ("text", resume["summary"]), ("heading", "SKILLS")]
    items += [("text", line) for line in resume["skills"]]
    items.append(("heading", "EXPERIENCE"))
    for role, dates, bullets in resume["experience"]:
        items.append(("subheading", f"{role} ({dates})"))
        items += [("bullet", b) for b in bullets]
    items.append(("heading", "EDUCATION"))
    items += [("text", line) for line in resume["education"]]
    if resume["projects"]:
        items.append(("heading", "PROJECTS"))
        items += [("bullet", p) for p in resume["projects"]]
    return items


def write_docx(path: Path, resume: dict) -> None:
    document = Document()
    for kind, text in build_items(resume):
        if kind == "name":
            document.add_heading(text, level=0)
        elif kind == "heading":
            document.add_heading(text, level=1)
        elif kind == "subheading":
            document.add_heading(text, level=2)
        elif kind == "bullet":
            document.add_paragraph(text, style="List Bullet")
        else:
            document.add_paragraph(text)
    document.save(str(path))


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def write_pdf(path: Path, resume: dict, lines_per_page: int = 48) -> None:
    """A very small PDF writer (plain Helvetica text), so no extra library is needed."""
    lines: list[str] = []
    for kind, text in build_items(resume):
        if kind in ("heading", "name"):
            lines.append("")
        prefix = "- " if kind == "bullet" else ""
        wrapped = textwrap.wrap(prefix + text, width=90) or [""]
        lines += wrapped
    pages = [lines[i:i + lines_per_page] for i in range(0, len(lines), lines_per_page)] or [[]]

    objects: list[bytes] = [b"<< /Type /Catalog /Pages 2 0 R >>"]
    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(len(pages)))
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>".encode())
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    for i, page_lines in enumerate(pages):
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {5 + 2 * i} 0 R >>".encode()
        )
        commands = ["BT", "/F1 11 Tf", "14 TL", "50 750 Td"]
        for line in page_lines:
            commands.append(f"({_escape(line)}) Tj")
            commands.append("T*")
        commands.append("ET")
        stream = "\n".join(commands).encode("latin-1", "replace")
        objects.append(b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream")

    output = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(output))
        output += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref_position = len(output)
    output += f"xref\n0 {len(objects) + 1}\n".encode() + b"0000000000 65535 f \n"
    for offset in offsets:
        output += f"{offset:010d} 00000 n \n".encode()
    output += (f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
               f"startxref\n{xref_position}\n%%EOF\n").encode()
    path.write_bytes(bytes(output))


def main() -> None:
    RESUME_DIR.mkdir(parents=True, exist_ok=True)
    BAD_DIR.mkdir(parents=True, exist_ok=True)

    (HERE / "sample_job_description.txt").write_text(JOB_DESCRIPTION, encoding="utf-8")
    print("created sample_job_description.txt")

    for resume in RESUMES:
        path = RESUME_DIR / resume["file"]
        if path.suffix == ".docx":
            write_docx(path, resume)
        else:
            write_pdf(path, resume)
        print("created resumes/" + resume["file"])

    # Bad files: each one must be rejected or fail cleanly
    (BAD_DIR / "bad_empty.pdf").write_bytes(b"")
    (BAD_DIR / "bad_corrupted.pdf").write_bytes(b"%PDF-1.4\n" + b"this is not a real pdf structure. " * 40)
    (BAD_DIR / "bad_renamed.pdf").write_text("This is only a plain text file renamed to .pdf", encoding="utf-8")
    print("created bad_files/ (3 files)")


if __name__ == "__main__":
    main()

