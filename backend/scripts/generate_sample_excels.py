"""Generate the 6 synthetic sample Excel (.xlsx) files in backend/data/raw/.

Reuses the synthetic domain data and schema headers from
``tests/dependency/fixtures/build_fixtures.py``.

Run from repo root:
    .venv/bin/python backend/scripts/generate_sample_excels.py
"""

from __future__ import annotations

import argparse
import io
import sys
from pathlib import Path

from openpyxl import Workbook

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.dependency.config import get_data_dir
from tests.dependency.fixtures.build_fixtures import (
    ARM_H,
    AXONIUS_H,
    BAAS_H,
    CMDB_H,
    FIXED_TS,
    RVTOOLS_H,
    VISUAL_H,
    _check,
    _pin_zip_timestamps,
    arm_rows,
    axonius_rows,
    baas_rows,
    cmdb_rows,
    rvtools_export_a,
    rvtools_export_b,
    visual_rows,
)


def _write_xlsx(
    out_dir: Path,
    filename: str,
    sheet: str,
    headers: list[str],
    records: list[dict],
) -> Path:
    wb = Workbook()
    wb.properties.created = FIXED_TS
    wb.properties.modified = FIXED_TS
    wb.properties.creator = "sample-excel-generator"
    ws = wb.active
    ws.title = sheet
    ws.append(headers)
    for rec in records:
        _check(rec, headers, filename)
        ws.append([rec.get(h, "") for h in headers])
    buf = io.BytesIO()
    wb.save(buf)
    target = out_dir / filename
    _pin_zip_timestamps(buf.getvalue(), target)
    return target


def generate_all(out_dir: Path | None = None) -> list[Path]:
    """Generate all 6 sample .xlsx files into ``out_dir`` (defaults to data/raw)."""
    target_dir = Path(out_dir) if out_dir is not None else get_data_dir()
    target_dir.mkdir(parents=True, exist_ok=True)

    rv_rows = rvtools_export_a() + [r for r in rvtools_export_b() if r["VM"] != "appsrv02"]
    specs = [
        ("sample_arm_applications.xlsx", "Sheet1", ARM_H, arm_rows()),
        ("sample_cmdb_servers.xlsx", "Sheet1", CMDB_H, cmdb_rows()),
        ("sample_baas_relationships.xlsx", "Sheet1", BAAS_H, baas_rows()),
        ("sample_axonius_devices.xlsx", "Sheet1", AXONIUS_H, axonius_rows()),
        ("sample_visual_group.xlsx", "Sheet1", VISUAL_H, visual_rows()),
        ("sample_rvtools_vinfo.xlsx", "vInfo", RVTOOLS_H, rv_rows),
    ]
    return [_write_xlsx(target_dir, name, sheet, hdr, rows) for name, sheet, hdr, rows in specs]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out-dir", type=Path, default=None, help="output directory for .xlsx files")
    args = parser.parse_args(argv)
    created = generate_all(args.out_dir)
    for path in created:
        print(f"generated: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
