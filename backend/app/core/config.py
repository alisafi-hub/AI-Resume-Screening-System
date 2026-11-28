"""
Application settings.

All configuration comes from environment variables or the backend/.env file.
No secrets are written in code. The rest of the app does:

    from app.core.config import settings
"""
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# This file is backend/app/core/config.py, so parents[2] is the "backend" folder.
BACKEND_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = BACKEND_DIR / ".env"


class Settings(BaseSettings):
    """Each field below is filled from the .env variable with the same name."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",  # ignore unknown variables instead of crashing
    )

    app_env: str = "development"

    # LLM (used from Phase 2)
    groq_api_key: str = ""
    llm_model: str = ""
    embedding_model: str = "all-MiniLM-L6-v2"

    # Storage (used from Step 1.3)
    database_url: str = "sqlite:///./storage/db/hr_screening.db"
    upload_dir: str = "./storage/uploads"
    max_file_size_mb: int = 5
    max_files_per_upload: int = 50

    # Web
    cors_origins: str = "http://localhost:5173"

    # Email text
    company_name: str = "Your Company"
    hr_name: str = "HR Team"

    # SMTP (used in Phase 5)
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""

    @property
    def cors_origins_list(self) -> list[str]:
        """Turn 'a,b' into ['a', 'b']."""
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def groq_key_present(self) -> bool:
        """True or False only. The key itself is never exposed."""
        return bool(self.groq_api_key.strip())

    @property
    def smtp_configured(self) -> bool:
        """True only if every required email setting has a value."""
        required = (self.smtp_host, self.smtp_username, self.smtp_password, self.smtp_from_email)
        return all(value.strip() for value in required)


settings = Settings()