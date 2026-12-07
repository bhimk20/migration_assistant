"""End-to-end ingest: raw exports -> identity-resolved inventory in SQLite.

Missing sources become warnings, bad files become errors, and the run continues with
whatever loaded. Retired and decommissioned servers are stored, flagged by ``status``.
"""

from __future__ import annotations

import json
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from openpyxl.utils.exceptions import InvalidFileException

from app.dependency.classify import classify_dependencies
from app.dependency.config import get_data_dir, get_db_path
from app.dependency.decompose import decompose_applications
from app.dependency.grouping import generate_migration_groups
from app.dependency.ingest.loaders import (
    load_arm,
    load_baas_relationships,
    load_rvtools,
    load_server_records,
    load_visual_group,
    scan_data_dir,
)
from app.dependency.ingest.matching import resolve_identities
from app.dependency.ingest.profile import profile_all
from app.dependency.ingest.sources import map_row_to_record
from app.dependency.models import IngestReport
from app.dependency.records import MatchedServer, MatchReview, ServerRecord
from app.dependency.resolver import ingest_relationships
from app.dependency.shared import detect_shared_infrastructure
from app.dependency.store import Store

# Errors from reading or parsing one export; the run records them and continues.
_FILE_ERRORS = (ValueError, OSError, zipfile.BadZipFile, InvalidFileException)

# Server sources in identity-precedence order; each maps to one loader.
_SERVER_SOURCES = ("cmdb", "baas", "axonius", "rvtools")


def profile_path_for(db_path: Path) -> Path:
    """Profile JSON saved next to the database: ``dependency.sqlite`` -> ``dependency.profile.json``."""
    return db_path.with_name(f"{db_path.stem}.profile.json")


def _load_servers(
    files: dict[str, list[Path]],
    report: IngestReport,
    *,
    baas_rows: list[dict[str, Any]] | None = None,
    baas_failed: bool = False,
) -> list[ServerRecord]:
    records: list[ServerRecord] = []
    for source in _SERVER_SOURCES:
        paths = files.get(source, [])
        if not paths:
            report.warnings.append(f"{source}: no source file found; skipped")
            continue
        if source == "baas" and baas_failed:
            continue
        loaded: list[ServerRecord] = []
        try:
            if source == "rvtools":
                loaded = load_rvtools(paths)
            elif source == "baas" and baas_rows is not None:
                if baas_rows:
                    loaded = [
                        map_row_to_record(
                            "baas",
                            row,
                            str(row["source_file"]),
                            int(row["source_row"]),
                        )
                        for row in baas_rows
                    ]
                else:
                    for path in paths:
                        loaded.extend(load_server_records("baas", path))
            else:
                for path in paths:
                    loaded.extend(load_server_records(source, path))
        except _FILE_ERRORS as exc:  # includes MissingColumnsError (a ValueError)
            report.errors.append(f"{source}: {exc}")
            continue
        report.records_loaded[source] = len(loaded)
        records.extend(loaded)
    return records


def _first_file_rows(
    files: dict[str, list[Path]],
    source: str,
    loader: Callable[[Path], list[dict[str, Any]]],
    report: IngestReport,
) -> list[dict[str, Any]]:
    """Raw rows from every file of ``source``; errors are reported, not raised."""
    rows: list[dict[str, Any]] = []
    for path in files.get(source, []):
        try:
            rows.extend(loader(path))
        except _FILE_ERRORS as exc:
            report.errors.append(f"{source}: {path.name}: {exc}")
    return rows


