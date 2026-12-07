"""Per-source column maps: raw export headers -> ServerRecord fields.

Each source declares, for every ServerRecord field, the raw headers that may supply it
(first non-empty wins, in the order listed) plus the REQUIRED headers that must exist.
Pandas renames duplicate headers to ``X.1``; lookups use the first occurrence (the bare
name), so duplicates are tolerated without special handling.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from app.dependency.ingest.normalize import (
    _parse_number,
    normalize_hostname,
    normalize_ip,
    normalize_serial,
    normalize_status,
    to_gb,
)
from app.dependency.records import ServerRecord


class MissingColumnsError(ValueError):
    """A source export lacks one or more REQUIRED columns."""

    def __init__(self, source: str, missing: Iterable[str]):
        self.source = source
        self.missing = list(missing)
        super().__init__(f"{source}: missing required column(s): {', '.join(self.missing)}")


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


COLUMN_MAPS: dict[str, SourceSpec] = {
    "cmdb": SourceSpec(
        required=(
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
        required=(
            "u_server_1",
            "u_server_1.fqdn",
            "u_server_1.ip_address",
            "u_server_1.serial_number",
            "u_server_1.hardware_status",
            "u_server_1.os",
            "u_server_1.ram",
        ),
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
        required=(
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
        required=(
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
    source: str, row: Mapping[str, Any], source_file: str, source_row: int
) -> ServerRecord:
    """Map one raw export row (header -> value) to a normalized ServerRecord."""
    spec = _spec_for(source)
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
