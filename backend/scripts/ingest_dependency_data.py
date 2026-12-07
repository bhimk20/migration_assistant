"""Rebuild the dependency inventory database from raw exports and print the IngestReport.

Run from backend/: ../.venv/bin/python scripts/ingest_dependency_data.py
Defaults come from DEPENDENCY_DATA_DIR / DEPENDENCY_DB_PATH (see app/dependency/config.py).
Exits 1 when the report contains errors.
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.dependency.ingest.pipeline import run_ingest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data-dir", type=Path, default=None, help="directory of raw exports")
    parser.add_argument("--db-path", type=Path, default=None, help="output SQLite database")
    args = parser.parse_args(argv)

    report = run_ingest(data_dir=args.data_dir, db_path=args.db_path)
    print(report.model_dump_json(indent=2))
    return 1 if report.errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
