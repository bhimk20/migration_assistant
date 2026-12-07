"""Filesystem locations and source defaults for dependency-analysis exports.

File discovery matches exports strictly by column headers (see ``ingest/sources.py``)
rather than filename patterns.
"""

from __future__ import annotations

import os
from pathlib import Path

# backend/app/dependency/config.py -> backend/
BACKEND_DIR = Path(__file__).resolve().parents[2]

_DEFAULT_DATA_DIR = BACKEND_DIR / "data" / "raw"
_DEFAULT_DB_PATH = BACKEND_DIR / "data" / "dependency.sqlite"

SUPPORTED_EXTENSIONS: tuple[str, ...] = (".xlsx", ".xlsm", ".csv")

# Sheet to read for sources whose workbook has a named sheet; others use the detected/first sheet.
DEFAULT_SHEETS: dict[str, str] = {
    "rvtools": "vInfo",
}


def get_data_dir() -> Path:
    """Directory holding raw exports. Reads DEPENDENCY_DATA_DIR at call time."""
    override = os.environ.get("DEPENDENCY_DATA_DIR")
    return Path(override).expanduser() if override else _DEFAULT_DATA_DIR


def get_db_path() -> Path:
    """SQLite database path. Reads DEPENDENCY_DB_PATH at call time."""
    override = os.environ.get("DEPENDENCY_DB_PATH")
    return Path(override).expanduser() if override else _DEFAULT_DB_PATH
