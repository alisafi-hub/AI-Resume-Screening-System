
from pathlib import Path
from types import SimpleNamespace

import pytest
from docx import Document
from pypdf import PdfWriter


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SAMPLE_RESUME_DIR = PROJECT_ROOT / "sample_data" / "resumes"
BAD_FILE_DIR = PROJECT_ROOT / "sample_data" / "bad_files"


@pytest.fixture(scope="session")
def sample_resume_paths():
    """Return paths for all four committed sample resumes."""

    expected = {
        "daniel_brooks.pdf",
        "omar_siddiqui.pdf",
        "priya_nair.docx",
        "sara_malik.docx",
    }

    actual = {
        path.name: path
        for path in SAMPLE_RESUME_DIR.iterdir()
        if path.is_file()
    }

    missing = expected - set(actual)

    if missing:
        pytest.fail(f"Missing sample resumes: {sorted(missing)}")

    return {name: actual[name] for name in expected}


@pytest.fixture(scope="session")
def sample_bad_paths():
    """Return paths for the three committed invalid sample files."""

    expected = {
        "bad_corrupted.pdf",
        "bad_empty.pdf",
        "bad_renamed.pdf",
    }

    actual = {
        path.name: path
        for path in BAD_FILE_DIR.iterdir()
        if path.is_file()
    }

    missing = expected - set(actual)

    if missing:
        pytest.fail(f"Missing bad sample files: {sorted(missing)}")

    return {name: actual[name] for name in expected}


@pytest.fixture
def make_blank_pdf():
    """Create a valid PDF with one blank page."""

    def create(path):
        path = Path(path)

        writer = PdfWriter()
        writer.add_blank_page(width=612, height=792)

        with path.open("wb") as output:
            writer.write(output)

        return path

    return create


@pytest.fixture
def make_docx():
    """Create a DOCX with paragraphs and optional table content."""

    def create(path, paragraphs=None, table_rows=None):
        path = Path(path)
        document = Document()

        for paragraph in paragraphs or []:
            document.add_paragraph(paragraph)

        rows = table_rows or []

        if rows:
            column_count = len(rows[0])
            table = document.add_table(rows=1, cols=column_count)

            for row_index, row_data in enumerate(rows):
                if row_index == 0:
                    cells = table.rows[0].cells
                else:
                    cells = table.add_row().cells

                for cell_index, value in enumerate(row_data):
                    cells[cell_index].text = value

        document.save(path)
        return path

    return create


@pytest.fixture
def api_env(tmp_path, monkeypatch):
    """
    Isolated API test environment.

    Every test receives:
    - A temporary SQLite database.
    - A temporary uploads directory.
    - A FastAPI TestClient.
    - A database session factory for database assertions.

    The application's real database and uploads are never used.
    """

    from sqlalchemy import create_engine, event
    from sqlalchemy.engine import URL
    from sqlalchemy.orm import sessionmaker
    from fastapi.testclient import TestClient

    import app.models  # Register all SQLAlchemy models.

    from app.core.config import settings
    from app.core.database import Base, get_db
    from app.main import app
    from app import main as main_module

    # Create a completely separate database for this test.
    database_path = tmp_path / "test_database.sqlite3"

    test_engine = create_engine(
        URL.create("sqlite", database=str(database_path)),
        connect_args={"check_same_thread": False},
    )

    # Ensure SQLite enforces foreign keys in the temporary database.
    @event.listens_for(test_engine, "connect")
    def enable_foreign_keys(connection, _record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=test_engine)

    TestSessionLocal = sessionmaker(
        bind=test_engine,
        autoflush=False,
        expire_on_commit=False,
    )

    # Every API upload goes into a temporary folder.
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True)

    monkeypatch.setattr(settings, "upload_dir", str(upload_dir))
    monkeypatch.setattr(settings, "max_file_size_mb", 5)
    monkeypatch.setattr(settings, "max_files_per_upload", 50)

    # Health endpoint must not inspect the real configured database.
    monkeypatch.setattr(main_module, "check_database", lambda: True)

    def override_get_db():
        db = TestSessionLocal()
        try:
            yield db
        finally:
            db.close()

    # Preserve any dependency overrides that existed before this fixture.
    previous_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_db] = override_get_db

    # Do not use TestClient as a context manager.
    # That avoids triggering the application's real startup/lifespan routine.
    client = TestClient(app)

    environment = SimpleNamespace(
        client=client,
        engine=test_engine,
        SessionLocal=TestSessionLocal,
        upload_dir=upload_dir,
        database_path=database_path,
    )

    try:
        yield environment
    finally:
        client.close()

        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous_overrides)

        test_engine.dispose()
