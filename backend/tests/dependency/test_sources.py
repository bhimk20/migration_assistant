"""Column maps and row-to-record mapping, using the synthetic fixture exports."""

from __future__ import annotations

import io
import re
import zipfile
from pathlib import Path

import pytest
from openpyxl import Workbook

from app.dependency.ingest.loaders import read_table
from app.dependency.ingest.sources import (
    SOURCE_SCHEMAS,
    MissingColumnsError,
    inspect_file_schema,
    map_row_to_record,
)

FIXTURES = Path(__file__).resolve().parent / "fixtures"
CMDB = FIXTURES / "cmdb_ci_server.csv"
AXONIUS = FIXTURES / "axonius-devices_2026-01-01T00-00-00UTC.csv"
RVTOOLS_A = FIXTURES / "rvtools_export_a.xlsx"
BAAS = FIXTURES / "BA_AS_Server_No_Filter==DO_NOT_RUN==.csv"


def _row(path: Path, sheet: str | None = None, where: str | None = None) -> dict:
    df = read_table(path, sheet)
    if where is None:
        return df.iloc[0].to_dict()
    column, value = where.split("=", 1)
    return df[df[column] == value].iloc[0].to_dict()


def test_cmdb_row_maps_all_fields():
    rec = map_row_to_record("cmdb", _row(CMDB, where="name=appsrv01"), "cmdb_ci_server.csv", 1)
    assert rec.source == "cmdb"
    assert rec.source_file == "cmdb_ci_server.csv"
    assert rec.source_row == 1
    assert rec.raw_name == "appsrv01"
    assert rec.short_name == "appsrv01"
    assert rec.fqdn == "appsrv01.example.internal"
    assert rec.ip == "10.0.0.11"
    assert re.fullmatch(r"[0-9a-f]{32}", rec.serial)
    assert rec.config_item_id == "CID-appsrv01"
    assert rec.status == "operational"
    assert rec.os == "Microsoft Windows Server 2019 Standard"
    assert rec.cpu == 4.0
    assert rec.ram_gb == 16.0  # ram is MB in CMDB
    assert rec.disk_gb == 120.0
    assert rec.extra["sys_class_name"] == "cmdb_ci_win_server"
    assert rec.extra["environment"] == "Production"
    assert rec.extra["os_version"] == "2019"


def test_cmdb_numeric_install_status_seven_is_retired():
    rec = map_row_to_record("cmdb", _row(CMDB, where="name=dbsrv03"), "f.csv", 6)
    assert rec.status == "retired"


def test_cmdb_retired_row_status():
    rec = map_row_to_record("cmdb", _row(CMDB, where="name=appsrv03"), "f.csv", 5)
    assert rec.status == "retired"


def test_baas_uppercase_host_normalizes_to_short_lowercase():
    rec = map_row_to_record("baas", _row(BAAS, where="u_server_1=APPSRV01"), "b.csv", 1)
    assert rec.raw_name == "APPSRV01"
    assert rec.short_name == "appsrv01"
    assert rec.fqdn == "appsrv01.example.internal"
    assert rec.ram_gb == 16.0  # MB
    assert rec.status == "operational"


def test_axonius_row_maps_and_converts_units():
    rec = map_row_to_record(
        "axonius",
        _row(AXONIUS, where="Aggregated: Preferred Asset Name=shrsrv01"),
        "a.csv",
        6,
    )
    assert rec.short_name == "shrsrv01"
    assert rec.fqdn == "shrsrv01.example.internal"
    assert rec.config_item_id == "CID-shrsrv01"
    assert rec.status == "operational"  # 'Online'
    assert rec.ip is None  # axonius export has no IP column
    assert rec.ram_gb == 8.0  # GB already
    assert rec.disk_gb == 100.0
    assert rec.cpu == 2.0


def test_rvtools_row_uses_powerstate_and_mib_units():
    rec = map_row_to_record(
        "rvtools", _row(RVTOOLS_A, "vInfo", where="VM=appsrv01"), "rvtools_export_a.xlsx", 1
    )
    assert rec.short_name == "appsrv01"
    assert rec.fqdn is None  # DNS Name is blank in the fixture
    assert rec.ip == "10.0.0.11"
    assert rec.serial == "421a2b3c4d5e6f708192a3b4c5d6e7f8"  # SMBIOS UUID, hex only
    assert rec.status == "operational"
    assert rec.ram_gb == 16.0  # Memory in MiB
    assert rec.disk_gb == 120.0
    assert set(rec.extra) == {"VM UUID", "VI SDK UUID"}


def test_rvtools_powered_off_is_unknown():
    row = _row(RVTOOLS_A, "vInfo", where="VM=appsrv01")
    row["Powerstate"] = "poweredOff"
    rec = map_row_to_record("rvtools", row, "x.xlsx", 7)
    assert rec.status == "unknown"


def test_rvtools_serial_falls_back_to_vm_uuid_when_smbios_empty():
    row = _row(RVTOOLS_A, "vInfo", where="VM=appsrv02")
    row["SMBIOS UUID"] = ""
    rec = map_row_to_record("rvtools", row, "x.xlsx", 2)
    assert rec.serial == re.sub(r"[^0-9a-f]", "", row["VM UUID"].lower())


def test_missing_required_column_raises_with_name():
    row = _row(CMDB, where="name=appsrv01")
    del row["fqdn"]
    with pytest.raises(MissingColumnsError, match="fqdn") as exc:
        map_row_to_record("cmdb", row, "f.csv", 1)
    assert exc.value.source == "cmdb"
    assert exc.value.missing == ["fqdn"]


