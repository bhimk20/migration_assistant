"""Phase 8: Cost BOM Integration & ArchitectureSpec Adapter.

Builds per-application Bills of Materials (BOM) from dependency-engine inventory,
separating dedicated and shared resources (1/N allocation), preserving source
evidence, and never substituting zero for missing sizing attributes.
"""

from __future__ import annotations

from typing import Any

from app.dependency.store import Store
from app.estimator.models.spec import (
    ApiComponent,
    ArchitectureSpec,
    Component,
    ContainerComponent,
    Environment,
    Region,
    SqlDbComponent,
    WebComponent,
)

SIZING_SOURCE_PRECEDENCE: tuple[str, ...] = ("axonius", "rvtools", "cmdb", "baas")

_RETIRED_STATUSES = frozenset({"retired", "decommissioned"})
_ACCEPTED_GROUP_STATUSES = frozenset({"accepted", "approved"})
_SIZING_ATTRS: tuple[str, ...] = ("cpu", "ram_gb", "disk_gb")
_DEV_ENV_MARKERS: tuple[str, ...] = ("dev", "test", "non-prod", "uat")
_CONTAINER_TECH_MARKERS: tuple[str, ...] = ("kubernetes", "openshift", "k8s")
_SQLSERVER_MARKERS: tuple[str, ...] = ("sql server", "sqlserver", "mssql")


def _positive_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    return num if num > 0 else None


def _select_sizing(
    server: dict[str, Any],
    source_records: list[dict[str, Any]],
) -> tuple[dict[str, float | None], dict[str, dict[str, Any] | None]]:
    """Select cpu, ram_gb, disk_gb by SIZING_SOURCE_PRECEDENCE with servers-table fallback."""
    values: dict[str, float | None] = {}
    evidence: dict[str, dict[str, Any] | None] = {}

    by_source: dict[str, list[dict[str, Any]]] = {}
    for rec in source_records:
        src = (rec.get("source") or "").strip().lower()
        by_source.setdefault(src, []).append(rec)

    for attr in _SIZING_ATTRS:
        chosen_val: float | None = None
        chosen_ev: dict[str, Any] | None = None

        for src in SIZING_SOURCE_PRECEDENCE:
            for rec in by_source.get(src, ()):
                val = _positive_float(rec.get(attr))
                if val is not None:
                    chosen_val = val
                    chosen_ev = {
                        "source": rec.get("source"),
                        "source_file": rec.get("source_file"),
                        "source_row": rec.get("source_row"),
                        "value": val,
                    }
                    break
            if chosen_val is not None:
                break

        if chosen_val is None:
            fallback_val = _positive_float(server.get(attr))
            if fallback_val is not None:
                chosen_val = fallback_val
                chosen_ev = {
                    "source": "servers",
                    "source_file": "servers",
                    "source_row": None,
                    "value": fallback_val,
                }

        values[attr] = chosen_val
        evidence[attr] = chosen_ev

    return values, evidence


def _linked_server_ids(store: Store, apm_id: str) -> list[str]:
    """Return sorted unique server resource_ids linked via confirmed CONSUMES_SERVICE -> DEPENDS_ON."""
    consumes = store.list_relationships(
        source_id=apm_id,
        rel_type="CONSUMES_SERVICE",
        validation_status="confirmed",
    )
    service_ids = sorted({edge["target_id"] for edge in consumes})
    server_ids: set[str] = set()
    for svc_id in service_ids:
        depends = store.list_relationships(
            source_id=svc_id,
            rel_type="DEPENDS_ON",
            validation_status="confirmed",
        )
        for edge in depends:
            server_ids.add(edge["target_id"])
    return sorted(server_ids)


def _component_by_resource(store: Store, apm_id: str) -> dict[str, dict[str, Any]]:
    """Map resource_id -> preferred component record for apm_id."""
    by_res: dict[str, dict[str, Any]] = {}
    for comp in store.list_components(application_id=apm_id):
        res_id = comp.get("resource_id")
        if not res_id:
            continue
        existing = by_res.get(res_id)
        if existing is None or (
            existing.get("validation_status") != "confirmed"
            and comp.get("validation_status") == "confirmed"
        ):
            by_res[res_id] = comp
    return by_res


def _build_connectivity_requirements(store: Store, apm_id: str) -> list[dict[str, Any]]:
    reqs: list[dict[str, Any]] = []
    for dep in store.list_dependency_classifications(source_id=apm_id, category="confirmed"):
        reqs.append(
            {
                "kind": "confirmed_dependency",
                "target_id": dep["target_id"],
                "relationship_basis": dep["relationship_basis"],
                "evidence_source": dep["evidence_source"],
                "evidence_reference": dep["evidence_reference"],
            }
        )
    for peer in store.list_application_peers(app_id=apm_id):
        reqs.append(
            {
                "kind": "shared_network_peer",
                "target_id": peer["peer_app_id"],
                "shared_resource_id": peer["shared_resource_id"],
                "relationship": peer["relationship"],
                "validation_status": peer["validation_status"],
                "evidence_source": peer["evidence_source"],
                "evidence_reference": peer["evidence_reference"],
            }
        )
    return reqs


