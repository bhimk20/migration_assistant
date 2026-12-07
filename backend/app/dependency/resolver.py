"""Phase 2: Relationship resolver for BA-AS and VISUAL-GROUP data.

Builds normalized ``relationships`` and ``unresolved_references`` from ServiceNow
BA-AS exports (confirmed) and VISUAL-GROUP exports (inferred), and resolves any
application ID into its services, current servers, retired servers, and evidence.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any

from app.dependency.ingest.normalize import (
    normalize_hostname,
    normalize_ip,
    normalize_serial,
)
from app.dependency.store import Store

_LIST_SPLIT_RE = re.compile(r"[;,]")

_EdgeKey = tuple[str, str, str | None, str | None, str, str]


def _clean(value: Any) -> str:
    return str(value).strip() if value is not None else ""


def _evidence_ref(row: Mapping[str, Any]) -> str:
    source_file = _clean(row.get("source_file"))
    source_row = _clean(row.get("source_row"))
    if source_file and source_row:
        return f"{source_file}:{source_row}"
    return source_file or source_row


def _split_refs(raw: Any) -> list[str]:
    text = _clean(raw)
    if not text:
        return []
    return [token.strip() for token in _LIST_SPLIT_RE.split(text) if token.strip()]


class _ServerIndex:
    """Exact-match lookup tables for canonical servers and BA-AS source records."""

    def __init__(self, store: Store) -> None:
        servers = store.list_servers()
        source_records = store.list_source_records()

        self.known_server_ids: set[str] = {s["resource_id"] for s in servers}
        self.by_baas_row: dict[tuple[str, int], str] = {}
        self.by_serial: dict[str, str] = {}
        self.by_fqdn: dict[str, str] = {}
        self.by_short_ip: dict[tuple[str, str], str] = {}
        self.by_short_unique: dict[str, str] = {}

        short_candidates: dict[str, set[str]] = {}
        for srv in servers:
            rid = srv["resource_id"]
            fqdn = normalize_hostname(srv.get("fqdn")).fqdn
            if fqdn and fqdn not in self.by_fqdn:
                self.by_fqdn[fqdn] = rid

            short = normalize_hostname(srv.get("hostname")).short
            if short:
                short_candidates.setdefault(short, set()).add(rid)

            ip = normalize_ip(srv.get("ip_address"))
            if short and ip and (short, ip) not in self.by_short_ip:
                self.by_short_ip[(short, ip)] = rid

        for short, rids in short_candidates.items():
            if len(rids) == 1:
                self.by_short_unique[short] = next(iter(rids))

        for sr in source_records:
            rid = sr.get("resource_id")
            if not rid or rid not in self.known_server_ids:
                continue
            if sr.get("source") == "baas" and sr.get("source_file") and sr.get("source_row"):
                try:
                    row_num = int(sr["source_row"])
                except (TypeError, ValueError):
                    row_num = -1
                if row_num >= 0:
                    self.by_baas_row[(str(sr["source_file"]), row_num)] = rid

            serial = normalize_serial(sr.get("serial"))
            if serial and serial not in self.by_serial:
                self.by_serial[serial] = rid

    def match_baas(self, row: Mapping[str, Any]) -> str | None:
        """Match a BA-AS row to a server ``resource_id`` without fuzzy matching."""
        source_file = _clean(row.get("source_file"))
        raw_row = row.get("source_row")
        if source_file and raw_row not in (None, ""):
            try:
                key = (source_file, int(raw_row))
            except (TypeError, ValueError):
                key = None
            if key is not None and key in self.by_baas_row:
                return self.by_baas_row[key]

        serial = normalize_serial(_clean(row.get("u_server_1.serial_number")))
        if serial and serial in self.by_serial:
            return self.by_serial[serial]

        fqdn = (
            normalize_hostname(_clean(row.get("u_server_1.fqdn"))).fqdn
            or normalize_hostname(_clean(row.get("u_server_1"))).fqdn
        )
        if fqdn and fqdn in self.by_fqdn:
            return self.by_fqdn[fqdn]

        short = normalize_hostname(_clean(row.get("u_server_1"))).short
        ip = normalize_ip(_clean(row.get("u_server_1.ip_address")))
        if short and ip and (short, ip) in self.by_short_ip:
            return self.by_short_ip[(short, ip)]

        return None

    def match_visual_server(self, row: Mapping[str, Any]) -> str | None:
        """Match a VISUAL-GROUP server row to a canonical ``resource_id``."""
        oid = _clean(row.get("OID"))
        if oid in self.known_server_ids:
            return oid

        for field in ("Hostname", "Name", "DisplayName"):
            host = normalize_hostname(_clean(row.get(field)))
            if host.fqdn and host.fqdn in self.by_fqdn:
                return self.by_fqdn[host.fqdn]
            if host.short and host.short in self.by_short_unique:
                return self.by_short_unique[host.short]

        return None


def _add_edge(
    edges: list[dict[str, Any]],
    seen: set[_EdgeKey],
    known_apps: set[str],
    *,
    source_id: str,
    target_id: str,
    rel_type: str,
    rel_type_raw: str | None,
    evidence_source: str,
    evidence_reference: str,
    validation_status: str,
) -> None:
    if not source_id or not target_id or source_id == target_id:
        return
    if source_id in known_apps and target_id in known_apps:
        return
    key: _EdgeKey = (
        source_id,
        target_id,
        rel_type,
        rel_type_raw,
        evidence_source,
        evidence_reference,
    )
    if key in seen:
        return
    seen.add(key)
    edges.append(
        {
            "source_id": source_id,
            "target_id": target_id,
            "rel_type": rel_type,
            "rel_type_raw": rel_type_raw,
            "evidence_source": evidence_source,
            "evidence_reference": evidence_reference,
            "validation_status": validation_status,
        }
    )


def _process_baas_rows(
    baas_rows: Iterable[Mapping[str, Any]],
    known_apps: set[str],
    known_services: set[str],
    server_index: _ServerIndex,
    edges: list[dict[str, Any]],
    seen: set[_EdgeKey],
    unresolved: list[dict[str, Any]],
) -> None:
    for row in baas_rows:
        apm_id = _clean(row.get("u_business_application_1.number"))
        service_id = _clean(row.get("u_service_1.number"))
        ev_ref = _evidence_ref(row)

        if service_id:
            if service_id not in known_services:
                unresolved.append(
                    {
                        "application_id": apm_id or None,
                        "service_id": service_id,
                        "ref_type": "service",
                        "raw_reference": service_id,
                        "evidence_source": "baas",
                        "evidence_reference": ev_ref,
                        "reason": "service not found in application_services",
                    }
                )
            elif apm_id:
                app_svc_raw = _clean(row.get("u_rel_business_application_1_service_1.type")) or None
                _add_edge(
                    edges,
                    seen,
                    known_apps,
                    source_id=apm_id,
                    target_id=service_id,
                    rel_type="CONSUMES_SERVICE",
                    rel_type_raw=app_svc_raw,
                    evidence_source="baas",
                    evidence_reference=ev_ref,
                    validation_status="confirmed",
                )

        raw_server = (
            _clean(row.get("u_server_1"))
            or _clean(row.get("u_server_1.fqdn"))
            or _clean(row.get("u_server_1.serial_number"))
            or _clean(row.get("u_server_1.ip_address"))
        )
        if not raw_server:
            continue

        resource_id = server_index.match_baas(row)
        if resource_id is None:
            unresolved.append(
                {
                    "application_id": apm_id or None,
                    "service_id": service_id or None,
                    "ref_type": "server",
                    "raw_reference": raw_server,
                    "evidence_source": "baas",
                    "evidence_reference": ev_ref,
                    "reason": "server not found in servers",
                }
            )
            continue

        if service_id and service_id in known_services:
            svc_srv_raw = _clean(row.get("u_rel_service_1_server_1.type")) or None
            _add_edge(
                edges,
                seen,
                known_apps,
                source_id=service_id,
                target_id=resource_id,
                rel_type="DEPENDS_ON",
                rel_type_raw=svc_srv_raw,
                evidence_source="baas",
                evidence_reference=ev_ref,
                validation_status="confirmed",
            )


def _process_visual_rows(
    visual_rows: list[dict[str, Any]],
    known_apps: set[str],
    server_index: _ServerIndex,
    edges: list[dict[str, Any]],
    seen: set[_EdgeKey],
) -> None:
    visual_apps = set(known_apps)
    oid_to_resource: dict[str, str] = {}

    for row in visual_rows:
        oid = _clean(row.get("OID"))
        if not oid:
            continue
        row_class = _clean(row.get("CLASS")).lower()
        if row_class == "application":
            visual_apps.add(oid)
        elif row_class == "server" or oid.startswith("SRV-"):
            matched = server_index.match_visual_server(row)
            if matched is not None:
                oid_to_resource[oid] = matched

    def _map_id(raw_id: str) -> str:
        return oid_to_resource.get(raw_id, raw_id)

    for row in visual_rows:
        raw_oid = _clean(row.get("OID"))
        if not raw_oid:
            continue
        oid = _map_id(raw_oid)
        ev_ref = _evidence_ref(row)

        for target in _split_refs(row.get("Contains_Ref_List")):
            _add_edge(
                edges,
                seen,
                visual_apps,
                source_id=oid,
                target_id=_map_id(target),
                rel_type="CONTAINS",
                rel_type_raw="Contains_Ref_List",
                evidence_source="visual_group",
                evidence_reference=ev_ref,
                validation_status="inferred",
            )

        for target in _split_refs(row.get("Dependencies_Ref_List")):
            _add_edge(
                edges,
                seen,
                visual_apps,
                source_id=oid,
                target_id=_map_id(target),
                rel_type="VISUAL_DEPENDENCY",
                rel_type_raw="Dependencies_Ref_List",
                evidence_source="visual_group",
                evidence_reference=ev_ref,
                validation_status="inferred",
            )

        for parent in _split_refs(row.get("Parents_Ref_List")):
            _add_edge(
                edges,
                seen,
                visual_apps,
                source_id=_map_id(parent),
                target_id=oid,
                rel_type="PARENT_OF",
                rel_type_raw="Parents_Ref_List",
                evidence_source="visual_group",
                evidence_reference=ev_ref,
                validation_status="inferred",
            )

        poid = _clean(row.get("POID"))
        if poid:
            _add_edge(
                edges,
                seen,
                visual_apps,
                source_id=_map_id(poid),
                target_id=oid,
                rel_type="PARENT_OF",
                rel_type_raw="POID",
                evidence_source="visual_group",
                evidence_reference=ev_ref,
                validation_status="inferred",
            )


def build_relationships(
    store: Store,
    baas_rows: list[dict[str, Any]],
    visual_rows: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Build normalized relationship edges and unresolved references."""
    known_apps = {a["application_id"] for a in store.list_applications()}
    known_services = {s["service_id"] for s in store.list_services()}
    server_index = _ServerIndex(store)

    edges: list[dict[str, Any]] = []
    seen: set[_EdgeKey] = set()
    unresolved: list[dict[str, Any]] = []

    _process_baas_rows(
        baas_rows, known_apps, known_services, server_index, edges, seen, unresolved
    )
    _process_visual_rows(visual_rows, known_apps, server_index, edges, seen)

    return edges, unresolved


