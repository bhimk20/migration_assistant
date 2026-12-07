"""SQLite persistence for the dependency inventory and analysis tables.

Stdlib ``sqlite3`` only. Retired/decommissioned servers are kept and flagged by ``status``;
rows are never deleted except by ``reset()`` or table-specific replace helpers.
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
    application_id       TEXT PRIMARY KEY,
    application_name     TEXT NOT NULL,
    environment          TEXT,
    disposition          TEXT,
    criticality          TEXT,
    architecture_type    TEXT,
    application_type     TEXT,
    application_category TEXT,
    platform             TEXT,
    technology_stack     TEXT,
    short_description    TEXT,
    source_file          TEXT,
    source_row           INTEGER
);

CREATE TABLE IF NOT EXISTS application_services (
    service_id             TEXT PRIMARY KEY,
    service_name           TEXT NOT NULL,
    environment            TEXT,
    service_classification TEXT,
    source_file            TEXT,
    source_row             INTEGER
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
    status      TEXT,
    os          TEXT,
    cpu         REAL,
    ram_gb      REAL,
    disk_gb     REAL,
    extra_json  TEXT NOT NULL DEFAULT '{}'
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

CREATE INDEX IF NOT EXISTS ix_relationships_source ON relationships(source_id);
CREATE INDEX IF NOT EXISTS ix_relationships_target ON relationships(target_id);
CREATE INDEX IF NOT EXISTS ix_relationships_type ON relationships(rel_type);

CREATE TABLE IF NOT EXISTS unresolved_references (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    application_id      TEXT,
    service_id          TEXT,
    ref_type            TEXT NOT NULL,
    raw_reference       TEXT NOT NULL,
    evidence_source     TEXT NOT NULL,
    evidence_reference  TEXT NOT NULL,
    reason              TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_unresolved_app ON unresolved_references(application_id);

CREATE TABLE IF NOT EXISTS match_reviews (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    reason      TEXT NOT NULL,
    short_name  TEXT,
    detail_json TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_match_reviews_reason ON match_reviews(reason);

CREATE TABLE IF NOT EXISTS shared_resources (
    resource_id        TEXT PRIMARY KEY,
    distinct_app_count INTEGER NOT NULL,
    app_ids_json       TEXT NOT NULL,
    service_ids_json   TEXT NOT NULL,
    is_shared          INTEGER NOT NULL,
    identity_status    TEXT NOT NULL,
    is_retired_only    INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS application_peers (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    app_id              TEXT NOT NULL,
    peer_app_id         TEXT NOT NULL,
    shared_resource_id  TEXT NOT NULL,
    path_json           TEXT NOT NULL,
    relationship        TEXT NOT NULL,
    evidence_source     TEXT NOT NULL,
    evidence_reference  TEXT NOT NULL,
    validation_status   TEXT NOT NULL,
    is_retired_history  INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS ix_app_peers_app ON application_peers(app_id);
CREATE INDEX IF NOT EXISTS ix_app_peers_resource ON application_peers(shared_resource_id);

CREATE TABLE IF NOT EXISTS dependency_classification (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id           TEXT NOT NULL,
    target_id           TEXT NOT NULL,
    category            TEXT NOT NULL,
    relationship_basis  TEXT NOT NULL,
    evidence_source     TEXT NOT NULL,
    evidence_reference  TEXT NOT NULL,
    validation_status   TEXT NOT NULL,
    reason              TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_dep_class_source ON dependency_classification(source_id);
CREATE INDEX IF NOT EXISTS ix_dep_class_category ON dependency_classification(category);

CREATE TABLE IF NOT EXISTS components (
    component_id        TEXT PRIMARY KEY,
    application_id      TEXT NOT NULL,
    component_type      TEXT NOT NULL,
    technology          TEXT,
    resource_id         TEXT,
    validation_status   TEXT NOT NULL,
    rule_id             TEXT NOT NULL,
    evidence_source     TEXT NOT NULL,
    evidence_reference  TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_components_app ON components(application_id);
CREATE INDEX IF NOT EXISTS ix_components_resource ON components(resource_id);

CREATE TABLE IF NOT EXISTS migration_groups (
    group_id                TEXT PRIMARY KEY,
    application_id          TEXT NOT NULL,
    related_application_id  TEXT,
    reason                  TEXT NOT NULL,
    evidence_json           TEXT NOT NULL,
    recommendation          TEXT NOT NULL,
    rule_id                 TEXT NOT NULL,
    review_status           TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_migration_groups_app ON migration_groups(application_id);
"""

