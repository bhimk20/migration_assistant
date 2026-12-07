"""Tests for Phase 7: Migration Groups & Excel Findings Export."""

from __future__ import annotations

import io
from pathlib import Path

from openpyxl import load_workbook

from app.dependency.classify import classify_dependencies
from app.dependency.decompose import decompose_applications
from app.dependency.grouping import (
    GROUPING_RULES,
    export_findings_xlsx,
    generate_migration_groups,
    get_application_migration_groups,
)
from app.dependency.ingest.pipeline import run_ingest
from app.dependency.records import MatchedServer
from app.dependency.store import Store

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _empty_store(tmp_path: Path) -> Store:
    store = Store(tmp_path / "dep.sqlite")
    store.init_schema()
    return store


def _seed_apps(store: Store, apps: list[dict]) -> None:
    store.insert_applications(
        [
            {
                "application_id": a["application_id"],
                "application_name": a.get("application_name", a["application_id"]),
                "criticality": a.get("criticality"),
                "architecture_type": a.get("architecture_type"),
                "application_category": a.get("application_category"),
                "platform": a.get("platform"),
                "source_file": "ARM.xlsx",
                "source_row": idx + 2,
            }
            for idx, a in enumerate(apps)
        ]
    )


def _seed_servers(store: Store, servers: list[tuple[str, str, str, str]]) -> None:
    store.insert_servers(
        [
            MatchedServer(
                resource_id=res_id,
                hostname=hostname,
                fqdn=f"{hostname}.corp.local",
                ip="10.0.0.1",
                os=os_name,
                status=status,
                cpu=4.0,
                ram_gb=16.0,
                disk_gb=100.0,
                match_method="exact_fqdn",
                confidence="high",
                members=[],
            )
            for res_id, hostname, os_name, status in servers
        ]
    )


def test_grouping_rules_registry_is_inspectable() -> None:
    rule_ids = [r.rule_id for r in GROUPING_RULES]
    assert rule_ids == [
        "GRP-CONFIRMED-CRITICAL",
        "GRP-SHARED-DB",
        "GRP-SHARED-APP-SERVER",
        "GRP-SHARED-NETWORK",
        "GRP-SHARED-MONITORING",
        "GRP-UNKNOWN-VALIDATION",
        "GRP-NO-DEP",
    ]
    for rule in GROUPING_RULES:
        assert callable(rule.evaluate)
        assert rule.recommendation


# ----- Rule 1: GRP-CONFIRMED-CRITICAL -----


def test_confirmed_critical_positive(tmp_path: Path) -> None:
    store = _empty_store(tmp_path)
    _seed_apps(
        store,
        [
            {"application_id": "APM001", "application_name": "Core Pay", "criticality": "Critical"},
            {"application_id": "APM002", "application_name": "Ledger", "criticality": "Medium"},
        ],
    )
    store.replace_dependency_classifications(
        [
            {
                "source_id": "APM001",
                "target_id": "APM002",
                "category": "confirmed",
                "relationship_basis": "ServiceNow app-to-app",
                "evidence_source": "baas",
                "evidence_reference": "BAAS.csv:row=10",
                "validation_status": "confirmed",
                "reason": "Explicit ServiceNow dependency.",
            }
        ]
    )

    rows = generate_migration_groups(store)
    crit_rows = [r for r in rows if r["rule_id"] == "GRP-CONFIRMED-CRITICAL"]
    assert len(crit_rows) == 2
    for row in crit_rows:
        assert row["recommendation"] == "Assess coordinated migration"
        assert row["review_status"] == "proposed"
        assert "BAAS.csv:row=10" in row["evidence"]
    app1_row = next(r for r in crit_rows if r["application_id"] == "APM001")
    assert app1_row["related_application_id"] == "APM002"


