"""Column-based schemas, header inspection, and ServerRecord column maps.

File discovery and upload validation use ``SOURCE_SCHEMAS`` and ``inspect_file_schema``
to detect export type strictly from column headers, ignoring filenames.
"""

from __future__ import annotations

import csv
import xml.etree.ElementTree as ET
import zipfile
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from app.dependency.config import SUPPORTED_EXTENSIONS
from app.dependency.ingest.normalize import (
    _parse_number,
    normalize_hostname,
    normalize_ip,
    normalize_serial,
    normalize_status,
    to_gb,
)
from app.dependency.records import ServerRecord

SourceKey = Literal["cmdb", "baas", "axonius", "rvtools", "arm", "visual_group"]


class MissingColumnsError(ValueError):
    """A source export lacks one or more REQUIRED columns."""

    def __init__(self, source: str, missing: Iterable[str]):
        self.source = source
        self.missing = list(missing)
        super().__init__(f"{source}: missing required column(s): {', '.join(self.missing)}")


@dataclass(frozen=True)
class SourceSchema:
    key: SourceKey
    label: str
    description: str
    required_columns: tuple[str, ...]
    preferred_sheet: str | None = None
    allow_multiple: bool = False


@dataclass(frozen=True)
class FileInspectionResult:
    accepted: bool
    detected_source: str | None
    sheet: str | None
    headers: list[str]
    matched_columns: list[str]
    missing_columns: list[str]
    closest_source: str | None
    message: str


SOURCE_SCHEMAS: dict[str, SourceSchema] = {
    "cmdb": SourceSchema(
        key="cmdb",
        label="CMDB Servers",
        description="ServiceNow CMDB server CI export (cmdb_ci_server).",
        required_columns=(
            "name",
            "fqdn",
            "ip_address",
            "serial_number",
            "install_status",
            "os",
            "cpu_core_count",
            "ram",
            "disk_space",
        ),
        preferred_sheet=None,
        allow_multiple=False,
    ),
    "baas": SourceSchema(
        key="baas",
        label="BA-AS Relationships",
        description="ServiceNow business application to service and server mapping export.",
        required_columns=(
            "u_business_application_1",
            "u_business_application_1.number",
            "u_service_1",
            "u_service_1.number",
            "u_server_1",
            "u_server_1.fqdn",
            "u_server_1.ip_address",
            "u_server_1.serial_number",
            "u_server_1.hardware_status",
            "u_server_1.os",
            "u_server_1.ram",
        ),
        preferred_sheet=None,
        allow_multiple=False,
    ),
    "axonius": SourceSchema(
        key="axonius",
        label="Axonius Devices",
        description="Axonius aggregated device inventory export.",
        required_columns=(
            "Aggregated: Preferred Host Name",
            "Aggregated: Preferred Host Name (FQDN)",
            "Aggregated: Preferred Serial Number (VMware formatted)",
            "Aggregated: Preferred Config Item ID",
            "Aggregated: Preferred Status",
            "Aggregated: Preferred Total CPU Cores",
            "Aggregated: Preferred Total RAM (GB)",
            "Aggregated: Preferred Total Disk Space (GB)",
            "Aggregated: Preferred OS: Full String",
        ),
        preferred_sheet=None,
        allow_multiple=False,
    ),
    "rvtools": SourceSchema(
        key="rvtools",
        label="RVTools vInfo",
        description="VMware RVTools vInfo inventory export (multiple vCenter files allowed).",
        required_columns=(
            "VM",
            "DNS Name",
            "Primary IP Address",
            "VM UUID",
            "VI SDK UUID",
            "Powerstate",
            "CPUs",
            "Memory",
            "Total disk capacity MiB",
        ),
        preferred_sheet="vInfo",
        allow_multiple=True,
    ),
    "arm": SourceSchema(
        key="arm",
        label="ARM Applications",
        description="ServiceNow ARM business application portfolio export.",
        required_columns=(
            "Number",
            "Name",
            "Install Status",
            "Environment",
            "Business criticality",
        ),
        preferred_sheet=None,
        allow_multiple=False,
    ),
    "visual_group": SourceSchema(
        key="visual_group",
        label="Visual Group",
        description="Visual Group application, service, and server dependency export.",
        required_columns=(
            "CLASS",
            "OID",
            "Name",
            "Contains_Ref_List",
            "Parents_Ref_List",
        ),
        preferred_sheet=None,
        allow_multiple=False,
    ),
}


