"""Phase 5: Application Decomposition.

Classifies operational servers behind each application into infrastructure-oriented
technical components: Web, Application, Database, Batch, Integration, and Shared
platform. Weak or free-text evidence produces ``validation_status="candidate"``;
``"confirmed"`` requires both a verified technology attribute and an agreeing
service/role attribute.

Decomposition does not create dependency edges.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from app.dependency.store import Store

COMPONENT_TIERS: tuple[str, ...] = (
    "Web",
    "Application",
    "Database",
    "Batch",
    "Integration",
    "Shared platform",
)

# Generic CMDB server classes that identify OS family only, not an explicit tier role.
_GENERIC_SERVER_CLASSES = frozenset(
    {
        "cmdb_ci_server",
        "cmdb_ci_linux_server",
        "cmdb_ci_win_server",
        "cmdb_ci_unix_server",
        "cmdb_ci_aix_server",
        "cmdb_ci_solaris_server",
    }
)

_VERIFIED_TECH_FIELDS = (
    "sys_class_name",
    "u_server_1.sys_class_name",
    "os",
    "os_version",
    "u_server_1.os_version",
    "technology_stack",
    "platform",
    "Aggregated: Preferred OS: Full String",
    "Aggregated: Preferred Device Type",
)

_ROLE_FIELDS = (
    "service_classification",
    "application_type",
    "architecture_type",
    "application_category",
    "sys_class_name",
)

# Keywords in service/role attributes that indicate compatibility with each tier.
_TIER_ROLE_HINTS: dict[str, tuple[str, ...]] = {
    "Web": ("web", "http", "frontend", "front-end", "portal", "ui", "presentation"),
    "Application": (
        "application",
        "app",
        "business",
        "custom",
        "monolith",
        "three-tier",
        "n-tier",
        "microservice",
        "cots",
        "middleware",
    ),
    "Database": ("database", "db", "data", "rdbms", "storage"),
    "Batch": ("batch", "etl", "scheduler", "job", "cron"),
    "Integration": ("integration", "messaging", "api", "esb", "broker", "event"),
    "Shared platform": (
        "platform",
        "shared",
        "infrastructure",
        "container",
        "kubernetes",
        "virtualization",
        "hypervisor",
    ),
}

# Explicit tier indicators in service_classification / application_category that
# contradict other tiers if they name a different tier.
_EXCLUSIVE_ROLE_MARKERS: dict[str, tuple[str, ...]] = {
    "Web": ("web service", "web application", "frontend"),
    "Database": ("database service", "database", "db service"),
    "Batch": ("batch service", "batch", "etl"),
    "Integration": ("integration service", "messaging", "esb"),
    "Shared platform": ("shared platform", "platform service"),
}


@dataclass(frozen=True)
class DecompositionRule:
    """One deterministic classification rule in ``DECOMPOSITION_RULES``."""

    rule_id: str
    component_type: str
    keywords: tuple[str, ...] = ()
    sys_class_prefixes: tuple[str, ...] = ()
    default_validation: str = "candidate"
    source_fields: tuple[str, ...] = _VERIFIED_TECH_FIELDS
    description: str = ""


DECOMPOSITION_RULES: tuple[DecompositionRule, ...] = (
    DecompositionRule(
        rule_id="DEC-SHARED-01",
        component_type="Shared platform",
        keywords=(
            "kubernetes",
            "openshift",
            "k8s",
            "vmware",
            "esxi",
            "vcenter",
            "platform host",
            "shared platform",
            "hypervisor",
        ),
        sys_class_prefixes=("cmdb_ci_esx", "cmdb_ci_vcenter", "cmdb_ci_k8s"),
        default_validation="candidate",
        source_fields=(
            "shared_resources.is_shared",
            "sys_class_name",
            "technology_stack",
            "platform",
            "os",
        ),
        description="Shared platform host, container/virtualization platform, or shared server.",
    ),
    DecompositionRule(
        rule_id="DEC-DB-01",
        component_type="Database",
        keywords=(
            "db2",
            "sql server",
            "mssql",
            "oracle",
            "postgresql",
            "postgres",
            "mysql",
            "mariadb",
            "mongodb",
            "database",
            "db server",
            "rdbms",
        ),
        sys_class_prefixes=("cmdb_ci_db",),
        default_validation="candidate",
        source_fields=_VERIFIED_TECH_FIELDS,
        description="Database engine or CMDB database CI class.",
    ),
    DecompositionRule(
        rule_id="DEC-WEB-01",
        component_type="Web",
        keywords=(
            "iis",
            "nginx",
            "apache",
            "httpd",
            "http server",
            "web server",
            "reverse proxy",
            "haproxy",
        ),
        sys_class_prefixes=("cmdb_ci_web",),
        default_validation="candidate",
        source_fields=_VERIFIED_TECH_FIELDS,
        description="Web / HTTP server or reverse proxy.",
    ),
    DecompositionRule(
        rule_id="DEC-INT-01",
        component_type="Integration",
        keywords=(
            "api gateway",
            "apigee",
            "kong",
            "mq",
            "ibm mq",
            "kafka",
            "rabbitmq",
            "esb",
            "mulesoft",
            "messaging",
            "integration",
            "service bus",
            "broker",
        ),
        sys_class_prefixes=("cmdb_ci_esb", "cmdb_ci_mq"),
        default_validation="candidate",
        source_fields=_VERIFIED_TECH_FIELDS,
        description="API gateway, messaging broker, ESB, or integration middleware.",
    ),
    DecompositionRule(
        rule_id="DEC-BATCH-01",
        component_type="Batch",
        keywords=(
            "batch",
            "autosys",
            "control-m",
            "cron",
            "scheduler",
            "etl",
            "informatica",
            "talend",
            "airflow",
            "job runner",
        ),
        sys_class_prefixes=(),
        default_validation="candidate",
        source_fields=_VERIFIED_TECH_FIELDS,
        description="Batch scheduler, ETL, or background job runner.",
    ),
    DecompositionRule(
        rule_id="DEC-APP-01",
        component_type="Application",
        keywords=(
            "java",
            ".net",
            "dotnet",
            "tomcat",
            "jboss",
            "websphere",
            "weblogic",
            "wildfly",
            "app server",
            "application server",
            "node.js",
            "nodejs",
            "python",
            "spring boot",
        ),
        sys_class_prefixes=("cmdb_ci_app_server", "cmdb_ci_java_server"),
        default_validation="candidate",
        source_fields=_VERIFIED_TECH_FIELDS,
        description="Application runtime or middleware server.",
    ),
    DecompositionRule(
        rule_id="DEC-APP-FALLBACK",
        component_type="Application",
        keywords=(),
        sys_class_prefixes=(),
        default_validation="candidate",
        source_fields=("servers.status",),
        description="Fallback for operational servers with no specific tier keyword.",
    ),
)

_SPECIFIC_RULES = tuple(r for r in DECOMPOSITION_RULES if r.rule_id != "DEC-APP-FALLBACK")
_FALLBACK_RULE = next(r for r in DECOMPOSITION_RULES if r.rule_id == "DEC-APP-FALLBACK")
_SHARED_RULE = next(r for r in DECOMPOSITION_RULES if r.rule_id == "DEC-SHARED-01")


def _contains_keyword(text: str, keyword: str) -> bool:
    """Case-insensitive boundary-aware keyword match."""
    if not text or not keyword:
        return False
    pattern = rf"(?<![a-z0-9]){re.escape(keyword.lower())}(?![a-z0-9])"
    return re.search(pattern, text.lower()) is not None


def _match_rule_in_text(rule: DecompositionRule, text: str) -> str | None:
    """Return the matched keyword/prefix if ``rule`` matches ``text``, else None."""
    if not text:
        return None
    lowered = text.strip().lower()
    for prefix in rule.sys_class_prefixes:
        if lowered.startswith(prefix):
            return text.strip()
    for kw in rule.keywords:
        if _contains_keyword(lowered, kw):
            return kw
    return None


def _collect_server_evidence(
    server: dict[str, Any],
    source_records: list[dict[str, Any]],
    app: dict[str, Any],
    service: dict[str, Any] | None,
    rel_evidence: tuple[str, str],
) -> tuple[list[tuple[str, str, str, str]], list[tuple[str, str, str, str]], list[tuple[str, str]]]:
    """Collect (field_name, value, ev_source, ev_ref) tuples for verified, weak, and role fields."""
    verified: list[tuple[str, str, str, str]] = []
    weak: list[tuple[str, str, str, str]] = []
    roles: list[tuple[str, str]] = []

    app_ref = (
        f"{app['source_file']}:{app['source_row']}"
        if app.get("source_file") and app.get("source_row") is not None
        else f"applications:{app['application_id']}"
    )

    for sr in source_records:
        sr_source = sr.get("source") or "cmdb"
        sr_ref = f"{sr['source_file']}:{sr['source_row']}"
        extra = sr.get("extra") or {}

        for key in ("sys_class_name", "u_server_1.sys_class_name"):
            val = str(extra.get(key) or "").strip()
            if val:
                verified.append((key, val, sr_source, sr_ref))
                if val.lower() not in _GENERIC_SERVER_CLASSES:
                    roles.append((key, val))

        for key in ("os_version", "u_server_1.os_version"):
            val = str(extra.get(key) or "").strip()
            if val:
                verified.append((key, val, sr_source, sr_ref))

        for key in (
            "Aggregated: Preferred OS: Full String",
            "Aggregated: Preferred Device Type",
        ):
            val = str(extra.get(key) or "").strip()
            if val:
                verified.append((key, val, sr_source, sr_ref))

        if sr.get("os"):
            verified.append(("os", str(sr["os"]).strip(), sr_source, sr_ref))

        if extra.get("short_description"):
            weak.append(("short_description", str(extra["short_description"]).strip(), sr_source, sr_ref))
        if sr.get("raw_name"):
            weak.append(("raw_name", str(sr["raw_name"]).strip(), sr_source, sr_ref))

    if server.get("os"):
        verified.append(("servers.os", str(server["os"]).strip(), rel_evidence[0], rel_evidence[1]))
    if server.get("hostname"):
        weak.append(("servers.hostname", str(server["hostname"]).strip(), rel_evidence[0], rel_evidence[1]))

    for field_name in ("technology_stack", "platform"):
        val = str(app.get(field_name) or "").strip()
        if val:
            verified.append((field_name, val, "arm", app_ref))

    if app.get("short_description"):
        weak.append(("applications.short_description", str(app["short_description"]).strip(), "arm", app_ref))

    if service and service.get("service_classification"):
        roles.append(("service_classification", str(service["service_classification"]).strip()))
    for field_name in ("application_type", "architecture_type", "application_category"):
        val = str(app.get(field_name) or "").strip()
        if val:
            roles.append((field_name, val))

    return verified, weak, roles


def _roles_agree_with_tier(component_type: str, roles: list[tuple[str, str]]) -> bool:
    """Return True only when at least one role attribute is present and agrees with ``component_type``."""
    if not roles:
        return False

    role_texts = [val.lower() for _, val in roles if val]
    if not role_texts:
        return False

    # Check for explicit contradiction from another tier's exclusive markers.
    for other_tier, markers in _EXCLUSIVE_ROLE_MARKERS.items():
        if other_tier == component_type:
            continue
        for text in role_texts:
            if any(_contains_keyword(text, marker) for marker in markers):
                return False

    # Explicit tier server class (non-generic sys_class_name) counts as role agreement.
    for field_name, val in roles:
        if field_name in ("sys_class_name", "u_server_1.sys_class_name"):
            return True

    hints = _TIER_ROLE_HINTS.get(component_type, ())
    return any(_contains_keyword(text, hint) for text in role_texts for hint in hints)


def _classify_server(
    app: dict[str, Any],
    service: dict[str, Any] | None,
    server: dict[str, Any],
    source_records: list[dict[str, Any]],
    is_shared: bool,
    rel_evidence: tuple[str, str],
) -> dict[str, Any]:
    """Classify one operational server for an application into a component dict."""
    verified, weak, roles = _collect_server_evidence(
        server, source_records, app, service, rel_evidence
    )

    default_source, default_ref = rel_evidence
    if source_records:
        sr0 = source_records[0]
        default_source = sr0.get("source") or default_source
        default_ref = f"{sr0['source_file']}:{sr0['source_row']}"

    # 1. Shared servers from shared_resources are always labelled Shared platform.
    if is_shared:
        matched_tech: str | None = None
        ev_source, ev_ref = default_source, default_ref
        for _, val, src, ref in verified:
            hit = _match_rule_in_text(_SHARED_RULE, val)
            if hit:
                matched_tech = hit
                ev_source, ev_ref = src, ref
                break
        validation = (
            "confirmed"
            if matched_tech is not None and _roles_agree_with_tier("Shared platform", roles)
            else "candidate"
        )
        return {
            "component_id": f"CMP-{app['application_id']}-{server['resource_id']}",
            "application_id": app["application_id"],
            "component_type": "Shared platform",
            "technology": matched_tech or server.get("os") or "Shared platform",
            "resource_id": server["resource_id"],
            "validation_status": validation,
            "rule_id": _SHARED_RULE.rule_id,
            "evidence_source": ev_source,
            "evidence_reference": ev_ref,
        }

    # 2. Check specific rules against verified technology attributes.
    for rule in _SPECIFIC_RULES:
        for _, val, src, ref in verified:
            hit = _match_rule_in_text(rule, val)
            if hit:
                validation = (
                    "confirmed"
                    if _roles_agree_with_tier(rule.component_type, roles)
                    else "candidate"
                )
                return {
                    "component_id": f"CMP-{app['application_id']}-{server['resource_id']}",
                    "application_id": app["application_id"],
                    "component_type": rule.component_type,
                    "technology": hit,
                    "resource_id": server["resource_id"],
                    "validation_status": validation,
                    "rule_id": rule.rule_id,
                    "evidence_source": src,
                    "evidence_reference": ref,
                }

    # 3. Check specific rules against free-text / weak attributes (always candidate).
    for rule in _SPECIFIC_RULES:
        for _, val, src, ref in weak:
            hit = _match_rule_in_text(rule, val)
            if hit:
                return {
                    "component_id": f"CMP-{app['application_id']}-{server['resource_id']}",
                    "application_id": app["application_id"],
                    "component_type": rule.component_type,
                    "technology": hit,
                    "resource_id": server["resource_id"],
                    "validation_status": "candidate",
                    "rule_id": rule.rule_id,
                    "evidence_source": src,
                    "evidence_reference": ref,
                }

    # 4. Fallback: operational server with no specific tier keyword.
    return {
        "component_id": f"CMP-{app['application_id']}-{server['resource_id']}",
        "application_id": app["application_id"],
        "component_type": _FALLBACK_RULE.component_type,
        "technology": server.get("os") or "Unknown",
        "resource_id": server["resource_id"],
        "validation_status": "candidate",
        "rule_id": _FALLBACK_RULE.rule_id,
        "evidence_source": default_source,
        "evidence_reference": default_ref,
    }


def decompose_applications(store: Store) -> list[dict[str, Any]]:
    """Decompose every application's operational servers into components and persist them."""
    applications = store.list_applications()
    services_by_id = {s["service_id"]: s for s in store.list_services()}
    servers_by_id = {s["resource_id"]: s for s in store.list_servers()}
    shared_by_id = {r["resource_id"]: r for r in store.list_shared_resources()}

    source_records_by_res: dict[str, list[dict[str, Any]]] = {}
    for sr in store.list_source_records():
        if sr.get("resource_id"):
            source_records_by_res.setdefault(sr["resource_id"], []).append(sr)

    confirmed_rels = store.list_relationships(validation_status="confirmed")
    app_services: dict[str, list[str]] = {}
    service_servers: dict[str, list[tuple[str, dict[str, Any]]]] = {}
    for rel in confirmed_rels:
        if rel["rel_type"] == "CONSUMES_SERVICE":
            app_services.setdefault(rel["source_id"], []).append(rel["target_id"])
        elif rel["rel_type"] == "DEPENDS_ON":
            service_servers.setdefault(rel["source_id"], []).append((rel["target_id"], rel))

    rows: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()

    for app in applications:
        app_id = app["application_id"]
        for svc_id in app_services.get(app_id, ()):
            service = services_by_id.get(svc_id)
            for res_id, rel in service_servers.get(svc_id, ()):
                if (app_id, res_id) in seen:
                    continue
                server = servers_by_id.get(res_id)
                if server is None or server.get("status") != "operational":
                    continue
                seen.add((app_id, res_id))

                is_shared = bool(shared_by_id.get(res_id, {}).get("is_shared"))
                rel_evidence = (
                    rel.get("evidence_source") or "baas",
                    rel.get("evidence_reference") or f"servers:{res_id}",
                )
                rows.append(
                    _classify_server(
                        app=app,
                        service=service,
                        server=server,
                        source_records=source_records_by_res.get(res_id, []),
                        is_shared=is_shared,
                        rel_evidence=rel_evidence,
                    )
                )

    store.replace_components(rows)
    return rows


def get_application_components(store: Store, apm_id: str) -> dict[str, Any] | None:
    """Return an application's decomposed components grouped by tier, or None if unknown."""
    app = store.get_application(apm_id)
    if app is None:
        return None

    components = store.list_components(application_id=apm_id)
    shared_ids: set[str] = {
        r["resource_id"] for r in store.list_shared_resources(only_shared=True)
    }

    components_by_tier: dict[str, list[dict[str, Any]]] = {tier: [] for tier in COMPONENT_TIERS}
    for comp in components:
        tier = comp["component_type"]
        if tier not in components_by_tier:
            components_by_tier[tier] = []
        enriched = dict(comp)
        enriched["is_shared"] = (
            comp.get("resource_id") in shared_ids or tier == "Shared platform"
        )
        components_by_tier[tier].append(enriched)

    return {
        "application_id": apm_id,
        "application_name": app["application_name"],
        "components_by_tier": components_by_tier,
        "total_components": len(components),
    }
