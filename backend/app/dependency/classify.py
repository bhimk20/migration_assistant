"""Phase 4: Dependency classification and per-application dependency matrix.

Classifies candidate application relationships into three non-overlapping
evidence categories:
- ``confirmed``: explicit ServiceNow app-to-app or service-to-service edges.
- ``potential``: shared operational infrastructure or VISUAL-GROUP groupings.
- ``unknown``: missing monitoring-target / runtime telemetry evidence.

Shared infrastructure is never promoted to ``confirmed`` on its own, and
categories are never summed or merged in the dependency matrix.
"""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Any

from app.dependency.store import Store

_SERVICENOW_SOURCES = frozenset({"baas", "servicenow"})
_DB_PATTERN = re.compile(
    r"(?<!cm)(?:database|sql|oracle|postgres|mysql|mongo|mariadb|db2|\bdb|db(?:\d+|srv))"
)
_VISUAL_GROUP_REL_MARKERS = ("dependencies_ref_list", "contains_ref_list")


def _is_database_server(
    server: dict[str, Any] | None,
    source_records: list[dict[str, Any]] | None = None,
) -> bool:
    """Return True if server hostname, OS, or source extra metadata indicates a database."""
    if server:
        hostname = (server.get("hostname") or "").lower()
        os_name = (server.get("os") or "").lower()
        if _DB_PATTERN.search(hostname) or _DB_PATTERN.search(os_name):
            return True
    for rec in source_records or ():
        extra = rec.get("extra") or {}
        for val in extra.values():
            if _DB_PATTERN.search(str(val).lower()):
                return True
    return False


def _build_service_to_apps(
    relationships: list[dict[str, Any]],
    app_ids: set[str],
    service_ids: set[str],
) -> dict[str, list[str]]:
    """Map each service_id to its owning application_id(s) from relationships."""
    mapping: dict[str, list[str]] = defaultdict(list)
    for rel in relationships:
        src = rel["source_id"]
        tgt = rel["target_id"]
        if src in app_ids and tgt in service_ids and src not in mapping[tgt]:
            mapping[tgt].append(src)
    return mapping


def _build_app_servers(
    relationships: list[dict[str, Any]],
    service_to_apps: dict[str, list[str]],
    server_ids: set[str],
) -> dict[str, set[str]]:
    """Map each application_id to its linked server resource_ids."""
    app_servers: dict[str, set[str]] = defaultdict(set)
    for rel in relationships:
        src = rel["source_id"]
        tgt = rel["target_id"]
        if tgt in server_ids:
            for app_id in service_to_apps.get(src, ()):
                app_servers[app_id].add(tgt)
    return app_servers


def _is_visual_group_grouping(rel: dict[str, Any]) -> bool:
    """Return True if relationship is a VISUAL-GROUP Dependencies/Contains grouping."""
    if (rel.get("evidence_source") or "").lower() != "visual_group":
        return False
    raw = (rel.get("rel_type_raw") or "").lower()
    norm = (rel.get("rel_type") or "").lower()
    return any(m in raw or m in norm for m in _VISUAL_GROUP_REL_MARKERS)


def _has_monitoring_evidence(
    app_id: str,
    app_service_ids: set[str],
    relationships: list[dict[str, Any]],
) -> bool:
    """Return True if monitoring-target evidence is recorded for the application."""
    entities = {app_id} | app_service_ids
    for rel in relationships:
        if rel["source_id"] not in entities and rel["target_id"] not in entities:
            continue
        source = (rel.get("evidence_source") or "").lower()
        rel_type = (rel.get("rel_type") or "").lower()
        rel_raw = (rel.get("rel_type_raw") or "").lower()
        if "monitoring" in source or "monitoring" in rel_type or "monitoring" in rel_raw:
            return True
    return False


