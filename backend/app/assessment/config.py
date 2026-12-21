"""Configuration and runtime settings for the Assessment (AMIP) module."""

from __future__ import annotations

import json
import os
import secrets
from pathlib import Path

from cryptography.fernet import Fernet

# backend/app/assessment/config.py -> backend/
_BACKEND_DIR = Path(__file__).resolve().parents[2]
_DEFAULT_DB_PATH = _BACKEND_DIR / "data" / "assessment.sqlite"
_DEFAULT_UPLOADS_DIR = _BACKEND_DIR / "data" / "assessment_uploads"
_DEFAULT_SECRETS_FILE = _BACKEND_DIR / "data" / ".assessment_secrets.json"

APP_STATUSES = [
    "Draft",
    "Data Collection",
    "Processing",
    "Needs Information",
    "Ready for Assessment",
    "Assessment In Progress",
    "Assessment Completed",
    "Architect Review Required",
    "Reviewed",
    "Superseded",
]
DISPOSITIONS = [
    "Retain",
    "Retire",
    "Rehost",
    "Replatform",
    "Refactor",
    "Rearchitect",
    "NEEDS_INFORMATION",
]
SOURCE_TYPES = [
    "user_provided",
    "inventory_discovered",
    "extracted",
    "ai_inferred",
    "architect_validated",
]


def get_assessment_db_path() -> Path:
    """SQLite path for assessment data. Reads ASSESSMENT_DB_PATH at call time."""
    override = os.environ.get("ASSESSMENT_DB_PATH")
    return Path(override).expanduser() if override else _DEFAULT_DB_PATH


def get_uploads_dir() -> Path:
    """Directory for uploaded document blobs. Reads ASSESSMENT_UPLOADS_DIR at call time."""
    override = os.environ.get("ASSESSMENT_UPLOADS_DIR")
    if override:
        return Path(override).expanduser()
    db_override = os.environ.get("ASSESSMENT_DB_PATH")
    if db_override:
        return Path(db_override).expanduser().parent / "assessment_uploads"
    return _DEFAULT_UPLOADS_DIR


def is_auth_required() -> bool:
    """Whether Assessment endpoints require a Bearer JWT token (default: False for local use)."""
    raw = os.environ.get("ASSESSMENT_AUTH_REQUIRED", "false").strip().lower()
    return raw in {"1", "true", "yes", "on"}


def _load_or_create_local_secrets() -> dict[str, str]:
    path = _DEFAULT_SECRETS_FILE
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("jwt_secret") and data.get("fernet_key"):
                return data
        except (OSError, ValueError):
            data = {}
    data = {
        "jwt_secret": secrets.token_urlsafe(48),
        "fernet_key": Fernet.generate_key().decode("ascii"),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return data


def get_jwt_secret() -> str:
    env_val = os.environ.get("JWT_SECRET")
    if env_val:
        return env_val
    return _load_or_create_local_secrets()["jwt_secret"]


def get_fernet_key() -> bytes:
    env_val = os.environ.get("SECRETS_ENCRYPTION_KEY")
    if env_val:
        return env_val.encode("utf-8")
    return _load_or_create_local_secrets()["fernet_key"].encode("ascii")


def get_max_upload_mb() -> int:
    return int(os.environ.get("MAX_UPLOAD_MB", "25"))


def get_admin_credentials() -> tuple[str, str]:
    return (
        os.environ.get("ADMIN_EMAIL", "admin@admin.com"),
        os.environ.get("ADMIN_PASSWORD", "P@ssW@rd!"),
    )


def get_site_user_credentials() -> tuple[str, str]:
    return (
        os.environ.get("SITE_USER_EMAIL", "users@users.com"),
        os.environ.get("SITE_USER_PASSWORD", "P@ssW@rd!"),
    )


def get_demo_user_password() -> str:
    return os.environ.get("DEMO_USER_PASSWORD", "AmipDemo#2026")