def test_confirmed_critical_negative_low_criticality(tmp_path: Path) -> None:
    store = _empty_store(tmp_path)
    _seed_apps(
        store,
        [
            {"application_id": "APM001", "application_name": "Internal Tool", "criticality": "Low"},
            {"application_id": "APM002", "application_name": "Helper", "criticality": "Low"},
        ],
    )
    store.replace_dependency_classifications(
        [
            {
                "source_id": "APM001",
                "target_id": "APM002",
                "category": "confirmed",
                "relationship_basis": "ServiceNow app-to-app",
                "evidence_source": "baas",
                "evidence_reference": "BAAS.csv:row=11",
                "validation_status": "confirmed",
                "reason": "Explicit ServiceNow dependency.",
            }
        ]
    )

    rows = generate_migration_groups(store)
    assert not [r for r in rows if r["rule_id"] == "GRP-CONFIRMED-CRITICAL"]


# ----- Rule 2: GRP-SHARED-DB -----


def test_shared_db_positive(tmp_path: Path) -> None:
    store = _empty_store(tmp_path)
    _seed_apps(store, [{"application_id": "APM001"}, {"application_id": "APM002"}])
    _seed_servers(store, [("RES-DB1", "proddb01", "RHEL 8", "operational")])
    store.replace_application_peers(
        [
            {
                "app_id": "APM001",
                "peer_app_id": "APM002",
                "shared_resource_id": "RES-DB1",
                "path": ["APM001", "BSN1", "RES-DB1", "BSN2", "APM002"],
                "relationship": "SHARED_INFRASTRUCTURE",
                "evidence_source": "baas",
                "evidence_reference": "BAAS.csv:row=20",
                "validation_status": "candidate",
                "is_retired_history": False,
            }
        ]
    )

    rows = generate_migration_groups(store)
    db_rows = [r for r in rows if r["rule_id"] == "GRP-SHARED-DB"]
    assert len(db_rows) == 1
    assert db_rows[0]["application_id"] == "APM001"
    assert db_rows[0]["related_application_id"] == "APM002"
    assert db_rows[0]["recommendation"] == "Investigate joint migration"
    assert db_rows[0]["review_status"] == "proposed"
    assert "shared_resource:RES-DB1" in db_rows[0]["evidence"]


def test_shared_db_negative_retired_and_non_db(tmp_path: Path) -> None:
    store = _empty_store(tmp_path)
    _seed_apps(store, [{"application_id": "APM001"}, {"application_id": "APM002"}])
    _seed_servers(
        store,
        [
            ("RES-DB-RET", "olddb01", "RHEL 7", "retired"),
            ("RES-APP1", "appnode01", "RHEL 8", "operational"),
        ],
    )
    store.replace_application_peers(
        [
            {
                "app_id": "APM001",
                "peer_app_id": "APM002",
                "shared_resource_id": "RES-DB-RET",
                "path": ["APM001", "RES-DB-RET", "APM002"],
                "relationship": "SHARED_INFRASTRUCTURE",
                "evidence_source": "baas",
                "evidence_reference": "BAAS.csv:row=21",
                "validation_status": "candidate",
                "is_retired_history": True,
            },
            {
                "app_id": "APM001",
                "peer_app_id": "APM002",
                "shared_resource_id": "RES-APP1",
                "path": ["APM001", "RES-APP1", "APM002"],
                "relationship": "SHARED_INFRASTRUCTURE",
                "evidence_source": "baas",
                "evidence_reference": "BAAS.csv:row=22",
                "validation_status": "candidate",
                "is_retired_history": False,
            },
        ]
    )

    rows = generate_migration_groups(store)
    assert not [r for r in rows if r["rule_id"] == "GRP-SHARED-DB"]


# ----- Rule 3: GRP-SHARED-APP-SERVER -----


