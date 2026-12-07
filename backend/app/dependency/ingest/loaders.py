"""Streaming raw source export readers (CSV / XLSX / XLSM) and schema-based discovery."""

from __future__ import annotations

import csv
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pandas as pd
from openpyxl import load_workbook

from app.dependency.config import DEFAULT_SHEETS, SUPPORTED_EXTENSIONS, get_data_dir
from app.dependency.ingest.sources import (
    COLUMN_MAPS,
    SOURCE_SCHEMAS,
    FileInspectionResult,
    clean_header_row,
    deduplicate_headers,
    inspect_file_schema,
    map_row_to_record,
    validate_columns,
)
from app.dependency.records import ServerRecord


def cell_to_str(value: Any) -> str:
    """Convert a raw CSV/openpyxl cell value to string; None becomes ''."""
    return "" if value is None else str(value)


def _resolve_excel_sheet(wb: Any, source: str | None, sheet: str | None) -> str:
    sheetnames = list(wb.sheetnames)
    if not sheetnames:
        raise ValueError("workbook contains no worksheets")
    if sheet is not None:
        if sheet not in sheetnames:
            raise ValueError(f"worksheet {sheet!r} not found")
        return sheet
    if source is not None:
        preferred = DEFAULT_SHEETS.get(source)
        if preferred is None and source in SOURCE_SCHEMAS:
            preferred = SOURCE_SCHEMAS[source].preferred_sheet
        if preferred and preferred in sheetnames:
            return preferred
        if source in SOURCE_SCHEMAS:
            req = SOURCE_SCHEMAS[source].required_columns
            for name in sheetnames:
                ws = wb[name]
                ws.reset_dimensions()
                raw = next(ws.iter_rows(min_row=1, max_row=1, values_only=True), ())
                header_set = set(clean_header_row(raw))
                if all(col in header_set for col in req):
                    return name
    return sheetnames[0]


@contextmanager
def open_table_stream(
    path: Path | str,
    *,
    sheet: str | None = None,
    source: str | None = None,
) -> Iterator[tuple[list[str], list[str], Iterator[tuple[Any, ...]]]]:
    """Stream (raw_headers, dedup_headers, data_rows_iter) in O(1) memory."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.reader(handle)
            raw_header = next(reader, None)
            if raw_header is None:
                yield [], [], iter(())
                return
            raw_headers = clean_header_row(raw_header)
            dedup_headers = deduplicate_headers(raw_headers)
            yield raw_headers, dedup_headers, (tuple(row) for row in reader if row)
        return

    if suffix in (".xlsx", ".xlsm"):
        wb = load_workbook(path, read_only=True, data_only=True)
        try:
            target_sheet = _resolve_excel_sheet(wb, source, sheet)
            ws = wb[target_sheet]
            ws.reset_dimensions()
            row_iter = ws.iter_rows(values_only=True)
            raw_header = next(row_iter, None)
            if raw_header is None:
                yield [], [], iter(())
                return
            raw_headers = clean_header_row(raw_header)
            dedup_headers = deduplicate_headers(raw_headers)
            yield raw_headers, dedup_headers, row_iter
        finally:
            wb.close()
        return

    raise ValueError(f"unsupported file type: {path.name}")


def read_table(path: Path | str, sheet: str | None = None) -> pd.DataFrame:
    """Read a CSV or XLSX/XLSM as strings; empty cells become '' (never NaN)."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".csv":
        df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
        return df.fillna("")
    if suffix in (".xlsx", ".xlsm"):
        with open_table_stream(path, sheet=sheet) as (raw_headers, dedup_headers, rows):
            if not raw_headers:
                return pd.DataFrame()
            width = len(dedup_headers)
            records = [
                [cell_to_str(row[i]) if i < len(row) else "" for i in range(width)]
                for row in rows
            ]
        return pd.DataFrame(records, columns=dedup_headers)
    raise ValueError(f"unsupported file type: {path.name}")


def _is_empty_row(row: tuple[Any, ...], width: int) -> bool:
    limit = min(width, len(row))
    for i in range(limit):
        val = row[i]
        if val is not None and str(val).strip():
            return False
    return True


