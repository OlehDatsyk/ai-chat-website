"""
config.py
=========
Centralized, type-safe application configuration.

All environment-dependent values are loaded here — once — from the process
environment (populated from `.env` via python-dotenv). No other module should
call `os.getenv` directly; they should import `config` instead. This keeps
secrets and tunables in a single, auditable location (12-factor app style).
"""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

# Load .env before anything else reads the environment.
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _get_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _get_int(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None or value.strip() == "":
        return default
    try:
        return int(value)
    except ValueError:
        return default


def _get_float(name: str, default: float) -> float:
    value = os.getenv(name)
    if value is None or value.strip() == "":
        return default
    try:
        return float(value)
    except ValueError:
        return default


@dataclass(frozen=True)
class Config:
    """Immutable application configuration, sourced from environment variables."""

    # --- OpenAI ---
    OPENAI_API_KEY: str = field(default_factory=lambda: os.getenv("OPENAI_API_KEY", ""))
    OPENAI_MODEL: str = field(default_factory=lambda: os.getenv("OPENAI_MODEL", "gpt-4.1-mini"))
    OPENAI_TEMPERATURE: float = field(default_factory=lambda: _get_float("OPENAI_TEMPERATURE", 0.7))
    OPENAI_MAX_OUTPUT_TOKENS: int = field(
        default_factory=lambda: _get_int("OPENAI_MAX_OUTPUT_TOKENS", 2048)
    )
    SYSTEM_PROMPT: str = field(
        default_factory=lambda: os.getenv(
            "SYSTEM_PROMPT",
            "You are a helpful, knowledgeable, and friendly AI assistant. "
            "Format your answers in Markdown. Use fenced code blocks with "
            "language hints for any code.",
        )
    )
    MAX_HISTORY_MESSAGES: int = field(default_factory=lambda: _get_int("MAX_HISTORY_MESSAGES", 20))

    # --- Flask ---
    FLASK_ENV: str = field(default_factory=lambda: os.getenv("FLASK_ENV", "production"))
    DEBUG: bool = field(default_factory=lambda: _get_bool("FLASK_DEBUG", False))
    HOST: str = field(default_factory=lambda: os.getenv("FLASK_HOST", "0.0.0.0"))
    PORT: int = field(default_factory=lambda: _get_int("FLASK_PORT", 5000))
    SECRET_KEY: str = field(
        default_factory=lambda: os.getenv("FLASK_SECRET_KEY") or secrets.token_hex(32)
    )

    # --- Persistence ---
    CONVERSATIONS_DB_PATH: Path = field(
        default_factory=lambda: BASE_DIR / os.getenv("CONVERSATIONS_DB_PATH", "data/conversations.json")
    )

    # --- Logging ---
    LOG_LEVEL: str = field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO"))
    LOG_FILE: Path = field(default_factory=lambda: BASE_DIR / os.getenv("LOG_FILE", "logs/app.log"))

    def validate(self) -> list[str]:
        """Return a list of human-readable configuration problems (empty if healthy)."""
        problems: list[str] = []
        if not self.OPENAI_API_KEY or self.OPENAI_API_KEY == "sk-your-api-key-here":
            problems.append(
                "OPENAI_API_KEY is not set. Copy .env.example to .env and add your key."
            )
        if not (0.0 <= self.OPENAI_TEMPERATURE <= 2.0):
            problems.append("OPENAI_TEMPERATURE must be between 0.0 and 2.0.")
        if self.OPENAI_MAX_OUTPUT_TOKENS <= 0:
            problems.append("OPENAI_MAX_OUTPUT_TOKENS must be a positive integer.")
        return problems


config = Config()

# Ensure runtime directories exist.
config.CONVERSATIONS_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
config.LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