def test_shared_app_server_positive_assessment_only(tmp_path: Path) -> None:
    store = _empty_store(tmp_path)
    _seed_apps(store, [{"application_id": "APM001"}, {"application_id": "APM002"}])
    _seed_servers(store, [("RES-APP1", "shrsrv01", "Windows Server 2019", "operational")])
    store.replace_application_peers(
        [
            {
                "app_id": "APM001",
                "peer_app_id": "APM002",
                "shared_resource_id": "RES-APP1",
                "path": ["APM001", "BSN1", "RES-APP1", "BSN2", "APM002"],
                "relationship": "SHARED_INFRASTRUCTURE",
                "evidence_source": "baas",
                "evidence_reference": "BAAS.csv:row=30",
                "validation_status": "candidate",
                "is_retired_history": False,
            }
        ]
    )

    rows = generate_migration_groups(store)
    app_rows = [r for r in rows if r["rule_id"] == "GRP-SHARED-APP-SERVER"]
    assert len(app_rows) == 1
    assert app_rows[0]["recommendation"] == "Evaluate separation or coordinated migration"
    assert app_rows[0]["review_status"] == "proposed"
    assert "does not force" in app_rows[0]["reason"].lower()


def test_shared_app_server_negative_when_database(tmp_path: Path) -> None:
    store = _empty_store(tmp_path)
    _seed_apps(store, [{"application_id": "APM001"}, {"application_id": "APM002"}])
    _seed_servers(store, [("RES-DB1", "dbsrv01", "Linux", "operational")])
    store.replace_application_peers(
        [
            {
                "app_id": "APM001",
                "peer_app_id": "APM002",
                "shared_resource_id": "RES-DB1",
                "path": ["APM001", "RES-DB1", "APM002"],
                "relationship": "SHARED_INFRASTRUCTURE",
                "evidence_source": "baas",
                "evidence_reference": "BAAS.csv:row=31",
                "validation_status": "candidate",
                "is_retired_history": False,
            }
        ]
    )

    rows = generate_migration_groups(store)
    assert not [r for r in rows if r["rule_id"] == "GRP-SHARED-APP-SERVER"]


# ----- Rule 4: GRP-SHARED-NETWORK -----


def test_shared_network_positive(tmp_path: Path) -> None:
    store = _empty_store(tmp_path)
    _seed_apps(store, [{"application_id": "APM001"}, {"application_id": "APM002"}])
    _seed_servers(store, [("RES-NET1", "f5-lb-01", "TMOS", "operational")])
    store.replace_components(
        [
            {
                "component_id": "CMP-1",
                "application_id": "APM001",
                "component_type": "Integration",
                "technology": "F5 Load Balancer",
                "resource_id": "RES-NET1",
                "validation_status": "confirmed",
                "rule_id": "DEC-INT-01",
                "evidence_source": "cmdb",
                "evidence_reference": "cmdb.csv:row=4",
            }
        ]
    )
    store.replace_application_peers(
        [
            {
                "app_id": "APM001",
                "peer_app_id": "APM002",
                "shared_resource_id": "RES-NET1",
                "path": ["APM001", "RES-NET1", "APM002"],
                "relationship": "SHARED_INFRASTRUCTURE",
                "evidence_source": "baas",
                "evidence_reference": "BAAS.csv:row=40",
                "validation_status": "candidate",
                "is_retired_history": False,
            }
        ]
    )

    rows = generate_migration_groups(store)
    net_rows = [r for r in rows if r["rule_id"] == "GRP-SHARED-NETWORK"]
    assert len(net_rows) == 1
    assert net_rows[0]["recommendation"] == "Assess connectivity and routing impacts"
    assert net_rows[0]["review_status"] == "proposed"


def test_shared_network_negative_plain_app_server(tmp_path: Path) -> None:
    store = _empty_store(tmp_path)
    _seed_apps(store, [{"application_id": "APM001"}, {"application_id": "APM002"}])
    _seed_servers(store, [("RES-APP1", "tomcat01", "RHEL 8", "operational")])
    store.replace_application_peers(
        [
            {
                "app_id": "APM001",
                "peer_app_id": "APM002",
                "shared_resource_id": "RES-APP1",
                "path": ["APM001", "RES-APP1", "APM002"],
                "relationship": "SHARED_INFRASTRUCTURE",
                "evidence_source": "baas",
                "evidence_reference": "BAAS.csv:row=41",
                "validation_status": "candidate",
                "is_retired_history": False,
            }
        ]
    )

    rows = generate_migration_groups(store)
    assert not [r for r in rows if r["rule_id"] == "GRP-SHARED-NETWORK"]