@dataclass(frozen=True)
class SourceSpec:
    required: tuple[str, ...]
    name: tuple[str, ...] = ()
    fqdn: tuple[str, ...] = ()
    ip: tuple[str, ...] = ()
    serial: tuple[str, ...] = ()
    config_item_id: tuple[str, ...] = ()
    status: tuple[str, ...] = ()
    os: tuple[str, ...] = ()
    cpu: tuple[str, ...] = ()
    ram: tuple[str, ...] = ()
    ram_unit: str = "gb"
    disk: tuple[str, ...] = ()
    disk_unit: str = "gb"
    extra: tuple[str, ...] = ()

    @property
    def referenced_columns(self) -> tuple[str, ...]:
        """Unique column headers read when mapping this source's ServerRecords."""
        seen: dict[str, None] = {}
        for group in (
            self.required,
            self.name,
            self.fqdn,
            self.ip,
            self.serial,
            self.config_item_id,
            self.status,
            self.os,
            self.cpu,
            self.ram,
            self.disk,
            self.extra,
        ):
            for col in group:
                seen.setdefault(col, None)
        return tuple(seen)


COLUMN_MAPS: dict[str, SourceSpec] = {
    "cmdb": SourceSpec(
        required=SOURCE_SCHEMAS["cmdb"].required_columns,
        name=("name", "host_name"),
        fqdn=("fqdn",),
        ip=("ip_address",),
        serial=("serial_number",),
        config_item_id=("correlation_id", "object_id", "asset_tag"),
        # install_status first; operational/hardware status only when it is empty
        status=("install_status", "operational_status", "hardware_status"),
        os=("os",),
        cpu=("cpu_core_count",),
        ram=("ram",),
        ram_unit="mb",
        disk=("disk_space",),
        disk_unit="gb",
        extra=(
            "sys_class_name",
            "short_description",
            "os_version",
            "environment",
            "support_group",
            "owned_by",
        ),
    ),
    "baas": SourceSpec(
        required=SOURCE_SCHEMAS["baas"].required_columns,
        name=("u_server_1",),
        fqdn=("u_server_1.fqdn",),
        ip=("u_server_1.ip_address",),
        serial=("u_server_1.serial_number",),
        status=("u_server_1.hardware_status",),
        os=("u_server_1.os",),
        ram=("u_server_1.ram",),
        ram_unit="mb",
        extra=(
            "u_server_1.sys_class_name",
            "u_server_1.os_version",
            "u_server_1.environment",
            "u_server_1.support_group",
        ),
    ),
    "axonius": SourceSpec(
        # The export has no IP column in the documented schema; ip is optional and unmapped.
        required=SOURCE_SCHEMAS["axonius"].required_columns,
        name=("Aggregated: Preferred Host Name",),
        fqdn=("Aggregated: Preferred Host Name (FQDN)",),
        serial=("Aggregated: Preferred Serial Number (VMware formatted)",),
        config_item_id=("Aggregated: Preferred Config Item ID",),
        status=("Aggregated: Preferred Status",),
        os=("Aggregated: Preferred OS: Full String",),
        cpu=("Aggregated: Preferred Total CPU Cores",),
        ram=("Aggregated: Preferred Total RAM (GB)",),
        ram_unit="gb",
        disk=("Aggregated: Preferred Total Disk Space (GB)",),
        disk_unit="gb",
        extra=(
            "Aggregated: Preferred Device Type",
            "Aggregated: Preferred Is Virtual",
            "Aggregated: Preferred Asset Name",
        ),
    ),
    "rvtools": SourceSpec(
        required=SOURCE_SCHEMAS["rvtools"].required_columns,
        name=("VM",),
        fqdn=("DNS Name",),
        ip=("Primary IP Address",),
        # SMBIOS UUID is preferred; VM UUID is the fallback
        serial=("SMBIOS UUID", "VM UUID"),
        status=("Powerstate",),
        os=("OS according to the VMware Tools",),
        cpu=("CPUs",),
        ram=("Memory",),
        ram_unit="mib",
        disk=("Total disk capacity MiB",),
        disk_unit="mib",
        extra=("VM UUID", "VI SDK UUID"),
    ),
}


