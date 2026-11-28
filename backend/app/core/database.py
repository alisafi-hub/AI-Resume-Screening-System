"""
Database setup: SQLite + SQLAlchemy.

Other files use:
    from app.core.database import Base, SessionLocal, get_db, init_db, check_database
"""
from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import BACKEND_DIR, settings


class Base(DeclarativeBase):
    """Every table class in models.py inherits from this."""


def _build_url():
    """
    Turn DATABASE_URL into an absolute path for SQLite.
    A relative path like ./storage/db/x.db is resolved from the backend folder,
    so the same database file is used no matter where you run the app from.
    """
    url = make_url(settings.database_url)
    if url.get_backend_name() == "sqlite" and url.database not in (None, "", ":memory:"):
        db_path = Path(url.database)
        if not db_path.is_absolute():
            db_path = (BACKEND_DIR / db_path).resolve()
        db_path.parent.mkdir(parents=True, exist_ok=True)
        url = url.set(database=str(db_path))
    return url


DATABASE_URL = _build_url()
_IS_SQLITE = DATABASE_URL.get_backend_name() == "sqlite"

engine = create_engine(
    DATABASE_URL,
    # Background screening runs in another thread, so SQLite must allow that.
    connect_args={"check_same_thread": False} if _IS_SQLITE else {},
)

if _IS_SQLITE:

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragmas(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")    # fewer "database is locked" errors
        cursor.execute("PRAGMA foreign_keys=ON")     # SQLite enforces relationships
        cursor.execute("PRAGMA busy_timeout=5000")   # wait up to 5 s if the file is busy
        cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency: gives one session per request and always closes it."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create all tables that do not exist yet. Safe to run many times."""
    from app import models  # noqa: F401  (importing registers the tables on Base)

    Base.metadata.create_all(bind=engine)


def check_database() -> bool:
    """Real health check used by GET /health."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
    