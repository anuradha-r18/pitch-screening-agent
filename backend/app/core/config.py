"""Central configuration. Every secret / tunable comes from environment variables.

Values are read from (later files win):
  1. ../.env        (the original project .env with API keys)
  2. backend/.env   (backend-specific overrides, e.g. local DATABASE_URL)
  3. real environment variables
"""
from __future__ import annotations

import secrets
from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_DIR / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- App ---
    APP_NAME: str = "PitchScreen"
    ENVIRONMENT: str = "development"  # development | production
    FRONTEND_URL: str = "http://localhost:3000"
    API_PUBLIC_URL: str = "http://localhost:8000"
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    # --- Security ---
    SECRET_KEY: str = Field(default_factory=lambda: secrets.token_urlsafe(48))
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24
    ALLOW_ADMIN_SIGNUP: bool = False

    # --- Database ---
    DATABASE_URL: str = "postgresql+psycopg2://pitch:pitch_dev_pw@localhost:5433/pitchscreen"
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20

    # --- AI (Google Gemini) ---
    GOOGLE_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    # Tried in order when the primary model is overloaded (503) or rate-limited (429).
    GEMINI_FALLBACK_MODELS: str = "gemini-3.5-flash-lite,gemini-3.1-flash-lite"
    GEMINI_EMBEDDING_MODEL: str = "gemini-embedding-001"
    EMBEDDING_DIM: int = 768
    AI_MAX_RETRIES: int = 4
    AI_MAX_CONCURRENCY: int = 4
    AI_TIMEOUT_SECONDS: int = 120

    # --- Web research ---
    TAVILY_API_KEY: str = ""
    RESEARCH_MAX_CLAIMS: int = 5

    # --- Email ---
    EMAIL_PROVIDER: str = "auto"  # auto | resend | smtp | console
    RESEND_API_KEY: str = ""
    SENDER_EMAIL: str = "onboarding@resend.dev"
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_USE_TLS: bool = True

    # --- Meetings ---
    MEETING_PROVIDER: str = "jitsi"  # jitsi | google
    GOOGLE_SERVICE_ACCOUNT_FILE: str = ""
    GOOGLE_CALENDAR_ID: str = "primary"
    GOOGLE_CALENDAR_IMPERSONATE: str = ""  # Workspace user to act as (domain-wide delegation)

    # --- Business rules ---
    QUALIFICATION_THRESHOLD: float = 7.0
    INVESTOR_RESPONSE_HOURS: float = 24.0
    MATCH_TOP_N: int = 3
    MATCH_MIN_SCORE: float = 30.0
    MAX_INTERVIEW_QUESTIONS: int = 12
    INITIAL_QUESTIONS: int = 6
    SIMILARITY_BANDS: str = "30,60,80"  # upper bounds of low / moderate / high
    SIMILARITY_MIN_REPORT: float = 31.0  # don't store matches below this
    # Raw cosine similarity is mapped linearly onto 0-100 between these two points.
    # Calibrated on gemini-embedding-001 (768d) over anonymised summaries: unrelated pitches
    # (beverages vs fintech) measured ~0.79-0.80, near-duplicate ideas ~0.93-0.94.
    SIMILARITY_COS_FLOOR: float = 0.78
    SIMILARITY_COS_CEIL: float = 0.96

    # --- Uploads ---
    UPLOAD_DIR: str = str(BACKEND_DIR / "uploads")
    MAX_UPLOAD_MB: int = 15
    # Slides without a text layer (Canva exports, scans, screenshots) are read by Gemini in the worker.
    OCR_MAX_PAGES: int = 40   # per document; protects the AI quota
    OCR_BATCH_PAGES: int = 7  # pages per AI request

    # --- Worker ---
    EMBEDDED_WORKER: bool = True  # run job worker + scheduler inside the API process
    WORKER_POLL_SECONDS: float = 2.0
    SCHEDULER_INTERVAL_SECONDS: float = 30.0
    WORKER_THREADS: int = 2

    @field_validator("DATABASE_URL", mode="after")
    @classmethod
    def _normalize_db_url(cls, v: str) -> str:
        """Hosts (Neon, Supabase, Render) hand out postgres:// or postgresql://; SQLAlchemy needs the driver name."""
        v = v.strip()
        for prefix in ("postgres://", "postgresql://"):
            if v.startswith(prefix):
                return "postgresql+psycopg2://" + v[len(prefix):]
        return v

    @field_validator("FRONTEND_URL", "API_PUBLIC_URL", mode="after")
    @classmethod
    def _strip_slash(cls, v: str) -> str:
        return v.strip().rstrip("/")

    @property
    def cors_origins(self) -> list[str]:
        # Browsers send origins without a trailing slash, so a pasted "https://x.app/" must still match.
        return [o.strip().rstrip("/") for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def similarity_bands(self) -> tuple[float, float, float]:
        parts = [float(x) for x in self.SIMILARITY_BANDS.split(",")]
        return parts[0], parts[1], parts[2]

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
