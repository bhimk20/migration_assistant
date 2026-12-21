"""SQLite document store and local blob storage for the Assessment (AMIP) module.

Replaces MongoDB + GridFS with a single self-contained SQLite file
(default ``backend/data/assessment.sqlite``) and a local uploads directory
(default ``backend/data/assessment_uploads/``).
"""

from __future__ import annotations

import copy
import json
import logging
import re
import sqlite3
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from cryptography.fernet import Fernet

from app.assessment.config import get_assessment_db_path, get_fernet_key, get_uploads_dir

logger = logging.getLogger("migration_assistant.assessment")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS assessment_docs (
    collection TEXT NOT NULL,
    doc_id     TEXT NOT NULL,
    data_json  TEXT NOT NULL,
    PRIMARY KEY (collection, doc_id)
);

CREATE INDEX IF NOT EXISTS ix_assessment_docs_collection
    ON assessment_docs(collection);
CREATE INDEX IF NOT EXISTS ix_assessment_docs_program
    ON assessment_docs(collection, json_extract(data_json, '$.program_id'));
CREATE INDEX IF NOT EXISTS ix_assessment_docs_app
    ON assessment_docs(collection, json_extract(data_json, '$.app_id'));
CREATE INDEX IF NOT EXISTS ix_assessment_docs_run
    ON assessment_docs(collection, json_extract(data_json, '$.run_id'));
CREATE INDEX IF NOT EXISTS ix_assessment_docs_email
    ON assessment_docs(collection, json_extract(data_json, '$.email'));