def test_unknown_source_rejected():
    with pytest.raises(ValueError, match="visual_group"):
        map_row_to_record("visual_group", {}, "f.csv", 1)


def _write_xlsx_headers(
    path: Path,
    sheets: list[tuple[str, list[str], list[list[object]]]],
    *,
    corrupt_dimension: bool = False,
) -> Path:
    wb = Workbook()
    first_sheet_name, first_headers, first_rows = sheets[0]
    ws = wb.active
    ws.title = first_sheet_name
    ws.append(first_headers)
    for r in first_rows:
        ws.append(r)
    for sheet_name, headers, rows in sheets[1:]:
        extra_ws = wb.create_sheet(title=sheet_name)
        extra_ws.append(headers)
        for r in rows:
            extra_ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    data = buf.getvalue()
    if corrupt_dimension:
        raw = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(data)) as src, zipfile.ZipFile(raw, "w") as dst:
            for info in src.infolist():
                payload = src.read(info.filename)
                if info.filename == "xl/worksheets/sheet1.xml":
                    payload = re.sub(rb'<dimension ref="[^"]+"/>', b'<dimension ref="A1"/>', payload)
                dst.writestr(info, payload)
        data = raw.getvalue()
    path.write_bytes(data)
    return path


def test_source_schemas_cover_all_six_sources():
    assert set(SOURCE_SCHEMAS) == {"cmdb", "baas", "axonius", "rvtools", "arm", "visual_group"}
    assert SOURCE_SCHEMAS["rvtools"].allow_multiple is True
    assert SOURCE_SCHEMAS["rvtools"].preferred_sheet == "vInfo"
    for key, schema in SOURCE_SCHEMAS.items():
        assert schema.label
        assert schema.description
        assert len(schema.required_columns) >= 5
        if key != "rvtools":
            assert schema.allow_multiple is False


@pytest.mark.parametrize(
    ("source", "arbitrary_name", "sheet_name"),
    [
        ("cmdb", "totally_random_101.xlsx", "Export"),
        ("baas", "unrelated_name_202.xlsx", "Data"),
        ("axonius", "device_dump_303.xlsx", "Sheet1"),
        ("rvtools", "vcenter_snapshot_404.xlsx", "vInfo"),
        ("arm", "portfolio_505.xlsx", "Apps"),
        ("visual_group", "diagram_606.xlsx", "Sheet1"),
    ],
)
def test_inspect_file_schema_detects_by_columns_ignoring_filename(
    tmp_path: Path, source: str, arbitrary_name: str, sheet_name: str
):
    cols = list(SOURCE_SCHEMAS[source].required_columns)
    # Also include shared Number/Name on visual_group and extra columns to verify disambiguation.
    if source == "visual_group":
        cols = cols + ["Number", "Business Criticality"]
    path = _write_xlsx_headers(tmp_path / arbitrary_name, [(sheet_name, cols, [])])

    res = inspect_file_schema(path)
    assert res.accepted is True
    assert res.detected_source == source
    assert res.sheet == sheet_name
    assert res.missing_columns == []
    assert res.closest_source == source
    assert set(res.matched_columns) == set(SOURCE_SCHEMAS[source].required_columns)


def test_inspect_file_schema_prefers_vinfo_in_multisheet_workbook(tmp_path: Path):
    rv_cols = list(SOURCE_SCHEMAS["rvtools"].required_columns)
    path = _write_xlsx_headers(
        tmp_path / "arbitrary_multisheet.xlsx",
        [
            ("Summary", ["HostCount", "ClusterCount"], [[10, 2]]),
            ("vInfo", rv_cols, []),
        ],
    )
    res = inspect_file_schema(path)
    assert res.accepted is True
    assert res.detected_source == "rvtools"
    assert res.sheet == "vInfo"


def test_inspect_file_schema_handles_broken_dimension_metadata(tmp_path: Path):
    cmdb_cols = list(SOURCE_SCHEMAS["cmdb"].required_columns)
    path = _write_xlsx_headers(
        tmp_path / "broken_dim.xlsx",
        [("Sheet1", cmdb_cols, [])],
        corrupt_dimension=True,
    )
    res = inspect_file_schema(path)
    assert res.accepted is True
    assert res.detected_source == "cmdb"


def test_inspect_file_schema_rejects_partial_and_reports_missing_columns(tmp_path: Path):
    path = _write_xlsx_headers(
        tmp_path / "cmdb_ci_server.xlsx",  # filename looks like cmdb, but headers are incomplete
        [("Sheet1", ["name", "fqdn", "custom_note"], [])],
    )
    res = inspect_file_schema(path)
    assert res.accepted is False
    assert res.detected_source is None
    assert res.sheet == "Sheet1"
    assert res.closest_source == "cmdb"
    assert res.matched_columns == ["name", "fqdn"]
    assert "ip_address" in res.missing_columns
    assert "serial_number" in res.missing_columns
    assert "CMDB Servers" in res.message


def test_inspect_file_schema_rejects_unrelated_and_corrupt_files(tmp_path: Path):
    unrelated = _write_xlsx_headers(
        tmp_path / "budget.xlsx", [("Sheet1", ["Invoice", "Amount"], [])]
    )
    res1 = inspect_file_schema(unrelated)
    assert res1.accepted is False
    assert res1.detected_source is None
    assert res1.closest_source is None
    assert res1.matched_columns == []

    corrupt = tmp_path / "corrupt.xlsx"
    corrupt.write_bytes(b"not a zip archive")
    res2 = inspect_file_schema(corrupt)
    assert res2.accepted is False
    assert res2.detected_source is None
    assert res2.closest_source is None
