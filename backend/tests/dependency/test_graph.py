"""Tests for Phase 6 in-memory NetworkX dependency graph and bounded traversal."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.dependency.graph import (
    MAX_TRAVERSAL_DEPTH,
    build_dependency_graph,
    query_application_graph,
)
from app.dependency.ingest.pipeline import run_ingest
from app.dependency.records import MatchedServer, ServerRecord
from app.dependency.store import Store

FIXTURES = Path(__file__).resolve().parent / "fixtures"


@pytest.fixture
def ingested_store(tmp_path: Path) -> Store:
    db = tmp_path / "dep_graph.sqlite"
    report = run_ingest(data_dir=FIXTURES, db_path=db)
    assert report.errors == []
    return Store(db)


def test_pilot_depth_2_has_service_and_four_operational_servers_no_retired(
    ingested_store: Store,
) -> None:
    result = query_application_graph(ingested_store, "APM0000001", depth=2)
    assert result is not None
    assert result["application_id"] == "APM0000001"
    assert result["depth"] == 2
    assert result["status_filter"] == "all"

    nodes_by_id = {n["id"]: n for n in result["nodes"]}
    assert "APM0000001" in nodes_by_id
    assert nodes_by_id["APM0000001"]["depth"] == 0
    assert nodes_by_id["APM0000001"]["node_type"] == "Business Application"

    assert "BSN0000001" in nodes_by_id
    assert nodes_by_id["BSN0000001"]["depth"] == 1
    assert nodes_by_id["BSN0000001"]["node_type"] == "Application Service"

    server_nodes = [n for n in result["nodes"] if n["depth"] == 2]
    assert len(server_nodes) == 4
    assert {n["label"] for n in server_nodes} == {"appsrv01", "appsrv02", "dbsrv01", "dbsrv02"}
    assert all(n["status"] == "operational" for n in server_nodes)
    assert all(n["node_type"] == "Server" for n in server_nodes)

    # Retired servers must never appear in the active graph.
    retired_hostnames = {"appsrv01-old", "appsrv03", "dbsrv03"}
    assert retired_hostnames.isdisjoint({n["label"] for n in result["nodes"]})


def test_retired_servers_excluded_from_built_graph(ingested_store: Store) -> None:
    graph = build_dependency_graph(ingested_store)
    retired_ids = {
        srv["resource_id"]
        for srv in ingested_store.list_servers()
        if srv["status"] in {"retired", "decommissioned"}
    }
    assert retired_ids
    assert retired_ids.isdisjoint(set(graph.nodes))


def test_alpha_and_beta_pairs_share_server_without_direct_depends_on(
    ingested_store: Store,
) -> None:
    graph = build_dependency_graph(ingested_store)

    for app_a, app_b, shared_host in (
        ("APM0000002", "APM0000003", "shrsrv01"),
        ("APM0000004", "APM0000005", "shrsrv02"),
    ):
        direct_edges_ab = list(graph.get_edge_data(app_a, app_b, default={}).values())
        direct_edges_ba = list(graph.get_edge_data(app_b, app_a, default={}).values())
        assert all(e["rel_type"] != "DEPENDS_ON" for e in direct_edges_ab + direct_edges_ba)
        assert any(
            e["rel_type"] == "SHARES_RESOURCE" and e["validation_status"] == "inferred"
            for e in direct_edges_ab
        )

        # Confirmed traversal reaches the shared server at depth 2, peer service at depth 3,
        # and peer application at depth 4 via APP -> SERVICE -> SERVER <- SERVICE <- APP.
        res_confirmed = query_application_graph(
            ingested_store, app_a, depth=4, status="confirmed"
        )
        assert res_confirmed is not None
        by_id = {n["id"]: n for n in res_confirmed["nodes"]}
        shared_nodes = [n for n in res_confirmed["nodes"] if n["label"] == shared_host]
        assert len(shared_nodes) == 1
        assert shared_nodes[0]["node_type"] == "Shared Infrastructure"
        assert shared_nodes[0]["depth"] == 2
        assert app_b in by_id
        assert by_id[app_b]["depth"] == 4


def test_status_filtering_confirmed_and_inferred(ingested_store: Store) -> None:
    confirmed = query_application_graph(ingested_store, "APM0000001", depth=2, status="confirmed")
    assert confirmed is not None
    assert confirmed["edges"]
    assert all(e["validation_status"] == "confirmed" for e in confirmed["edges"])

    inferred = query_application_graph(ingested_store, "APM0000001", depth=2, status="inferred")
    assert inferred is not None
    assert inferred["edges"]
    assert all(e["validation_status"] == "inferred" for e in inferred["edges"])
    assert all(n["path_strength"] == "inferred" for n in inferred["nodes"] if n["depth"] > 0)


def test_depth_1_returns_only_direct_application_relationships(ingested_store: Store) -> None:
    result = query_application_graph(ingested_store, "APM0000001", depth=1)
    assert result is not None
    assert {n["id"] for n in result["nodes"]} == {"APM0000001", "BSN0000001"}
    assert all(e["source"] == "APM0000001" for e in result["edges"])


def test_depth_and_status_validation_errors(ingested_store: Store) -> None:
    with pytest.raises(ValueError, match="depth must be between 1 and"):
        query_application_graph(ingested_store, "APM0000001", depth=MAX_TRAVERSAL_DEPTH + 1)

    with pytest.raises(ValueError, match="depth must be between 1 and"):
        query_application_graph(ingested_store, "APM0000001", depth=0)

    with pytest.raises(ValueError, match="status must be one of"):
        query_application_graph(ingested_store, "APM0000001", depth=2, status="bogus")


def test_every_returned_edge_includes_evidence_attributes(ingested_store: Store) -> None:
    result = query_application_graph(ingested_store, "APM0000002", depth=3, status="all")
    assert result is not None
    assert result["edges"]
    for edge in result["edges"]:
        assert edge["evidence_source"]
        assert edge["evidence_reference"]
        assert edge["validation_status"] in {"confirmed", "inferred", "candidate", "unknown"}


def test_unknown_application_id_returns_none(ingested_store: Store) -> None:
    assert query_application_graph(ingested_store, "APM9999999", depth=2) is None


def test_path_strength_tracks_weakest_link_independently_of_depth(tmp_path: Path) -> None:
    store = Store(tmp_path / "strength.sqlite")
    store.init_schema()
    store.insert_applications(
        [
            {"application_id": "APM1", "application_name": "App One"},
            {"application_id": "APM2", "application_name": "App Two"},
        ]
    )
    store.insert_services([{"service_id": "BSN1", "service_name": "Svc One"}])
    store.insert_servers(
        [
            MatchedServer(
                resource_id="srv-1",
                hostname="srv01",
                fqdn="srv01.local",
                ip="10.0.0.1",
                os="Linux",
                status="operational",
                cpu=2.0,
                ram_gb=8.0,
                disk_gb=50.0,
                match_method="serial",
                confidence="high",
                members=[
                    ServerRecord(
                        source="cmdb",
                        source_file="cmdb.csv",
                        source_row=1,
                        raw_name="srv01",
                        short_name="srv01",
                        fqdn="srv01.local",
                        ip="10.0.0.1",
                        serial="SN1",
                        status="operational",
                    )
                ],
            )
        ]
    )
    store.replace_relationships(
        [
            {
                "source_id": "APM1",
                "target_id": "BSN1",
                "rel_type": "CONSUMES_SERVICE",
                "evidence_source": "baas",
                "evidence_reference": "baas.csv:1",
                "validation_status": "confirmed",
            },
            {
                "source_id": "BSN1",
                "target_id": "srv-1",
                "rel_type": "DEPENDS_ON",
                "evidence_source": "visual_group",
                "evidence_reference": "vg.csv:2",
                "validation_status": "inferred",
            },
            # Unconfirmed direct app->app DEPENDS_ON must be suppressed unless classified confirmed.
            {
                "source_id": "APM1",
                "target_id": "APM2",
                "rel_type": "DEPENDS_ON",
                "evidence_source": "visual_group",
                "evidence_reference": "vg.csv:3",
                "validation_status": "inferred",
            },
        ]
    )

    result = query_application_graph(store, "APM1", depth=2, status="all")
    assert result is not None
    nodes = {n["id"]: n for n in result["nodes"]}
    assert nodes["BSN1"]["depth"] == 1
    assert nodes["BSN1"]["path_strength"] == "confirmed"
    assert nodes["srv-1"]["depth"] == 2
    assert nodes["srv-1"]["path_strength"] == "inferred"
    assert "APM2" not in nodes

    # When dependency_classification confirms APM1 -> APM2, direct DEPENDS_ON is included.
    store.replace_dependency_classifications(
        [
            {
                "source_id": "APM1",
                "target_id": "APM2",
                "category": "confirmed",
                "relationship_basis": "ServiceNow app-to-app",
                "evidence_source": "baas",
                "evidence_reference": "baas.csv:10",
                "validation_status": "confirmed",
                "reason": "Explicit ServiceNow app-to-app dependency.",
            }
        ]
    )
    confirmed_res = query_application_graph(store, "APM1", depth=1, status="confirmed")
    assert confirmed_res is not None
    assert any(
        e["source"] == "APM1" and e["target"] == "APM2" and e["rel_type"] == "DEPENDS_ON"
        for e in confirmed_res["edges"]
    )


def test_graph_query_does_not_mutate_store(ingested_store: Store) -> None:
    before = ingested_store.summary()
    query_application_graph(ingested_store, "APM0000001", depth=3, status="all")
    after = ingested_store.summary()
    assert before == after
