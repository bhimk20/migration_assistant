"""Loaders, rvtools dedupe and file discovery against the synthetic fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.dependency.ingest.loaders import (
    discover_files,
    load_arm,
    load_baas_relationships,
    load_rvtools,
    load_server_records,
    load_visual_group,
    read_table,
)
from app.dependency.ingest.sources import MissingColumnsError

FIXTURES = Path(__file__).resolve().parent / "fixtures"
CMDB = FIXTURES / "cmdb_ci_server.csv"
AXONIUS = FIXTURES / "axonius-devices_2026-01-01T00-00-00UTC.csv"
BAAS = FIXTURES / "BA_AS_Server_No_Filter==DO_NOT_RUN==.csv"
VISUAL = FIXTURES / "VISUAL-GROUP.csv"
ARM = FIXTURES / "ARM ServiceNow Data.xlsx"
RV_A = FIXTURES / "rvtools_export_a.xlsx"
RV_B = FIXTURES / "rvtools_export_b.xlsx"


def test_cmdb_count_and_row_numbers():
    records = load_server_records("cmdb", CMDB)
    assert len(records) == 11
    assert records[0].source_row == 1
    assert records[-1].source_row == 11
    assert all(r.source_file == "cmdb_ci_server.csv" for r in records)


def test_axonius_count_and_duplicate_headers_load():
    df = read_table(AXONIUS)
    assert "Aggregated: Preferred CPUs: Cores" in df.columns
    assert "Aggregated: Preferred CPUs: Cores.1" in df.columns
    assert len(load_server_records("axonius", AXONIUS)) == 8


def test_baas_uppercase_host_and_row_count():
    records = load_server_records("baas", BAAS)
    assert len(records) == 13
    appsrv01 = [r for r in records if r.raw_name == "APPSRV01"]
    assert appsrv01 and all(r.short_name == "appsrv01" for r in appsrv01)


def test_rvtools_dedupes_across_files():
    raw = load_server_records("rvtools", RV_A) + load_server_records("rvtools", RV_B)
    assert len(raw) == 11
    records = load_rvtools([RV_A, RV_B])
    assert len(records) == 10
    dupes = [r for r in records if r.short_name == "appsrv02"]
    assert len(dupes) == 1
    assert dupes[0].source_file == "rvtools_export_a.xlsx"  # first occurrence kept
    assert dupes[0].extra["dup_count"] == "1"
    others = [r for r in records if r.short_name != "appsrv02"]
    assert all(r.extra["dup_count"] == "0" for r in others)


def test_load_rvtools_accepts_single_file_unchanged():
    assert len(load_rvtools([RV_A])) == 7


def test_discover_files_finds_every_source():
    found = discover_files(FIXTURES)
    assert {k: [p.name for p in v] for k, v in found.items()} == {
        "cmdb": ["cmdb_ci_server.csv"],
        "baas": ["BA_AS_Server_No_Filter==DO_NOT_RUN==.csv"],
        "axonius": ["axonius-devices_2026-01-01T00-00-00UTC.csv"],
        "visual_group": ["VISUAL-GROUP.csv"],
        "arm": ["ARM ServiceNow Data.xlsx"],
        "rvtools": ["rvtools_export_a.xlsx", "rvtools_export_b.xlsx"],
    }


def test_discover_files_missing_dir_is_empty(tmp_path):
    found = discover_files(tmp_path / "does-not-exist")
    assert all(paths == [] for paths in found.values())


def test_raw_loaders_keep_provenance():
    rel = load_baas_relationships(BAAS)
    assert len(rel) == 13
    assert rel[0]["source_file"] == BAAS.name
    assert rel[0]["source_row"] == 1
    vis = load_visual_group(VISUAL)
    assert len(vis) == 24
    assert vis[0]["source_row"] == 1
    arm = load_arm(ARM)
    assert len(arm) == 7
    assert arm[0]["Number"] == "APM0000001"
    assert arm[0]["source_file"] == ARM.name


def test_missing_column_error_from_file(tmp_path):
    path = tmp_path / "cmdb_ci_server.csv"
    path.write_text("name,ip_address\nappsrv01,10.0.0.11\n", encoding="utf-8")
    with pytest.raises(MissingColumnsError) as exc:
        load_server_records("cmdb", path)
    assert "fqdn" in exc.value.missing
    assert "cmdb: missing required column(s)" in str(exc.value)


def test_empty_rows_are_skipped(tmp_path):
    path = tmp_path / "cmdb_ci_server.csv"
    header = CMDB.read_text(encoding="utf-8").splitlines()[0]
    width = header.count(",")
    line = "appsrv01" + "," * width
    path.write_text(f"{header}\n{','.join([''] * (width + 1))}\n{line}\n", encoding="utf-8")
    records = load_server_records("cmdb", path)
    assert len(records) == 1
    assert records[0].source_row == 2


def test_discover_files_ignores_filenames_and_temp_files(tmp_path):
    from scripts.generate_sample_excels import generate_all

    generate_all(tmp_path)
    # Rename every generated .xlsx to an arbitrary name and add a ~$ temp lock file.
    renames = {
        "sample_arm_applications.xlsx": "f1_random.xlsx",
        "sample_cmdb_servers.xlsx": "f2_export.xlsx",
        "sample_baas_relationships.xlsx": "f3_mapping.xlsx",
        "sample_axonius_devices.xlsx": "f4_inventory.xlsx",
        "sample_visual_group.xlsx": "f5_visio.xlsx",
        "sample_rvtools_vinfo.xlsx": "f6_vmware.xlsx",
    }
    for old, new in renames.items():
        (tmp_path / old).rename(tmp_path / new)
    (tmp_path / "~$f2_export.xlsx").write_bytes(b"lock")
    (tmp_path / "notes.txt").write_text("ignore me", encoding="utf-8")

    found = discover_files(tmp_path)
    assert {k: [p.name for p in v] for k, v in found.items()} == {
        "cmdb": ["f2_export.xlsx"],
        "baas": ["f3_mapping.xlsx"],
        "axonius": ["f4_inventory.xlsx"],
        "rvtools": ["f6_vmware.xlsx"],
        "arm": ["f1_random.xlsx"],
        "visual_group": ["f5_visio.xlsx"],
    }


def test_streaming_xlsx_loads_all_sources_and_duplicate_headers(tmp_path):
    from scripts.generate_sample_excels import generate_all

    generate_all(tmp_path)
    df_ax = read_table(tmp_path / "sample_axonius_devices.xlsx")
    assert "Aggregated: Preferred CPUs: Cores" in df_ax.columns
    assert "Aggregated: Preferred CPUs: Cores.1" in df_ax.columns

    cmdb_recs = load_server_records("cmdb", tmp_path / "sample_cmdb_servers.xlsx")
    assert len(cmdb_recs) == 11
    assert cmdb_recs[0].ram_gb == 16.0

    baas_recs = load_server_records("baas", tmp_path / "sample_baas_relationships.xlsx")
    assert len(baas_recs) == 13

    assert len(load_arm(tmp_path / "sample_arm_applications.xlsx")) == 7
    assert len(load_baas_relationships(tmp_path / "sample_baas_relationships.xlsx")) == 13
    assert len(load_visual_group(tmp_path / "sample_visual_group.xlsx")) == 24