def _applications(
    files: dict[str, list[Path]],
    report: IngestReport,
    *,
    baas_rows: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Applications from ARM (preferred); BA-AS rows fill in when ARM is absent."""
    apps: dict[str, dict[str, Any]] = {}

    arm_rows = _first_file_rows(files, "arm", load_arm, report)
    for row in arm_rows:
        app_id = str(row.get("Number", "")).strip()
        name = str(row.get("Name", "")).strip()
        if not app_id or not name or app_id in apps:
            continue
        apps[app_id] = {
            "application_id": app_id,
            "application_name": name,
            "environment": str(row.get("Environment", "")).strip() or None,
            "disposition": str(row.get("Install Status", "")).strip() or None,
            "criticality": str(row.get("Business criticality", "")).strip() or None,
            "architecture_type": str(row.get("Architecture type", "")).strip() or None,
            "application_type": str(row.get("Application type", "")).strip() or None,
            "application_category": str(row.get("Application category", "")).strip() or None,
            "platform": str(row.get("Platform", "")).strip() or None,
            "technology_stack": str(row.get("Technology stack", "")).strip() or None,
            "short_description": str(row.get("Description", "")).strip() or None,
            "source_file": row["source_file"],
            "source_row": row["source_row"],
        }

    if not arm_rows:
        report.warnings.append("arm: no applications loaded; using BA-AS application columns")
        source_baas = (
            baas_rows
            if baas_rows is not None
            else _first_file_rows(files, "baas", load_baas_relationships, report)
        )
        for row in source_baas:
            app_id = str(row.get("u_business_application_1.number", "")).strip()
            name = str(row.get("u_business_application_1", "")).strip()
            if not app_id or not name or app_id in apps:
                continue
            apps[app_id] = {
                "application_id": app_id,
                "application_name": name,
                "environment": None,
                "disposition": str(row.get("u_business_application_1.install_status", "")).strip()
                or None,
                "criticality": None,
                "architecture_type": str(
                    row.get("u_business_application_1.architecture_type", "")
                ).strip()
                or None,
                "application_type": str(
                    row.get("u_business_application_1.application_type", "")
                ).strip()
                or None,
                "application_category": None,
                "platform": None,
                "technology_stack": None,
                "short_description": str(
                    row.get("u_business_application_1.short_description", "")
                ).strip()
                or None,
                "source_file": row["source_file"],
                "source_row": row["source_row"],
            }
    return list(apps.values())


def _services(
    files: dict[str, list[Path]],
    report: IngestReport,
    *,
    baas_rows: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    services: dict[str, dict[str, Any]] = {}
    source_baas = (
        baas_rows
        if baas_rows is not None
        else _first_file_rows(files, "baas", load_baas_relationships, report)
    )
    for row in source_baas:
        service_id = str(row.get("u_service_1.number", "")).strip()
        name = str(row.get("u_service_1", "")).strip()
        if not service_id or not name or service_id in services:
            continue
        services[service_id] = {
            "service_id": service_id,
            "service_name": name,
            "environment": None,
            "service_classification": str(
                row.get("u_service_1.service_classification", "")
            ).strip()
            or None,
            "source_file": row["source_file"],
            "source_row": row["source_row"],
        }
    return list(services.values())


def _merged_ip_conflicts(servers: list[MatchedServer]) -> list[MatchReview]:
    """Flag merged servers whose member records disagree on IP address.

    The matcher only reports IP disagreement between clusters it did not merge, so a
    server merged on serial with two different IPs would otherwise pass unnoticed.
    """
    reviews: list[MatchReview] = []
    for server in servers:
        if len({m.ip for m in server.members if m.ip}) > 1:
            reviews.append(
                MatchReview(
                    reason="ip_conflict",
                    short_name=server.hostname,
                    candidates=list(server.members),
                )
            )
    return reviews


def run_ingest(
    data_dir: Path | str | None = None, db_path: Path | str | None = None
) -> IngestReport:
    """Rebuild the dependency database from the raw exports in ``data_dir``.

    Defaults come from ``get_data_dir()`` / ``get_db_path()`` when not given. The
    database is reset on every run, so the result reflects only the current files.
    """
    data = Path(data_dir) if data_dir is not None else get_data_dir()
    db = Path(db_path) if db_path is not None else get_db_path()
    report = IngestReport()

    files, rejected, sheet_map = scan_data_dir(data)
    report.files_found = {source: len(paths) for source, paths in files.items()}
    for path, inspection in rejected:
        if inspection.closest_source and inspection.missing_columns:
            report.errors.append(
                f"{inspection.closest_source}: {path.name}: "
                f"missing required column(s): {', '.join(inspection.missing_columns)}"
            )
        else:
            report.errors.append(f"{path.name}: {inspection.message}")

    if not any(files.values()):
        report.warnings.append(f"no source files found in {data}")

    try:
        profile = profile_all(data, files=files, sheet_map=sheet_map)
    except _FILE_ERRORS as exc:
        report.errors.append(f"profile: {exc}")
    else:
        profile_path = profile_path_for(db)
        profile_path.parent.mkdir(parents=True, exist_ok=True)
        profile_path.write_text(json.dumps(profile, indent=2), encoding="utf-8")

    err_count_before_baas = len(report.errors)
    baas_rows = _first_file_rows(files, "baas", load_baas_relationships, report)
    baas_failed = len(report.errors) > err_count_before_baas

    records = _load_servers(files, report, baas_rows=baas_rows, baas_failed=baas_failed)
    servers, match_reviews = resolve_identities(records)
    reviews = match_reviews + _merged_ip_conflicts(servers)
    applications = _applications(files, report, baas_rows=baas_rows)
    services = _services(files, report, baas_rows=baas_rows)

    store = Store(db)
    store.reset()
    store.insert_servers(servers)
    store.insert_reviews(reviews)
    store.insert_applications(applications)
    store.insert_services(services)

    visual_rows = _first_file_rows(files, "visual_group", load_visual_group, report)
    ingest_relationships(store, baas_rows, visual_rows)
    detect_shared_infrastructure(store)
    classify_dependencies(store)
    decompose_applications(store)
    generate_migration_groups(store)

    report.servers = len(servers)
    report.reviews = len(reviews)
    return report