def clean_header_row(raw_headers: Iterable[Any]) -> list[str]:
    """Normalize header cells to strings and strip trailing empty header cells."""
    cleaned = ["" if cell is None else str(cell).strip() for cell in raw_headers]
    while cleaned and cleaned[-1] == "":
        cleaned.pop()
    return cleaned


def deduplicate_headers(headers: Iterable[str]) -> list[str]:
    """Rename duplicate header names using ``X.1``, ``X.2`` (matching pandas behavior)."""
    counts: dict[str, int] = {}
    used: set[str] = set()
    result: list[str] = []
    for col in headers:
        if col not in used:
            used.add(col)
            counts[col] = 0
            result.append(col)
            continue
        idx = counts.get(col, 0) + 1
        candidate = f"{col}.{idx}"
        while candidate in used:
            idx += 1
            candidate = f"{col}.{idx}"
        counts[col] = idx
        used.add(candidate)
        result.append(candidate)
    return result


def _schema_matches(schema: SourceSchema, header_set: set[str]) -> bool:
    return all(col in header_set for col in schema.required_columns)


def _accepted_result(
    schema: SourceSchema, sheet: str | None, headers: list[str]
) -> FileInspectionResult:
    matched = list(schema.required_columns)
    sheet_note = f" in sheet '{sheet}'" if sheet else ""
    return FileInspectionResult(
        accepted=True,
        detected_source=schema.key,
        sheet=sheet,
        headers=headers,
        matched_columns=matched,
        missing_columns=[],
        closest_source=schema.key,
        message=(
            f"Detected {schema.label}{sheet_note} "
            f"({len(matched)}/{len(matched)} required columns matched)."
        ),
    )


def _closest_match_across_sheets(
    sheet_headers: list[tuple[str | None, list[str]]],
) -> FileInspectionResult:
    if not sheet_headers:
        return FileInspectionResult(
            accepted=False,
            detected_source=None,
            sheet=None,
            headers=[],
            matched_columns=[],
            missing_columns=[],
            closest_source=None,
            message="File has no readable header row.",
        )

    best_score: tuple[float, int, int] = (-1.0, -1, -1)
    best_sheet: str | None = sheet_headers[0][0]
    best_headers: list[str] = sheet_headers[0][1]
    best_schema: SourceSchema | None = None
    best_matched: list[str] = []
    best_missing: list[str] = []

    for sheet_name, headers in sheet_headers:
        header_set = set(headers)
        for schema in SOURCE_SCHEMAS.values():
            matched = [col for col in schema.required_columns if col in header_set]
            missing = [col for col in schema.required_columns if col not in header_set]
            fraction = len(matched) / len(schema.required_columns)
            pref_bonus = 1 if schema.preferred_sheet == sheet_name else 0
            score = (fraction, len(matched), pref_bonus)
            if score > best_score:
                best_score = score
                best_sheet = sheet_name
                best_headers = headers
                best_schema = schema
                best_matched = matched
                best_missing = missing

    if not best_matched or best_schema is None:
        return FileInspectionResult(
            accepted=False,
            detected_source=None,
            sheet=best_sheet,
            headers=best_headers,
            matched_columns=[],
            missing_columns=[],
            closest_source=None,
            message=(
                "File does not match any required source schema "
                "(no expected source columns found)."
            ),
        )

    return FileInspectionResult(
        accepted=False,
        detected_source=None,
        sheet=best_sheet,
        headers=best_headers,
        matched_columns=best_matched,
        missing_columns=best_missing,
        closest_source=best_schema.key,
        message=(
            f"File does not match any required source schema. "
            f"Closest match: {best_schema.label} (missing: {', '.join(best_missing)})"
        ),
    )