def classify_dependencies(store: Store) -> list[dict[str, Any]]:
    """Classify dependencies for all applications and persist to ``dependency_classification``."""
    applications = store.list_applications()
    services = store.list_services()
    servers = store.list_servers()
    relationships = store.list_relationships()
    peers = store.list_application_peers(include_retired_history=False)
    shared_resources = {sr["resource_id"]: sr for sr in store.list_shared_resources()}
    source_records_by_res: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for rec in store.list_source_records():
        if rec.get("resource_id"):
            source_records_by_res[rec["resource_id"]].append(rec)

    app_ids = {app["application_id"] for app in applications}
    service_ids = {svc["service_id"] for svc in services}
    servers_by_id = {srv["resource_id"]: srv for srv in servers}
    server_ids = set(servers_by_id)

    service_to_apps = _build_service_to_apps(relationships, app_ids, service_ids)
    app_to_services: dict[str, set[str]] = defaultdict(set)
    for svc_id, owners in service_to_apps.items():
        for owner in owners:
            app_to_services[owner].add(svc_id)
    app_servers = _build_app_servers(relationships, service_to_apps, server_ids)

    rows: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str, str, str]] = set()

    def _add_row(row: dict[str, Any]) -> None:
        ev_ref = str(row["evidence_reference"]).strip()
        if not ev_ref:
            raise ValueError(f"evidence_reference must be non-empty for {row}")
        row["evidence_reference"] = ev_ref
        key = (
            row["source_id"],
            row["target_id"],
            row["category"],
            row["relationship_basis"],
            ev_ref,
        )
        if key not in seen:
            seen.add(key)
            rows.append(row)

    # 1. Confirmed rule: explicit ServiceNow app-to-app or service-to-service relationships
    for rel in relationships:
        ev_source = (rel.get("evidence_source") or "").strip()
        ev_ref = (rel.get("evidence_reference") or "").strip()
        val_status = (rel.get("validation_status") or "").strip().lower()
        if (
            ev_source.lower() not in _SERVICENOW_SOURCES
            or val_status != "confirmed"
            or not ev_ref
        ):
            continue

        src = rel["source_id"]
        tgt = rel["target_id"]

        if src in app_ids and tgt in app_ids and src != tgt:
            _add_row(
                {
                    "source_id": src,
                    "target_id": tgt,
                    "category": "confirmed",
                    "relationship_basis": "ServiceNow app-to-app",
                    "evidence_source": ev_source,
                    "evidence_reference": ev_ref,
                    "validation_status": "confirmed",
                    "reason": (
                        "Explicit ServiceNow application-to-application relationship "
                        f"({rel.get('rel_type_raw') or rel.get('rel_type') or 'confirmed'})."
                    ),
                }
            )
        elif src in service_ids and tgt in service_ids and src != tgt:
            src_apps = service_to_apps.get(src, [])
            tgt_apps = service_to_apps.get(tgt, [])
            if src_apps and tgt_apps:
                for src_app in src_apps:
                    for tgt_app in tgt_apps:
                        if src_app != tgt_app:
                            _add_row(
                                {
                                    "source_id": src_app,
                                    "target_id": tgt_app,
                                    "category": "confirmed",
                                    "relationship_basis": "ServiceNow service-to-service",
                                    "evidence_source": ev_source,
                                    "evidence_reference": ev_ref,
                                    "validation_status": "confirmed",
                                    "reason": (
                                        "Explicit ServiceNow service-to-service relationship "
                                        f"({src} -> {tgt}) mapped to owning applications."
                                    ),
                                }
                            )
            else:
                _add_row(
                    {
                        "source_id": src,
                        "target_id": tgt,
                        "category": "confirmed",
                        "relationship_basis": "ServiceNow service-to-service",
                        "evidence_source": ev_source,
                        "evidence_reference": ev_ref,
                        "validation_status": "confirmed",
                        "reason": (
                            "Explicit ServiceNow service-to-service relationship "
                            f"({src} -> {tgt}); owning application unmapped."
                        ),
                    }
                )

    # 2a. Potential rule: shared operational infrastructure from application_peers
    for peer in peers:
        if peer.get("is_retired_history"):
            continue
        app_id = peer["app_id"]
        peer_app_id = peer["peer_app_id"]
        res_id = peer["shared_resource_id"]
        if app_id == peer_app_id:
            continue

        server = servers_by_id.get(res_id)
        if server is not None and server.get("status") != "operational":
            continue
        sr_info = shared_resources.get(res_id)
        if sr_info is not None and sr_info.get("is_retired_only"):
            continue

        is_db = _is_database_server(server, source_records_by_res.get(res_id))
        basis = "shared database server" if is_db else "shared server"
        ev_source = (peer.get("evidence_source") or "").strip() or "phase3_shared_infrastructure"
        ev_ref = (
            (peer.get("evidence_reference") or "").strip()
            or f"shared_resource:{res_id}:{app_id}:{peer_app_id}"
        )

        _add_row(
            {
                "source_id": app_id,
                "target_id": peer_app_id,
                "category": "potential",
                "relationship_basis": basis,
                "evidence_source": ev_source,
                "evidence_reference": ev_ref,
                "validation_status": "inferred",
                "reason": (
                    f"Applications {app_id} and {peer_app_id} share operational resource "
                    f"{res_id}; shared infrastructure is a potential dependency, not a "
                    "confirmed business dependency."
                ),
            }
        )

    # 2b. Potential rule: VISUAL-GROUP cross-app / cross-service groupings
    for rel in relationships:
        if not _is_visual_group_grouping(rel):
            continue
        src = rel["source_id"]
        tgt = rel["target_id"]
        if src == tgt:
            continue

        src_is_entity = src in app_ids or src in service_ids
        tgt_is_entity = tgt in app_ids or tgt in service_ids
        if not (src_is_entity and tgt_is_entity):
            continue

        src_apps = [src] if src in app_ids else service_to_apps.get(src, [])
        tgt_apps = [tgt] if tgt in app_ids else service_to_apps.get(tgt, [])

        ev_ref = (
            (rel.get("evidence_reference") or "").strip()
            or f"visual_group:{src}:{tgt}"
        )
        basis_detail = rel.get("rel_type_raw") or rel.get("rel_type") or "grouping"

        if src_apps and tgt_apps:
            for src_app in src_apps:
                for tgt_app in tgt_apps:
                    if src_app != tgt_app:
                        _add_row(
                            {
                                "source_id": src_app,
                                "target_id": tgt_app,
                                "category": "potential",
                                "relationship_basis": "VISUAL-GROUP grouping",
                                "evidence_source": "visual_group",
                                "evidence_reference": ev_ref,
                                "validation_status": "inferred",
                                "reason": (
                                    f"VISUAL-GROUP {basis_detail} cross-application grouping "
                                    f"({src} -> {tgt}) requires validation; not a confirmed "
                                    "dependency."
                                ),
                            }
                        )
        else:
            _add_row(
                {
                    "source_id": src,
                    "target_id": tgt,
                    "category": "potential",
                    "relationship_basis": "VISUAL-GROUP grouping",
                    "evidence_source": "visual_group",
                    "evidence_reference": ev_ref,
                    "validation_status": "inferred",
                    "reason": (
                        f"VISUAL-GROUP {basis_detail} cross-service grouping "
                        f"({src} -> {tgt}) requires validation; not a confirmed dependency."
                    ),
                }
            )

    # 3. Unknown rule: missing monitoring-target / runtime telemetry evidence
    for app in applications:
        app_id = app["application_id"]
        if _has_monitoring_evidence(app_id, app_to_services.get(app_id, set()), relationships):
            continue

        has_db_server = any(
            _is_database_server(servers_by_id.get(res_id), source_records_by_res.get(res_id))
            for res_id in app_servers.get(app_id, set())
        )
        is_monitoring_app = "monitoring" in (app.get("application_name") or "").lower()
        target_id = (
            "UNOBSERVED_DB_MONITORING_TARGETS"
            if (has_db_server or is_monitoring_app)
            else "UNOBSERVED_MONITORING_TARGETS"
        )

        _add_row(
            {
                "source_id": app_id,
                "target_id": target_id,
                "category": "unknown",
                "relationship_basis": "missing monitoring evidence",
                "evidence_source": "system_gap_analysis",
                "evidence_reference": f"application:{app_id}:no_monitoring_target_source",
                "validation_status": "unknown",
                "reason": (
                    "Database and runtime monitoring-target data is absent from ingested "
                    "sources; absence of evidence is Unknown, not No dependency."
                ),
            }
        )

    store.replace_dependency_classifications(rows)
    return rows


def get_dependency_matrix(store: Store, apm_id: str) -> dict[str, Any] | None:
    """Return the grouped dependency matrix for ``apm_id``, or ``None`` if unknown."""
    app = store.get_application(apm_id)
    if app is None:
        return None

    classifications = store.list_dependency_classifications(source_id=apm_id)
    grouped: dict[str, list[dict[str, Any]]] = {
        "confirmed": [],
        "potential": [],
        "unknown": [],
    }

    for row in classifications:
        cat = row["category"]
        if cat not in grouped:
            continue
        grouped[cat].append(
            {
                "source": row["source_id"],
                "target": row["target_id"],
                "relationship": row["relationship_basis"],
                "evidence_status": row["validation_status"],
                "evidence_reference": row["evidence_reference"],
                "evidence_source": row["evidence_source"],
                "reason": row["reason"],
            }
        )

    return {
        "application_id": apm_id,
        "application_name": app["application_name"],
        "confirmed": grouped["confirmed"],
        "potential": grouped["potential"],
        "unknown": grouped["unknown"],
    }
