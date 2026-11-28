import pytest
from sqlalchemy import select

from app.models import ParseStatus, Resume, ResumeParsedData
from app.schemas import ParsedResume
from app.services import resume_processing_service


def create_job(client):
    response = client.post(
        "/api/jobs",
        json={
            "title": "Python Developer",
            "raw_description": (
                "Develop backend applications and maintain "
                "reliable software services."
            ),
        },
    )
    assert response.status_code == 201
    return response.json()["data"]["id"]


def upload_files(client, job_id, paths):
    files = []

    for path in paths:
        content_type = (
            "application/pdf"
            if path.suffix.lower() == ".pdf"
            else "application/vnd.openxmlformats-officedocument."
                 "wordprocessingml.document"
        )

        files.append(
            ("files", (path.name, path.read_bytes(), content_type))
        )

    return client.post(
        "/api/resumes/upload",
        data={"job_id": str(job_id)},
        files=files,
    )


def test_process_endpoint_success(
    api_env,
    sample_resume_paths,
    monkeypatch,
):
    job_id = create_job(api_env.client)

    upload = upload_files(
        api_env.client,
        job_id,
        list(sample_resume_paths.values()),
    )
    assert upload.status_code == 200

    def fake_parse_resume(raw_text, llm=None):
        return ParsedResume(
            full_name="Test Candidate",
            technical_skills=["Python", "FastAPI"],
        )

    monkeypatch.setattr(
        resume_processing_service,
        "parse_resume",
        fake_parse_resume,
    )

    response = api_env.client.post(
        "/api/resumes/process",
        data={"job_id": str(job_id)},
    )

    assert response.status_code == 200

    body = response.json()

    assert body["success"] is True
    assert body["data"]["job_id"] == job_id
    assert body["data"]["total"] == 4
    assert body["data"]["processed"] == 4
    assert body["data"]["failed"] == 0
    assert body["data"]["skipped"] == 0

    with api_env.SessionLocal() as db:
        resumes = db.scalars(
            select(Resume).where(Resume.job_id == job_id)
        ).all()

        assert all(
            resume.parse_status == ParseStatus.PARSED.value
            for resume in resumes
        )

        for resume in resumes:
            parsed = db.scalar(
                select(ResumeParsedData).where(
                    ResumeParsedData.resume_id == resume.id
                )
            )
            assert parsed.structured_data["full_name"] == "Test Candidate"


def test_process_endpoint_skips_ocr_resume(
    api_env,
    sample_resume_paths,
    tmp_path,
    make_blank_pdf,
    monkeypatch,
):
    job_id = create_job(api_env.client)

    paths = [sample_resume_paths["daniel_brooks.pdf"]]
    upload_files(api_env.client, job_id, paths)

    blank_pdf = make_blank_pdf(tmp_path / "scanned.pdf")
    upload_files(api_env.client, job_id, [blank_pdf])

    def fake_parse_resume(raw_text, llm=None):
        return ParsedResume(full_name="Test Candidate")

    monkeypatch.setattr(
        resume_processing_service,
        "parse_resume",
        fake_parse_resume,
    )

    response = api_env.client.post(
        "/api/resumes/process",
        data={"job_id": str(job_id)},
    )

    assert response.status_code == 200

    data = response.json()["data"]

    assert data["total"] == 2
    assert data["processed"] == 1
    assert data["failed"] == 0
    assert data["skipped"] == 1


def test_process_endpoint_continues_after_failure(
    api_env,
    sample_resume_paths,
    monkeypatch,
):
    job_id = create_job(api_env.client)

    upload_files(
        api_env.client,
        job_id,
        [
            sample_resume_paths["daniel_brooks.pdf"],
            sample_resume_paths["omar_siddiqui.pdf"],
        ],
    )

    calls = 0

    def fake_parse_resume(raw_text, llm=None):
        nonlocal calls
        calls += 1

        if calls == 1:
            raise RuntimeError("Simulated AI failure")

        return ParsedResume(full_name="Test Candidate")

    monkeypatch.setattr(
        resume_processing_service,
        "parse_resume",
        fake_parse_resume,
    )

    response = api_env.client.post(
        "/api/resumes/process",
        data={"job_id": str(job_id)},
    )

    assert response.status_code == 200

    data = response.json()["data"]

    assert data["total"] == 2
    assert data["processed"] == 1
    assert data["failed"] == 1
    assert data["skipped"] == 0