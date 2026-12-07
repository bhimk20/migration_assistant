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
