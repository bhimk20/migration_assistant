"""Phase 7: Rule-based migration group recommendations and Excel findings export.

Produces explainable, rule-based migration group recommendations for each
application from Phases 3-6 evidence. Recommendations are always created with
``review_status = "proposed"`` and never force group membership from shared
infrastructure alone.
"""

from __future__ import annotations

import hashlib
import io
import re
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from openpyxl import Workbook

from app.dependency.store import Store

PROPOSED_STATUS = "proposed"

_CRITICALITY_MARKERS = ("critical", "high", "tier 1", "tier-1", "p1")

_DB_PATTERN = re.compile(
    r"(?<!cm)(?:database|sql|oracle|postgres|mysql|mongo|mariadb|db2|\bdb|db(?:\d+|srv))"
)

_NETWORK_KEYWORDS = (
    "network",
    "firewall",
    "load balancer",
    "loadbalancer",
    "load_balancer",
    "f5",
    "netscaler",
    "router",
    "switch",
    "proxy",
    "vpn",
    "dns",
    "gateway",
    "esb",
    "integration",
    "routing",
    "bgp",
    "vlan",
)

_MONITORING_KEYWORDS = (
    "monitor",
    "monitoring",
    "splunk",
    "datadog",
    "dynatrace",
    "newrelic",
    "new relic",
    "nagios",
    "zabbix",
    "prometheus",
    "grafana",
    "solarwinds",
    "scom",
    "appdynamics",
    "observability",
    "telemetry",
    "syslog",
    "kibana",
    "logicmonitor",
    "icinga",
)


@dataclass(frozen=True)
class GroupingContext:
    """Immutable snapshot of Phase 1-6 data used by pure grouping rules."""

    apps_by_id: dict[str, dict[str, Any]]
    classifications_by_app: dict[str, list[dict[str, Any]]]
    peers_by_app: dict[str, list[dict[str, Any]]]
    shared_resources_by_id: dict[str, dict[str, Any]]
    servers_by_id: dict[str, dict[str, Any]]
    source_records_by_res: dict[str, list[dict[str, Any]]]
    components_by_res: dict[str, list[dict[str, Any]]]
    relationships: list[dict[str, Any]]


@dataclass(frozen=True)
class GroupingRule:
    """One inspectable, deterministic migration grouping rule."""

    rule_id: str
    recommendation: str
    description: str
    evaluate: Callable[[dict[str, Any], GroupingContext], list[dict[str, Any]]]


def _deterministic_group_id(
    rule_id: str,
    application_id: str,
    related_application_id: str | None,
) -> str:
    payload = f"{rule_id}|{application_id}|{related_application_id or ''}"
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]
    return f"MG-{digest}"


def _make_row(
    *,
    rule_id: str,
    application_id: str,
    related_application_id: str | None,
    reason: str,
    evidence: list[str],
    recommendation: str,
) -> dict[str, Any]:
    cleaned_evidence = [e.strip() for e in evidence if e and e.strip()]
    if not cleaned_evidence:
        cleaned_evidence = [f"rule:{rule_id}:application:{application_id}"]
    return {
        "group_id": _deterministic_group_id(rule_id, application_id, related_application_id),
        "application_id": application_id,
        "related_application_id": related_application_id,
        "reason": reason,
        "evidence": list(dict.fromkeys(cleaned_evidence)),
        "recommendation": recommendation,
        "rule_id": rule_id,
        "review_status": PROPOSED_STATUS,
    }


def _is_high_or_critical(app: dict[str, Any] | None) -> bool:
    if not app:
        return False
    crit = (app.get("criticality") or "").strip().lower()
    return any(marker in crit for marker in _CRITICALITY_MARKERS)


