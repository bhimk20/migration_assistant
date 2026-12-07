"""Read raw source exports (CSV / XLSX) into ServerRecords or raw row dicts."""

from __future__ import annotations

import fnmatch
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

import pandas as pd

from app.dependency.config import DEFAULT_SHEETS, FILE_PATTERNS, get_data_dir
from app.dependency.ingest.sources import map_row_to_record, validate_columns
from app.dependency.records import ServerRecord


def read_table(path: Path | str, sheet: str | None = None) -> pd.DataFrame:
    """Read a CSV or XLSX as strings; empty cells become '' (never NaN)."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".csv":
        df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    elif suffix in (".xlsx", ".xlsm"):
        df = pd.read_excel(
            path,
            sheet_name=sheet if sheet is not None else 0,
            dtype=str,
            keep_default_na=False,
        )
    else:
        raise ValueError(f"unsupported file type: {path.name}")
    return df.fillna("")


def _iter_rows(df: pd.DataFrame) -> Iterator[tuple[int, dict[str, Any]]]:
    """Yield (1-based data row number, row dict), skipping fully empty rows."""
    for number, row in enumerate(df.to_dict(orient="records"), start=1):
        if all(not str(value).strip() for value in row.values()):
            continue
        yield number, row


def load_server_records(
    source: str, path: Path | str, sheet: str | None = None
) -> list[ServerRecord]:
    """Load one server-type export into normalized ServerRecords."""
    path = Path(path)
    if sheet is None:
        sheet = DEFAULT_SHEETS.get(source)
    df = read_table(path, sheet)
    validate_columns(source, df.columns)
    return [map_row_to_record(source, row, path.name, number) for number, row in _iter_rows(df)]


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


def _raw_rows(path: Path | str, sheet: str | None = None) -> list[dict[str, Any]]:
    path = Path(path)
    df = read_table(path, sheet)
    return [
        {**row, "source_file": path.name, "source_row": number} for number, row in _iter_rows(df)
    ]


def load_baas_relationships(path: Path | str) -> list[dict[str, Any]]:
    """Raw BA-AS-Server rows (app -> service -> server), kept for phase 2."""
    return _raw_rows(path)


def load_visual_group(path: Path | str) -> list[dict[str, Any]]:
    """Raw VISUAL-GROUP rows (applications, services, servers), kept for phase 2."""
    return _raw_rows(path)


def load_arm(path: Path | str) -> list[dict[str, Any]]:
    """Raw ARM ServiceNow application rows, kept for phase 2."""
    return _raw_rows(path)


def discover_files(data_dir: Path | str | None = None) -> dict[str, list[Path]]:
    """Map each source to the sorted files in ``data_dir`` matching its pattern.

    Matching is case-insensitive. Missing directories yield empty lists.
    """
    base = Path(data_dir) if data_dir is not None else get_data_dir()
    found: dict[str, list[Path]] = {source: [] for source in FILE_PATTERNS}
    if not base.is_dir():
        return found
    entries = sorted(p for p in base.iterdir() if p.is_file() and not p.name.startswith("~$"))
    for source, pattern in FILE_PATTERNS.items():
        found[source] = [p for p in entries if fnmatch.fnmatchcase(p.name.lower(), pattern.lower())]
    return found
