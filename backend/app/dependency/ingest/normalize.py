"""Pure normalization helpers for dependency-analysis source data.

Stdlib only. Every function is side-effect free and accepts ``None`` / empty input
without raising, returning the "nothing usable" value for its type instead.
"""

from __future__ import annotations

import ipaddress
import math
import re
from dataclasses import dataclass
from typing import Literal

# TODO: verify code values against ServiceNow docs
_SERVICENOW_INSTALL_STATUS_CODES: dict[str, Literal["operational", "retired"]] = {
    "1": "operational",  # 'Installed'
    "7": "retired",  # 'Retired'
}

Status = Literal["operational", "retired", "decommissioned", "unknown"]

_STATUS_LABELS: dict[str, Status] = {
    "operational": "operational",
    "installed": "operational",
    "in use": "operational",
    "active": "operational",
    "powered on": "operational",
    "poweredon": "operational",
    "online": "operational",
    "retired": "retired",
    "absent": "retired",
    "disposed": "retired",
    "decommissioned": "decommissioned",
    "decom": "decommissioned",
}

# Factor that converts one unit of the key into GB. The convention is 1024-based
# throughout (MB and MiB are both treated as 1/1024 GB), matching RVTools/ServiceNow exports.
_UNIT_TO_GB: dict[str, float] = {
    "kib": 1 / (1024 * 1024),
    "mib": 1 / 1024,
    "mb": 1 / 1024,
    "gb": 1.0,
    "gib": 1.0,
}

_NUMBER_RE = re.compile(r"\d+(?:\.\d+)?|\.\d+")
_SIZE_RE = re.compile(r"([0-9.,]+)\s*([A-Za-z]*)")


@dataclass(frozen=True, slots=True)
class HostName:
    """Normalized host name. ``short`` is the first DNS label ('' if unusable)."""

    short: str
    fqdn: str | None = None


def normalize_hostname(raw: str | None) -> HostName:
    """Lowercase and split a host name into its short and FQDN forms.

    IP addresses are not host names and yield ``HostName('', None)``.
    """
    text = (raw or "").strip().lower()
    if not text:
        return HostName(short="")

    candidate = text[1:-1] if text.startswith("[") and text.endswith("]") else text
    try:
        ipaddress.ip_address(candidate)
    except ValueError:
        pass
    else:
        return HostName(short="")

    if "." not in text:
        return HostName(short=text)

    fqdn = text.rstrip(".")
    if not fqdn:
        return HostName(short="")
    return HostName(short=fqdn.split(".", 1)[0], fqdn=fqdn)


def normalize_ip(raw: str | None) -> str | None:
    """Return the canonical form of the first IPv4/IPv6 address in ``raw``.

    Lists are split on ``,`` or ``;``; empty tokens are skipped. The first
    non-empty token must be a valid address, otherwise the result is None.
    """
    if not raw:
        return None
    tokens = [token.strip() for token in re.split(r"[,;]", raw)]
    first = next((token for token in tokens if token), None)
    if first is None:
        return None
    try:
        return str(ipaddress.ip_address(first))
    except ValueError:
        return None


def normalize_status(raw: str | None) -> Status:
    """Map a source status label or ServiceNow install_status code to a Status.

    Never defaults to ``operational``: anything unrecognized is ``unknown``.
    """
    if not isinstance(raw, str):
        return "unknown"
    text = " ".join(raw.strip().lower().replace("_", " ").replace("-", " ").split())
    if not text:
        return "unknown"
    if text in _SERVICENOW_INSTALL_STATUS_CODES:
        return _SERVICENOW_INSTALL_STATUS_CODES[text]
    return _STATUS_LABELS.get(text, "unknown")


def normalize_serial(raw: str | None) -> str:
    """Reduce a serial or UUID to a lowercase hex string.

    Strips a ``VMware-`` prefix, then drops every character that is not a hex digit,
    so ``VMware-42 1a ...`` and ``3F2504E0-4F89-...`` both collapse to 32 hex chars.
    """
    if not raw:
        return ""
    text = raw.strip().lower()
    text = text.removeprefix("vmware-")
    return re.sub(r"[^0-9a-f]", "", text)


def _unit_factor(unit: str) -> float:
    factor = _UNIT_TO_GB.get(unit.strip().lower())
    if factor is None:
        raise ValueError(f"unsupported size unit: {unit!r}")
    return factor


def _parse_number(raw: float | str | None) -> float | None:
    """Parse a non-negative finite number; accepts thousands separators in strings."""
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        value = float(raw)
        return value if math.isfinite(value) and value >= 0 else None
    if isinstance(raw, str):
        cleaned = raw.strip().replace(",", "")
        if not _NUMBER_RE.fullmatch(cleaned):
            return None
        return float(cleaned)
    return None


def to_gb(value: float | str | None, unit: str) -> float | None:
    """Convert a size in ``unit`` to GB.

    Raises ValueError for an unsupported unit (a caller bug). Returns None for an
    empty or unparseable value.
    """
    factor = _unit_factor(unit)
    number = _parse_number(value)
    if number is None:
        return None
    return number * factor


def parse_size_gb(raw: str | None, default_unit: str) -> float | None:
    """Parse strings such as ``'16 GB'``, ``'2,048 MiB'`` or ``'4096'`` into GB.

    A bare number uses ``default_unit``. Returns None for empty input, unparseable
    numbers, or an unrecognized unit suffix. Raises ValueError if ``default_unit``
    itself is unsupported.
    """
    _unit_factor(default_unit)
    if raw is None:
        return None
    match = _SIZE_RE.fullmatch(str(raw).strip())
    if match is None:
        return None
    number_text, unit_text = match.groups()
    unit = unit_text or default_unit
    if unit.lower() not in _UNIT_TO_GB:
        return None
    return to_gb(number_text, unit)
