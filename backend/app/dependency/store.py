"""SQLite persistence for the dependency inventory.

Stdlib ``sqlite3`` only. Retired/decommissioned servers are kept and flagged by ``status``;
rows are never deleted except by ``reset()``.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path
from typing import Any

from app.dependency.records import MatchedServer, MatchReview

_SCHEMA = """
CREATE TABLE IF NOT EXISTS applications (
    application_id   TEXT PRIMARY KEY,
    application_name TEXT NOT NULL,
    environment      TEXT,
    disposition      TEXT,
    source_file      TEXT,
    source_row       INTEGER
);

CREATE TABLE IF NOT EXISTS application_services (
    service_id   TEXT PRIMARY KEY,
    service_name TEXT NOT NULL,
    environment  TEXT,
    source_file  TEXT,
    source_row   INTEGER
);

CREATE TABLE IF NOT EXISTS servers (
    resource_id  TEXT PRIMARY KEY,
    hostname     TEXT NOT NULL,
    fqdn         TEXT,
    ip_address   TEXT,
    os           TEXT,
    status       TEXT NOT NULL,
    cpu          REAL,
    ram_gb       REAL,
    disk_gb      REAL,
    match_method TEXT NOT NULL,
    confidence   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS source_records (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    resource_id TEXT REFERENCES servers(resource_id),
    source      TEXT NOT NULL,
    source_file TEXT NOT NULL,
    source_row  INTEGER NOT NULL,
    raw_name    TEXT,
    short_name  TEXT,
    fqdn        TEXT,
    ip          TEXT,
    serial      TEXT,
    status      TEXT
);

CREATE INDEX IF NOT EXISTS ix_source_records_resource ON source_records(resource_id);
CREATE INDEX IF NOT EXISTS ix_source_records_source ON source_records(source);
CREATE INDEX IF NOT EXISTS ix_servers_status ON servers(status);

CREATE TABLE IF NOT EXISTS relationships (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id           TEXT NOT NULL,
    target_id           TEXT NOT NULL,
    rel_type_raw        TEXT,
    rel_type            TEXT,
    evidence_source     TEXT,
    evidence_reference  TEXT,
    validation_status   TEXT,
    discovered_at       TEXT
);

CREATE TABLE IF NOT EXISTS match_reviews (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    reason      TEXT NOT NULL,
    short_name  TEXT,
    detail_json TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_match_reviews_reason ON match_reviews(reason);
"""

# Children first so foreign keys never block a drop.
_TABLES = (
    "source_records",
    "relationships",
    "match_reviews",
    "application_services",
    "applications",
    "servers",
)


class Store:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    # ----- schema -----

    def init_schema(self) -> None:
        """Create all tables and indexes. Safe to call repeatedly."""
        with self._connect() as conn:
            conn.executescript(_SCHEMA)

    def reset(self) -> None:
        """Drop every table and recreate the schema empty."""
        with self._connect() as conn:
            for table in _TABLES:
                conn.execute(f"DROP TABLE IF EXISTS {table}")  # constant names only
        self.init_schema()

    # ----- writes -----

    def insert_applications(self, rows: Iterable[Mapping[str, Any]]) -> None:
        with self._connect() as conn:
            conn.executemany(
                """
                INSERT OR REPLACE INTO applications
                    (application_id, application_name, environment, disposition,
                     source_file, source_row)
                VALUES (:application_id, :application_name, :environment, :disposition,
                        :source_file, :source_row)
                """,
                list(rows),
            )

    def insert_services(self, rows: Iterable[Mapping[str, Any]]) -> None:
        with self._connect() as conn:
            conn.executemany(
                """
                INSERT OR REPLACE INTO application_services
                    (service_id, service_name, environment, source_file, source_row)
                VALUES (:service_id, :service_name, :environment, :source_file, :source_row)
                """,
                list(rows),
            )

    def insert_servers(self, servers: Iterable[MatchedServer]) -> None:
        """Upsert servers and replace their source-record members."""
        with self._connect() as conn:
            for server in servers:
                # Members first: they reference servers(resource_id).
                conn.execute(
                    "DELETE FROM source_records WHERE resource_id = ?", (server.resource_id,)
                )
                conn.execute(
                    """
                    INSERT OR REPLACE INTO servers
                        (resource_id, hostname, fqdn, ip_address, os, status, cpu, ram_gb,
                         disk_gb, match_method, confidence)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        server.resource_id,
                        server.hostname,
                        server.fqdn,
                        server.ip,
                        server.os,
                        server.status,
                        server.cpu,
                        server.ram_gb,
                        server.disk_gb,
                        server.match_method,
                        server.confidence,
                    ),
                )
                conn.executemany(
                    """
                    INSERT INTO source_records
                        (resource_id, source, source_file, source_row, raw_name, short_name,
                         fqdn, ip, serial, status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            server.resource_id,
                            m.source,
                            m.source_file,
                            m.source_row,
                            m.raw_name,
                            m.short_name,
                            m.fqdn,
                            m.ip,
                            m.serial,
                            m.status,
                        )
                        for m in server.members
                    ],
                )

    def insert_reviews(self, reviews: Iterable[MatchReview]) -> None:
        """Store review items. Candidates are kept as JSON in ``detail_json``."""
        with self._connect() as conn:
            conn.executemany(
                "INSERT INTO match_reviews (reason, short_name, detail_json) VALUES (?, ?, ?)",
                [
                    (
                        r.reason,
                        r.short_name,
                        json.dumps({"candidates": [asdict(c) for c in r.candidates]}),
                    )
                    for r in reviews
                ],
            )

    # ----- reads -----

    def list_servers(self, status: str | None = None) -> list[dict[str, Any]]:
        sql = "SELECT * FROM servers"
        params: tuple[str, ...] = ()
        if status is not None:
            sql += " WHERE status = ?"
            params = (status,)
        sql += " ORDER BY resource_id"
        with self._connect() as conn:
            return [dict(row) for row in conn.execute(sql, params)]

    def list_reviews(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, reason, short_name, detail_json FROM match_reviews ORDER BY id"
            ).fetchall()
        return [
            {
                "id": row["id"],
                "reason": row["reason"],
                "short_name": row["short_name"],
                "detail": json.loads(row["detail_json"]),
            }
            for row in rows
        ]

    def summary(self) -> dict[str, Any]:
        with self._connect() as conn:
            return {
                "server_counts_by_status": _group(
                    conn, "SELECT status, COUNT(*) FROM servers GROUP BY status"
                ),
                "server_counts_by_method": _group(
                    conn, "SELECT match_method, COUNT(*) FROM servers GROUP BY match_method"
                ),
                "review_count": _scalar(conn, "SELECT COUNT(*) FROM match_reviews"),
                "reviews_by_reason": _group(
                    conn, "SELECT reason, COUNT(*) FROM match_reviews GROUP BY reason"
                ),
                "source_record_counts_by_source": _group(
                    conn, "SELECT source, COUNT(*) FROM source_records GROUP BY source"
                ),
                "application_count": _scalar(conn, "SELECT COUNT(*) FROM applications"),
                "service_count": _scalar(conn, "SELECT COUNT(*) FROM application_services"),
            }


def _group(conn: sqlite3.Connection, sql: str) -> dict[str, int]:
    return {row[0]: row[1] for row in conn.execute(sql)}


def _scalar(conn: sqlite3.Connection, sql: str) -> int:
    return int(conn.execute(sql).fetchone()[0])