def inspect_file_schema(path: Path | str) -> FileInspectionResult:
    """Inspect only the header row of a CSV/XLSX/XLSM file and match by columns."""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(path)
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"unsupported file type: {path.name}")

    if suffix == ".csv":
        try:
            with path.open("r", encoding="utf-8-sig", newline="") as handle:
                raw_row = next(csv.reader(handle), [])
        except (OSError, UnicodeDecodeError, csv.Error) as exc:
            return FileInspectionResult(
                accepted=False,
                detected_source=None,
                sheet=None,
                headers=[],
                matched_columns=[],
                missing_columns=[],
                closest_source=None,
                message=f"Could not read CSV header row: {exc}",
            )
        headers = clean_header_row(raw_row)
        header_set = set(headers)
        for schema in SOURCE_SCHEMAS.values():
            if _schema_matches(schema, header_set):
                return _accepted_result(schema, None, headers)
        return _closest_match_across_sheets([(None, headers)])

    wb = None
    try:
        wb = load_workbook(path, read_only=True, data_only=True)
        sheetnames = list(wb.sheetnames)
        if not sheetnames:
            return FileInspectionResult(
                accepted=False,
                detected_source=None,
                sheet=None,
                headers=[],
                matched_columns=[],
                missing_columns=[],
                closest_source=None,
                message="Workbook contains no worksheets.",
            )

        cached_headers: dict[str, list[str]] = {}

        def _headers_for(sheet_name: str) -> list[str]:
            if sheet_name not in cached_headers:
                ws = wb[sheet_name]
                ws.reset_dimensions()
                raw = next(ws.iter_rows(min_row=1, max_row=1, values_only=True), ())
                cached_headers[sheet_name] = clean_header_row(raw)
            return cached_headers[sheet_name]

        for schema in SOURCE_SCHEMAS.values():
            if schema.preferred_sheet and schema.preferred_sheet in sheetnames:
                headers = _headers_for(schema.preferred_sheet)
                if _schema_matches(schema, set(headers)):
                    return _accepted_result(schema, schema.preferred_sheet, headers)

        for sheet_name in sheetnames:
            headers = _headers_for(sheet_name)
            header_set = set(headers)
            for schema in SOURCE_SCHEMAS.values():
                if _schema_matches(schema, header_set):
                    return _accepted_result(schema, sheet_name, headers)

        return _closest_match_across_sheets(
            [(sheet_name, _headers_for(sheet_name)) for sheet_name in sheetnames]
        )
    except (
        OSError,
        ValueError,
        KeyError,
        zipfile.BadZipFile,
        InvalidFileException,
        ET.ParseError,
    ) as exc:
        return FileInspectionResult(
            accepted=False,
            detected_source=None,
            sheet=None,
            headers=[],
            matched_columns=[],
            missing_columns=[],
            closest_source=None,
            message=f"Could not read Excel workbook header: {exc}",
        )
    finally:
        if wb is not None:
            wb.close()


def _spec_for(source: str) -> SourceSpec:
    try:
        return COLUMN_MAPS[source]
    except KeyError:
        raise ValueError(f"no server column map for source {source!r}") from None


def validate_columns(source: str, headers: Iterable[Any]) -> None:
    """Raise MissingColumnsError if any REQUIRED header for ``source`` is absent."""
    present = {str(h) for h in headers}
    missing = [col for col in _spec_for(source).required if col not in present]
    if missing:
        raise MissingColumnsError(source, missing)


def _first(row: Mapping[str, Any], headers: Iterable[str]) -> str:
    """Stripped value of the first non-empty header in ``headers``, or ''."""
    for header in headers:
        value = row.get(header)
        if value is None:
            continue
        text = str(value).strip()
        if text:
            return text
    return ""


def map_row_to_record(
    source: str,
    row: Mapping[str, Any],
    source_file: str,
    source_row: int,
    *,
    validate: bool = True,
) -> ServerRecord:
    """Map one raw export row (header -> value) to a normalized ServerRecord."""
    spec = _spec_for(source)
    if validate:
        validate_columns(source, row.keys())

    name_raw = _first(row, spec.name)
    fqdn_raw = _first(row, spec.fqdn)
    short_host = normalize_hostname(name_raw)
    fqdn_host = normalize_hostname(fqdn_raw)

    return ServerRecord(
        source=source,
        source_file=source_file,
        source_row=source_row,
        raw_name=name_raw or fqdn_raw,
        short_name=short_host.short or fqdn_host.short,
        fqdn=fqdn_host.fqdn or short_host.fqdn,
        ip=normalize_ip(_first(row, spec.ip)),
        serial=normalize_serial(_first(row, spec.serial)),
        config_item_id=_first(row, spec.config_item_id),
        status=normalize_status(_first(row, spec.status)),
        os=_first(row, spec.os),
        cpu=_parse_number(_first(row, spec.cpu)),
        ram_gb=to_gb(_first(row, spec.ram), spec.ram_unit) if spec.ram else None,
        disk_gb=to_gb(_first(row, spec.disk), spec.disk_unit) if spec.disk else None,
        extra={key: _first(row, (key,)) for key in spec.extra},
    )
