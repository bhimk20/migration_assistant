"""Phase 3: Shared infrastructure detection and per-application peer queries."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from app.dependency.store import Store

SHARED_INFRASTRUCTURE_REL = "SHARED_INFRASTRUCTURE"
VALIDATION_NOTE = (
    "Shared-resource associations are candidates until validated against source records; "
    "shared infrastructure is not a confirmed application dependency."
)
_RETIRED_STATUSES = frozenset({"retired", "decommissioned"})


def _norm(value: str | None) -> str:
    return (value or "").strip().lower()


def _review_match_sets(
    reviews: list[dict[str, Any]],
) -> tuple[set[str], set[str], set[str], set[str]]:
    """Return lowercased (short_names, fqdns, serials) and exact resource_ids from reviews."""
    short_names: set[str] = set()
    fqdns: set[str] = set()
    serials: set[str] = set()
    resource_ids: set[str] = set()

    for rev in reviews:
        if sn := _norm(rev.get("short_name")):
            short_names.add(sn)
        detail = rev.get("detail") or {}
        for cand in detail.get("candidates", []):
            if sn := _norm(cand.get("short_name")):
                short_names.add(sn)
            if fqdn := _norm(cand.get("fqdn")):
                fqdns.add(fqdn)
            if serial := _norm(cand.get("serial")):
                serials.add(serial)
            if rid := (cand.get("resource_id") or "").strip():
                resource_ids.add(rid)

    return short_names, fqdns, serials, resource_ids


def _server_identity_status(
    server: dict[str, Any],
    members: list[dict[str, Any]],
    review_sets: tuple[set[str], set[str], set[str], set[str]],
) -> str:
    """Return 'in review' if the server or any member matches a match_reviews item."""
    rev_names, rev_fqdns, rev_serials, rev_rids = review_sets
    if server["resource_id"] in rev_rids:
        return "in review"
    if _norm(server.get("hostname")) in rev_names:
        return "in review"
    if (fqdn := _norm(server.get("fqdn"))) and fqdn in rev_fqdns:
        return "in review"

    for member in members:
        if (sn := _norm(member.get("short_name"))) and sn in rev_names:
            return "in review"
        if (mfqdn := _norm(member.get("fqdn"))) and mfqdn in rev_fqdns:
            return "in review"
        if (serial := _norm(member.get("serial"))) and serial in rev_serials:
            return "in review"

    return "matched"


def _combine_evidence(edges: list[dict[str, Any]], fallback_ref: str) -> tuple[str, str]:
    """Combine evidence_source and evidence_reference across edges, preserving order."""
    sources: list[str] = []
    refs: list[str] = []
    for edge in edges:
        src = (edge.get("evidence_source") or "").strip()
        if src and src not in sources:
            sources.append(src)
        ref = (edge.get("evidence_reference") or "").strip()
        if ref and ref not in refs:
            refs.append(ref)
    return (", ".join(sources) or "baas", "; ".join(refs) or fallback_ref)


def detect_shared_infrastructure(
    store: Store,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Detect shared servers across applications and persist shared_resources & application_peers."""
    servers = store.list_servers()
    consumes_edges = store.list_relationships(
        rel_type="CONSUMES_SERVICE", validation_status="confirmed"
    )
    depends_edges = store.list_relationships(
        rel_type="DEPENDS_ON", validation_status="confirmed"
    )
    reviews = store.list_reviews()
    applications = store.list_applications()
    services = store.list_services()
    source_records = store.list_source_records()

    app_ids_known = {a["application_id"] for a in applications}
    svc_ids_known = {s["service_id"] for s in services}

    source_by_res: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for rec in source_records:
        if rec.get("resource_id"):
            source_by_res[rec["resource_id"]].append(rec)

    review_sets = _review_match_sets(reviews)

    # service_id -> list of (app_id, consumes_edge)
    apps_by_service: dict[str, list[tuple[str, dict[str, Any]]]] = defaultdict(list)
    for edge in consumes_edges:
        app_id = edge["source_id"]
        svc_id = edge["target_id"]
        if app_id in app_ids_known and svc_id in svc_ids_known:
            apps_by_service[svc_id].append((app_id, edge))

    # resource_id -> list of (svc_id, depends_edge)
    services_by_server: dict[str, list[tuple[str, dict[str, Any]]]] = defaultdict(list)
    for edge in depends_edges:
        svc_id = edge["source_id"]
        rid = edge["target_id"]
        if svc_id in svc_ids_known:
            services_by_server[rid].append((svc_id, edge))

    shared_rows: list[dict[str, Any]] = []
    peer_rows: list[dict[str, Any]] = []

    for srv in servers:
        rid = srv["resource_id"]
        identity_status = _server_identity_status(srv, source_by_res.get(rid, []), review_sets)

        # Deduplicate by (app_id, svc_id) so repeated source rows don't duplicate peer paths.
        seen_app_svc: dict[tuple[str, str], tuple[dict[str, Any], dict[str, Any]]] = {}
        for svc_id, dep_edge in services_by_server.get(rid, []):
            for app_id, cons_edge in apps_by_service.get(svc_id, []):
                seen_app_svc.setdefault((app_id, svc_id), (cons_edge, dep_edge))

        app_svc_entries = sorted(seen_app_svc.items(), key=lambda item: item[0])
        distinct_apps = sorted({app_id for (app_id, _), _ in app_svc_entries})
        distinct_services = sorted({svc_id for (_, svc_id), _ in app_svc_entries})
        distinct_app_count = len(distinct_apps)

        status = _norm(srv.get("status"))
        is_operational = status == "operational"
        is_retired = status in _RETIRED_STATUSES
        is_shared = is_operational and distinct_app_count > 1
        is_retired_only = is_retired and distinct_app_count > 1

        shared_rows.append(
            {
                "resource_id": rid,
                "distinct_app_count": distinct_app_count,
                "app_ids": distinct_apps,
                "service_ids": distinct_services,
                "is_shared": is_shared,
                "identity_status": identity_status,
                "is_retired_only": is_retired_only,
            }
        )

        if not (is_shared or is_retired_only):
            continue

        for (app_id, svc_a), (cons_a, dep_a) in app_svc_entries:
            for (peer_app_id, svc_b), (cons_b, dep_b) in app_svc_entries:
                if app_id == peer_app_id:
                    continue
                path = [app_id, svc_a, rid, svc_b, peer_app_id]
                ev_source, ev_ref = _combine_evidence(
                    [cons_a, dep_a, dep_b, cons_b],
                    fallback_ref=f"{app_id}->{svc_a}->{rid}<-{svc_b}<-{peer_app_id}",
                )
                peer_rows.append(
                    {
                        "app_id": app_id,
                        "peer_app_id": peer_app_id,
                        "shared_resource_id": rid,
                        "path": path,
                        "relationship": SHARED_INFRASTRUCTURE_REL,
                        "evidence_source": ev_source,
                        "evidence_reference": ev_ref,
                        "validation_status": "inferred",
                        "is_retired_history": is_retired_only,
                    }
                )

    store.replace_shared_resources(shared_rows)
    store.replace_application_peers(peer_rows)
    return shared_rows, peer_rows


