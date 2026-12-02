"""
Application settings.

Every value is read from environment variables (or a .env file) exactly once,
at import time, and exposed through the module-level ``settings`` object.
Nothing else in the codebase should read os.environ directly -- that keeps all
configuration discoverable in one place.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# Absolute path to the "backend" directory, used to resolve relative paths so
# the app behaves the same whether it is launched from the repo root or from
# inside backend/.
BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Typed view over the environment. See .env.example for documentation."""

    model_config = SettingsConfigDict(
        env_file=(BACKEND_DIR.parent / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- Application -------------------------------------------------------
    APP_NAME: str = "Bid Compliance Verification Platform"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    # --- Security ----------------------------------------------------------
    SECRET_KEY: str = "dev-only-insecure-key-change-me-before-any-deployment"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480
    # NoDecode: pydantic-settings normally tries to JSON-decode a list field
    # read from an env var / .env file, which fails on plain comma-separated
    # text like "http://a,http://b" *before* our _split_csv validator below
    # ever runs. NoDecode skips that JSON attempt and hands the raw string
    # straight to the validator instead.
    BACKEND_CORS_ORIGINS: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )

    # --- Database ----------------------------------------------------------
    DATABASE_URL: str = "sqlite:///./codestrix.db"

    # --- Redis / Celery ----------------------------------------------------
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"
    CELERY_TASK_ALWAYS_EAGER: bool = False

    # --- Vector store ------------------------------------------------------
    CHROMA_HOST: str = ""
    CHROMA_PORT: int = 8000
    CHROMA_COLLECTION: str = "bid_documents"
    CHROMA_PERSIST_DIR: str = "./chroma_data"

    # --- Portal adapter layer ---------------------------------------------
    PORTAL_MODE: str = "mock"
    PORTAL_MOCK_MIN_LATENCY_MS: int = 180
    PORTAL_MOCK_MAX_LATENCY_MS: int = 900
    PORTAL_MOCK_FAILURE_RATE: float = 0.04
    PORTAL_CACHE_TTL_HOURS: int = 24
    PORTAL_SANDBOX_BASE_URL: str = ""

    # --- LLM ---------------------------------------------------------------
    LLM_PROVIDER: str = "anthropic"
    LLM_MODEL: str = "claude-sonnet-4-5"
    ANTHROPIC_API_KEY: str = ""
    OPENAI_BASE_URL: str = ""
    OPENAI_API_KEY: str = ""
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.1:8b"
    LLM_RECORD_MODE: str = "record"
    LLM_FIXTURE_DIR: str = "./seeds/llm_fixtures"

    # --- Embeddings / OCR --------------------------------------------------
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    OCR_ENGINE: str = "tesseract"
    OCR_LANGUAGES: str = "eng"

    # --- Uploads -----------------------------------------------------------
    STORAGE_DIR: str = "./storage"
    MAX_UPLOAD_MB: int = 25
    ALLOWED_UPLOAD_EXTENSIONS: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: [".pdf", ".png", ".jpg", ".jpeg", ".tif", ".tiff"]
    )

    # --- Seed --------------------------------------------------------------
    SEED_DEMO_PASSWORD: str = "Demo@2026"

    # ----------------------------------------------------------------------
    # Validators
    # ----------------------------------------------------------------------
    @field_validator("BACKEND_CORS_ORIGINS", "ALLOWED_UPLOAD_EXTENSIONS", mode="before")
    @classmethod
    def _split_csv(cls, v):
        """Allow these list settings to be given as a comma-separated string."""
        if isinstance(v, str):
            return [item.strip() for item in v.split(",") if item.strip()]
        return v

    @field_validator("PORTAL_MODE")
    @classmethod
    def _check_portal_mode(cls, v: str) -> str:
        allowed = {"mock", "sandbox", "live"}
        if v not in allowed:
            raise ValueError(f"PORTAL_MODE must be one of {sorted(allowed)}, got {v!r}")
        return v

    # ----------------------------------------------------------------------
    # Derived helpers
    # ----------------------------------------------------------------------
    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")

    @property
    def storage_path(self) -> Path:
        p = Path(self.STORAGE_DIR)
        return p if p.is_absolute() else (BACKEND_DIR / p).resolve()

    @property
    def fixture_path(self) -> Path:
        p = Path(self.LLM_FIXTURE_DIR)
        return p if p.is_absolute() else (BACKEND_DIR / p).resolve()


@lru_cache
def get_settings() -> Settings:
    """Cached accessor -- FastAPI dependencies and tests use this."""
    return Settings()


settings = get_settings()