def _resource_text_blobs(res_id: str, ctx: GroupingContext) -> list[str]:
    blobs: list[str] = []
    server = ctx.servers_by_id.get(res_id)
    if server:
        for field in ("hostname", "fqdn", "os"):
            if val := (server.get(field) or "").strip():
                blobs.append(val.lower())
    for rec in ctx.source_records_by_res.get(res_id, ()):
        for val in (rec.get("extra") or {}).values():
            if text := str(val).strip():
                blobs.append(text.lower())
    for comp in ctx.components_by_res.get(res_id, ()):
        for field in ("component_type", "technology"):
            if val := (comp.get(field) or "").strip():
                blobs.append(val.lower())
    return blobs


def _classify_shared_resource(res_id: str, peer: dict[str, Any], ctx: GroupingContext) -> str:
    """Classify a shared resource into ``db``, ``network``, ``monitoring``, or ``app_server``."""
    components = ctx.components_by_res.get(res_id, ())
    comp_types = {(c.get("component_type") or "").strip().lower() for c in components}

    # 1. Database component or DB server
    if "database" in comp_types:
        return "db"
    server = ctx.servers_by_id.get(res_id)
    if server:
        hostname = (server.get("hostname") or "").lower()
        os_name = (server.get("os") or "").lower()
        if _DB_PATTERN.search(hostname) or _DB_PATTERN.search(os_name):
            return "db"
    for rec in ctx.source_records_by_res.get(res_id, ()):
        for val in (rec.get("extra") or {}).values():
            if _DB_PATTERN.search(str(val).lower()):
                return "db"

    blobs = _resource_text_blobs(res_id, ctx)

    # 2. Network / integration / routing infrastructure
    if "integration" in comp_types or "network" in comp_types:
        return "network"
    if any(kw in blob for blob in blobs for kw in _NETWORK_KEYWORDS):
        return "network"

    # 3. Monitoring infrastructure
    if "monitoring" in comp_types:
        return "monitoring"
    if any(kw in blob for blob in blobs for kw in _MONITORING_KEYWORDS):
        return "monitoring"
    peer_rel = (peer.get("relationship") or "").lower()
    peer_ref = (peer.get("evidence_reference") or "").lower()
    if "monitoring" in peer_rel or "monitoring" in peer_ref:
        return "monitoring"
    for app_id in (peer.get("app_id"), peer.get("peer_app_id")):
        peer_app = ctx.apps_by_id.get(app_id or "")
        if peer_app:
            app_text = " ".join(
                str(peer_app.get(f) or "").lower()
                for f in (
                    "application_name",
                    "application_category",
                    "application_type",
                    "short_description",
                )
            )
            if "monitoring" in app_text:
                return "monitoring"

    # 4. Application / general server
    return "app_server"


