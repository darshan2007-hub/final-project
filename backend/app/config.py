"""Environment configuration, database URL normalization, and secret redaction."""

from __future__ import annotations

import logging
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Literal, Optional
from urllib.parse import parse_qsl, quote, unquote, urlencode

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

BACKEND_DIR = Path(__file__).resolve().parent.parent
BACKEND_ROOT = BACKEND_DIR
DEFAULT_ENV_FILE = BACKEND_DIR / ".env"

_PG_FULL_URL_RE = re.compile(
    r"^([a-zA-Z][a-zA-Z0-9+.-]*://)([^:@/\s]+):(.*)@([A-Za-z0-9._-]+(?::\d+)?)(/.*)?$"
)
_URL_CREDENTIALS_RE = re.compile(r"([a-zA-Z][a-zA-Z0-9+.-]*://[^:/@\s]+:)(.+?)(@[A-Za-z0-9._-]+)")


def _extract_raw_password(url: str) -> str:
    """Safely extract raw password even if it contains '@', '/', ':', '<', '>', or '?'."""
    match = _PG_FULL_URL_RE.match((url or "").strip())
    if match:
        return match.group(3)
    return ""


def normalize_database_url(url: str, *, ensure_ssl: bool = True) -> str:
    """Rewrite postgresql:// or postgres:// to postgresql+psycopg:// and ensure sslmode=require."""
    raw = (url or "").strip()
    if not raw:
        return raw

    if raw.startswith("postgresql://"):
        raw = "postgresql+psycopg://" + raw[len("postgresql://") :]
    elif raw.startswith("postgres://"):
        raw = "postgresql+psycopg://" + raw[len("postgres://") :]

    if not raw.startswith("postgresql"):
        return raw

    match = _PG_FULL_URL_RE.match(raw)
    if not match:
        return raw

    prefix, username, raw_password, host_port, tail = match.groups()
    tail = tail or ""
    # Always percent-encode raw password safely so SQLAlchemy & psycopg3 parse special characters cleanly
    encoded_password = quote(unquote(raw_password), safe="")

    if "?" in tail:
        path_only, query_part = tail.split("?", 1)
    else:
        path_only, query_part = tail, ""

    if "#" in query_part:
        query_part, _frag = query_part.split("#", 1)

    if ensure_ssl:
        query_pairs = parse_qsl(query_part, keep_blank_values=True) if query_part else []
        if not any(k.lower() == "sslmode" for k, _ in query_pairs):
            query_pairs.append(("sslmode", "require"))
        query_part = urlencode(query_pairs)

    rebuilt = f"{prefix}{username}:{encoded_password}@{host_port}{path_only}"
    if query_part:
        rebuilt += f"?{query_part}"
    return rebuilt


def redact_database_url(url: Optional[str]) -> str:
    """Return a URL string with any embedded password replaced by '***'."""
    if not url:
        return ""
    masked = _URL_CREDENTIALS_RE.sub(r"\1***\3", url)
    pwd = _extract_raw_password(url)
    if pwd:
        masked = masked.replace(pwd, "***")
    return masked


def sanitize_db_error(exc: Exception, database_url: Optional[str] = None) -> str:
    """Redact credentials and raw passwords from SQLAlchemy/DB exception messages."""
    text = redact_database_url(str(exc))
    if database_url:
        pwd = _extract_raw_password(database_url)
        candidates = {pwd, unquote(pwd), quote(unquote(pwd), safe="")} if pwd else set()
        for secret_candidate in candidates:
            if secret_candidate:
                text = text.replace(secret_candidate, "***")
    return text


class AppSettings(BaseSettings):
    """Application settings loaded from environment variables and backend/.env."""

    model_config = SettingsConfigDict(
        env_file=str(DEFAULT_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    APP_ENV: str = Field(default="development")
    LOG_LEVEL: str = Field(default="INFO")
    DATA_BACKEND: Literal["json", "sqlite", "postgresql"] = Field(default="json")
    DATA_DIR: str = Field(default=str(BACKEND_DIR / "data"))
    STATE_DIR: Optional[str] = Field(default=None)
    DATABASE_URL: Optional[str] = Field(default=None)
    USER_AUTH_SECRET: Optional[str] = Field(default=None)
    ENFORCE_TASK_PREREQUISITES: bool = Field(default=True)
    TASK_LINK_SECRET: Optional[str] = Field(default=None)
    TASK_LINK_TTL_HOURS: int = Field(default=72)
    TASK_LINK_RATE_LIMIT_PER_MIN: int = Field(default=30)
    WHATSAPP_ADAPTER_MODE: Literal["simulated", "sandbox"] = Field(default="simulated")
    PARTNER_API_SECRET: Optional[str] = Field(default=None)
    PARTNER_API_KEY_VERSION: int = Field(default=1)

    @property
    def normalized_database_url(self) -> Optional[str]:
        if not self.DATABASE_URL:
            return None
        return normalize_database_url(self.DATABASE_URL)


@lru_cache(maxsize=1)
def get_settings() -> AppSettings:
    """Return cached Pydantic settings instance (reads env + backend/.env)."""
    return AppSettings()


def create_postgres_engine(database_url: str, *, logger: Optional[logging.Logger] = None) -> Engine:
    """Build a pooled SQLAlchemy psycopg3 engine with SSL enforcement and safe error logging."""
    normalized = normalize_database_url(database_url, ensure_ssl=True)
    match = _PG_FULL_URL_RE.match(normalized)
    host_port = match.group(4) if match else ""
    tail = (match.group(5) or "") if match else ""
    query_part = tail.split("?", 1)[1] if "?" in tail else ""
    port_match = re.search(r":(\d+)$", host_port)
    port_num = int(port_match.group(1)) if port_match else None

    connect_args: Dict[str, Any] = {}
    # Supavisor transaction pooler (port 6543 / pgbouncer) disables server prepared statements cleanly
    if port_num == 6543 or "pgbouncer" in query_part.lower():
        connect_args["prepare_threshold"] = None

    try:
        return create_engine(
            normalized,
            pool_pre_ping=True,
            pool_recycle=300,
            pool_size=5,
            max_overflow=5,
            connect_args=connect_args,
        )
    except Exception as exc:
        safe_msg = sanitize_db_error(exc, database_url)
        if logger is not None:
            logger.error("Database engine creation failed for %s: %s", redact_database_url(normalized), safe_msg)
        raise RuntimeError(f"Failed to initialize PostgreSQL engine: {safe_msg}") from None


create_configured_engine = create_postgres_engine


def load_database_settings() -> AppSettings:
    """Return uncached AppSettings instance for database config tests and CLI."""
    return AppSettings()


def redact_database_secrets(text: Any, database_url: Optional[str] = None) -> str:
    """Redact credentials and raw passwords from arbitrary error text or exceptions."""
    return sanitize_db_error(text if isinstance(text, Exception) else Exception(str(text)), database_url)