def load_server_records(
    source: str, path: Path | str, sheet: str | None = None
) -> list[ServerRecord]:
    """Load one server-type export into normalized ServerRecords via column projection."""
    path = Path(path)
    if source not in COLUMN_MAPS:
        raise ValueError(f"no server column map for source {source!r}")
    spec = COLUMN_MAPS[source]

    with open_table_stream(path, sheet=sheet, source=source) as (raw_headers, _, rows):
        validate_columns(source, raw_headers)

        # Map each referenced header to its first column index (duplicates use first).
        first_index: dict[str, int] = {}
        for idx, header in enumerate(raw_headers):
            if header and header not in first_index:
                first_index[header] = idx
        col_indices = {
            col: first_index[col] for col in spec.referenced_columns if col in first_index
        }
        width = len(raw_headers)

        records: list[ServerRecord] = []
        for row_num, row in enumerate(rows, start=1):
            if _is_empty_row(row, width):
                continue
            projected = {
                col: (cell_to_str(row[idx]) if idx < len(row) else "")
                for col, idx in col_indices.items()
            }
            records.append(
                map_row_to_record(source, projected, path.name, row_num, validate=False)
            )
        return records


def load_rvtools(paths: Iterable[Path | str]) -> list[ServerRecord]:
    """Load RVTools exports, keeping one record per (VM UUID, VI SDK UUID).

    The first occurrence (in ``paths`` order) is kept; every kept record gets
    ``extra['dup_count']`` = number of later duplicates dropped for that VM.
    Rows lacking a VM UUID are never deduplicated.
    """
    kept: list[ServerRecord] = []
    keys: list[tuple[str, str] | None] = []
    index: dict[tuple[str, str], int] = {}
    dup_counts: dict[tuple[str, str], int] = {}

    for path in paths:
        for record in load_server_records("rvtools", path):
            vm_uuid = record.extra.get("VM UUID", "")
            if not vm_uuid:
                kept.append(record)
                keys.append(None)
                continue
            key = (vm_uuid, record.extra.get("VI SDK UUID", ""))
            if key in index:
                dup_counts[key] = dup_counts.get(key, 0) + 1
                continue
            index[key] = len(kept)
            kept.append(record)
            keys.append(key)

    for record, key in zip(kept, keys, strict=True):
        record.extra["dup_count"] = str(dup_counts.get(key, 0)) if key else "0"
    return kept


def _raw_rows(
    path: Path | str, sheet: str | None = None, *, source: str | None = None
) -> list[dict[str, Any]]:
    path = Path(path)
    with open_table_stream(path, sheet=sheet, source=source) as (raw_headers, dedup_headers, rows):
        if not raw_headers:
            return []
        width = len(dedup_headers)
        result: list[dict[str, Any]] = []
        for row_num, row in enumerate(rows, start=1):
            if _is_empty_row(row, width):
                continue
            item: dict[str, Any] = {
                col: (cell_to_str(row[i]) if i < len(row) else "")
                for i, col in enumerate(dedup_headers)
            }
            item["source_file"] = path.name
            item["source_row"] = row_num
            result.append(item)
        return result


def load_baas_relationships(path: Path | str) -> list[dict[str, Any]]:
    """Raw BA-AS-Server rows (app -> service -> server), kept for phase 2."""
    return _raw_rows(path, source="baas")


def load_visual_group(path: Path | str) -> list[dict[str, Any]]:
    """Raw VISUAL-GROUP rows (applications, services, servers), kept for phase 2."""
    return _raw_rows(path, source="visual_group")


def load_arm(path: Path | str) -> list[dict[str, Any]]:
    """Raw ARM ServiceNow application rows, kept for phase 2."""
    return _raw_rows(path, source="arm")


def scan_data_dir(
    data_dir: Path | str | None = None,
) -> tuple[dict[str, list[Path]], list[tuple[Path, FileInspectionResult]], dict[Path, str | None]]:
    """Inspect all supported export files in ``data_dir`` purely by column headers."""
    base = Path(data_dir) if data_dir is not None else get_data_dir()
    found: dict[str, list[Path]] = {source: [] for source in SOURCE_SCHEMAS}
    rejected: list[tuple[Path, FileInspectionResult]] = []
    sheet_map: dict[Path, str | None] = {}

    if not base.is_dir():
        return found, rejected, sheet_map

    entries = sorted(
        p
        for p in base.iterdir()
        if p.is_file()
        and not p.name.startswith("~$")
        and p.suffix.lower() in SUPPORTED_EXTENSIONS
    )
    for path in entries:
        inspection = inspect_file_schema(path)
        if inspection.accepted and inspection.detected_source is not None:
            found[inspection.detected_source].append(path)
            sheet_map[path] = inspection.sheet
        else:
            rejected.append((path, inspection))

    return found, rejected, sheet_map


def discover_files(data_dir: Path | str | None = None) -> dict[str, list[Path]]:
    """Map each source to sorted files in ``data_dir`` matching its column schema."""
    found, _, _ = scan_data_dir(data_dir)
    return found
