"""Tests for Phase 5: Application Decomposition (app.dependency.decompose)."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.dependency.decompose import (
    COMPONENT_TIERS,
    DECOMPOSITION_RULES,
    decompose_applications,
    get_application_components,
)
from app.dependency.ingest.loaders import load_baas_relationships
from app.dependency.ingest.pipeline import run_ingest
from app.dependency.records import MatchedServer, ServerRecord
from app.dependency.store import Store

FIXTURES = Path(__file__).resolve().parent / "fixtures"


@pytest.fixture
def store(tmp_path: Path) -> Store:
    s = Store(tmp_path / "dep.sqlite")
    s.init_schema()
    return s


def _seed_single_app(
    store: Store,
    *,
    app_id: str = "APM100",
    app_name: str = "Test App",
    application_type: str | None = None,
    architecture_type: str | None = None,
    application_category: str | None = None,
    platform: str | None = None,
    technology_stack: str | None = None,
    app_short_description: str | None = None,
    svc_id: str = "BSN100",
    service_classification: str | None = None,
    res_id: str = "res-100",
    hostname: str = "srv100",
    os: str = "Red Hat Enterprise Linux 8.9",
    status: str = "operational",
    extra: dict[str, str] | None = None,
    is_shared: bool = False,
) -> None:
    store.insert_applications(
        [
            {
                "application_id": app_id,
                "application_name": app_name,
                "application_type": application_type,
                "architecture_type": architecture_type,
                "application_category": application_category,
                "platform": platform,
                "technology_stack": technology_stack,
                "short_description": app_short_description,
                "source_file": "arm.xlsx",
                "source_row": 2,
            }
        ]
    )
    store.insert_services(
        [
            {
                "service_id": svc_id,
                "service_name": f"{app_name} - AS",
                "service_classification": service_classification,
                "source_file": "baas.csv",
                "source_row": 2,
            }
        ]
    )
    store.insert_servers(
        [
            MatchedServer(
                resource_id=res_id,
                hostname=hostname,
                fqdn=f"{hostname}.example.internal",
                ip="10.0.0.10",
                os=os,
                status=status,
                cpu=4.0,
                ram_gb=16.0,
                disk_gb=100.0,
                match_method="serial",
                confidence="high",
                members=[
                    ServerRecord(
                        source="cmdb",
                        source_file="cmdb.csv",
                        source_row=2,
                        raw_name=hostname,
                        short_name=hostname,
                        fqdn=f"{hostname}.example.internal",
                        ip="10.0.0.10",
                        serial=f"SN-{res_id}",
                        status=status,
                        os=os,
                        extra=extra or {"sys_class_name": "cmdb_ci_linux_server"},
                    )
                ],
            )
        ]
    )
    store.replace_relationships(
        [
            {
                "source_id": app_id,
                "target_id": svc_id,
                "rel_type_raw": "Uses::Used by",
                "rel_type": "CONSUMES_SERVICE",
                "evidence_source": "baas",
                "evidence_reference": "baas.csv:2",
                "validation_status": "confirmed",
            },
            {
                "source_id": svc_id,
                "target_id": res_id,
                "rel_type_raw": "Depends on::Used by",
                "rel_type": "DEPENDS_ON",
                "evidence_source": "baas",
                "evidence_reference": "baas.csv:2",
                "validation_status": "confirmed",
            },
        ]
    )
    if is_shared:
        store.replace_shared_resources(
            [
                {
                    "resource_id": res_id,
                    "distinct_app_count": 2,
                    "app_ids": [app_id, "APM999"],
                    "service_ids": [svc_id, "BSN999"],
                    "is_shared": True,
                    "identity_status": "matched",
                }
            ]
        )


def test_rule_table_has_all_six_tiers_and_fallback():
    rule_ids = {r.rule_id for r in DECOMPOSITION_RULES}
    assert {
        "DEC-SHARED-01",
        "DEC-DB-01",
        "DEC-WEB-01",
        "DEC-INT-01",
        "DEC-BATCH-01",
        "DEC-APP-01",
        "DEC-APP-FALLBACK",
    } <= rule_ids
    tiers = {r.component_type for r in DECOMPOSITION_RULES}
    assert tiers == set(COMPONENT_TIERS)


@pytest.mark.parametrize(
    ("rule_id", "expected_tier", "os_str", "extra", "role_kwargs", "is_shared"),
    [
        (
            "DEC-SHARED-01",
            "Shared platform",
            "Red Hat Enterprise Linux 8.9",
            {"sys_class_name": "cmdb_ci_k8s_cluster"},
            {"service_classification": "Shared Platform"},
            False,
        ),
        (
            "DEC-DB-01",
            "Database",
            "Red Hat Enterprise Linux 8.9 (Oracle 19c)",
            {"sys_class_name": "cmdb_ci_db_ora_instance"},
            {"service_classification": "Database Service"},
            False,
        ),
        (
            "DEC-WEB-01",
            "Web",
            "Microsoft Windows Server 2019 (IIS 10)",
            {"sys_class_name": "cmdb_ci_web_server"},
            {"service_classification": "Web Service"},
            False,
        ),
        (
            "DEC-INT-01",
            "Integration",
            "Red Hat Enterprise Linux 8.9 (Kafka)",
            {"sys_class_name": "cmdb_ci_mq_server"},
            {"service_classification": "Integration Service"},
            False,
        ),
        (
            "DEC-BATCH-01",
            "Batch",
            "Red Hat Enterprise Linux 8.9 (Autosys)",
            {"sys_class_name": "cmdb_ci_linux_server"},
            {"application_type": "Batch"},
            False,
        ),
        (
            "DEC-APP-01",
            "Application",
            "Red Hat Enterprise Linux 8.9 (Java 17)",
            {"sys_class_name": "cmdb_ci_app_server"},
            {"service_classification": "Application Service"},
            False,
        ),
    ],
)
def test_each_specific_rule_positive_confirmed(
    store: Store,
    rule_id: str,
    expected_tier: str,
    os_str: str,
    extra: dict[str, str],
    role_kwargs: dict[str, str],
    is_shared: bool,
):
    _seed_single_app(store, os=os_str, extra=extra, is_shared=is_shared, **role_kwargs)
    rows = decompose_applications(store)
    assert len(rows) == 1
    comp = rows[0]
    assert comp["rule_id"] == rule_id
    assert comp["component_type"] == expected_tier
    assert comp["validation_status"] == "confirmed"
    assert comp["evidence_source"]
    assert comp["evidence_reference"]


@pytest.mark.parametrize(
    ("excluded_rule_id", "os_str", "extra"),
    [
        ("DEC-SHARED-01", "Red Hat Enterprise Linux 8.9", {"sys_class_name": "cmdb_ci_linux_server"}),
        ("DEC-DB-01", "Red Hat Enterprise Linux 8.9", {"sys_class_name": "cmdb_ci_linux_server"}),
        ("DEC-WEB-01", "Red Hat Enterprise Linux 8.9", {"sys_class_name": "cmdb_ci_linux_server"}),
        ("DEC-INT-01", "Red Hat Enterprise Linux 8.9", {"sys_class_name": "cmdb_ci_linux_server"}),
        ("DEC-BATCH-01", "Red Hat Enterprise Linux 8.9", {"sys_class_name": "cmdb_ci_linux_server"}),
        ("DEC-APP-01", "Red Hat Enterprise Linux 8.9", {"sys_class_name": "cmdb_ci_linux_server"}),
    ],
)
def test_each_specific_rule_negative_does_not_match(
    store: Store, excluded_rule_id: str, os_str: str, extra: dict[str, str]
):
    _seed_single_app(store, os=os_str, extra=extra)
    rows = decompose_applications(store)
    assert len(rows) == 1
    assert rows[0]["rule_id"] != excluded_rule_id
    assert rows[0]["rule_id"] == "DEC-APP-FALLBACK"
    assert rows[0]["validation_status"] == "candidate"


def test_fallback_rule_positive_and_negative(store: Store):
    # Positive: generic Linux server with no tier keywords -> DEC-APP-FALLBACK (candidate)
    _seed_single_app(store, os="Red Hat Enterprise Linux 8.9")
    rows = decompose_applications(store)
    assert len(rows) == 1
    assert rows[0]["rule_id"] == "DEC-APP-FALLBACK"
    assert rows[0]["component_type"] == "Application"
    assert rows[0]["validation_status"] == "candidate"

    # Negative: server with Nginx does NOT fall into DEC-APP-FALLBACK
    _seed_single_app(store, os="Ubuntu 22.04 Nginx")
    rows = decompose_applications(store)
    assert len(rows) == 1
    assert rows[0]["rule_id"] == "DEC-WEB-01"
    assert rows[0]["component_type"] == "Web"


def test_keyword_only_in_short_description_yields_candidate(store: Store):
    _seed_single_app(
        store,
        os="Red Hat Enterprise Linux 8.9",
        extra={
            "sys_class_name": "cmdb_ci_linux_server",
            "short_description": "Oracle database host for billing",
        },
        service_classification="Database Service",
    )
    rows = decompose_applications(store)
    assert len(rows) == 1
    assert rows[0]["component_type"] == "Database"
    assert rows[0]["rule_id"] == "DEC-DB-01"
    assert rows[0]["validation_status"] == "candidate"


def test_java_process_with_no_stated_role_yields_candidate(store: Store):
    _seed_single_app(
        store,
        technology_stack="Java 17",
        extra={"sys_class_name": "cmdb_ci_linux_server"},
        service_classification=None,
        application_type=None,
        architecture_type=None,
        application_category=None,
    )
    rows = decompose_applications(store)
    assert len(rows) == 1
    assert rows[0]["component_type"] == "Application"
    assert rows[0]["rule_id"] == "DEC-APP-01"
    assert rows[0]["validation_status"] == "candidate"


def test_contradictory_role_yields_candidate(store: Store):
    _seed_single_app(
        store,
        technology_stack="Oracle",
        extra={"sys_class_name": "cmdb_ci_db_ora_instance"},
        service_classification="Web Service",
    )
    rows = decompose_applications(store)
    assert len(rows) == 1
    assert rows[0]["component_type"] == "Database"
    assert rows[0]["validation_status"] == "candidate"


def test_retired_and_decommissioned_servers_excluded(store: Store):
    _seed_single_app(
        store,
        res_id="res-ret",
        hostname="oldweb01",
        os="Microsoft Windows Server 2019 (IIS)",
        status="retired",
    )
    assert decompose_applications(store) == []

    _seed_single_app(
        store,
        res_id="res-dec",
        hostname="olddb01",
        os="Red Hat Enterprise Linux 8.9 (PostgreSQL)",
        status="decommissioned",
    )
    assert decompose_applications(store) == []


def test_shared_server_produces_shared_platform_component(store: Store):
    _seed_single_app(
        store,
        res_id="res-shr",
        hostname="shrsrv01",
        os="Red Hat Enterprise Linux 8.9",
        is_shared=True,
    )
    rows = decompose_applications(store)
    assert len(rows) == 1
    assert rows[0]["component_type"] == "Shared platform"
    assert rows[0]["rule_id"] == "DEC-SHARED-01"
    assert rows[0]["validation_status"] == "candidate"

    grouped = get_application_components(store, "APM100")
    assert grouped is not None
    assert grouped["total_components"] == 1
    shared_list = grouped["components_by_tier"]["Shared platform"]
    assert len(shared_list) == 1
    assert shared_list[0]["is_shared"] is True


def test_get_application_components_grouped_and_unknown_returns_none(store: Store):
    assert get_application_components(store, "APM_UNKNOWN") is None

    _seed_single_app(
        store,
        app_id="APM200",
        os="Microsoft Windows Server 2019 (IIS)",
        extra={"sys_class_name": "cmdb_ci_web_server"},
        service_classification="Web Service",
    )
    decompose_applications(store)
    result = get_application_components(store, "APM200")
    assert result is not None
    assert result["application_id"] == "APM200"
    assert result["application_name"] == "Test App"
    assert set(result["components_by_tier"]) == set(COMPONENT_TIERS)
    assert result["total_components"] == 1
    assert len(result["components_by_tier"]["Web"]) == 1
    assert result["components_by_tier"]["Web"][0]["is_shared"] is False


def test_pilot_apm0000001_from_fixtures(tmp_path: Path):
    db = tmp_path / "pilot.sqlite"
    run_ingest(data_dir=FIXTURES, db_path=db)
    store = Store(db)

    # Populate BA-AS APM->BSN and BSN->server relationships matching Phase 2
    baas_rows = load_baas_relationships(FIXTURES / "BA_AS_Server_No_Filter==DO_NOT_RUN==.csv")
    servers_by_host = {s["hostname"].lower(): s for s in store.list_servers()}
    rels = []
    for row in baas_rows:
        app_id = str(row["u_business_application_1.number"]).strip()
        svc_id = str(row["u_service_1.number"]).strip()
        srv_name = str(row["u_server_1"]).strip().lower()
        srv = servers_by_host.get(srv_name)
        ref = f"{row['source_file']}:{row['source_row']}"
        rels.append(
            {
                "source_id": app_id,
                "target_id": svc_id,
                "rel_type_raw": row["u_rel_business_application_1_service_1.type"],
                "rel_type": "CONSUMES_SERVICE",
                "evidence_source": "baas",
                "evidence_reference": ref,
                "validation_status": "confirmed",
            }
        )
        if srv is not None:
            rels.append(
                {
                    "source_id": svc_id,
                    "target_id": srv["resource_id"],
                    "rel_type_raw": row["u_rel_service_1_server_1.type"],
                    "rel_type": "DEPENDS_ON",
                    "evidence_source": "baas",
                    "evidence_reference": ref,
                    "validation_status": "confirmed",
                }
            )
    store.replace_relationships(rels)
    rel_count_before = len(store.list_relationships())

    all_components = decompose_applications(store)
    assert len(all_components) > 0
    assert len(store.list_relationships()) == rel_count_before  # no dependency edges created

    pilot = get_application_components(store, "APM0000001")
    assert pilot is not None
    # APM0000001 has 4 operational servers (appsrv01, appsrv02, dbsrv01, dbsrv02)
    # and 2 retired servers (appsrv01-old, appsrv03) which must be excluded.
    assert pilot["total_components"] == 4
    pilot_comps = [c for tier_list in pilot["components_by_tier"].values() for c in tier_list]
    for comp in pilot_comps:
        assert comp["rule_id"]
        assert comp["evidence_source"]
        assert comp["evidence_reference"]
    retired_ids = {s["resource_id"] for s in store.list_servers() if s["status"] != "operational"}
    assert {c["resource_id"] for c in pilot_comps}.isdisjoint(retired_ids)
