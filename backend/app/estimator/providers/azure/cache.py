"""JSON file cache for Azure Retail Prices query results.

Entry file: <directory>/<sha256(odata_filter)>.json with the content
    {"filter": "<odata filter>", "fetched_at": "2026-12-05T12:00:00Z", "items": [...]}

Three deliberately separate lookups:
- get_fresh: entry newer than the TTL. Checked before any live call.
- get_stale: entry of any age. Fallback when live calls fail.
- get_snapshot: bundled read-only snapshot (app/estimator/providers/azure/snapshot/), any age.

A missing, unreadable or malformed file is a miss, never an error.
"""

import hashlib
import json
import os
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[4]
DEFAULT_DIR = PROJECT_ROOT / ".cache" / "azure"
SNAPSHOT_DIR = Path(__file__).resolve().parent / "snapshot"
DEFAULT_TTL = timedelta(hours=24)
TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


@dataclass(frozen=True)
class CacheEntry:
    items: list[dict]
    fetched: datetime  # timezone-aware, UTC

    @property
    def fetched_at(self) -> str:
        return self.fetched.strftime(TIME_FORMAT)


class PriceCache:
    def __init__(
        self,
        directory: Path | None = None,
        *,
        ttl: timedelta = DEFAULT_TTL,
        snapshot_dir: Path | None = None,
        clock: Callable[[], datetime] | None = None,
    ):
        self.directory = Path(directory) if directory is not None else DEFAULT_DIR
        self.snapshot_dir = Path(snapshot_dir) if snapshot_dir is not None else SNAPSHOT_DIR
        self.ttl = ttl
        self._clock = clock or (lambda: datetime.now(UTC))

    @staticmethod
    def key(odata_filter: str) -> str:
        return hashlib.sha256(odata_filter.encode("utf-8")).hexdigest()

    def get_fresh(self, odata_filter: str) -> CacheEntry | None:
        entry = self._read(self.directory, odata_filter)
        if entry is not None and self._clock() - entry.fetched < self.ttl:
            return entry
        return None

    def get_stale(self, odata_filter: str) -> CacheEntry | None:
        return self._read(self.directory, odata_filter)

    def get_snapshot(self, odata_filter: str) -> CacheEntry | None:
        return self._read(self.snapshot_dir, odata_filter)

    def put(self, odata_filter: str, items: list[dict]) -> str:
        """Write a complete result. Returns the fetched_at stamp.

        Write failures are ignored: the caller still has the live data. The file
        is written via a temp file and os.replace, so readers never see a partial file.
        """
        fetched_at = self._clock().astimezone(UTC).strftime(TIME_FORMAT)
        payload = {"filter": odata_filter, "fetched_at": fetched_at, "items": items}
        tmp_name = None
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            fd, tmp_name = tempfile.mkstemp(dir=self.directory, suffix=".tmp")
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(payload, handle)
            os.replace(tmp_name, self._path(self.directory, odata_filter))
        except OSError:
            if tmp_name is not None:
                Path(tmp_name).unlink(missing_ok=True)
        return fetched_at

    def _path(self, directory: Path, odata_filter: str) -> Path:
        return directory / f"{self.key(odata_filter)}.json"

    def _read(self, directory: Path, odata_filter: str) -> CacheEntry | None:
        try:
            raw = json.loads(self._path(directory, odata_filter).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None  # missing, unreadable, or not valid JSON (ValueError covers decode errors)
        if not isinstance(raw, dict) or raw.get("filter") != odata_filter:
            return None
        items = raw.get("items")
        fetched_raw = raw.get("fetched_at")
        if not isinstance(items, list) or not all(isinstance(i, dict) for i in items):
            return None
        if not isinstance(fetched_raw, str):
            return None
        try:
            fetched = datetime.fromisoformat(fetched_raw)
        except ValueError:
            return None
        if fetched.tzinfo is None:
            return None
        return CacheEntry(items=items, fetched=fetched.astimezone(UTC))
