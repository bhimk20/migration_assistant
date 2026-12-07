"""Tests for Phase 2 relationship resolver (app.dependency.resolver)."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.dependency.ingest.loaders import load_baas_relationships, load_visual_group
from app.dependency.ingest.pipeline import run_ingest
from app.dependency.records import MatchedServer, ServerRecord
from app.dependency.resolver import build_relationships, ingest_relationships, resolve
from app.dependency.store import Store

FIXTURES = Path(__file__).resolve().parent / "fixtures"


@pytest.fixture
def resolved_store(tmp_path: Path) -> Store:
    db = tmp_path / "dep.sqlite"
    run_ingest(data_dir=FIXTURES, db_path=db)
    store = Store(db)
    baas_rows = load_baas_relationships(FIXTURES / "BA_AS_Server_No_Filter==DO_NOT_RUN==.csv")
    visual_rows = load_visual_group(FIXTURES / "VISUAL-GROUP.csv")
    rel_count, unresolved_count = ingest_relationships(store, baas_rows, visual_rows)
    assert rel_count > 0
    assert unresolved_count == 0
    return store


def test_pilot_application_resolves_service_and_servers(resolved_store: Store) -> None:
    result = resolve(resolved_store, "APM0000001")
    assert result is not None

    assert result["application"] == {
        "application_id": "APM0000001",
        "application_name": "Sample Monitoring App",
        "environment": "Production",
        "criticality": "Medium",
        "disposition": "Installed",
    }

    assert len(result["services"]) == 1
    svc = result["services"][0]
    assert svc["service_id"] == "BSN0000001"
    assert svc["service_name"] == "Sample Monitoring App - AS"
    assert svc["rel_type"] == "CONSUMES_SERVICE"
    assert svc["rel_type_raw"] == "Uses::Used by"
    assert svc["evidence_source"] == "baas"
    assert svc["evidence_reference"].startswith("BA_AS_Server_No_Filter==DO_NOT_RUN==.csv:")
    assert svc["validation_status"] == "confirmed"

    current_hosts = sorted(s["hostname"] for s in result["servers_current"])
    retired_hosts = sorted(s["hostname"] for s in result["servers_retired"])
    assert current_hosts == ["appsrv01", "appsrv02", "dbsrv01", "dbsrv02"]
    assert retired_hosts == ["appsrv01-old", "appsrv03"]

    for srv in result["servers_current"] + result["servers_retired"]:
        assert srv["service_id"] == "BSN0000001"
        assert srv["rel_type"] == "DEPENDS_ON"
        assert srv["rel_type_raw"] == "Depends on::Used by"
        assert srv["evidence_source"] == "baas"
        assert srv["validation_status"] == "confirmed"

    assert result["unresolved"] == []


def test_unknown_application_returns_none(resolved_store: Store) -> None:
    assert resolve(resolved_store, "APM9999999") is None


def test_visual_group_edges_inferred_and_mapped(resolved_store: Store) -> None:
    result = resolve(resolved_store, "APM0000001")
    assert result is not None

    visual_edges = [e for e in result["edges"] if e["evidence_source"] == "visual_group"]
    assert visual_edges
    assert all(e["validation_status"] == "inferred" for e in visual_edges)
    assert any(e["rel_type"] == "CONTAINS" and e["rel_type_raw"] == "Contains_Ref_List" for e in visual_edges)
    assert any(
        e["rel_type"] == "PARENT_OF" and e["rel_type_raw"] in ("Parents_Ref_List", "POID")
        for e in visual_edges
    )

    # SRV-* OIDs should be mapped to canonical server resource_ids, not left as SRV-*
    known_server_ids = {s["resource_id"] for s in resolved_store.list_servers()}
    bsn_contains_targets = {
        e["target_id"]
        for e in visual_edges
        if e["source_id"] == "BSN0000001" and e["rel_type"] == "CONTAINS"
    }
    assert bsn_contains_targets
    assert bsn_contains_targets.issubset(known_server_ids)


def test_no_application_to_application_edges(tmp_path: Path) -> None:
    store = Store(tmp_path / "dep.sqlite")
    store.init_schema()
    store.insert_applications(
        [
            {"application_id": "APM0000001", "application_name": "App One"},
            {"application_id": "APM0000002", "application_name": "App Two"},
        ]
    )
    visual_rows = [
        {
            "CLASS": "Application",
            "OID": "APM0000001",
            "POID": "APM0000002",
            "Contains_Ref_List": "APM0000002",
            "Dependencies_Ref_List": "APM0000002",
            "Parents_Ref_List": "APM0000002",
            "source_file": "VISUAL-GROUP.csv",
            "source_row": 1,
        }
    ]
    rels, _ = build_relationships(store, [], visual_rows)
    assert rels == []

    ingest_relationships(store, [], visual_rows)
    res = resolve(store, "APM0000001")
    assert res is not None
    assert res["edges"] == []


def test_unresolved_missing_server_and_service_and_no_fuzzy_match(tmp_path: Path) -> None:
    store = Store(tmp_path / "dep.sqlite")
    store.init_schema()
    store.insert_applications([{"application_id": "APM1", "application_name": "App 1"}])
    store.insert_services([{"service_id": "BSN1", "service_name": "Svc 1"}])
    store.insert_servers(
        [
            MatchedServer(
                resource_id="srv-1",
                hostname="appsrv01",
                fqdn="appsrv01.example.internal",
                ip="10.0.0.11",
                os="Linux",
                status="operational",
                cpu=2.0,
                ram_gb=8.0,
                disk_gb=50.0,
                match_method="single_source",
                confidence="low",
                members=(
                    ServerRecord(
                        source="cmdb",
                        source_file="cmdb.csv",
                        source_row=1,
                        raw_name="appsrv01",
                        short_name="appsrv01",
                        fqdn="appsrv01.example.internal",
                        ip="10.0.0.11",
                        serial="421a2b3c4d5e6f708192a3b4c5d6e7f8",
                        status="operational",
                    ),
                ),
            )
        ]
    )

    baas_rows = [
        # Missing server
        {
            "u_business_application_1.number": "APM1",
            "u_rel_business_application_1_service_1.type": "Uses::Used by",
            "u_service_1.number": "BSN1",
            "u_rel_service_1_server_1.type": "Depends on::Used by",
            "u_server_1": "ghostsrv99",
            "u_server_1.fqdn": "ghostsrv99.example.internal",
            "u_server_1.ip_address": "10.0.0.99",
            "u_server_1.serial_number": "",
            "source_file": "baas.csv",
            "source_row": 1,
        },
        # Same short name as appsrv01, but different IP and no serial/fqdn -> must NOT fuzzy match
        {
            "u_business_application_1.number": "APM1",
            "u_rel_business_application_1_service_1.type": "Uses::Used by",
            "u_service_1.number": "BSN1",
            "u_rel_service_1_server_1.type": "Depends on::Used by",
            "u_server_1": "appsrv01",
            "u_server_1.fqdn": "",
            "u_server_1.ip_address": "10.0.0.250",
            "u_server_1.serial_number": "",
            "source_file": "baas.csv",
            "source_row": 2,
        },
        # Missing service
        {
            "u_business_application_1.number": "APM1",
            "u_rel_business_application_1_service_1.type": "Uses::Used by",
            "u_service_1.number": "BSN_MISSING",
            "u_rel_service_1_server_1.type": "Depends on::Used by",
            "u_server_1": "appsrv01",
            "u_server_1.fqdn": "appsrv01.example.internal",
            "u_server_1.ip_address": "10.0.0.11",
            "u_server_1.serial_number": "",
            "source_file": "baas.csv",
            "source_row": 3,
        },
    ]

    rel_count, unres_count = ingest_relationships(store, baas_rows, [])
    assert rel_count == 2  # APM1 -> BSN1 from row 1 and row 2 (distinct evidence_reference)
    assert unres_count == 3

    res = resolve(store, "APM1")
    assert res is not None
    assert res["servers_current"] == []
    assert res["servers_retired"] == []
    assert len(res["unresolved"]) == 3
    ref_types = sorted(u["ref_type"] for u in res["unresolved"])
    assert ref_types == ["server", "server", "service"]


def test_baas_matching_fallbacks_and_decommissioned_and_dedup(tmp_path: Path) -> None:
    store = Store(tmp_path / "dep.sqlite")
    store.init_schema()
    store.insert_applications([{"application_id": "APM1", "application_name": "App 1"}])
    store.insert_services([{"service_id": "BSN1", "service_name": "Svc 1"}])
    store.insert_servers(
        [
            MatchedServer(
                resource_id="srv-decom",
                hostname="decom01",
                fqdn="decom01.example.internal",
                ip="10.0.0.77",
                os="Linux",
                status="decommissioned",
                cpu=2.0,
                ram_gb=4.0,
                disk_gb=40.0,
                match_method="single_source",
                confidence="low",
                members=(
                    ServerRecord(
                        source="cmdb",
                        source_file="cmdb.csv",
                        source_row=1,
                        raw_name="decom01",
                        short_name="decom01",
                        fqdn="decom01.example.internal",
                        ip="10.0.0.77",
                        serial="VMware-11 22 33 44 55 66 77 88-99 aa bb cc dd ee ff 00",
                        status="decommissioned",
                    ),
                ),
            )
        ]
    )

    row = {
        "u_business_application_1.number": "APM1",
        "u_rel_business_application_1_service_1.type": "Uses::Used by",
        "u_service_1.number": "BSN1",
        "u_rel_service_1_server_1.type": "Depends on::Used by",
        "u_server_1": "DECOM01",
        "u_server_1.fqdn": "",
        "u_server_1.ip_address": "10.0.0.77",
        "u_server_1.serial_number": "",
        "source_file": "baas.csv",
        "source_row": 5,
    }
    visual = [
        {
            "CLASS": "Business Service",
            "OID": "BSN1",
            "Dependencies_Ref_List": "SRV-unmapped",
            "source_file": "visual.csv",
            "source_row": 2,
        }
    ]
    # Duplicate BA-AS row should be deduplicated
    rels, unresolved = build_relationships(store, [row, dict(row)], visual)
    assert unresolved == []
    assert len(rels) == 3  # APM1->BSN1, BSN1->srv-decom, BSN1->SRV-unmapped

    ingest_relationships(store, [row, dict(row)], visual)
    res = resolve(store, "APM1")
    assert res is not None
    assert res["servers_current"] == []
    assert [s["resource_id"] for s in res["servers_retired"]] == ["srv-decom"]
    assert any(
        e["target_id"] == "SRV-unmapped" and e["rel_type"] == "VISUAL_DEPENDENCY"
        for e in res["edges"]
    )
