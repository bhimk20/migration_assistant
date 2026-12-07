"""End-to-end ingest (app.dependency.ingest.pipeline.run_ingest) against the synthetic fixtures."""

import json
import shutil
import sqlite3
from pathlib import Path

import pytest

from app.dependency.ingest.pipeline import profile_path_for, run_ingest
from app.dependency.store import Store

FIXTURES = Path(__file__).resolve().parent / "fixtures"


@pytest.fixture
def ingested(tmp_path: Path):
    db = tmp_path / "dep.sqlite"
    report = run_ingest(data_dir=FIXTURES, db_path=db)
    return report, Store(db), db


def _by_host(store: Store) -> dict[str, list[dict]]:
    by_host: dict[str, list[dict]] = {}
    for server in store.list_servers():
        by_host.setdefault(server["hostname"], []).append(server)
    return by_host


def test_report_counts_and_no_errors(ingested):
    report, _, _ = ingested
    assert report.errors == []
    assert report.warnings == []
    assert report.files_found["rvtools"] == 2
    assert report.records_loaded == {"cmdb": 11, "baas": 13, "axonius": 8, "rvtools": 10}
    assert report.servers == 12
    assert report.reviews == 1


def test_operational_and_retired_servers_present(ingested):
    _, store, _ = ingested
    by_host = _by_host(store)
    for host in ("appsrv01", "appsrv02", "dbsrv01", "dbsrv02", "rvonly01"):
        assert by_host[host][0]["status"] == "operational", host
    # retired / decommissioned servers are kept, flagged by status
    assert by_host["appsrv01-old"][0]["status"] == "retired"
    assert by_host["appsrv03"][0]["status"] == "retired"
    assert by_host["dbsrv03"][0]["status"] == "retired"  # ServiceNow install_status 7


def test_ip_conflict_review_for_ipconf01(ingested):
    _, store, _ = ingested
    reviews = store.list_reviews()
    assert [(r["reason"], r["short_name"]) for r in reviews] == [("ip_conflict", "ipconf01")]
    ips = {c["source"]: c["ip"] for c in reviews[0]["detail"]["candidates"]}
    assert ips == {"cmdb": "10.0.0.40", "baas": "10.0.0.40", "rvtools": "10.0.0.41"}
    # the VM is still one server: the serial matched it
    assert len(_by_host(store)["ipconf01"]) == 1


def test_rvonly_server_is_single_source_low_confidence(ingested):
    _, store, _ = ingested
    (server,) = _by_host(store)["rvonly01"]
    assert server["match_method"] == "single_source"
    assert server["confidence"] == "low"


def test_same_vm_across_two_rvtools_exports_is_one_server(ingested):
    _, store, _ = ingested
    assert len(_by_host(store)["appsrv02"]) == 1


def test_appsrv01_merged_across_all_sources_by_serial(ingested):
    _, store, db = ingested
    (server,) = _by_host(store)["appsrv01"]
    assert server["match_method"] == "serial"
    assert server["confidence"] == "high"
    with sqlite3.connect(db) as conn:
        sources = conn.execute(
            "SELECT source FROM source_records WHERE resource_id = ? ORDER BY source",
            (server["resource_id"],),
        ).fetchall()
    assert [row[0] for row in sources] == ["axonius", "baas", "cmdb", "rvtools"]


def test_applications_and_services_inserted(ingested):
    _, store, _ = ingested
    summary = store.summary()
    assert summary["application_count"] == 7
    assert summary["service_count"] == 7


def test_profile_saved_next_to_database(ingested):
    _, _, db = ingested
    path = profile_path_for(db)
    assert path.name == "dep.profile.json"
    profile = json.loads(path.read_text(encoding="utf-8"))
    assert set(profile) == {"cmdb", "baas", "axonius", "visual_group", "arm", "rvtools"}
    assert profile["cmdb"][0]["row_count"] == 11


def test_rerun_resets_database(tmp_path: Path):
    db = tmp_path / "dep.sqlite"
    first = run_ingest(data_dir=FIXTURES, db_path=db)
    second = run_ingest(data_dir=FIXTURES, db_path=db)
    assert first.servers == second.servers
    assert Store(db).summary()["review_count"] == 1


def test_empty_data_dir_returns_warnings_not_crash(tmp_path: Path):
    empty = tmp_path / "raw"
    empty.mkdir()
    db = tmp_path / "dep.sqlite"
    report = run_ingest(data_dir=empty, db_path=db)
    assert report.errors == []
    assert report.servers == 0
    assert report.reviews == 0
    assert any("no source files found" in w for w in report.warnings)
    assert any(w.startswith("cmdb: no source file") for w in report.warnings)
    assert db.is_file()


def test_missing_required_columns_reported_as_error(tmp_path: Path):
    raw = tmp_path / "raw"
    raw.mkdir()
    shutil.copy(FIXTURES / "rvtools_export_a.xlsx", raw / "rvtools_export_a.xlsx")
    (raw / "cmdb_ci_server.csv").write_text("name,fqdn\nappsrv01,appsrv01.example.internal\n")
    report = run_ingest(data_dir=raw, db_path=tmp_path / "dep.sqlite")
    assert any(e.startswith("cmdb:") and "missing required column" in e for e in report.errors)
    # the run continues with the sources that did load
    assert report.records_loaded == {"rvtools": 7}
    assert report.servers == 7


def test_ingest_pure_sample_excels_with_arbitrary_filenames(tmp_path: Path, monkeypatch):
    from app.dependency.ingest import loaders
    from scripts.generate_sample_excels import generate_all

    raw = tmp_path / "raw"
    generate_all(raw)

    # Verify baas is loaded at most once during run_ingest (excluding profile_all).
    baas_calls = 0
    original_loader = loaders.load_baas_relationships

    def counting_baas(path):
        nonlocal baas_calls
        baas_calls += 1
        return original_loader(path)

    monkeypatch.setattr("app.dependency.ingest.pipeline.load_baas_relationships", counting_baas)

    db = tmp_path / "dep.sqlite"
    report = run_ingest(data_dir=raw, db_path=db)
    assert report.errors == []
    assert report.warnings == []
    assert report.files_found == {
        "cmdb": 1,
        "baas": 1,
        "axonius": 1,
        "rvtools": 1,
        "arm": 1,
        "visual_group": 1,
    }
    assert report.records_loaded == {"cmdb": 11, "baas": 13, "axonius": 8, "rvtools": 10}
    assert report.servers == 12
    assert report.reviews == 1
    assert baas_calls == 1