# Children first so foreign keys never block a drop.
_TABLES = (
    "migration_groups",
    "components",
    "dependency_classification",
    "application_peers",
    "shared_resources",
    "unresolved_references",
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

    # ----- writes: Phase 1 -----

    def insert_applications(self, rows: Iterable[Mapping[str, Any]]) -> None:
        normalized = [
            {
                "application_id": r["application_id"],
                "application_name": r["application_name"],
                "environment": r.get("environment"),
                "disposition": r.get("disposition"),
                "criticality": r.get("criticality"),
                "architecture_type": r.get("architecture_type"),
                "application_type": r.get("application_type"),
                "application_category": r.get("application_category"),
                "platform": r.get("platform"),
                "technology_stack": r.get("technology_stack"),
                "short_description": r.get("short_description"),
                "source_file": r.get("source_file"),
                "source_row": r.get("source_row"),
            }
            for r in rows
        ]
        with self._connect() as conn:
            conn.executemany(
                """
                INSERT OR REPLACE INTO applications
                    (application_id, application_name, environment, disposition,
                     criticality, architecture_type, application_type,
                     application_category, platform, technology_stack,
                     short_description, source_file, source_row)
                VALUES (:application_id, :application_name, :environment, :disposition,
                        :criticality, :architecture_type, :application_type,
                        :application_category, :platform, :technology_stack,
                        :short_description, :source_file, :source_row)
                """,
                normalized,
            )

    def insert_services(self, rows: Iterable[Mapping[str, Any]]) -> None:
        normalized = [
            {
                "service_id": r["service_id"],
                "service_name": r["service_name"],
                "environment": r.get("environment"),
                "service_classification": r.get("service_classification"),
                "source_file": r.get("source_file"),
                "source_row": r.get("source_row"),
            }
            for r in rows
        ]
        with self._connect() as conn:
            conn.executemany(
                """
                INSERT OR REPLACE INTO application_services
                    (service_id, service_name, environment, service_classification,
                     source_file, source_row)
                VALUES (:service_id, :service_name, :environment, :service_classification,
                        :source_file, :source_row)
                """,
                normalized,
            )

    def insert_servers(self, servers: Iterable[MatchedServer]) -> None:
        """Upsert servers and replace their source-record members."""
        with self._connect() as conn:
            for server in servers:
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
                         fqdn, ip, serial, status, os, cpu, ram_gb, disk_gb, extra_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                            m.os,
                            m.cpu,
                            m.ram_gb,
                            m.disk_gb,
                            json.dumps(m.extra),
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

    # ----- writes: Phases 2-7 -----

    def replace_relationships(self, rows: Iterable[Mapping[str, Any]]) -> None:
        items = [
            {
                "source_id": r["source_id"],
                "target_id": r["target_id"],
                "rel_type_raw": r.get("rel_type_raw"),
                "rel_type": r.get("rel_type"),
                "evidence_source": r.get("evidence_source"),
                "evidence_reference": r.get("evidence_reference"),
                "validation_status": r.get("validation_status"),
                "discovered_at": r.get("discovered_at"),
            }
            for r in rows
        ]
        with self._connect() as conn:
            conn.execute("DELETE FROM relationships")
            conn.executemany(
                """
                INSERT INTO relationships
                    (source_id, target_id, rel_type_raw, rel_type,
                     evidence_source, evidence_reference, validation_status, discovered_at)
                VALUES (:source_id, :target_id, :rel_type_raw, :rel_type,
                        :evidence_source, :evidence_reference, :validation_status, :discovered_at)
                """,
                items,
            )

    def insert_relationships(self, rows: Iterable[Mapping[str, Any]]) -> None:
        items = [
            {
                "source_id": r["source_id"],
                "target_id": r["target_id"],
                "rel_type_raw": r.get("rel_type_raw"),
                "rel_type": r.get("rel_type"),
                "evidence_source": r.get("evidence_source"),
                "evidence_reference": r.get("evidence_reference"),
                "validation_status": r.get("validation_status"),
                "discovered_at": r.get("discovered_at"),
            }
            for r in rows
        ]
        with self._connect() as conn:
            conn.executemany(
                """
                INSERT INTO relationships
                    (source_id, target_id, rel_type_raw, rel_type,
                     evidence_source, evidence_reference, validation_status, discovered_at)
                VALUES (:source_id, :target_id, :rel_type_raw, :rel_type,
                        :evidence_source, :evidence_reference, :validation_status, :discovered_at)
                """,
                items,
            )

    def replace_unresolved_references(self, rows: Iterable[Mapping[str, Any]]) -> None:
        items = [
            {
                "application_id": r.get("application_id"),
                "service_id": r.get("service_id"),
                "ref_type": r["ref_type"],
                "raw_reference": r["raw_reference"],
                "evidence_source": r["evidence_source"],
                "evidence_reference": r["evidence_reference"],
                "reason": r["reason"],
            }
            for r in rows
        ]
        with self._connect() as conn:
            conn.execute("DELETE FROM unresolved_references")
            conn.executemany(
                """
                INSERT INTO unresolved_references
                    (application_id, service_id, ref_type, raw_reference,
                     evidence_source, evidence_reference, reason)
                VALUES (:application_id, :service_id, :ref_type, :raw_reference,
                        :evidence_source, :evidence_reference, :reason)
                """,
                items,
            )

    def replace_shared_resources(self, rows: Iterable[Mapping[str, Any]]) -> None:
        items = [
            {
                "resource_id": r["resource_id"],
                "distinct_app_count": int(r["distinct_app_count"]),
                "app_ids_json": json.dumps(list(r["app_ids"])),
                "service_ids_json": json.dumps(list(r["service_ids"])),
                "is_shared": 1 if r["is_shared"] else 0,
                "identity_status": r["identity_status"],
                "is_retired_only": 1 if r.get("is_retired_only") else 0,
            }
            for r in rows
        ]
        with self._connect() as conn:
            conn.execute("DELETE FROM shared_resources")
            conn.executemany(
                """
                INSERT INTO shared_resources
                    (resource_id, distinct_app_count, app_ids_json, service_ids_json,
                     is_shared, identity_status, is_retired_only)
                VALUES (:resource_id, :distinct_app_count, :app_ids_json, :service_ids_json,
                        :is_shared, :identity_status, :is_retired_only)
                """,
                items,
            )

    def replace_application_peers(self, rows: Iterable[Mapping[str, Any]]) -> None:
        items = [
            {
                "app_id": r["app_id"],
                "peer_app_id": r["peer_app_id"],
                "shared_resource_id": r["shared_resource_id"],
                "path_json": json.dumps(list(r["path"])),
                "relationship": r["relationship"],
                "evidence_source": r["evidence_source"],
                "evidence_reference": r["evidence_reference"],
                "validation_status": r["validation_status"],
                "is_retired_history": 1 if r.get("is_retired_history") else 0,
            }
            for r in rows
        ]
        with self._connect() as conn:
            conn.execute("DELETE FROM application_peers")
            conn.executemany(
                """
                INSERT INTO application_peers
                    (app_id, peer_app_id, shared_resource_id, path_json, relationship,
                     evidence_source, evidence_reference, validation_status, is_retired_history)
                VALUES (:app_id, :peer_app_id, :shared_resource_id, :path_json, :relationship,
                        :evidence_source, :evidence_reference, :validation_status,
                        :is_retired_history)
                """,
                items,
            )

    def replace_dependency_classifications(self, rows: Iterable[Mapping[str, Any]]) -> None:
        items = [
            {
                "source_id": r["source_id"],
                "target_id": r["target_id"],
                "category": r["category"],
                "relationship_basis": r["relationship_basis"],
                "evidence_source": r["evidence_source"],
                "evidence_reference": r["evidence_reference"],
                "validation_status": r["validation_status"],
                "reason": r["reason"],
            }
            for r in rows
        ]
        with self._connect() as conn:
            conn.execute("DELETE FROM dependency_classification")
            conn.executemany(
                """
                INSERT INTO dependency_classification
                    (source_id, target_id, category, relationship_basis,
                     evidence_source, evidence_reference, validation_status, reason)
                VALUES (:source_id, :target_id, :category, :relationship_basis,
                        :evidence_source, :evidence_reference, :validation_status, :reason)
                """,
                items,
            )

    def replace_components(self, rows: Iterable[Mapping[str, Any]]) -> None:
        items = [
            {
                "component_id": r["component_id"],
                "application_id": r["application_id"],
                "component_type": r["component_type"],
                "technology": r.get("technology"),
                "resource_id": r.get("resource_id"),
                "validation_status": r["validation_status"],
                "rule_id": r["rule_id"],
                "evidence_source": r["evidence_source"],
                "evidence_reference": r["evidence_reference"],
            }
            for r in rows
        ]
        with self._connect() as conn:
            conn.execute("DELETE FROM components")
            conn.executemany(
                """
                INSERT INTO components
                    (component_id, application_id, component_type, technology, resource_id,
                     validation_status, rule_id, evidence_source, evidence_reference)
                VALUES (:component_id, :application_id, :component_type, :technology, :resource_id,
                        :validation_status, :rule_id, :evidence_source, :evidence_reference)
                """,
                items,
            )

    def replace_migration_groups(self, rows: Iterable[Mapping[str, Any]]) -> None:
        items = [
            {
                "group_id": r["group_id"],
                "application_id": r["application_id"],
                "related_application_id": r.get("related_application_id"),
                "reason": r["reason"],
                "evidence_json": json.dumps(list(r["evidence"])),
                "recommendation": r["recommendation"],
                "rule_id": r["rule_id"],
                "review_status": r["review_status"],
            }
            for r in rows
        ]
        with self._connect() as conn:
            conn.execute("DELETE FROM migration_groups")
            conn.executemany(
                """
                INSERT INTO migration_groups
                    (group_id, application_id, related_application_id, reason,
                     evidence_json, recommendation, rule_id, review_status)
                VALUES (:group_id, :application_id, :related_application_id, :reason,
                        :evidence_json, :recommendation, :rule_id, :review_status)
                """,
                items,
            )

    # ----- reads -----

    def list_applications(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            return [
                dict(row)
                for row in conn.execute("SELECT * FROM applications ORDER BY application_id")
            ]

    def get_application(self, application_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM applications WHERE application_id = ?", (application_id,)
            ).fetchone()
            return dict(row) if row is not None else None

    def list_services(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            return [
                dict(row)
                for row in conn.execute("SELECT * FROM application_services ORDER BY service_id")
            ]

    def get_service(self, service_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM application_services WHERE service_id = ?", (service_id,)
            ).fetchone()
            return dict(row) if row is not None else None

    def list_servers(self, status: str | None = None) -> list[dict[str, Any]]:
        sql = "SELECT * FROM servers"
        params: tuple[str, ...] = ()
        if status is not None:
            sql += " WHERE status = ?"
            params = (status,)
        sql += " ORDER BY resource_id"
        with self._connect() as conn:
            return [dict(row) for row in conn.execute(sql, params)]

    def get_server(self, resource_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM servers WHERE resource_id = ?", (resource_id,)
            ).fetchone()
            return dict(row) if row is not None else None

    def list_source_records(
        self, resource_id: str | None = None, source: str | None = None
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if resource_id is not None:
            clauses.append("resource_id = ?")
            params.append(resource_id)
        if source is not None:
            clauses.append("source = ?")
            params.append(source)
        sql = "SELECT * FROM source_records"
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY id"
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        result: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            item["extra"] = json.loads(item.pop("extra_json", "{}") or "{}")
            result.append(item)
        return result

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

    def list_relationships(
        self,
        source_id: str | None = None,
        target_id: str | None = None,
        rel_type: str | None = None,
        validation_status: str | None = None,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if source_id is not None:
            clauses.append("source_id = ?")
            params.append(source_id)
        if target_id is not None:
            clauses.append("target_id = ?")
            params.append(target_id)
        if rel_type is not None:
            clauses.append("rel_type = ?")
            params.append(rel_type)
        if validation_status is not None:
            clauses.append("validation_status = ?")
            params.append(validation_status)
        sql = "SELECT * FROM relationships"
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY id"
        with self._connect() as conn:
            return [dict(row) for row in conn.execute(sql, params)]

    def list_unresolved_references(self, application_id: str | None = None) -> list[dict[str, Any]]:
        sql = "SELECT * FROM unresolved_references"
        params: tuple[str, ...] = ()
        if application_id is not None:
            sql += " WHERE application_id = ?"
            params = (application_id,)
        sql += " ORDER BY id"
        with self._connect() as conn:
            return [dict(row) for row in conn.execute(sql, params)]

    def list_shared_resources(self, only_shared: bool = False) -> list[dict[str, Any]]:
        sql = "SELECT * FROM shared_resources"
        if only_shared:
            sql += " WHERE is_shared = 1"
        sql += " ORDER BY resource_id"
        with self._connect() as conn:
            rows = conn.execute(sql).fetchall()
        return [
            {
                "resource_id": row["resource_id"],
                "distinct_app_count": row["distinct_app_count"],
                "app_ids": json.loads(row["app_ids_json"]),
                "service_ids": json.loads(row["service_ids_json"]),
                "is_shared": bool(row["is_shared"]),
                "identity_status": row["identity_status"],
                "is_retired_only": bool(row["is_retired_only"]),
            }
            for row in rows
        ]

    def list_application_peers(
        self, app_id: str | None = None, include_retired_history: bool = False
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if app_id is not None:
            clauses.append("app_id = ?")
            params.append(app_id)
        if not include_retired_history:
            clauses.append("is_retired_history = 0")
        sql = "SELECT * FROM application_peers"
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY id"
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [
            {
                "id": row["id"],
                "app_id": row["app_id"],
                "peer_app_id": row["peer_app_id"],
                "shared_resource_id": row["shared_resource_id"],
                "path": json.loads(row["path_json"]),
                "relationship": row["relationship"],
                "evidence_source": row["evidence_source"],
                "evidence_reference": row["evidence_reference"],
                "validation_status": row["validation_status"],
                "is_retired_history": bool(row["is_retired_history"]),
            }
            for row in rows
        ]

    def list_dependency_classifications(
        self, source_id: str | None = None, category: str | None = None
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if source_id is not None:
            clauses.append("source_id = ?")
            params.append(source_id)
        if category is not None:
            clauses.append("category = ?")
            params.append(category)
        sql = "SELECT * FROM dependency_classification"
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY id"
        with self._connect() as conn:
            return [dict(row) for row in conn.execute(sql, params)]

    def list_components(self, application_id: str | None = None) -> list[dict[str, Any]]:
        sql = "SELECT * FROM components"
        params: tuple[str, ...] = ()
        if application_id is not None:
            sql += " WHERE application_id = ?"
            params = (application_id,)
        sql += " ORDER BY component_id"
        with self._connect() as conn:
            return [dict(row) for row in conn.execute(sql, params)]

    def list_migration_groups(self, application_id: str | None = None) -> list[dict[str, Any]]:
        sql = "SELECT * FROM migration_groups"
        params: tuple[str, ...] = ()
        if application_id is not None:
            sql += " WHERE application_id = ?"
            params = (application_id,)
        sql += " ORDER BY group_id"
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [
            {
                "group_id": row["group_id"],
                "application_id": row["application_id"],
                "related_application_id": row["related_application_id"],
                "reason": row["reason"],
                "evidence": json.loads(row["evidence_json"]),
                "recommendation": row["recommendation"],
                "rule_id": row["rule_id"],
                "review_status": row["review_status"],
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
