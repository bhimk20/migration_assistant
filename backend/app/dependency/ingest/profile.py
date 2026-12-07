"""Structural profiling of raw source exports, for mapping and data-quality review."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from app.dependency.config import DEFAULT_SHEETS
from app.dependency.ingest.loaders import cell_to_str, discover_files, open_table_stream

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


def profile_file(
    path: Path | str,
    sheet: str | None = None,
    *,
    source: str | None = None,
) -> dict[str, Any]:
    """Profile one export file in a single streaming pass. Result is JSON-serializable.

    - ``null_pct``: percent of rows where the column is blank.
    - ``duplicate_row_count``: rows that exactly repeat an earlier row.
    - ``duplicate_values``: for id-like columns (name/id/serial/uuid/fqdn/hostname/ip),
      the number of distinct non-blank values occurring more than once.
    - ``format_samples``: up to 3 distinct non-blank values from hostname-like and
      IP-like columns.
    """
    path = Path(path)
    with open_table_stream(path, sheet=sheet, source=source) as (_, columns, rows):
        if not columns:
            return {
                "file": path.name,
                "sheet": sheet,
                "columns": [],
                "row_count": 0,
                "null_pct": {},
                "duplicate_row_count": 0,
                "duplicate_values": {},
                "format_samples": {"hostname": {}, "ip": {}},
            }

        width = len(columns)
        blank_counts = [0] * width
        id_col_indices = [
            i for i, col in enumerate(columns) if any(token in col.lower() for token in _ID_TOKENS)
        ]
        id_seen: dict[int, dict[str, bool]] = {i: {} for i in id_col_indices}

        sample_cols: list[tuple[int, str, str]] = []
        for i, col in enumerate(columns):
            if _is_hostname_column(col):
                sample_cols.append((i, col, "hostname"))
            elif _is_ip_column(col):
                sample_cols.append((i, col, "ip"))

        format_samples: dict[str, dict[str, list[str]]] = {"hostname": {}, "ip": {}}
        sample_seen: dict[int, set[str]] = {}
        for i, col, kind in sample_cols:
            format_samples[kind][col] = []
            sample_seen[i] = set()

        seen_row_digests: set[bytes] = set()
        duplicate_row_count = 0
        row_count = 0

        for row in rows:
            row_count += 1
            hasher = hashlib.blake2b(digest_size=16)
            stripped_cells = [""] * width
            row_len = len(row)

            for i in range(width):
                raw = cell_to_str(row[i]) if i < row_len else ""
                hasher.update(len(raw).to_bytes(4, "little"))
                hasher.update(raw.encode("utf-8"))
                s = raw.strip()
                stripped_cells[i] = s
                if s == "":
                    blank_counts[i] += 1

            digest = hasher.digest()
            if digest in seen_row_digests:
                duplicate_row_count += 1
            else:
                seen_row_digests.add(digest)

            for i in id_col_indices:
                val = stripped_cells[i]
                if val:
                    seen_map = id_seen[i]
                    seen_map[val] = val in seen_map

            for i, col, kind in sample_cols:
                samples = format_samples[kind][col]
                if len(samples) < _SAMPLE_LIMIT:
                    val = stripped_cells[i]
                    if val and val not in sample_seen[i]:
                        sample_seen[i].add(val)
                        samples.append(val)

        null_pct = {
            col: round(100.0 * blank_counts[i] / row_count, 2) if row_count else 0.0
            for i, col in enumerate(columns)
        }
        duplicate_values = {
            columns[i]: sum(1 for is_dup in id_seen[i].values() if is_dup)
            for i in id_col_indices
        }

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


def profile_all(
    data_dir: Path | str | None = None,
    *,
    files: dict[str, list[Path]] | None = None,
    sheet_map: Mapping[Path, str | None] | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Profile every discovered file, grouped by source."""
    discovered = files if files is not None else discover_files(data_dir)
    result: dict[str, list[dict[str, Any]]] = {}
    for source, paths in discovered.items():
        entries: list[dict[str, Any]] = []
        for path in paths:
            if sheet_map is not None and path in sheet_map:
                sheet = sheet_map[path]
            else:
                sheet = DEFAULT_SHEETS.get(source)
            entries.append(profile_file(path, sheet, source=source))
        result[source] = entries
    return result