# ----- Rule 5: GRP-SHARED-MONITORING -----


def test_shared_monitoring_positive(tmp_path: Path) -> None:
    store = _empty_store(tmp_path)
    _seed_apps(
        store,
        [
            {"application_id": "APM001", "application_name": "Billing"},
            {"application_id": "APM002", "application_name": "Enterprise Monitoring"},
        ],
    )
    _seed_servers(store, [("RES-MON1", "splunk-fwd-01", "Linux", "operational")])
    store.replace_application_peers(
        [
            {
                "app_id": "APM001",
                "peer_app_id": "APM002",
                "shared_resource_id": "RES-MON1",
                "path": ["APM001", "RES-MON1", "APM002"],
                "relationship": "SHARED_INFRASTRUCTURE",
                "evidence_source": "baas",
                "evidence_reference": "BAAS.csv:row=50",
                "validation_status": "candidate",
                "is_retired_history": False,
            }
        ]
    )

    rows = generate_migration_groups(store)
    mon_rows = [r for r in rows if r["rule_id"] == "GRP-SHARED-MONITORING"]
    assert len(mon_rows) == 1
    assert mon_rows[0]["recommendation"] == "Plan monitoring continuity"
    assert mon_rows[0]["review_status"] == "proposed"


def test_shared_monitoring_negative_plain_app_server(tmp_path: Path) -> None:
    store = _empty_store(tmp_path)
    _seed_apps(store, [{"application_id": "APM001"}, {"application_id": "APM002"}])
    _seed_servers(store, [("RES-APP1", "web01", "RHEL 8", "operational")])
    store.replace_application_peers(
        [
            {
                "app_id": "APM001",
                "peer_app_id": "APM002",
                "shared_resource_id": "RES-APP1",
                "path": ["APM001", "RES-APP1", "APM002"],
                "relationship": "SHARED_INFRASTRUCTURE",
                "evidence_source": "baas",
                "evidence_reference": "BAAS.csv:row=51",
                "validation_status": "candidate",
                "is_retired_history": False,
            }
        ]
    )

    rows = generate_migration_groups(store)
    assert not [r for r in rows if r["rule_id"] == "GRP-SHARED-MONITORING"]


# ----- Rule 6 & Rule 7: GRP-UNKNOWN-VALIDATION & GRP-NO-DEP -----


def test_pilot_apm0000001_gets_unknown_validation_not_independent(tmp_path: Path) -> None:
    db = tmp_path / "pilot.sqlite"
    run_ingest(data_dir=FIXTURES, db_path=db)
    store = Store(db)
    classify_dependencies(store)
    decompose_applications(store)

    rows = generate_migration_groups(store)
    assert rows
    assert all(r["review_status"] == "proposed" for r in rows)
    assert all(len(r["evidence"]) > 0 for r in rows)

    pilot = get_application_migration_groups(store, "APM0000001")
    assert pilot is not None
    assert pilot["application_id"] == "APM0000001"
    pilot_rule_ids = {r["rule_id"] for r in pilot["recommendations"]}
    assert "GRP-UNKNOWN-VALIDATION" in pilot_rule_ids
    assert "GRP-NO-DEP" not in pilot_rule_ids


def test_unknown_validation_negative_when_confirmed_exists(tmp_path: Path) -> None:
    store = _empty_store(tmp_path)
    _seed_apps(store, [{"application_id": "APM001"}, {"application_id": "APM002"}])
    store.replace_dependency_classifications(
        [
            {
                "source_id": "APM001",
                "target_id": "APM002",
                "category": "confirmed",
                "relationship_basis": "ServiceNow app-to-app",
                "evidence_source": "baas",
                "evidence_reference": "BAAS.csv:row=60",
                "validation_status": "confirmed",
                "reason": "Confirmed.",
            },
            {
                "source_id": "APM001",
                "target_id": "UNOBSERVED_MONITORING_TARGETS",
                "category": "unknown",
                "relationship_basis": "missing monitoring evidence",
                "evidence_source": "system_gap_analysis",
                "evidence_reference": "application:APM001:no_monitoring_target_source",
                "validation_status": "unknown",
                "reason": "Unknown.",
            },
        ]
    )

    rows = generate_migration_groups(store)
    assert not [
        r for r in rows if r["application_id"] == "APM001" and r["rule_id"] == "GRP-UNKNOWN-VALIDATION"
    ]