"""


def now() -> str:
    return datetime.now(tz=UTC).isoformat()


def new_id(prefix: str = "") -> str:
    return f"{prefix}{uuid.uuid4().hex[:12]}"


def strip(doc: dict[str, Any] | None) -> dict[str, Any] | None:
    if doc is None:
        return None
    out = dict(doc)
    out.pop("_id", None)
    return out


def encrypt(value: str) -> str:
    return Fernet(get_fernet_key()).encrypt(value.encode("utf-8")).decode("utf-8")


def decrypt(token: str) -> str:
    return Fernet(get_fernet_key()).decrypt(token.encode("utf-8")).decode("utf-8")


def _get_nested(doc: dict[str, Any], dotted_key: str) -> Any:
    cur: Any = doc
    for part in dotted_key.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return None
    return cur


def _set_nested(doc: dict[str, Any], dotted_key: str, value: Any) -> None:
    parts = dotted_key.split(".")
    cur = doc
    for part in parts[:-1]:
        nxt = cur.get(part)
        if not isinstance(nxt, dict):
            nxt = {}
            cur[part] = nxt
        cur = nxt
    cur[parts[-1]] = value


def _match_condition(actual: Any, cond: Any) -> bool:
    if isinstance(cond, dict) and any(k.startswith("$") for k in cond):
        for op, expected in cond.items():
            if op == "$in":
                if isinstance(actual, list):
                    if not any(item in expected for item in actual):
                        return False
                elif actual not in expected:
                    return False
            elif op == "$ne":
                if actual == expected:
                    return False
            elif op == "$regex":
                flags = re.IGNORECASE if "i" in str(cond.get("$options", "")) else 0
                if actual is None or not re.search(str(expected), str(actual), flags):
                    return False
            elif op == "$options":
                continue
            elif op == "$exists":
                exists = actual is not None
                if bool(expected) != exists:
                    return False
            elif op == "$gte":
                if actual is None or actual < expected:
                    return False
            elif op == "$lte":
                if actual is None or actual > expected:
                    return False
            else:
                raise ValueError(f"Unsupported query operator: {op}")
        return True
    if isinstance(actual, list) and not isinstance(cond, list):
        return cond in actual
    return actual == cond


def _matches(doc: dict[str, Any], query: dict[str, Any] | None) -> bool:
    if not query:
        return True
    for key, cond in query.items():
        if key == "$or":
            if not any(_matches(doc, sub) for sub in cond):
                return False
        else:
            actual = _get_nested(doc, key) if "." in key else doc.get(key)
            if not _match_condition(actual, cond):
                return False
    return True


_MISSING = object()


def _get_nested_or_missing(doc: dict[str, Any], dotted_key: str) -> Any:
    cur: Any = doc
    for part in dotted_key.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return _MISSING
    return cur


def _delete_nested(doc: dict[str, Any], dotted_key: str) -> None:
    parts = dotted_key.split(".")
    cur: Any = doc
    for part in parts[:-1]:
        if not isinstance(cur, dict) or part not in cur:
            return
        cur = cur[part]
    if isinstance(cur, dict):
        cur.pop(parts[-1], None)


def _apply_projection(
    doc: dict[str, Any], projection: dict[str, Any] | None
) -> dict[str, Any]:
    out = copy.deepcopy(doc)
    out.pop("_id", None)
    if not projection:
        return out
    excludes = {k for k, v in projection.items() if not v}
    includes = {k for k, v in projection.items() if v}
    if includes:
        projected: dict[str, Any] = {}
        for k in includes:
            if "." in k:
                val = _get_nested_or_missing(out, k)
                if val is not _MISSING:
                    _set_nested(projected, k, val)
            elif k in out:
                projected[k] = out[k]
        return projected
    for k in excludes:
        if "." in k:
            _delete_nested(out, k)
        else:
            out.pop(k, None)
    return out


def _apply_update(doc: dict[str, Any], update: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(doc)
    if "$set" in update:
        for k, v in update["$set"].items():
            if "." in k:
                _set_nested(out, k, copy.deepcopy(v))
            else:
                out[k] = copy.deepcopy(v)
    if "$push" in update:
        for k, spec in update["$push"].items():
            arr = out.get(k)
            if not isinstance(arr, list):
                arr = []
            if isinstance(spec, dict) and "$each" in spec:
                arr.extend(copy.deepcopy(spec["$each"]))
                if "$slice" in spec:
                    sl = int(spec["$slice"])
                    arr = arr[sl:] if sl < 0 else arr[:sl]
            else:
                arr.append(copy.deepcopy(spec))
            out[k] = arr
    if "$addToSet" in update:
        for k, val in update["$addToSet"].items():
            arr = out.get(k)
            if not isinstance(arr, list):
                arr = []
            if val not in arr:
                arr.append(copy.deepcopy(val))
            out[k] = arr
    return out


class UpdateResult:
    def __init__(self, matched_count: int, modified_count: int) -> None:
        self.matched_count = matched_count
        self.modified_count = modified_count


class DeleteResult:
    def __init__(self, deleted_count: int) -> None:
        self.deleted_count = deleted_count


class Cursor:
    def __init__(
        self,
        collection: Collection,
        query: dict[str, Any] | None,
        projection: dict[str, Any] | None = None,
    ) -> None:
        self._collection = collection
        self._query = query or {}
        self._projection = projection
        self._sort_spec: list[tuple[str, int]] = []
        self._limit_val: int | None = None

    def sort(self, key_or_list: str | list[tuple[str, int]], direction: int = 1) -> Cursor:
        if isinstance(key_or_list, str):
            self._sort_spec.append((key_or_list, direction))
        else:
            self._sort_spec.extend(key_or_list)
        return self

    def limit(self, n: int) -> Cursor:
        self._limit_val = n
        return self

    def _execute(self) -> list[dict[str, Any]]:
        docs = self._collection._load_matching(self._query)
        for field, direction in reversed(self._sort_spec):
            docs.sort(
                key=lambda d: (
                    _get_nested(d, field) is None,
                    str(_get_nested(d, field) or "")
                    if not isinstance(_get_nested(d, field), (int, float))
                    else _get_nested(d, field),
                ),
                reverse=(direction < 0),
            )
        if self._limit_val is not None:
            docs = docs[: self._limit_val]
        return [_apply_projection(d, self._projection) for d in docs]

    async def to_list(self, length: int | None = None) -> list[dict[str, Any]]:
        docs = self._execute()
        if length is not None:
            return docs[:length]
        return docs

    def __aiter__(self):
        self._iter_items = iter(self._execute())
        return self

    async def __anext__(self) -> dict[str, Any]:
        try:
            return next(self._iter_items)
        except StopIteration as exc:
            raise StopAsyncIteration from exc


class Collection:
    def __init__(self, store: AssessmentStore, name: str) -> None:
        self._store = store
        self._name = name

    def _load_all_rows(self, conn: sqlite3.Connection) -> list[tuple[str, dict[str, Any]]]:
        rows = conn.execute(
            "SELECT doc_id, data_json FROM assessment_docs WHERE collection = ?",
            (self._name,),
        ).fetchall()
        return [(row["doc_id"], json.loads(row["data_json"])) for row in rows]

    def _load_matching(self, query: dict[str, Any]) -> list[dict[str, Any]]:
        with self._store._connect() as conn:
            # Fast-path lookup by exact id
            if (
                len(query) == 1
                and "id" in query
                and isinstance(query["id"], str)
            ):
                row = conn.execute(
                    "SELECT data_json FROM assessment_docs WHERE collection = ? AND doc_id = ?",
                    (self._name, query["id"]),
                ).fetchone()
                if row is None:
                    return []
                return [json.loads(row["data_json"])]
            return [doc for _, doc in self._load_all_rows(conn) if _matches(doc, query)]

    def find(
        self,
        query: dict[str, Any] | None = None,
        projection: dict[str, Any] | None = None,
    ) -> Cursor:
        return Cursor(self, query, projection)

    async def find_one(
        self,
        query: dict[str, Any] | None = None,
        projection: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        docs = self._load_matching(query or {})
        if not docs:
            return None
        return _apply_projection(docs[0], projection)

    async def insert_one(self, doc: dict[str, Any]) -> None:
        payload = copy.deepcopy(doc)
        payload.pop("_id", None)
        doc_id = str(payload.get("id") or new_id("doc_"))
        payload.setdefault("id", doc_id)
        with self._store._connect() as conn:
            conn.execute(
                "INSERT INTO assessment_docs (collection, doc_id, data_json) VALUES (?, ?, ?)",
                (self._name, doc_id, json.dumps(payload, default=str)),
            )

    async def insert_many(self, docs: list[dict[str, Any]]) -> None:
        with self._store._connect() as conn:
            for doc in docs:
                payload = copy.deepcopy(doc)
                payload.pop("_id", None)
                doc_id = str(payload.get("id") or new_id("doc_"))
                payload.setdefault("id", doc_id)
                conn.execute(
                    "INSERT INTO assessment_docs (collection, doc_id, data_json) VALUES (?, ?, ?)",
                    (self._name, doc_id, json.dumps(payload, default=str)),
                )

    async def update_one(
        self,
        query: dict[str, Any],
        update: dict[str, Any],
        upsert: bool = False,
    ) -> UpdateResult:
        with self._store._connect() as conn:
            for doc_id, doc in self._load_all_rows(conn):
                if _matches(doc, query):
                    updated = _apply_update(doc, update)
                    new_doc_id = str(updated.get("id") or doc_id)
                    if new_doc_id != doc_id:
                        conn.execute(
                            "DELETE FROM assessment_docs WHERE collection = ? AND doc_id = ?",
                            (self._name, doc_id),
                        )
                        conn.execute(
                            "INSERT INTO assessment_docs (collection, doc_id, data_json) "
                            "VALUES (?, ?, ?)",
                            (self._name, new_doc_id, json.dumps(updated, default=str)),
                        )
                    else:
                        conn.execute(
                            "UPDATE assessment_docs SET data_json = ? "
                            "WHERE collection = ? AND doc_id = ?",
                            (json.dumps(updated, default=str), self._name, doc_id),
                        )
                    return UpdateResult(1, 1)
            if upsert:
                base = {
                    k: v
                    for k, v in query.items()
                    if not k.startswith("$") and not isinstance(v, dict)
                }
                created = _apply_update(base, update)
                doc_id = str(created.get("id") or new_id("doc_"))
                created.setdefault("id", doc_id)
                conn.execute(
                    "INSERT INTO assessment_docs (collection, doc_id, data_json) VALUES (?, ?, ?)",
                    (self._name, doc_id, json.dumps(created, default=str)),
                )
                return UpdateResult(0, 1)
        return UpdateResult(0, 0)

    async def update_many(
        self,
        query: dict[str, Any],
        update: dict[str, Any],
    ) -> UpdateResult:
        matched = 0
        with self._store._connect() as conn:
            for doc_id, doc in self._load_all_rows(conn):
                if _matches(doc, query):
                    matched += 1
                    updated = _apply_update(doc, update)
                    conn.execute(
                        "UPDATE assessment_docs SET data_json = ? "
                        "WHERE collection = ? AND doc_id = ?",
                        (json.dumps(updated, default=str), self._name, doc_id),
                    )
        return UpdateResult(matched, matched)

    async def delete_one(self, query: dict[str, Any]) -> DeleteResult:
        with self._store._connect() as conn:
            for doc_id, doc in self._load_all_rows(conn):
                if _matches(doc, query):
                    conn.execute(
                        "DELETE FROM assessment_docs WHERE collection = ? AND doc_id = ?",
                        (self._name, doc_id),
                    )
                    return DeleteResult(1)
        return DeleteResult(0)

    async def count_documents(self, query: dict[str, Any] | None = None) -> int:
        return len(self._load_matching(query or {}))


class AssessmentStore:
    """SQLite-backed document store supporting attribute and subscript collection access."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        self._explicit_path = Path(db_path) if db_path is not None else None
        self._initialized_paths: set[Path] = set()

    @property
    def db_path(self) -> Path:
        return self._explicit_path if self._explicit_path is not None else get_assessment_db_path()

    def _ensure_initialized(self, path: Path) -> None:
        if path in self._initialized_paths and path.exists():
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(path)
        try:
            conn.executescript(_SCHEMA)
            conn.commit()
        finally:
            conn.close()
        self._initialized_paths.add(path)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        path = self.db_path
        self._ensure_initialized(path)
        conn = sqlite3.connect(path)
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
        self._ensure_initialized(self.db_path)

    def __getitem__(self, name: str) -> Collection:
        return Collection(self, name)

    def __getattr__(self, name: str) -> Collection:
        if name.startswith("_"):
            raise AttributeError(name)
        return Collection(self, name)


class LocalBlobStore:
    """Local filesystem replacement for GridFS document binary storage."""

    def _dir(self) -> Path:
        path = get_uploads_dir()
        path.mkdir(parents=True, exist_ok=True)
        return path

    async def upload_from_stream(
        self,
        filename: str,
        data: bytes,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        blob_id = new_id("blob_")
        target = self._dir() / blob_id
        target.write_bytes(data)
        return blob_id

    async def read_bytes(self, blob_id: str) -> bytes:
        target = self._dir() / blob_id
        if not target.exists():
            raise FileNotFoundError(f"Blob '{blob_id}' not found")
        return target.read_bytes()


db = AssessmentStore()
fs = LocalBlobStore()


async def audit(
    user: dict[str, Any] | None,
    action: str,
    entity_type: str,
    entity_id: str | None = None,
    program_id: str | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    await db.audit_logs.insert_one(
        {
            "id": new_id("aud_"),
            "at": now(),
            "user_id": user["id"] if user else "system",
            "user_email": user["email"] if user else "system",
            "action": action,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "program_id": program_id,
            "details": details or {},
        }
    )