def _merge_rows_by_key(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Merge rows sharing (rule_id, application_id, related_application_id)."""
    merged: dict[tuple[str, str, str | None], dict[str, Any]] = {}
    for row in rows:
        key = (row["rule_id"], row["application_id"], row["related_application_id"])
        if key not in merged:
            merged[key] = row
        else:
            existing = merged[key]
            existing["evidence"] = list(dict.fromkeys(existing["evidence"] + row["evidence"]))
    return list(merged.values())


# ----- Pure rule evaluators -----


def _eval_confirmed_critical(
    app: dict[str, Any], ctx: GroupingContext
) -> list[dict[str, Any]]:
    app_id = app["application_id"]
    rows: list[dict[str, Any]] = []
    for cls in ctx.classifications_by_app.get(app_id, ()):
        if cls.get("category") != "confirmed":
            continue
        other_id = cls["target_id"] if cls["source_id"] == app_id else cls["source_id"]
        related_app = ctx.apps_by_id.get(other_id)
        related_app_id = other_id if related_app is not None else None

        explicit_critical = "critical" in " ".join(
            str(cls.get(f) or "").lower() for f in ("reason", "relationship_basis")
        )
        if not (
            explicit_critical
            or _is_high_or_critical(app)
            or _is_high_or_critical(related_app)
        ):
            continue

        ev_ref = (cls.get("evidence_reference") or "").strip()
        ev_src = (cls.get("evidence_source") or "").strip()
        evidence = [
            ev_ref or f"dependency_classification:{cls['source_id']}->{cls['target_id']}",
            f"dependency_classification:{ev_src}:{cls['source_id']}->{cls['target_id']}",
        ]
        rows.append(
            _make_row(
                rule_id="GRP-CONFIRMED-CRITICAL",
                application_id=app_id,
                related_application_id=related_app_id,
                reason=(
                    f"Confirmed critical application dependency between {app_id} and "
                    f"{other_id} ({cls.get('relationship_basis', 'confirmed')})."
                ),
                evidence=evidence,
                recommendation="Assess coordinated migration",
            )
        )
    return _merge_rows_by_key(rows)


def _eval_shared_peer_kind(
    app: dict[str, Any],
    ctx: GroupingContext,
    *,
    target_kind: str,
    rule_id: str,
    recommendation: str,
    reason_prefix: str,
) -> list[dict[str, Any]]:
    app_id = app["application_id"]
    rows: list[dict[str, Any]] = []
    for peer in ctx.peers_by_app.get(app_id, ()):
        if peer.get("is_retired_history"):
            continue
        res_id = peer["shared_resource_id"]
        sr = ctx.shared_resources_by_id.get(res_id)
        if sr and sr.get("is_retired_only"):
            continue
        server = ctx.servers_by_id.get(res_id)
        if server and (server.get("status") or "").lower() in {"retired", "decommissioned"}:
            continue
        if _classify_shared_resource(res_id, peer, ctx) != target_kind:
            continue

        peer_app_id = peer["peer_app_id"]
        related_app_id = peer_app_id if peer_app_id != app_id else None
        ev_ref = (peer.get("evidence_reference") or "").strip()
        evidence = [f"shared_resource:{res_id}"]
        if ev_ref:
            evidence.append(ev_ref)

        rows.append(
            _make_row(
                rule_id=rule_id,
                application_id=app_id,
                related_application_id=related_app_id,
                reason=(
                    f"{reason_prefix} on shared resource {res_id} with {peer_app_id}; "
                    "assessment recommendation only (shared infrastructure does not force "
                    "migration group membership)."
                ),
                evidence=evidence,
                recommendation=recommendation,
            )
        )
    return _merge_rows_by_key(rows)


def _eval_shared_db(app: dict[str, Any], ctx: GroupingContext) -> list[dict[str, Any]]:
    return _eval_shared_peer_kind(
        app,
        ctx,
        target_kind="db",
        rule_id="GRP-SHARED-DB",
        recommendation="Investigate joint migration",
        reason_prefix="Shared database infrastructure detected",
    )


def _eval_shared_app_server(app: dict[str, Any], ctx: GroupingContext) -> list[dict[str, Any]]:
    return _eval_shared_peer_kind(
        app,
        ctx,
        target_kind="app_server",
        rule_id="GRP-SHARED-APP-SERVER",
        recommendation="Evaluate separation or coordinated migration",
        reason_prefix="Shared application server detected",
    )


def _eval_shared_network(app: dict[str, Any], ctx: GroupingContext) -> list[dict[str, Any]]:
    return _eval_shared_peer_kind(
        app,
        ctx,
        target_kind="network",
        rule_id="GRP-SHARED-NETWORK",
        recommendation="Assess connectivity and routing impacts",
        reason_prefix="Shared network or integration infrastructure detected",
    )


def _eval_shared_monitoring(app: dict[str, Any], ctx: GroupingContext) -> list[dict[str, Any]]:
    return _eval_shared_peer_kind(
        app,
        ctx,
        target_kind="monitoring",
        rule_id="GRP-SHARED-MONITORING",
        recommendation="Plan monitoring continuity",
        reason_prefix="Shared monitoring infrastructure detected",
    )


def _eval_unknown_validation(app: dict[str, Any], ctx: GroupingContext) -> list[dict[str, Any]]:
    app_id = app["application_id"]
    app_cls = ctx.classifications_by_app.get(app_id, ())
    has_confirmed = any(c.get("category") == "confirmed" for c in app_cls)
    unknown_rows = [c for c in app_cls if c.get("category") == "unknown"]
    if has_confirmed or not unknown_rows:
        return []

    evidence = [
        (c.get("evidence_reference") or f"dependency_classification:unknown:{app_id}").strip()
        for c in unknown_rows
    ]
    return [
        _make_row(
            rule_id="GRP-UNKNOWN-VALIDATION",
            application_id=app_id,
            related_application_id=None,
            reason=(
                f"Application {app_id} has unresolved Unknown dependency evidence and no "
                "confirmed dependencies; validate missing evidence before independent migration."
            ),
            evidence=evidence,
            recommendation="Validate missing dependency evidence before independent migration",
        )
    ]


def _eval_no_dep(app: dict[str, Any], ctx: GroupingContext) -> list[dict[str, Any]]:
    app_id = app["application_id"]
    app_cls = ctx.classifications_by_app.get(app_id, ())
    has_any_classification = any(
        c.get("category") in ("confirmed", "potential", "unknown") for c in app_cls
    )
    has_active_peers = any(
        not p.get("is_retired_history") for p in ctx.peers_by_app.get(app_id, ())
    )
    if has_any_classification or has_active_peers:
        return []

    evidence = [f"application:{app_id}:no_dependencies_identified"]
    if app.get("source_file"):
        evidence.append(f"{app['source_file']}:row={app.get('source_row', '')}")
    return [
        _make_row(
            rule_id="GRP-NO-DEP",
            application_id=app_id,
            related_application_id=None,
            reason=(
                f"No confirmed, potential, or unknown dependencies identified for {app_id}; "
                "independent migration may be feasible, subject to validation."
            ),
            evidence=evidence,
            recommendation="Independent migration may be feasible, subject to validation",
        )
    ]


GROUPING_RULES: tuple[GroupingRule, ...] = (
    GroupingRule(
        rule_id="GRP-CONFIRMED-CRITICAL",
        recommendation="Assess coordinated migration",
        description=(
            "Confirmed critical application dependency where either application has "
            "high/critical criticality or the dependency is explicitly critical."
        ),
        evaluate=_eval_confirmed_critical,
    ),
    GroupingRule(
        rule_id="GRP-SHARED-DB",
        recommendation="Investigate joint migration",
        description="Non-retired shared database component or database server peer.",
        evaluate=_eval_shared_db,
    ),
    GroupingRule(
        rule_id="GRP-SHARED-APP-SERVER",
        recommendation="Evaluate separation or coordinated migration",
        description="Non-retired shared application or general server peer.",
        evaluate=_eval_shared_app_server,
    ),
    GroupingRule(
        rule_id="GRP-SHARED-NETWORK",
        recommendation="Assess connectivity and routing impacts",
        description="Shared resource or component classified as network/integration/routing.",
        evaluate=_eval_shared_network,
    ),
    GroupingRule(
        rule_id="GRP-SHARED-MONITORING",
        recommendation="Plan monitoring continuity",
        description="Shared resource used for monitoring or monitoring platform.",
        evaluate=_eval_shared_monitoring,
    ),
    GroupingRule(
        rule_id="GRP-UNKNOWN-VALIDATION",
        recommendation="Validate missing dependency evidence before independent migration",
        description="Unknown dependency evidence present and no confirmed dependency.",
        evaluate=_eval_unknown_validation,
    ),
    GroupingRule(
        rule_id="GRP-NO-DEP",
        recommendation="Independent migration may be feasible, subject to validation",
        description="No confirmed, potential, or unknown dependencies identified.",
        evaluate=_eval_no_dep,
    ),
)


def _build_context(store: Store) -> GroupingContext:
    apps = store.list_applications()
    apps_by_id = {a["application_id"]: a for a in apps}

    classifications_by_app: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for cls in store.list_dependency_classifications():
        src = cls["source_id"]
        tgt = cls["target_id"]
        if src in apps_by_id:
            classifications_by_app[src].append(cls)
        if tgt in apps_by_id and tgt != src:
            classifications_by_app[tgt].append(cls)

    peers_by_app: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for peer in store.list_application_peers(include_retired_history=False):
        peers_by_app[peer["app_id"]].append(peer)

    shared_resources_by_id = {sr["resource_id"]: sr for sr in store.list_shared_resources()}
    servers_by_id = {srv["resource_id"]: srv for srv in store.list_servers()}

    source_records_by_res: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for rec in store.list_source_records():
        if rec.get("resource_id"):
            source_records_by_res[rec["resource_id"]].append(rec)

    components_by_res: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for comp in store.list_components():
        if comp.get("resource_id"):
            components_by_res[comp["resource_id"]].append(comp)

    relationships = store.list_relationships()

    return GroupingContext(
        apps_by_id=apps_by_id,
        classifications_by_app=dict(classifications_by_app),
        peers_by_app=dict(peers_by_app),
        shared_resources_by_id=shared_resources_by_id,
        servers_by_id=servers_by_id,
        source_records_by_res=dict(source_records_by_res),
        components_by_res=dict(components_by_res),
        relationships=relationships,
    )


def generate_migration_groups(store: Store) -> list[dict[str, Any]]:
    """Evaluate all grouping rules for every application and persist to ``migration_groups``."""
    ctx = _build_context(store)
    rows: list[dict[str, Any]] = []
    for app_id in sorted(ctx.apps_by_id):
        app = ctx.apps_by_id[app_id]
        for rule in GROUPING_RULES:
            rows.extend(rule.evaluate(app, ctx))

    store.replace_migration_groups(rows)
    return rows


def get_application_migration_groups(store: Store, apm_id: str) -> dict[str, Any] | None:
    """Return migration group recommendations for ``apm_id``, or ``None`` if unknown."""
    app = store.get_application(apm_id)
    if app is None:
        return None
    recommendations = store.list_migration_groups(application_id=apm_id)
    return {
        "application_id": apm_id,
        "application_name": app["application_name"],
        "recommendations": recommendations,
    }


def export_findings_xlsx(store: Store) -> bytes:
    """Generate an in-memory ``.xlsx`` workbook of relationships, shared resources, and groups."""
    wb = Workbook()

    # Sheet 1: Relationships
    ws_rel = wb.active
    ws_rel.title = "Relationships"
    ws_rel.append(
        [
            "source_id",
            "target_id",
            "rel_type",
            "rel_type_raw",
            "evidence_source",
            "evidence_reference",
            "validation_status",
        ]
    )
    for rel in store.list_relationships():
        ws_rel.append(
            [
                rel.get("source_id"),
                rel.get("target_id"),
                rel.get("rel_type"),
                rel.get("rel_type_raw"),
                rel.get("evidence_source"),
                rel.get("evidence_reference"),
                rel.get("validation_status"),
            ]
        )

    # Sheet 2: Shared Resources
    ws_sr = wb.create_sheet(title="Shared Resources")
    ws_sr.append(
        [
            "resource_id",
            "distinct_app_count",
            "app_ids",
            "service_ids",
            "is_shared",
            "identity_status",
        ]
    )
    for sr in store.list_shared_resources():
        ws_sr.append(
            [
                sr.get("resource_id"),
                sr.get("distinct_app_count"),
                ", ".join(sr.get("app_ids") or []),
                ", ".join(sr.get("service_ids") or []),
                bool(sr.get("is_shared")),
                sr.get("identity_status"),
            ]
        )

    # Sheet 3: Recommendations
    ws_rec = wb.create_sheet(title="Recommendations")
    ws_rec.append(
        [
            "group_id",
            "application_id",
            "related_application_id",
            "rule_id",
            "recommendation",
            "reason",
            "evidence",
            "review_status",
        ]
    )
    for rec in store.list_migration_groups():
        ws_rec.append(
            [
                rec.get("group_id"),
                rec.get("application_id"),
                rec.get("related_application_id"),
                rec.get("rule_id"),
                rec.get("recommendation"),
                rec.get("reason"),
                "; ".join(rec.get("evidence") or []),
                rec.get("review_status"),
            ]
        )

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