def test_no_dep_positive_and_negative(tmp_path: Path) -> None:
    store = _empty_store(tmp_path)
    _seed_apps(
        store,
        [
            {"application_id": "APM-CLEAN", "application_name": "Standalone"},
            {"application_id": "APM-UNK", "application_name": "Unobserved"},
        ],
    )
    store.replace_dependency_classifications(
        [
            {
                "source_id": "APM-UNK",
                "target_id": "UNOBSERVED_MONITORING_TARGETS",
                "category": "unknown",
                "relationship_basis": "missing monitoring evidence",
                "evidence_source": "system_gap_analysis",
                "evidence_reference": "application:APM-UNK:no_monitoring_target_source",
                "validation_status": "unknown",
                "reason": "Missing monitoring.",
            }
        ]
    )

    rows = generate_migration_groups(store)
    clean_rows = [r for r in rows if r["application_id"] == "APM-CLEAN"]
    assert len(clean_rows) == 1
    assert clean_rows[0]["rule_id"] == "GRP-NO-DEP"
    assert (
        clean_rows[0]["recommendation"]
        == "Independent migration may be feasible, subject to validation"
    )
    assert clean_rows[0]["review_status"] == "proposed"
    assert len(clean_rows[0]["evidence"]) >= 1

    unk_rows = [r for r in rows if r["application_id"] == "APM-UNK"]
    assert [r["rule_id"] for r in unk_rows] == ["GRP-UNKNOWN-VALIDATION"]

    # Deterministic group_id across re-runs
    rows_again = generate_migration_groups(store)
    assert [r["group_id"] for r in rows] == [r["group_id"] for r in rows_again]


# ----- Lookup & Excel Export -----


def test_get_application_migration_groups_unknown_returns_none(tmp_path: Path) -> None:
    store = _empty_store(tmp_path)
    assert get_application_migration_groups(store, "APM9999999") is None


def test_export_findings_xlsx_valid_workbook(tmp_path: Path) -> None:
    db = tmp_path / "export.sqlite"
    run_ingest(data_dir=FIXTURES, db_path=db)
    store = Store(db)
    classify_dependencies(store)
    decompose_applications(store)
    generate_migration_groups(store)

    xlsx_bytes = export_findings_xlsx(store)
    assert isinstance(xlsx_bytes, bytes)
    assert len(xlsx_bytes) > 0

    wb = load_workbook(io.BytesIO(xlsx_bytes))
    assert wb.sheetnames == ["Relationships", "Shared Resources", "Recommendations"]

    ws_rel = wb["Relationships"]
    rel_headers = [cell.value for cell in ws_rel[1]]
    assert rel_headers == [
        "source_id",
        "target_id",
        "rel_type",
        "rel_type_raw",
        "evidence_source",
        "evidence_reference",
        "validation_status",
    ]
    assert ws_rel.max_row >= 2

    ws_sr = wb["Shared Resources"]
    sr_headers = [cell.value for cell in ws_sr[1]]
    assert sr_headers == [
        "resource_id",
        "distinct_app_count",
        "app_ids",
        "service_ids",
        "is_shared",
        "identity_status",
    ]
    assert ws_sr.max_row >= 2

    ws_rec = wb["Recommendations"]
    rec_headers = [cell.value for cell in ws_rec[1]]
    assert rec_headers == [
        "group_id",
        "application_id",
        "related_application_id",
        "rule_id",
        "recommendation",
        "reason",
        "evidence",
        "review_status",
    ]
    assert ws_rec.max_row >= 2
    for row in ws_rec.iter_rows(min_row=2, values_only=True):
        assert row[-1] == "proposed"
