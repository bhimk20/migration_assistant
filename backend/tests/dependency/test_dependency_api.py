"""HTTP tests for /dependency routes. Env overrides point at the fixtures and a tmp database."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app

FIXTURES = Path(__file__).resolve().parent / "fixtures"


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("DEPENDENCY_DATA_DIR", str(FIXTURES))
    monkeypatch.setenv("DEPENDENCY_DB_PATH", str(tmp_path / "dep.sqlite"))
    return TestClient(app)


def test_inventory_before_ingest_is_409(client: TestClient):
    assert client.get("/dependency/inventory/summary").status_code == 409
    assert client.get("/dependency/inventory/reviews").status_code == 409


def test_profile_before_ingest_is_404(client: TestClient):
    assert client.get("/dependency/profile").status_code == 404


def test_ingest_then_read_inventory(client: TestClient):
    response = client.post("/dependency/ingest")
    assert response.status_code == 200
    report = response.json()
    assert report["servers"] == 12
    assert report["reviews"] == 1
    assert report["errors"] == []

    summary = client.get("/dependency/inventory/summary").json()
    assert summary["server_counts_by_status"] == {"operational": 9, "retired": 3}
    assert summary["review_count"] == 1
    assert summary["reviews_by_reason"] == {"ip_conflict": 1}
    assert summary["application_count"] == 7
    assert summary["service_count"] == 7

    reviews = client.get("/dependency/inventory/reviews").json()
    assert len(reviews) == 1
    assert reviews[0]["reason"] == "ip_conflict"
    assert reviews[0]["short_name"] == "ipconf01"
    assert {c["source"] for c in reviews[0]["detail"]["candidates"]} == {
        "cmdb",
        "baas",
        "rvtools",
    }


def test_profile_after_ingest(client: TestClient):
    client.post("/dependency/ingest")
    response = client.get("/dependency/profile")
    assert response.status_code == 200
    assert response.json()["rvtools"][0]["file"] == "rvtools_export_a.xlsx"


def test_phase2_application_resolve_endpoint(client: TestClient):
    client.post("/dependency/ingest")
    apps_resp = client.get("/dependency/applications")
    assert apps_resp.status_code == 200
    apps = apps_resp.json()
    assert len(apps) == 7
    assert apps[0]["application_id"] == "APM0000001"

    resp = client.get("/dependency/applications/APM0000001")
    assert resp.status_code == 200
    data = resp.json()
    assert data["application"]["application_id"] == "APM0000001"
    assert [s["service_id"] for s in data["services"]] == ["BSN0000001"]
    assert sorted(s["hostname"] for s in data["servers_current"]) == [
        "appsrv01",
        "appsrv02",
        "dbsrv01",
        "dbsrv02",
    ]
    assert sorted(s["hostname"] for s in data["servers_retired"]) == ["appsrv01-old", "appsrv03"]
    assert client.get("/dependency/applications/APM9999999").status_code == 404


def test_phase3_shared_endpoint(client: TestClient):
    client.post("/dependency/ingest")
    pilot = client.get("/dependency/applications/APM0000001/shared")
    assert pilot.status_code == 200
    assert pilot.json()["shared_resources"] == []

    alpha = client.get("/dependency/applications/APM0000002/shared")
    assert alpha.status_code == 200
    shared = alpha.json()["shared_resources"]
    assert [r["hostname"] for r in shared] == ["shrsrv01"]
    assert shared[0]["peers"][0]["peer_app_id"] == "APM0000003"
    assert shared[0]["peers"][0]["relationship"] == "SHARED_INFRASTRUCTURE"
    assert client.get("/dependency/applications/APM9999999/shared").status_code == 404


def test_phase4_dependency_matrix_endpoint(client: TestClient):
    client.post("/dependency/ingest")
    pilot = client.get("/dependency/applications/APM0000001/dependency-matrix")
    assert pilot.status_code == 200
    data = pilot.json()
    assert data["confirmed"] == []
    assert len(data["unknown"]) >= 1

    alpha = client.get("/dependency/applications/APM0000002/dependency-matrix")
    assert alpha.status_code == 200
    assert alpha.json()["confirmed"] == []
    assert any(row["target"] == "APM0000003" for row in alpha.json()["potential"])
    assert client.get("/dependency/applications/APM9999999/dependency-matrix").status_code == 404


def test_phase5_components_endpoint(client: TestClient):
    client.post("/dependency/ingest")
    resp = client.get("/dependency/applications/APM0000001/components")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_components"] == 4
    all_comps = [c for items in data["components_by_tier"].values() for c in items]
    assert all(c["rule_id"] for c in all_comps)
    assert client.get("/dependency/applications/APM9999999/components").status_code == 404


def test_phase6_graph_endpoint(client: TestClient):
    client.post("/dependency/ingest")
    resp = client.get("/dependency/graph/APM0000001?depth=2&status=all")
    assert resp.status_code == 200
    data = resp.json()
    node_ids = {n["id"] for n in data["nodes"]}
    assert "APM0000001" in node_ids
    assert "BSN0000001" in node_ids
    assert len([n for n in data["nodes"] if n["node_type"] == "Server"]) == 4

    assert client.get("/dependency/graph/APM0000001?depth=99").status_code == 400
    assert client.get("/dependency/graph/APM9999999?depth=2").status_code == 404


def test_phase7_migration_groups_and_excel_export_endpoints(client: TestClient):
    import io

    from openpyxl import load_workbook

    client.post("/dependency/ingest")
    resp = client.get("/dependency/applications/APM0000001/migration-groups")
    assert resp.status_code == 200
    recs = resp.json()["recommendations"]
    assert len(recs) >= 1
    assert all(r["review_status"] == "proposed" for r in recs)
    assert client.get("/dependency/applications/APM9999999/migration-groups").status_code == 404

    xlsx = client.get("/dependency/exports/findings.xlsx")
    assert xlsx.status_code == 200
    wb = load_workbook(io.BytesIO(xlsx.content))
    assert wb.sheetnames == ["Relationships", "Shared Resources", "Recommendations"]


def test_phase8_bom_and_spec_endpoints(client: TestClient):
    from app.estimator.models.spec import ArchitectureSpec

    client.post("/dependency/ingest")
    bom_resp = client.get("/dependency/applications/APM0000001/bom")
    assert bom_resp.status_code == 200
    bom = bom_resp.json()
    assert len(bom["dedicated_resources"]) == 4
    assert bom["shared_resources"] == []
    assert client.get("/dependency/applications/APM9999999/bom").status_code == 404

    alpha_bom = client.get("/dependency/applications/APM0000002/bom").json()
    assert len(alpha_bom["shared_resources"]) == 1
    assert alpha_bom["shared_resources"][0]["allocation_share"] == 0.5
    assert alpha_bom["shared_resources"][0]["allocation_flag"] == "shared_allocation"

    spec_resp = client.get("/dependency/applications/APM0000001/bom/spec?region=us-east")
    assert spec_resp.status_code == 200
    validated = ArchitectureSpec.model_validate(spec_resp.json())
    assert len(validated.components) == 4
    assert client.get("/dependency/applications/APM9999999/bom/spec").status_code == 404
