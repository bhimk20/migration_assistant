"""Structural profiling of raw source exports, for mapping and data-quality review."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from app.dependency.config import DEFAULT_SHEETS
from app.dependency.ingest.loaders import discover_files, read_table

_ID_TOKENS = ("name", "id", "serial", "uuid", "fqdn", "hostname", "ip")
_HOST_TOKENS = ("host", "fqdn", "dns name", "dns_name")
# 'ip' as a standalone token so 'ip_address' and 'Primary IP Address' match but
# 'Description' or 'Shipping' do not.
_IP_RE = re.compile(r"(^|[^a-z])ip([^a-z]|$)")
_SAMPLE_LIMIT = 3


def _is_hostname_column(column: str) -> bool:
    lowered = column.lower()
    return any(token in lowered for token in _HOST_TOKENS)


def _is_ip_column(column: str) -> bool:
    return _IP_RE.search(column.lower()) is not None


def profile_file(path: Path | str, sheet: str | None = None) -> dict[str, Any]:
    """Profile one export file. Result is JSON-serializable.

    - ``null_pct``: percent of rows where the column is blank.
    - ``duplicate_row_count``: rows that exactly repeat an earlier row.
    - ``duplicate_values``: for id-like columns (name/id/serial/uuid/fqdn/hostname/ip),
      the number of distinct non-blank values occurring more than once.
    - ``format_samples``: up to 3 distinct non-blank values from hostname-like and
      IP-like columns.
    """
    path = Path(path)
    df = read_table(path, sheet)
    columns = [str(c) for c in df.columns]
    row_count = len(df)

    stripped: dict[str, Any] = {col: df[col].astype(str).str.strip() for col in columns}

    null_pct: dict[str, float] = {}
    for col in columns:
        blanks = int((stripped[col] == "").sum())
        null_pct[col] = round(100.0 * blanks / row_count, 2) if row_count else 0.0

    duplicate_values: dict[str, int] = {}
    for col in columns:
        if not any(token in col.lower() for token in _ID_TOKENS):
            continue
        values = stripped[col][stripped[col] != ""].value_counts()
        duplicate_values[col] = int((values > 1).sum())

    format_samples: dict[str, dict[str, list[str]]] = {"hostname": {}, "ip": {}}
    for col in columns:
        if _is_hostname_column(col):
            kind = "hostname"
        elif _is_ip_column(col):
            kind = "ip"
        else:
            continue
        distinct: list[str] = []
        for value in stripped[col]:
            if value and value not in distinct:
                distinct.append(value)
            if len(distinct) == _SAMPLE_LIMIT:
                break
        format_samples[kind][col] = distinct

    duplicate_row_count = int(df.duplicated().sum()) if columns else 0

    return {
        "file": path.name,
        "sheet": sheet,
        "columns": columns,
        "row_count": row_count,
        "null_pct": null_pct,
        "duplicate_row_count": duplicate_row_count,
        "duplicate_values": duplicate_values,
        "format_samples": format_samples,
    }


def profile_all(data_dir: Path | str | None = None) -> dict[str, list[dict[str, Any]]]:
    """Profile every discovered file, grouped by source."""
    result: dict[str, list[dict[str, Any]]] = {}
    for source, paths in discover_files(data_dir).items():
        result[source] = [profile_file(p, DEFAULT_SHEETS.get(source)) for p in paths]
    return result