def ingest_relationships(
    store: Store,
    baas_rows: list[dict[str, Any]],
    visual_rows: list[dict[str, Any]],
) -> tuple[int, int]:
    """Build and persist relationships and unresolved references in ``store``."""
    rels, unresolved = build_relationships(store, baas_rows, visual_rows)
    store.replace_relationships(rels)
    store.replace_unresolved_references(unresolved)
    return len(rels), len(unresolved)


def resolve(store: Store, apm_id: str) -> dict[str, Any] | None:
    """Resolve an application ID into its services, servers, unresolved refs, and edges."""
    app = store.get_application(apm_id)
    if app is None:
        return None

    known_apps = {a["application_id"] for a in store.list_applications()}
    all_relationships = store.list_relationships()

    services_by_id: dict[str, dict[str, Any]] = {}
    for edge in all_relationships:
        if edge["source_id"] != apm_id or edge["rel_type"] != "CONSUMES_SERVICE":
            continue
        svc_id = edge["target_id"]
        if svc_id in services_by_id:
            continue
        svc = store.get_service(svc_id)
        services_by_id[svc_id] = {
            "service_id": svc_id,
            "service_name": svc["service_name"] if svc is not None else "",
            "environment": svc["environment"] if svc is not None else None,
            "evidence_source": edge["evidence_source"],
            "evidence_reference": edge["evidence_reference"],
            "rel_type": edge["rel_type"],
            "rel_type_raw": edge["rel_type_raw"],
            "validation_status": edge["validation_status"],
        }

    service_ids = set(services_by_id)
    servers_by_id: dict[str, dict[str, Any]] = {}
    for edge in all_relationships:
        if (
            edge["source_id"] not in service_ids
            or edge["rel_type"] != "DEPENDS_ON"
            or edge["validation_status"] != "confirmed"
            or edge["evidence_source"] != "baas"
        ):
            continue
        rid = edge["target_id"]
        if rid in servers_by_id:
            continue
        srv = store.get_server(rid)
        if srv is None:
            continue
        servers_by_id[rid] = {
            **srv,
            "service_id": edge["source_id"],
            "evidence_source": edge["evidence_source"],
            "evidence_reference": edge["evidence_reference"],
            "rel_type": edge["rel_type"],
            "rel_type_raw": edge["rel_type_raw"],
            "validation_status": edge["validation_status"],
        }

    servers_current = [s for s in servers_by_id.values() if s["status"] == "operational"]
    servers_retired = [
        s for s in servers_by_id.values() if s["status"] in ("retired", "decommissioned")
    ]

    relevant_ids = {apm_id} | service_ids | set(servers_by_id)
    relevant_edges = [
        edge
        for edge in all_relationships
        if (edge["source_id"] in relevant_ids or edge["target_id"] in relevant_ids)
        and not (edge["source_id"] in known_apps and edge["target_id"] in known_apps)
    ]

    return {
        "application": {
            "application_id": app["application_id"],
            "application_name": app["application_name"],
            "environment": app["environment"],
            "criticality": app["criticality"],
            "disposition": app["disposition"],
        },
        "services": list(services_by_id.values()),
        "servers_current": servers_current,
        "servers_retired": servers_retired,
        "unresolved": store.list_unresolved_references(application_id=apm_id),
        "edges": relevant_edges,
    }