def _ownership_fields(records: list[dict[str, Any]]) -> tuple[str | None, str | None]:
    """Extract (environment, support_group) from BA-AS first, then CMDB source records."""
    environment: str | None = None
    support_group: str | None = None

    for source_name, env_key, sg_key in (
        ("baas", "u_server_1.environment", "u_server_1.support_group"),
        ("cmdb", "environment", "support_group"),
    ):
        for rec in records:
            if rec.get("source") != source_name:
                continue
            extra = rec.get("extra") or {}
            if environment is None and (val := (extra.get(env_key) or "").strip()):
                environment = val
            if support_group is None and (val := (extra.get(sg_key) or "").strip()):
                support_group = val

    return environment, support_group


def _build_resource_entries(
    store: Store,
    peers: list[dict[str, Any]],
    servers_by_id: dict[str, dict[str, Any]],
    shared_by_id: dict[str, dict[str, Any]],
    apps_by_id: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    peers_by_res: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for peer in peers:
        peers_by_res[peer["shared_resource_id"]].append(peer)

    entries: list[dict[str, Any]] = []
    for rid in sorted(peers_by_res):
        srv = servers_by_id.get(rid, {})
        shared = shared_by_id.get(rid, {})
        environment, support_group = _ownership_fields(store.list_source_records(resource_id=rid))
        peer_list = [
            {
                "peer_app_id": p["peer_app_id"],
                "peer_app_name": apps_by_id.get(p["peer_app_id"], {}).get(
                    "application_name", p["peer_app_id"]
                ),
                "path": p["path"],
                "relationship": p["relationship"],
                "evidence_source": p["evidence_source"],
                "evidence_reference": p["evidence_reference"],
                "validation_status": p["validation_status"],
            }
            for p in peers_by_res[rid]
        ]
        entries.append(
            {
                "resource_id": rid,
                "hostname": srv.get("hostname"),
                "fqdn": srv.get("fqdn"),
                "ip_address": srv.get("ip_address"),
                "status": srv.get("status"),
                "identity_status": shared.get("identity_status", "matched"),
                "distinct_app_count": shared.get("distinct_app_count", 0),
                "environment": environment,
                "support_group": support_group,
                "peers": peer_list,
            }
        )
    return entries


def get_application_shared(store: Store, apm_id: str) -> dict[str, Any] | None:
    """Return shared infrastructure and peer applications for an application, or None."""
    app = store.get_application(apm_id)
    if app is None:
        return None

    apps_by_id = {a["application_id"]: a for a in store.list_applications()}
    servers_by_id = {s["resource_id"]: s for s in store.list_servers()}
    shared_by_id = {r["resource_id"]: r for r in store.list_shared_resources()}
    all_peers = store.list_application_peers(app_id=apm_id, include_retired_history=True)

    current_peers = [p for p in all_peers if not p["is_retired_history"]]
    retired_peers = [p for p in all_peers if p["is_retired_history"]]

    return {
        "application_id": apm_id,
        "application_name": app["application_name"],
        "validation_note": VALIDATION_NOTE,
        "shared_resources": _build_resource_entries(
            store, current_peers, servers_by_id, shared_by_id, apps_by_id
        ),
        "retired_shared_history": _build_resource_entries(
            store, retired_peers, servers_by_id, shared_by_id, apps_by_id
        ),
    }
