from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.dependency.store import Store
from app.main import app


def _sample_spec(
    *,
    name: str = "Billing Service",
    region: str = "us-east",
    environment: str = "prod",
    with_connections: bool = True,
) -> dict[str, Any]:
    spec: dict[str, Any] = {
        "name": name,
        "description": "Core billing API and database",
        "region": region,
        "environment": environment,
        "monthly_egress_gb": 50,
        "components": [
            {
                "id": "billing_api",
                "type": "api",
                "name": "Billing API",
                "hosting": "app_service",
                "vcpu": 2,
                "ram_gb": 8,
                "instances": 2,
                "ha": True,
            },
            {
                "id": "billing_db",
                "type": "sql_db",
                "name": "Billing DB",
                "engine": "postgresql",
                "vcpu": 4,
                "ram_gb": 16,
                "storage_gb": 256,
                "ha": True,
            },
        ],
        "connections": (
            [{"from": "billing_api", "to": "billing_db"}] if with_connections else []
        ),
    }
    return spec


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("ESTIMATOR_DB_PATH", str(tmp_path / "architectures.sqlite"))
    return TestClient(app)


def test_crud_standalone_and_linked_applications(client: TestClient) -> None:
    # Initially empty
    res = client.get("/applications")
    assert res.status_code == 200
    assert res.json() == []

    # Create standalone application
    standalone_resp = client.post(
        "/applications",
        json={"spec": _sample_spec(name="Standalone Portal"), "application_id": None},
    )
    assert standalone_resp.status_code == 201
    standalone = standalone_resp.json()
    assert standalone["id"] == "standalone-portal"
    assert standalone["application_id"] is None
    assert standalone["name"] == "Standalone Portal"
    assert standalone["component_count"] == 2
    assert standalone["spec"]["connections"] == [{"from": "billing_api", "to": "billing_db"}]

    # Create application linked to Step 1 application_id
    linked_resp = client.post(
        "/applications",
        json={
            "spec": _sample_spec(name="Payments Core", region="ca-central", environment="dev"),
            "application_id": "APM-1001",
        },
    )
    assert linked_resp.status_code == 201
    linked = linked_resp.json()
    assert linked["id"] == "payments-core"
    assert linked["application_id"] == "APM-1001"
    assert linked["region"] == "ca-central"
    assert linked["environment"] == "dev"

    # List all returns both summaries
    list_all = client.get("/applications")
    assert list_all.status_code == 200
    all_ids = {item["id"] for item in list_all.json()}
    assert all_ids == {"standalone-portal", "payments-core"}

    # List filtered by application_id returns only linked
    list_filtered = client.get("/applications", params={"application_id": "APM-1001"})
    assert list_filtered.status_code == 200
    filtered_items = list_filtered.json()
    assert len(filtered_items) == 1
    assert filtered_items[0]["id"] == "payments-core"
    assert filtered_items[0]["application_id"] == "APM-1001"

    # Fetch by record ID
    get_by_id = client.get(f"/applications/{standalone['id']}")
    assert get_by_id.status_code == 200
    assert get_by_id.json()["spec"]["connections"] == [{"from": "billing_api", "to": "billing_db"}]

    # Fetch by application_id
    get_by_app = client.get("/applications/by-app/APM-1001")
    assert get_by_app.status_code == 200
    assert get_by_app.json()["id"] == "payments-core"
    assert get_by_app.json()["spec"]["connections"] == [{"from": "billing_api", "to": "billing_db"}]

    # Missing lookups return 404
    assert client.get("/applications/does-not-exist").status_code == 404
    assert client.get("/applications/by-app/APM-9999").status_code == 404

    # Update existing record by record ID
    updated_spec = _sample_spec(name="Standalone Portal v2", region="eu-west")
    update_resp = client.put(
        f"/applications/{standalone['id']}",
        json={"spec": updated_spec, "application_id": "APM-2002"},
    )
    assert update_resp.status_code == 200
    updated = update_resp.json()
    assert updated["id"] == standalone["id"]
    assert updated["name"] == "Standalone Portal v2"
    assert updated["region"] == "eu-west"
    assert updated["application_id"] == "APM-2002"
    assert updated["spec"]["connections"] == [{"from": "billing_api", "to": "billing_db"}]

    # Update unknown record returns 404
    assert (
        client.put(
            "/applications/unknown-id",
            json={"spec": updated_spec, "application_id": None},
        ).status_code
        == 404
    )

    # Delete record
    del_resp = client.delete(f"/applications/{standalone['id']}")
    assert del_resp.status_code == 200
    assert del_resp.json() == {"deleted": standalone["id"]}

    # Deleting again or fetching deleted returns 404
    assert client.delete(f"/applications/{standalone['id']}").status_code == 404
    assert client.get(f"/applications/{standalone['id']}").status_code == 404


