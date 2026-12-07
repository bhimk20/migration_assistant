"""File profiling against the synthetic fixture exports."""

from __future__ import annotations

import json
from pathlib import Path

from app.dependency.ingest.profile import profile_all, profile_file

FIXTURES = Path(__file__).resolve().parent / "fixtures"
CMDB = FIXTURES / "cmdb_ci_server.csv"
BAAS = FIXTURES / "BA_AS_Server_No_Filter==DO_NOT_RUN==.csv"
RV_A = FIXTURES / "rvtools_export_a.xlsx"


def test_profile_cmdb_basics():
    prof = profile_file(CMDB)
    assert prof["row_count"] == 11
    assert "fqdn" in prof["columns"]
    assert prof["duplicate_row_count"] == 0
    # dbsrv03 has blank operational_status and hardware_status
    assert prof["null_pct"]["operational_status"] > 0
    assert prof["duplicate_values"]["correlation_id"] == 0
    assert "ip_address" in prof["format_samples"]["ip"]
    assert prof["format_samples"]["ip"]["ip_address"][:1] == ["10.0.0.11"]
    assert len(prof["format_samples"]["ip"]["ip_address"]) <= 3


def test_profile_baas_reports_repeated_server_serials():
    prof = profile_file(BAAS)
    assert prof["row_count"] == 13
    # shared servers appear under more than one service
    assert prof["duplicate_values"]["u_server_1.serial_number"] >= 1


def test_profile_rvtools_sheet_and_json_serializable():
    prof = profile_file(RV_A, sheet="vInfo")
    assert prof["row_count"] == 7
    assert "VM" in prof["columns"]
    assert "DNS Name" in prof["null_pct"]
    json.dumps(prof)  # must not raise


def test_profile_all_groups_by_source():
    result = profile_all(FIXTURES)
    assert set(result) == {"cmdb", "baas", "axonius", "visual_group", "arm", "rvtools"}
    assert len(result["rvtools"]) == 2
    assert len(result["cmdb"]) == 1
    json.dumps(result)


def test_streaming_profile_xlsx_matches_expected_metrics(tmp_path: Path):
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = "Data"
    ws.append(["name", "ip_address", "fqdn", "notes"])
    ws.append(["web01", "10.0.0.1", "web01.example.internal", ""])
    ws.append(["web01", "10.0.0.1", "web01.example.internal", ""])
    ws.append(["web02", "", "web02.example.internal", "ok"])
    xlsx_path = tmp_path / "sample.xlsx"
    wb.save(xlsx_path)

    prof = profile_file(xlsx_path, sheet="Data")
    assert prof["file"] == "sample.xlsx"
    assert prof["sheet"] == "Data"
    assert prof["row_count"] == 3
    assert prof["duplicate_row_count"] == 1
    assert prof["duplicate_values"]["name"] == 1
    assert prof["duplicate_values"]["ip_address"] == 1
    assert prof["null_pct"]["ip_address"] == round(100.0 / 3, 2)
    assert prof["null_pct"]["notes"] == round(200.0 / 3, 2)
    assert prof["format_samples"]["ip"]["ip_address"] == ["10.0.0.1"]
    assert prof["format_samples"]["hostname"]["fqdn"] == [
        "web01.example.internal",
        "web02.example.internal",
    ]
