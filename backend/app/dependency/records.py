"""Shared record types passed between loaders, matching, store and pipeline."""

from dataclasses import dataclass, field

# source names used everywhere
SOURCES = ("cmdb", "baas", "axonius", "rvtools", "visual_group", "arm")


@dataclass
class ServerRecord:
    """One server/VM/device row from a single source, already normalized."""

    source: str  # one of cmdb | baas | axonius | rvtools
    source_file: str
    source_row: int  # 1-based data row number
    raw_name: str = ""
    short_name: str = ""
    fqdn: str | None = None
    ip: str | None = None
    serial: str = ""  # normalize_serial() output; also holds VM/SMBIOS UUID for rvtools
    config_item_id: str = ""  # cmdb correlation_id/object_id/asset_tag; axonius Config Item ID
    status: str = "unknown"  # operational | retired | decommissioned | unknown
    os: str = ""
    cpu: float | None = None
    ram_gb: float | None = None
    disk_gb: float | None = None
    extra: dict[str, str] = field(default_factory=dict)


@dataclass
class MatchedServer:
    resource_id: str
    hostname: str
    fqdn: str | None
    ip: str | None
    os: str
    status: str
    cpu: float | None
    ram_gb: float | None
    disk_gb: float | None
    match_method: str  # serial | config_item | fqdn | hostname_ip | single_source
    confidence: str  # high | medium | low
    members: list[ServerRecord] = field(default_factory=list)


@dataclass
class MatchReview:
    reason: str  # e.g. "short_name_only", "ip_conflict"
    short_name: str
    candidates: list[ServerRecord] = field(default_factory=list)
