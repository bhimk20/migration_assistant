"""Column maps and row-to-record mapping, using the synthetic fixture exports."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from app.dependency.ingest.loaders import read_table
from app.dependency.ingest.sources import MissingColumnsError, map_row_to_record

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
