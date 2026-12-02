"""Environment-driven application settings."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - optional in minimal test environments
    load_dotenv = None

ALLOWED_GENERATION_MODES = ("auto", "ollama", "extractive")


def _read_int(name: str, default: int) -> int:
    value = os.getenv(name, str(default))
    try:
        parsed = int(value)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer") from exc
    if parsed <= 0:
        raise ValueError(f"{name} must be greater than zero")
    return parsed


def _read_float(name: str, default: float) -> float:
    value = os.getenv(name, str(default))
    try:
        parsed = float(value)
    except ValueError as exc:
        raise ValueError(f"{name} must be a number") from exc
    if not 0 <= parsed <= 1:
        raise ValueError(f"{name} must be between 0 and 1")
    return parsed


@dataclass(frozen=True)
class Settings:
    """Configuration that is safe to load without contacting external services."""

    app_env: str = "development"
    log_level: str = "INFO"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    llm_model: str = "llama3.2:3b"
    ollama_base_url: str = "http://localhost:11434"
    vector_db_path: Path = Path("./vector_db")
    top_k: int = 4
    relevance_threshold: float = 0.45
    generation_mode: str = "auto"

    @classmethod
    def from_env(cls) -> "Settings":
        """Build settings from AMDC-prefixed environment variables."""
        if load_dotenv is not None:
            load_dotenv(override=False)
        generation_mode = os.getenv("AMDC_GENERATION_MODE", cls.generation_mode).strip().lower()
        if generation_mode not in ALLOWED_GENERATION_MODES:
            raise ValueError(
                f"AMDC_GENERATION_MODE must be one of: {', '.join(ALLOWED_GENERATION_MODES)}"
            )
        return cls(
            app_env=os.getenv("AMDC_APP_ENV", cls.app_env),
            log_level=os.getenv("AMDC_LOG_LEVEL", cls.log_level).upper(),
            embedding_model=os.getenv("AMDC_EMBEDDING_MODEL", cls.embedding_model),
            llm_model=os.getenv("AMDC_LLM_MODEL", cls.llm_model),
            ollama_base_url=os.getenv("AMDC_OLLAMA_BASE_URL", cls.ollama_base_url),
            vector_db_path=Path(os.getenv("AMDC_VECTOR_DB_PATH", str(cls.vector_db_path))),
            top_k=_read_int("AMDC_TOP_K", cls.top_k),
            relevance_threshold=_read_float(
                "AMDC_RELEVANCE_THRESHOLD", cls.relevance_threshold
            ),
            generation_mode=generation_mode,
        )
