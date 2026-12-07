"""Tests for Phase 8: Cost BOM Integration & ArchitectureSpec Adapter."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.dependency.bom import (
    SIZING_SOURCE_PRECEDENCE,
    build_application_bom,
    to_architecture_spec,
)
from app.dependency.ingest.pipeline import run_ingest
from app.dependency.records import MatchedServer, ServerRecord
from app.dependency.store import Store
from app.estimator.models.spec import (
    ApiComponent,
    ArchitectureSpec,
    ContainerComponent,
    SqlDbComponent,
    WebComponent,
)

FIXTURES = Path(__file__).resolve().parent / "fixtures"


@pytest.fixture
def ingested_store(tmp_path: Path) -> Store:
    db = tmp_path / "dep.sqlite"
    run_ingest(data_dir=FIXTURES, db_path=db)
    return Store(db)


def _seed_minimal_app(
    store: Store,
    *,
    apm_id: str = "APM9000001",
    app_name: str = "Test App",
    environment: str = "Production",
    criticality: str = "High",
    servers: list[MatchedServer] | None = None,
) -> None:
    store.init_schema()
    store.insert_applications(
        [
            {
                "application_id": apm_id,
                "application_name": app_name,
                "environment": environment,
                "criticality": criticality,
            }
        ]
    )
    store.insert_services([{"service_id": "BSN9000001", "service_name": "Test Service"}])
    if servers:
        store.insert_servers(servers)
        rels = [
            {
                "source_id": apm_id,
                "target_id": "BSN9000001",
                "rel_type": "CONSUMES_SERVICE",
                "validation_status": "confirmed",
                "evidence_source": "baas",
                "evidence_reference": "test:1",
            }
        ]
        for idx, srv in enumerate(servers, start=2):
            rels.append(
                {
                    "source_id": "BSN9000001",
                    "target_id": srv.resource_id,
                    "rel_type": "DEPENDS_ON",
                    "validation_status": "confirmed",
                    "evidence_source": "baas",
                    "evidence_reference": f"test:{idx}",
                }
            )
        store.insert_relationships(rels)


def test_unknown_application_returns_none(ingested_store: Store) -> None:
    assert build_application_bom(ingested_store, "APM9999999") is None


def test_pilot_apm0000001_bom_four_dedicated_zero_retired(ingested_store: Store) -> None:
    bom = build_application_bom(ingested_store, "APM0000001")
    assert bom is not None
    assert bom["application_id"] == "APM0000001"
    assert bom["sizing_precedence"] == list(SIZING_SOURCE_PRECEDENCE)
    assert bom["shared_resources"] == []

    dedicated = bom["dedicated_resources"]
    assert len(dedicated) == 4
    hostnames = {item["hostname"] for item in dedicated}
    assert hostnames == {"appsrv01", "appsrv02", "dbsrv01", "dbsrv02"}
    assert all(item["status"] == "operational" for item in dedicated)
    for item in dedicated:
        assert "source_evidence" in item
        assert item["source_evidence"]["sizing"]["cpu"] is not None
        assert len(item["source_evidence"]["identity"]) >= 1

    # Retired servers are included only when explicitly requested
    bom_with_retired = build_application_bom(ingested_store, "APM0000001", include_retired=True)
    assert bom_with_retired is not None
    assert len(bom_with_retired["dedicated_resources"]) == 6
    all_hosts = {item["hostname"] for item in bom_with_retired["dedicated_resources"]}
    assert {"appsrv01-old", "appsrv03"}.issubset(all_hosts)


def test_alpha_shared_server_shrsrv01_allocated_half(ingested_store: Store) -> None:
    bom = build_application_bom(ingested_store, "APM0000002")
    assert bom is not None
    shared = bom["shared_resources"]
    assert len(shared) == 1
    shrsrv = shared[0]
    assert shrsrv["hostname"] == "shrsrv01"
    assert shrsrv["allocation_flag"] == "shared_allocation"
    assert shrsrv["distinct_app_count"] == 2
    assert shrsrv["allocation_share"] == pytest.approx(0.5)
    assert "estimate" in shrsrv["allocation_note"].lower()
    assert shrsrv["allocated_cpu"] == pytest.approx(shrsrv["cpu"] * 0.5)
    assert shrsrv["allocated_ram_gb"] == pytest.approx(shrsrv["ram_gb"] * 0.5)
    assert shrsrv["allocated_disk_gb"] == pytest.approx(shrsrv["disk_gb"] * 0.5)


def test_missing_sizing_produces_unresolved_never_zero(tmp_path: Path) -> None:
    store = Store(tmp_path / "missing.sqlite")
    srv = MatchedServer(
        resource_id="srv-missing-01",
        hostname="nosize01",
        fqdn="nosize01.example.internal",
        ip="10.0.0.50",
        os="Linux",
        status="operational",
        cpu=None,
        ram_gb=None,
        disk_gb=100.0,
        match_method="single_source",
        confidence="low",
        members=[
            ServerRecord(
                source="cmdb",
                source_file="cmdb.csv",
                source_row=1,
                raw_name="nosize01",
                short_name="nosize01",
                fqdn="nosize01.example.internal",
                ip="10.0.0.50",
                serial=None,
                status="operational",
                os="Linux",
                cpu=None,
                ram_gb=None,
                disk_gb=100.0,
            )
        ],
    )
    _seed_minimal_app(store, servers=[srv])

    bom = build_application_bom(store, "APM9000001")
    assert bom is not None
    item = bom["dedicated_resources"][0]
    assert item["cpu"] is None
    assert item["ram_gb"] is None
    assert item["disk_gb"] == 100.0

    assert len(bom["unresolved_sizing"]) == 1
    entry = bom["unresolved_sizing"][0]
    assert entry["resource_id"] == "srv-missing-01"
    assert entry["hostname"] == "nosize01"
    assert entry["missing_fields"] == ["cpu", "ram_gb"]
    assert "never zero" in entry["reason"].lower()

    # No priceable components remain -> ValueError
    with pytest.raises(ValueError, match="no priceable components"):
        to_architecture_spec(bom)


def test_sizing_source_precedence(tmp_path: Path) -> None:
    store = Store(tmp_path / "prec.sqlite")
    srv = MatchedServer(
        resource_id="srv-prec-01",
        hostname="precsrv01",
        fqdn=None,
        ip=None,
        os="Linux",
        status="operational",
        cpu=1.0,
        ram_gb=2.0,
        disk_gb=50.0,
        match_method="serial",
        confidence="high",
        members=[
            ServerRecord(
                source="cmdb",
                source_file="cmdb.csv",
                source_row=2,
                raw_name="precsrv01",
                short_name="precsrv01",
                fqdn=None,
                ip=None,
                serial="SER-1",
                status="operational",
                os="Linux",
                cpu=4.0,
                ram_gb=16.0,
                disk_gb=200.0,
            ),
            ServerRecord(
                source="rvtools",
                source_file="rv.xlsx",
                source_row=3,
                raw_name="precsrv01",
                short_name="precsrv01",
                fqdn=None,
                ip=None,
                serial="SER-1",
                status="operational",
                os="Linux",
                cpu=8.0,
                ram_gb=None,
                disk_gb=300.0,
            ),
            ServerRecord(
                source="axonius",
                source_file="ax.csv",
                source_row=4,
                raw_name="precsrv01",
                short_name="precsrv01",
                fqdn=None,
                ip=None,
                serial="SER-1",
                status="operational",
                os="Linux",
                cpu=16.0,
                ram_gb=None,
                disk_gb=None,
            ),
        ],
    )
    _seed_minimal_app(store, servers=[srv])

    bom = build_application_bom(store, "APM9000001")
    assert bom is not None
    item = bom["dedicated_resources"][0]
    assert item["cpu"] == 16.0
    assert item["ram_gb"] == 16.0
    assert item["disk_gb"] == 300.0
    assert item["source_evidence"]["sizing"]["cpu"]["source"] == "axonius"
    assert item["source_evidence"]["sizing"]["ram_gb"]["source"] == "cmdb"
    assert item["source_evidence"]["sizing"]["disk_gb"]["source"] == "rvtools"


def test_migration_groups_filter_proposed_include_accepted(tmp_path: Path) -> None:
    store = Store(tmp_path / "groups.sqlite")
    _seed_minimal_app(store)
    store.replace_migration_groups(
        [
            {
                "group_id": "GRP-PROP-1",
                "application_id": "APM9000001",
                "related_application_id": "APM9000002",
                "reason": "Shared DB",
                "evidence": ["ev1"],
                "recommendation": "Move together",
                "rule_id": "MG-01",
                "review_status": "proposed",
            },
            {
                "group_id": "GRP-ACC-1",
                "application_id": "APM9000001",
                "related_application_id": "APM9000003",
                "reason": "Confirmed dependency",
                "evidence": ["ev2"],
                "recommendation": "Wave 1",
                "rule_id": "MG-02",
                "review_status": "accepted",
            },
        ]
    )

    bom = build_application_bom(store, "APM9000001")
    assert bom is not None
    group_ids = [g["group_id"] for g in bom["accepted_migration_groups"]]
    assert group_ids == ["GRP-ACC-1"]


def test_to_architecture_spec_round_trip_and_component_mapping(
    ingested_store: Store, tmp_path: Path
) -> None:
    # Pilot APM0000001 round-trip
    bom = build_application_bom(ingested_store, "APM0000001")
    assert bom is not None
    spec = to_architecture_spec(bom)
    assert isinstance(spec, ArchitectureSpec)
    assert spec.environment == "prod"
    assert len(spec.components) == 4
    round_tripped = ArchitectureSpec.model_validate(spec.model_dump(by_alias=True))
    assert round_tripped == spec

    # Component tier mapping + dev environment
    store = Store(tmp_path / "tiers.sqlite")
    servers = [
        MatchedServer(
            resource_id=rid,
            hostname=host,
            fqdn=None,
            ip=None,
            os=os_name,
            status="operational",
            cpu=4.0,
            ram_gb=16.0,
            disk_gb=200.0,
            match_method="single_source",
            confidence="high",
            members=[],
        )
        for rid, host, os_name in (
            ("srv-web", "web01", "Linux"),
            ("srv-db", "db01", "Windows Server"),
            ("srv-k8s", "k8s01", "RHEL"),
            ("srv-app", "app01", "Linux"),
        )
    ]
    _seed_minimal_app(store, environment="UAT", servers=servers)
    store.replace_components(
        [
            {
                "component_id": "C1",
                "application_id": "APM9000001",
                "component_type": "Web",
                "technology": "Nginx",
                "resource_id": "srv-web",
                "validation_status": "confirmed",
                "rule_id": "R1",
                "evidence_source": "cmdb",
                "evidence_reference": "1",
            },
            {
                "component_id": "C2",
                "application_id": "APM9000001",
                "component_type": "Database",
                "technology": "Microsoft SQL Server 2019",
                "resource_id": "srv-db",
                "validation_status": "confirmed",
                "rule_id": "R2",
                "evidence_source": "cmdb",
                "evidence_reference": "2",
            },
            {
                "component_id": "C3",
                "application_id": "APM9000001",
                "component_type": "Shared platform",
                "technology": "Red Hat OpenShift",
                "resource_id": "srv-k8s",
                "validation_status": "confirmed",
                "rule_id": "R3",
                "evidence_source": "cmdb",
                "evidence_reference": "3",
            },
            {
                "component_id": "C4",
                "application_id": "APM9000001",
                "component_type": "Application",
                "technology": "Java",
                "resource_id": "srv-app",
                "validation_status": "candidate",
                "rule_id": "R4",
                "evidence_source": "cmdb",
                "evidence_reference": "4",
            },
        ]
    )

    bom_tiers = build_application_bom(store, "APM9000001")
    assert bom_tiers is not None
    spec_tiers = to_architecture_spec(bom_tiers, region="eu-west")
    assert spec_tiers.environment == "dev"
    assert spec_tiers.region == "eu-west"

    by_id = {c.id: c for c in spec_tiers.components}
    assert isinstance(by_id["srv-web"], WebComponent)
    assert isinstance(by_id["srv-db"], SqlDbComponent)
    assert by_id["srv-db"].engine == "sqlserver"
    assert by_id["srv-db"].storage_gb == 200.0
    assert isinstance(by_id["srv-k8s"], ContainerComponent)
    assert isinstance(by_id["srv-app"], ApiComponent)
