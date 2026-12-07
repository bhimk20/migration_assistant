"""Tests for Phase 4 dependency classification and dependency matrix."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.dependency.classify import classify_dependencies, get_dependency_matrix
from app.dependency.ingest.pipeline import run_ingest
from app.dependency.store import Store

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _seed_ingested_store(tmp_path: Path) -> Store:
    """Run Phase 1 ingest on fixtures and populate Phase 2/3 relationships and peers."""
    db = tmp_path / "dep.sqlite"
    run_ingest(data_dir=FIXTURES, db_path=db)
    store = Store(db)

    servers_by_host = {s["hostname"]: s for s in store.list_servers()}

    # Phase 2 style BA-AS relationships: APM -> BSN (CONSUMES_SERVICE) and BSN -> server (DEPENDS_ON)
    service_to_app = {
        "BSN0000001": "APM0000001",
        "BSN0000002": "APM0000002",
        "BSN0000003": "APM0000003",
        "BSN0000004": "APM0000004",
        "BSN0000005": "APM0000005",
        "BSN0000006": "APM0000006",
        "BSN0000007": "APM0000007",
    }
    service_to_hosts = {
        "BSN0000001": ["appsrv01", "appsrv02", "dbsrv01", "dbsrv02"],
        "BSN0000002": ["shrsrv01", "ipconf01"],
        "BSN0000003": ["shrsrv01"],
        "BSN0000004": ["shrsrv02"],
        "BSN0000005": ["shrsrv02"],
        "BSN0000006": ["shrsrv03"],
        "BSN0000007": ["shrsrv03"],
    }

    rels: list[dict] = []
    row_num = 2
    for svc_id, app_id in service_to_app.items():
        rels.append(
            {
                "source_id": app_id,
                "target_id": svc_id,
                "rel_type_raw": "Uses::Used by",
                "rel_type": "CONSUMES_SERVICE",
                "evidence_source": "baas",
                "evidence_reference": f"BA_AS_Server_No_Filter==DO_NOT_RUN==.csv:row={row_num}",
                "validation_status": "confirmed",
            }
        )
        for host in service_to_hosts[svc_id]:
            srv = servers_by_host[host]
            rels.append(
                {
                    "source_id": svc_id,
                    "target_id": srv["resource_id"],
                    "rel_type_raw": "Depends on::Used by",
                    "rel_type": "DEPENDS_ON",
                    "evidence_source": "baas",
                    "evidence_reference": f"BA_AS_Server_No_Filter==DO_NOT_RUN==.csv:row={row_num}",
                    "validation_status": "confirmed",
                }
            )
            row_num += 1

    # Same-app VISUAL-GROUP containment (should NOT become a cross-app potential dependency)
    rels.append(
        {
            "source_id": "APM0000001",
            "target_id": "BSN0000001",
            "rel_type_raw": "Contains_Ref_List",
            "rel_type": "CONTAINS",
            "evidence_source": "visual_group",
            "evidence_reference": "VISUAL-GROUP.csv:row=2",
            "validation_status": "inferred",
        }
    )
    store.replace_relationships(rels)

    # Phase 3 style shared_resources and application_peers for Alpha, Beta, Gamma pairs
    shared_rows = []
    peer_rows = []
    pairs = [
        ("shrsrv01", "APM0000002", "BSN0000002", "APM0000003", "BSN0000003"),
        ("shrsrv02", "APM0000004", "BSN0000004", "APM0000005", "BSN0000005"),
        ("shrsrv03", "APM0000006", "BSN0000006", "APM0000007", "BSN0000007"),
    ]
    for host, app_a, svc_a, app_b, svc_b in pairs:
        res_id = servers_by_host[host]["resource_id"]
        shared_rows.append(
            {
                "resource_id": res_id,
                "distinct_app_count": 2,
                "app_ids": [app_a, app_b],
                "service_ids": [svc_a, svc_b],
                "is_shared": True,
                "identity_status": "matched",
                "is_retired_only": False,
            }
        )
        peer_rows.append(
            {
                "app_id": app_a,
                "peer_app_id": app_b,
                "shared_resource_id": res_id,
                "path": [app_a, svc_a, res_id, svc_b, app_b],
                "relationship": "SHARED_INFRASTRUCTURE",
                "evidence_source": "baas",
                "evidence_reference": f"shared_resource:{res_id}:{app_a}:{app_b}",
                "validation_status": "inferred",
                "is_retired_history": False,
            }
        )
        peer_rows.append(
            {
                "app_id": app_b,
                "peer_app_id": app_a,
                "shared_resource_id": res_id,
                "path": [app_b, svc_b, res_id, svc_a, app_a],
                "relationship": "SHARED_INFRASTRUCTURE",
                "evidence_source": "baas",
                "evidence_reference": f"shared_resource:{res_id}:{app_b}:{app_a}",
                "validation_status": "inferred",
                "is_retired_history": False,
            }
        )

    store.replace_shared_resources(shared_rows)
    store.replace_application_peers(peer_rows)
    return store


@pytest.fixture
def store(tmp_path: Path) -> Store:
    return _seed_ingested_store(tmp_path)


def test_pilot_has_zero_confirmed_and_shows_unknown_db_monitoring(store: Store):
    rows = classify_dependencies(store)
    pilot_rows = [r for r in rows if r["source_id"] == "APM0000001"]

    confirmed = [r for r in pilot_rows if r["category"] == "confirmed"]
    assert confirmed == []

    unknown = [r for r in pilot_rows if r["category"] == "unknown"]
    assert len(unknown) == 1
    assert unknown[0]["target_id"] == "UNOBSERVED_DB_MONITORING_TARGETS"
    assert unknown[0]["relationship_basis"] == "missing monitoring evidence"
    assert unknown[0]["evidence_source"] == "system_gap_analysis"
    assert unknown[0]["validation_status"] == "unknown"
    assert unknown[0]["evidence_reference"] == "application:APM0000001:no_monitoring_target_source"


def test_alpha_beta_gamma_shared_servers_are_potential_not_confirmed(store: Store):
    rows = classify_dependencies(store)

    expected_pairs = {
        ("APM0000002", "APM0000003"),
        ("APM0000003", "APM0000002"),
        ("APM0000004", "APM0000005"),
        ("APM0000005", "APM0000004"),
        ("APM0000006", "APM0000007"),
        ("APM0000007", "APM0000006"),
    }

    confirmed_pairs = {
        (r["source_id"], r["target_id"]) for r in rows if r["category"] == "confirmed"
    }
    assert confirmed_pairs == set()

    potential_shared = [
        r for r in rows if r["category"] == "potential" and r["relationship_basis"] == "shared server"
    ]
    assert {(r["source_id"], r["target_id"]) for r in potential_shared} == expected_pairs
    for row in potential_shared:
        assert row["validation_status"] == "inferred"
        assert "not a confirmed" in row["reason"].lower()


def test_explicit_service_to_service_servicenow_relationship_is_confirmed(store: Store):
    existing_rels = store.list_relationships()
    existing_rels.append(
        {
            "source_id": "BSN0000002",
            "target_id": "BSN0000004",
            "rel_type_raw": "Depends on::Used by",
            "rel_type": "DEPENDS_ON",
            "evidence_source": "baas",
            "evidence_reference": "BA_AS_Server_No_Filter==DO_NOT_RUN==.csv:row=99",
            "validation_status": "confirmed",
        }
    )
    store.replace_relationships(existing_rels)

    rows = classify_dependencies(store)
    confirmed = [r for r in rows if r["category"] == "confirmed"]
    assert len(confirmed) == 1
    assert confirmed[0]["source_id"] == "APM0000002"
    assert confirmed[0]["target_id"] == "APM0000004"
    assert confirmed[0]["relationship_basis"] == "ServiceNow service-to-service"
    assert confirmed[0]["evidence_source"] == "baas"
    assert confirmed[0]["evidence_reference"] == "BA_AS_Server_No_Filter==DO_NOT_RUN==.csv:row=99"
    assert confirmed[0]["validation_status"] == "confirmed"


def test_explicit_app_to_app_and_unmapped_service_to_service_confirmed(store: Store):
    existing_rels = store.list_relationships()
    existing_rels.extend(
        [
            {
                "source_id": "APM0000004",
                "target_id": "APM0000006",
                "rel_type_raw": "Consumes::Provided by",
                "rel_type": "DEPENDS_ON",
                "evidence_source": "servicenow",
                "evidence_reference": "servicenow_cmdb_rel.csv:row=12",
                "validation_status": "confirmed",
            },
            # Unmapped service-to-service (BSN9999999 not owned by any app)
            {
                "source_id": "BSN0000006",
                "target_id": "BSN9999999",
                "rel_type_raw": "Depends on::Used by",
                "rel_type": "DEPENDS_ON",
                "evidence_source": "baas",
                "evidence_reference": "baas.csv:row=201",
                "validation_status": "confirmed",
            },
        ]
    )
    store.insert_services(
        [
            {
                "service_id": "BSN9999999",
                "service_name": "Unmapped External Service",
                "source_file": "baas.csv",
                "source_row": 201,
            }
        ]
    )
    store.replace_relationships(existing_rels)

    rows = classify_dependencies(store)
    confirmed = {(r["source_id"], r["target_id"]): r for r in rows if r["category"] == "confirmed"}
    assert ("APM0000004", "APM0000006") in confirmed
    assert confirmed[("APM0000004", "APM0000006")]["relationship_basis"] == "ServiceNow app-to-app"
    assert ("BSN0000006", "BSN9999999") in confirmed
    assert (
        confirmed[("BSN0000006", "BSN9999999")]["relationship_basis"]
        == "ServiceNow service-to-service"
    )


def test_visual_group_cross_app_and_shared_db_server_and_retired_exclusion(store: Store):
    servers_by_host = {s["hostname"]: s for s in store.list_servers()}
    dbsrv01_id = servers_by_host["dbsrv01"]["resource_id"]
    retired_id = servers_by_host["appsrv03"]["resource_id"]

    # Add a shared database server peer (operational) and a retired-history peer
    peers = store.list_application_peers(include_retired_history=True)
    peers.extend(
        [
            {
                "app_id": "APM0000001",
                "peer_app_id": "APM0000002",
                "shared_resource_id": dbsrv01_id,
                "path": ["APM0000001", "BSN0000001", dbsrv01_id, "BSN0000002", "APM0000002"],
                "relationship": "SHARED_INFRASTRUCTURE",
                "evidence_source": "baas",
                "evidence_reference": f"shared_resource:{dbsrv01_id}:APM0000001:APM0000002",
                "validation_status": "inferred",
                "is_retired_history": False,
            },
            {
                "app_id": "APM0000001",
                "peer_app_id": "APM0000007",
                "shared_resource_id": retired_id,
                "path": ["APM0000001", "BSN0000001", retired_id, "BSN0000007", "APM0000007"],
                "relationship": "SHARED_INFRASTRUCTURE",
                "evidence_source": "baas",
                "evidence_reference": f"shared_resource:{retired_id}:APM0000001:APM0000007",
                "validation_status": "inferred",
                "is_retired_history": True,
            },
        ]
    )
    store.replace_application_peers(peers)

    # Add a cross-app VISUAL-GROUP Dependencies_Ref_List edge
    rels = store.list_relationships()
    rels.append(
        {
            "source_id": "APM0000003",
            "target_id": "APM0000005",
            "rel_type_raw": "Dependencies_Ref_List",
            "rel_type": "DEPENDS_ON",
            "evidence_source": "visual_group",
            "evidence_reference": "VISUAL-GROUP.csv:row=42",
            "validation_status": "inferred",
        }
    )
    store.replace_relationships(rels)

    rows = classify_dependencies(store)
    potential = [r for r in rows if r["category"] == "potential"]

    db_edges = [
        r
        for r in potential
        if r["source_id"] == "APM0000001" and r["target_id"] == "APM0000002"
    ]
    assert len(db_edges) == 1
    assert db_edges[0]["relationship_basis"] == "shared database server"

    # Retired history peer must NOT appear
    assert not any(
        r["source_id"] == "APM0000001" and r["target_id"] == "APM0000007" for r in potential
    )

    # Same-app APM0000001 -> BSN0000001 VISUAL-GROUP Contains_Ref_List must NOT appear
    assert not any(
        r["source_id"] == "APM0000001" and r["target_id"] == "BSN0000001" for r in potential
    )

    # Cross-app VISUAL-GROUP Dependencies_Ref_List must appear as potential
    vg_edges = [
        r
        for r in potential
        if r["source_id"] == "APM0000003"
        and r["target_id"] == "APM0000005"
        and r["relationship_basis"] == "VISUAL-GROUP grouping"
    ]
    assert len(vg_edges) == 1
    assert vg_edges[0]["evidence_source"] == "visual_group"
    assert vg_edges[0]["evidence_reference"] == "VISUAL-GROUP.csv:row=42"


def test_no_classification_has_empty_evidence_reference(store: Store):
    rows = classify_dependencies(store)
    assert len(rows) > 0
    for row in rows:
        assert isinstance(row["evidence_reference"], str)
        assert row["evidence_reference"].strip() != ""

    persisted = store.list_dependency_classifications()
    assert len(persisted) == len(rows)
    for row in persisted:
        assert row["evidence_reference"].strip() != ""


def test_dependency_matrix_grouped_output_and_unknown_id(store: Store):
    # Add one confirmed relationship so all three categories are exercised
    rels = store.list_relationships()
    rels.append(
        {
            "source_id": "BSN0000002",
            "target_id": "BSN0000004",
            "rel_type_raw": "Depends on::Used by",
            "rel_type": "DEPENDS_ON",
            "evidence_source": "baas",
            "evidence_reference": "BA_AS.csv:row=50",
            "validation_status": "confirmed",
        }
    )
    store.replace_relationships(rels)
    classify_dependencies(store)

    assert get_dependency_matrix(store, "APM_DOES_NOT_EXIST") is None

    matrix = get_dependency_matrix(store, "APM0000002")
    assert matrix is not None
    assert matrix["application_id"] == "APM0000002"
    assert matrix["application_name"] == "Alpha Advisor Site"
    assert len(matrix["confirmed"]) == 1
    assert len(matrix["potential"]) == 1
    assert len(matrix["unknown"]) == 1

    expected_keys = {
        "source",
        "target",
        "relationship",
        "evidence_status",
        "evidence_reference",
        "evidence_source",
        "reason",
    }
    for cat in ("confirmed", "potential", "unknown"):
        for item in matrix[cat]:
            assert set(item.keys()) == expected_keys
            assert item["evidence_reference"].strip() != ""

    # Re-running classify_dependencies replaces rather than duplicating
    classify_dependencies(store)
    matrix_again = get_dependency_matrix(store, "APM0000002")
    assert matrix_again == matrix