def test_upsert_by_application_id_creates_then_updates(client: TestClient) -> None:
    first_spec = _sample_spec(name="Orders App", region="us-east")
    create_resp = client.put(
        "/applications/by-app/APM-3001",
        json={"spec": first_spec},
    )
    assert create_resp.status_code == 200
    created = create_resp.json()
    assert created["application_id"] == "APM-3001"
    assert created["name"] == "Orders App"
    assert created["spec"]["connections"] == [{"from": "billing_api", "to": "billing_db"}]

    second_spec = _sample_spec(name="Orders App Updated", region="us-west")
    update_resp = client.put(
        "/applications/by-app/APM-3001",
        json={"spec": second_spec},
    )
    assert update_resp.status_code == 200
    updated = update_resp.json()
    assert updated["id"] == created["id"]
    assert updated["application_id"] == "APM-3001"
    assert updated["name"] == "Orders App Updated"
    assert updated["region"] == "us-west"
    assert updated["spec"]["connections"] == [{"from": "billing_api", "to": "billing_db"}]

    # Still only one record in the store
    list_resp = client.get("/applications")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1


def test_duplicate_application_id_returns_409(client: TestClient) -> None:
    first = client.post(
        "/applications",
        json={"spec": _sample_spec(name="App One"), "application_id": "APM-4001"},
    )
    assert first.status_code == 201

    # Creating another architecture linked to the same application_id -> 409
    duplicate = client.post(
        "/applications",
        json={"spec": _sample_spec(name="App Two"), "application_id": "APM-4001"},
    )
    assert duplicate.status_code == 409

    # Updating a different record to point to an already-linked application_id -> 409
    standalone = client.post(
        "/applications",
        json={"spec": _sample_spec(name="App Three"), "application_id": None},
    )
    assert standalone.status_code == 201
    conflict_update = client.put(
        f"/applications/{standalone.json()['id']}",
        json={"spec": _sample_spec(name="App Three"), "application_id": "APM-4001"},
    )
    assert conflict_update.status_code == 409


def test_strict_architecture_spec_validation_returns_422(client: TestClient) -> None:
    # Extra unknown field at root level
    extra_field_spec = _sample_spec()
    extra_field_spec["unexpected_field"] = "nope"
    resp_extra = client.post(
        "/applications",
        json={"spec": extra_field_spec, "application_id": None},
    )
    assert resp_extra.status_code == 422

    # Invalid component type
    invalid_comp_spec = _sample_spec(with_connections=False)
    invalid_comp_spec["components"] = [
        {"id": "bad_1", "type": "nonexistent_service", "vcpu": 2, "ram_gb": 4}
    ]
    resp_invalid_comp = client.post(
        "/applications",
        json={"spec": invalid_comp_spec, "application_id": None},
    )
    assert resp_invalid_comp.status_code == 422

    # Connection referencing unknown component
    bad_conn_spec = _sample_spec()
    bad_conn_spec["connections"] = [{"from": "billing_api", "to": "ghost_db"}]
    resp_bad_conn = client.post(
        "/applications",
        json={"spec": bad_conn_spec, "application_id": None},
    )
    assert resp_bad_conn.status_code == 422


def test_connections_serialize_with_from_and_to_aliases(client: TestClient) -> None:
    spec = _sample_spec(name="Alias Check")
    create_resp = client.post(
        "/applications",
        json={"spec": spec, "application_id": "APM-5001"},
    )
    assert create_resp.status_code == 201
    created_conns = create_resp.json()["spec"]["connections"]
    assert created_conns == [{"from": "billing_api", "to": "billing_db"}]
    assert "source" not in created_conns[0]
    assert "target" not in created_conns[0]

    fetched = client.get(f"/applications/{create_resp.json()['id']}").json()
    assert fetched["spec"]["connections"] == [{"from": "billing_api", "to": "billing_db"}]
    assert "source" not in fetched["spec"]["connections"][0]
    assert "target" not in fetched["spec"]["connections"][0]


def test_dependency_store_reset_does_not_affect_saved_architectures(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ESTIMATOR_DB_PATH", str(tmp_path / "architectures.sqlite"))
    client = TestClient(app)

    saved = client.post(
        "/applications",
        json={"spec": _sample_spec(name="Persistent App"), "application_id": "APM-7001"},
    )
    assert saved.status_code == 201
    record_id = saved.json()["id"]

    # Reset the Step 1 dependency store in a separate SQLite file
    dep_store = Store(tmp_path / "dependency.sqlite")
    dep_store.reset()

    # Saved cloud architecture must still be intact
    fetched = client.get(f"/applications/{record_id}")
    assert fetched.status_code == 200
    assert fetched.json()["name"] == "Persistent App"
    assert fetched.json()["application_id"] == "APM-7001"

    by_app = client.get("/applications/by-app/APM-7001")
    assert by_app.status_code == 200
    assert by_app.json()["id"] == record_id