def _build_backup_requirements(
    environment: str | None,
    criticality: str | None,
    resources: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    env_lower = (environment or "").lower()
    crit_lower = (criticality or "").lower()
    is_prod = "prod" in env_lower and not any(m in env_lower for m in _DEV_ENV_MARKERS)
    is_high_crit = any(m in crit_lower for m in ("high", "critical", "tier 1", "1"))

    reqs: list[dict[str, Any]] = []
    for res in resources:
        is_db = res.get("component_type") == "Database"
        reasons: list[str] = []
        if is_db:
            reasons.append("Database tier")
        if is_prod:
            reasons.append("Production environment")
        if is_high_crit:
            reasons.append(f"Criticality: {criticality}")
        if not reasons:
            continue
        reqs.append(
            {
                "resource_id": res["resource_id"],
                "hostname": res["hostname"],
                "component_type": res.get("component_type"),
                "storage_gb": (
                    res.get("allocated_disk_gb")
                    if res.get("allocation_flag") == "shared_allocation"
                    else res.get("disk_gb")
                ),
                "reasons": reasons,
            }
        )
    return reqs


def build_application_bom(
    store: Store, apm_id: str, include_retired: bool = False
) -> dict[str, Any] | None:
    """Build a per-application Cost BOM from the dependency store."""
    app = store.get_application(apm_id)
    if app is None:
        return None

    shared_by_id = {r["resource_id"]: r for r in store.list_shared_resources()}
    comp_by_res = _component_by_resource(store, apm_id)

    dedicated_resources: list[dict[str, Any]] = []
    shared_resources: list[dict[str, Any]] = []
    unresolved_sizing: list[dict[str, Any]] = []
    storage_requirements: list[dict[str, Any]] = []

    for resource_id in _linked_server_ids(store, apm_id):
        server = store.get_server(resource_id)
        if server is None:
            continue
        status_norm = (server.get("status") or "").strip().lower()
        if not include_retired and status_norm in _RETIRED_STATUSES:
            continue

        source_records = store.list_source_records(resource_id=resource_id)
        sizing, sizing_evidence = _select_sizing(server, source_records)

        missing_fields = [attr for attr in _SIZING_ATTRS if sizing[attr] is None]
        if missing_fields:
            unresolved_sizing.append(
                {
                    "resource_id": resource_id,
                    "hostname": server["hostname"],
                    "missing_fields": missing_fields,
                    "reason": (
                        "Missing sizing attribute(s) in matched sources; "
                        "reported as unresolved, never zero."
                    ),
                }
            )

        comp = comp_by_res.get(resource_id)
        identity_evidence = [
            {
                "source": rec.get("source"),
                "source_file": rec.get("source_file"),
                "source_row": rec.get("source_row"),
            }
            for rec in source_records
        ]

        item: dict[str, Any] = {
            "resource_id": resource_id,
            "hostname": server["hostname"],
            "fqdn": server.get("fqdn"),
            "ip_address": server.get("ip_address"),
            "os": server.get("os"),
            "status": server.get("status"),
            "cpu": sizing["cpu"],
            "ram_gb": sizing["ram_gb"],
            "disk_gb": sizing["disk_gb"],
            "component_type": comp.get("component_type") if comp else None,
            "technology": comp.get("technology") if comp else None,
            "source_evidence": {
                "sizing": sizing_evidence,
                "identity": identity_evidence,
            },
        }

        shared_entry = shared_by_id.get(resource_id)
        is_shared = bool(
            shared_entry
            and shared_entry.get("is_shared")
            and int(shared_entry.get("distinct_app_count", 0)) > 1
        )
        if is_shared:
            n_apps = int(shared_entry["distinct_app_count"])
            share = 1.0 / n_apps
            item.update(
                {
                    "allocation_share": share,
                    "allocation_flag": "shared_allocation",
                    "distinct_app_count": n_apps,
                    "allocation_note": (
                        "Shared infrastructure allocation is an estimate "
                        "(1/N across distinct current applications)."
                    ),
                    "allocated_cpu": sizing["cpu"] * share if sizing["cpu"] is not None else None,
                    "allocated_ram_gb": (
                        sizing["ram_gb"] * share if sizing["ram_gb"] is not None else None
                    ),
                    "allocated_disk_gb": (
                        sizing["disk_gb"] * share if sizing["disk_gb"] is not None else None
                    ),
                }
            )
            shared_resources.append(item)
            storage_gb = item["allocated_disk_gb"]
        else:
            dedicated_resources.append(item)
            storage_gb = item["disk_gb"]

        if storage_gb is not None:
            storage_requirements.append(
                {
                    "resource_id": resource_id,
                    "hostname": server["hostname"],
                    "storage_gb": storage_gb,
                    "is_shared": is_shared,
                    "component_type": item["component_type"],
                    "source_evidence": sizing_evidence["disk_gb"],
                }
            )

    all_resources = dedicated_resources + shared_resources
    accepted_groups = [
        grp
        for grp in store.list_migration_groups(application_id=apm_id)
        if (grp.get("review_status") or "").strip().lower() in _ACCEPTED_GROUP_STATUSES
    ]

    return {
        "application_id": app["application_id"],
        "application_name": app["application_name"],
        "environment": app.get("environment"),
        "criticality": app.get("criticality"),
        "dedicated_resources": dedicated_resources,
        "shared_resources": shared_resources,
        "connectivity_requirements": _build_connectivity_requirements(store, apm_id),
        "storage_requirements": storage_requirements,
        "backup_requirements": _build_backup_requirements(
            app.get("environment"), app.get("criticality"), all_resources
        ),
        "accepted_migration_groups": accepted_groups,
        "unresolved_sizing": unresolved_sizing,
        "sizing_precedence": list(SIZING_SOURCE_PRECEDENCE),
    }


def _map_environment(env: str | None) -> Environment:
    lower = (env or "").lower()
    if any(marker in lower for marker in _DEV_ENV_MARKERS):
        return "dev"
    return "prod"


def _is_container_tech(technology: str | None) -> bool:
    lower = (technology or "").lower()
    return any(marker in lower for marker in _CONTAINER_TECH_MARKERS)


def _db_engine(technology: str | None, os_name: str | None) -> str:
    combined = f"{technology or ''} {os_name or ''}".lower()
    if any(marker in combined for marker in _SQLSERVER_MARKERS):
        return "sqlserver"
    return "postgresql"


def _resource_to_component(
    res: dict[str, Any],
    *,
    is_shared: bool,
) -> Component | None:
    cpu = res.get("allocated_cpu") if is_shared else res.get("cpu")
    ram_gb = res.get("allocated_ram_gb") if is_shared else res.get("ram_gb")
    disk_gb = res.get("allocated_disk_gb") if is_shared else res.get("disk_gb")

    if cpu is None or cpu <= 0 or ram_gb is None or ram_gb <= 0:
        return None

    comp_id = str(res["resource_id"])
    name = res.get("hostname") or comp_id
    comp_type = res.get("component_type")
    technology = res.get("technology")

    if comp_type == "Database":
        if disk_gb is None or disk_gb <= 0:
            return None
        return SqlDbComponent(
            id=comp_id,
            name=name,
            type="sql_db",
            engine=_db_engine(technology, res.get("os")),  # type: ignore[arg-type]
            vcpu=float(cpu),
            ram_gb=float(ram_gb),
            storage_gb=float(disk_gb),
        )

    if comp_type == "Web":
        return WebComponent(
            id=comp_id,
            name=name,
            type="web",
            hosting="vm",
            vcpu=float(cpu),
            ram_gb=float(ram_gb),
        )

    if _is_container_tech(technology):
        return ContainerComponent(
            id=comp_id,
            name=name,
            type="container",
            vcpu=float(cpu),
            ram_gb=float(ram_gb),
        )

    return ApiComponent(
        id=comp_id,
        name=name,
        type="api",
        hosting="vm",
        vcpu=float(cpu),
        ram_gb=float(ram_gb),
    )


def to_architecture_spec(bom: dict[str, Any], region: Region = "us-east") -> ArchitectureSpec:
    """Convert an application BOM into a strict ArchitectureSpec for the pricing engine."""
    components: list[Component] = []

    for res in bom.get("dedicated_resources", ()):
        comp = _resource_to_component(res, is_shared=False)
        if comp is not None:
            components.append(comp)

    for res in bom.get("shared_resources", ()):
        comp = _resource_to_component(res, is_shared=True)
        if comp is not None:
            components.append(comp)

    if not components:
        app_id = bom.get("application_id", "<unknown>")
        raise ValueError(
            f"Application '{app_id}' has no priceable components with valid sizing."
        )

    name = bom.get("application_name") or bom.get("application_id") or "application"
    return ArchitectureSpec(
        name=str(name),
        region=region,
        environment=_map_environment(bom.get("environment")),
        components=components,
    )
