"""SQLite persistence for user-defined cloud application architectures.

Stored in a dedicated SQLite database (default ``backend/data/architectures.sqlite``),
independent of ``dependency.sqlite`` so re-uploading Excels and re-running Step 1
ingest never wipes saved cloud architectures or their ``application_id`` links.
"""

from __future__ import annotations

import os
import re
import sqlite3
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel

from app.estimator.models.spec import ArchitectureSpec, Environment, Region

# backend/app/estimator/app_store.py -> backend/
_BACKEND_DIR = Path(__file__).resolve().parents[2]
_DEFAULT_DB_PATH = _BACKEND_DIR / "data" / "architectures.sqlite"

_SLUG_RE = re.compile(r"[^a-z0-9]+")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS cloud_architectures (
    id              TEXT PRIMARY KEY,
    application_id  TEXT UNIQUE,
    name            TEXT NOT NULL,
    description     TEXT,
    region          TEXT NOT NULL,
    environment     TEXT NOT NULL,
    component_count INTEGER NOT NULL,
    spec_json       TEXT NOT NULL,
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_cloud_arch_app_id
    ON cloud_architectures(application_id);
"""


class DuplicateApplicationLinkError(ValueError):
    """Raised when an application_id is already linked to another saved architecture."""


class SavedApplicationSummary(BaseModel):
    id: str
    application_id: str | None = None
    name: str
    description: str | None = None
    region: Region
    environment: Environment
    component_count: int
    created_at: str
    updated_at: str


class SavedApplication(SavedApplicationSummary):
    spec: ArchitectureSpec


class SaveApplicationRequest(BaseModel):
    spec: ArchitectureSpec
    application_id: str | None = None


class UpsertByAppRequest(BaseModel):
    spec: ArchitectureSpec


def get_architectures_db_path() -> Path:
    """SQLite path for saved cloud architectures. Reads ESTIMATOR_DB_PATH at call time."""
    override = os.environ.get("ESTIMATOR_DB_PATH")
    return Path(override).expanduser() if override else _DEFAULT_DB_PATH


def _utc_now_iso() -> str:
    return datetime.now(tz=UTC).isoformat()


def _normalize_app_id(application_id: str | None) -> str | None:
    if application_id is None:
        return None
    cleaned = application_id.strip()
    return cleaned or None


def _slugify(name: str) -> str:
    slug = _SLUG_RE.sub("-", name.strip().lower()).strip("-")
    if not slug:
        return f"app-{uuid.uuid4().hex[:8]}"
    return slug[:64].rstrip("-") or f"app-{uuid.uuid4().hex[:8]}"


def _row_to_summary(row: sqlite3.Row) -> SavedApplicationSummary:
    return SavedApplicationSummary(
        id=row["id"],
        application_id=row["application_id"],
        name=row["name"],
        description=row["description"],
        region=row["region"],
        environment=row["environment"],
        component_count=int(row["component_count"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _row_to_saved(row: sqlite3.Row) -> SavedApplication:
    spec = ArchitectureSpec.model_validate_json(row["spec_json"])
    return SavedApplication(
        id=row["id"],
        application_id=row["application_id"],
        name=row["name"],
        description=row["description"],
        region=row["region"],
        environment=row["environment"],
        component_count=int(row["component_count"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        spec=spec,
    )


class ArchitectureStore:
    def __init__(self, db_path: str | Path | None = None) -> None:
        self.db_path = Path(db_path) if db_path is not None else get_architectures_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(_SCHEMA)

    def _allocate_id(self, conn: sqlite3.Connection, base_name: str) -> str:
        base = _slugify(base_name)
        candidate = base
        suffix = 2
        while conn.execute(
            "SELECT 1 FROM cloud_architectures WHERE id = ?", (candidate,)
        ).fetchone():
            candidate = f"{base}-{suffix}"
            suffix += 1
        return candidate

    def list_all(self, application_id: str | None = None) -> list[SavedApplicationSummary]:
        norm_app_id = _normalize_app_id(application_id)
        with self._connect() as conn:
            if norm_app_id is not None:
                rows = conn.execute(
                    """
                    SELECT id, application_id, name, description, region, environment,
                           component_count, created_at, updated_at
                    FROM cloud_architectures
                    WHERE application_id = ?
                    ORDER BY updated_at DESC, name ASC
                    """,
                    (norm_app_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT id, application_id, name, description, region, environment,
                           component_count, created_at, updated_at
                    FROM cloud_architectures
                    ORDER BY updated_at DESC, name ASC
                    """
                ).fetchall()
        return [_row_to_summary(row) for row in rows]

    def get(self, record_id: str) -> SavedApplication | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM cloud_architectures WHERE id = ?", (record_id,)
            ).fetchone()
        return _row_to_saved(row) if row is not None else None

    def get_by_application_id(self, application_id: str) -> SavedApplication | None:
        norm_app_id = _normalize_app_id(application_id)
        if norm_app_id is None:
            return None
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM cloud_architectures WHERE application_id = ?",
                (norm_app_id,),
            ).fetchone()
        return _row_to_saved(row) if row is not None else None

    def create(
        self,
        spec: ArchitectureSpec,
        application_id: str | None = None,
    ) -> SavedApplication:
        norm_app_id = _normalize_app_id(application_id)
        now = _utc_now_iso()
        spec_json = spec.model_dump_json(by_alias=True)
        with self._connect() as conn:
            record_id = self._allocate_id(conn, spec.name)
            try:
                conn.execute(
                    """
                    INSERT INTO cloud_architectures (
                        id, application_id, name, description, region, environment,
                        component_count, spec_json, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        record_id,
                        norm_app_id,
                        spec.name,
                        spec.description,
                        spec.region,
                        spec.environment,
                        len(spec.components),
                        spec_json,
                        now,
                        now,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                raise DuplicateApplicationLinkError(
                    f"Application ID '{norm_app_id}' is already linked to another saved architecture."
                ) from exc
            row = conn.execute(
                "SELECT * FROM cloud_architectures WHERE id = ?", (record_id,)
            ).fetchone()
        assert row is not None
        return _row_to_saved(row)

    def update(
        self,
        record_id: str,
        spec: ArchitectureSpec,
        application_id: str | None = None,
    ) -> SavedApplication | None:
        norm_app_id = _normalize_app_id(application_id)
        now = _utc_now_iso()
        spec_json = spec.model_dump_json(by_alias=True)
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT id FROM cloud_architectures WHERE id = ?", (record_id,)
            ).fetchone()
            if existing is None:
                return None
            try:
                conn.execute(
                    """
                    UPDATE cloud_architectures
                    SET application_id = ?,
                        name = ?,
                        description = ?,
                        region = ?,
                        environment = ?,
                        component_count = ?,
                        spec_json = ?,
                        updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        norm_app_id,
                        spec.name,
                        spec.description,
                        spec.region,
                        spec.environment,
                        len(spec.components),
                        spec_json,
                        now,
                        record_id,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                raise DuplicateApplicationLinkError(
                    f"Application ID '{norm_app_id}' is already linked to another saved architecture."
                ) from exc
            row = conn.execute(
                "SELECT * FROM cloud_architectures WHERE id = ?", (record_id,)
            ).fetchone()
        return _row_to_saved(row) if row is not None else None

    def upsert_by_application_id(
        self,
        application_id: str,
        spec: ArchitectureSpec,
    ) -> SavedApplication:
        norm_app_id = _normalize_app_id(application_id)
        if norm_app_id is None:
            raise ValueError("application_id must be a non-empty string")
        existing = self.get_by_application_id(norm_app_id)
        if existing is not None:
            updated = self.update(existing.id, spec, application_id=norm_app_id)
            assert updated is not None
            return updated
        return self.create(spec, application_id=norm_app_id)

    def delete(self, record_id: str) -> bool:
        with self._connect() as conn:
            cursor = conn.execute(
                "DELETE FROM cloud_architectures WHERE id = ?", (record_id,)
            )
            return cursor.rowcount > 0

