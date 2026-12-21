"""Integration tests for the Assessment (AMIP) FastAPI endpoints using an isolated SQLite DB."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from app.assessment.config import get_admin_credentials
from app.main import app


@pytest.fixture()
def isolated_client(tmp_path, monkeypatch):
    """Return a TestClient backed by a fresh, isolated SQLite DB and uploads directory."""
    db_path = tmp_path / "assessment.sqlite"
    monkeypatch.setenv("ASSESSMENT_DB_PATH", str(db_path))
    monkeypatch.setenv("ASSESSMENT_AUTH_REQUIRED", "false")
    with TestClient(app) as client:
        yield client


def test_seed_and_list_without_login(isolated_client: TestClient):
    """When ASSESSMENT_AUTH_REQUIRED=false (default), seeded data is accessible without a token."""
    me_res = isolated_client.get("/assessment/me")
    assert me_res.status_code == 200
    me = me_res.json()
    assert me["role"] == "platform_admin"

    progs_res = isolated_client.get("/assessment/programs")
    assert progs_res.status_code == 200
    programs = progs_res.json()
    assert len(programs) >= 1
    assert programs[0]["application_count"] >= 1

    apps_res = isolated_client.get("/assessment/applications")
    assert apps_res.status_code == 200
    apps = apps_res.json()
    assert len(apps) >= 1

    dash_res = isolated_client.get("/assessment/dashboard")
    assert dash_res.status_code == 200
    dash = dash_res.json()
    assert dash["kpis"]["programs"] == len(programs)
    assert dash["kpis"]["applications"] == len(apps)
    assert "by_disposition" in dash


def test_role_switching_read_only_enforces_rbac(isolated_client: TestClient):
    """Switching role via X-Assessment-Role: read_only allows reads and blocks writes with 403."""
    headers = {"X-Assessment-Role": "read_only"}

    me_res = isolated_client.get("/assessment/me", headers=headers)
    assert me_res.status_code == 200
    assert me_res.json()["role"] == "read_only"

    # Read endpoints remain accessible
    progs_res = isolated_client.get("/assessment/programs", headers=headers)
    assert progs_res.status_code == 200
    programs = progs_res.json()
    assert len(programs) >= 1

    # Write endpoint: creating a program must be forbidden
    create_prog = isolated_client.post(
        "/assessment/programs",
        headers=headers,
        json={"name": "Unauthorized Program", "program_code": "UNAUTH-01"},
    )
    assert create_prog.status_code == 403

    # Write endpoint: creating an application must be forbidden
    create_app = isolated_client.post(
        "/assessment/applications",
        headers=headers,
        json={
            "program_id": programs[0]["id"],
            "name": "Unauthorized App",
            "app_code": "UNAUTH-APP",
        },
    )
    assert create_app.status_code == 403

    # Write endpoint: running an assessment must be forbidden
    apps = isolated_client.get("/assessment/applications", headers=headers).json()
    assert len(apps) >= 1
    run_res = isolated_client.post(
        f"/assessment/applications/{apps[0]['id']}/assessments",
        headers=headers,
    )
    assert run_res.status_code == 403


def test_auth_required_enforces_401_and_allows_login(tmp_path, monkeypatch):
    """When ASSESSMENT_AUTH_REQUIRED=true, unauthenticated calls return 401 and login succeeds."""
    monkeypatch.setenv("ASSESSMENT_DB_PATH", str(tmp_path / "assessment.sqlite"))
    monkeypatch.setenv("ASSESSMENT_AUTH_REQUIRED", "true")

    with TestClient(app) as client:
        # Provider metadata endpoint is public and reports auth_required=True
        prov_res = client.get("/assessment/auth/providers")
        assert prov_res.status_code == 200
        assert prov_res.json()["auth_required"] is True

        # Protected endpoints reject unauthenticated requests with 401
        assert client.get("/assessment/me").status_code == 401
        assert client.get("/assessment/programs").status_code == 401
        assert client.get("/assessment/dashboard").status_code == 401

        # Login with seeded admin credentials
        admin_email, admin_password = get_admin_credentials()
        login_res = client.post(
            "/assessment/auth/login",
            json={"email": admin_email, "password": admin_password},
        )
        assert login_res.status_code == 200
        body = login_res.json()
        token = body["token"]
        assert token
        assert body["user"]["role"] == "platform_admin"

        # Authenticated requests succeed
        auth_headers = {"Authorization": f"Bearer {token}"}
        me_res = client.get("/assessment/me", headers=auth_headers)
        assert me_res.status_code == 200
        assert me_res.json()["email"] == admin_email.lower()

        progs_res = client.get("/assessment/programs", headers=auth_headers)
        assert progs_res.status_code == 200
        assert len(progs_res.json()) >= 1


def test_upload_txt_extract_assess_and_export_reports(isolated_client: TestClient):
    """Upload a .txt doc, extract fields, run a new assessment version, and export PDF/XLSX/JSON."""
    apps = isolated_client.get("/assessment/applications").json()
    assert len(apps) >= 1
    target_app = apps[0]
    app_id = target_app["id"]
    program_id = target_app["program_id"]

    # Record current assessment versions before running a new one
    runs_before = isolated_client.get(f"/assessment/applications/{app_id}/assessments").json()
    prev_max_version = max((r["version"] for r in runs_before), default=0)

    # Upload a .txt document containing key-value fields matching questionnaire labels/aliases
    txt_content = (
        "Application Discovery Notes\n"
        "Programming Language: Java\n"
        "Language Version: 17\n"
        "Framework: Spring Boot\n"
        "Operating System: Linux\n"
        "OS Version: RHEL 8\n"
        "Container Readiness: Containerized\n"
        "RTO: 4 hours\n"
        "RPO: 1 hour\n"
    ).encode("utf-8")

    upload_res = isolated_client.post(
        "/assessment/documents",
        data={"program_id": program_id, "app_id": app_id, "category": "architecture"},
        files=[("files", ("discovery_notes.txt", txt_content, "text/plain"))],
    )
    assert upload_res.status_code == 200
    upload_items = upload_res.json()
    assert len(upload_items) == 1
    assert "error" not in upload_items[0]
    doc_id = upload_items[0]["document"]["id"]
    assert doc_id

    # Verify extractions were produced from the uploaded document
    ext_res = isolated_client.get(
        "/assessment/extractions",
        params={"app_id": app_id, "document_id": doc_id},
    )
    assert ext_res.status_code == 200
    extractions = ext_res.json()
    assert len(extractions) >= 1

    # Run a new assessment version
    run_res = isolated_client.post(f"/assessment/applications/{app_id}/assessments")
    assert run_res.status_code == 200
    new_run = run_res.json()
    assert new_run["version"] == prev_max_version + 1
    run_id = new_run["id"]
    assert run_id

    # Export JSON report
    json_res = isolated_client.get(f"/assessment/assessments/{run_id}/export/json")
    assert json_res.status_code == 200
    assert "application/json" in json_res.headers["content-type"]
    exported_json = json.loads(json_res.content)
    assert exported_json["assessment"]["id"] == run_id
    assert "report" in exported_json

    # Export PDF report
    pdf_res = isolated_client.get(f"/assessment/assessments/{run_id}/export/pdf")
    assert pdf_res.status_code == 200
    assert "application/pdf" in pdf_res.headers["content-type"]
    assert pdf_res.content.startswith(b"%PDF")

    # Export XLSX report
    xlsx_res = isolated_client.get(f"/assessment/assessments/{run_id}/export/xlsx")
    assert xlsx_res.status_code == 200
    assert (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        in xlsx_res.headers["content-type"]
    )
    # XLSX files are ZIP archives starting with PK
    assert xlsx_res.content.startswith(b"PK")
