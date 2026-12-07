"""HTTP routes for the dependency-analysis engine (Phases 1-8)."""

from __future__ import annotations

import json
import os
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response

from app.dependency.bom import build_application_bom, to_architecture_spec
from app.dependency.classify import get_dependency_matrix
from app.dependency.config import SUPPORTED_EXTENSIONS, get_data_dir, get_db_path
from app.dependency.decompose import get_application_components
from app.dependency.graph import query_application_graph
from app.dependency.grouping import export_findings_xlsx, get_application_migration_groups
from app.dependency.ingest.loaders import scan_data_dir
from app.dependency.ingest.pipeline import profile_path_for, run_ingest
from app.dependency.ingest.sources import SOURCE_SCHEMAS, inspect_file_schema
from app.dependency.models import (
    ApplicationBomResponse,
    ApplicationComponentsResponse,
    ApplicationResolutionResponse,
    ApplicationSharedResponse,
    ApplicationSummary,
    DependencyGraphResponse,
    DependencyMatrixResponse,
    IngestReport,
    InventorySummary,
    MigrationGroupsResponse,
    ReviewItem,
    SourceDeleteResponse,
    SourceFileInfo,
    SourceSchemaInfo,
    SourcesListResponse,
    SourceUploadResponse,
)
from app.dependency.resolver import resolve
from app.dependency.shared import get_application_shared
from app.dependency.store import Store
from app.estimator.models.spec import ArchitectureSpec, Region

router = APIRouter(prefix="/dependency", tags=["dependency"])

_XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _existing_store() -> Store:
    """Store for the configured database; 409 when ingest has never produced one."""
    db_path = get_db_path()
    if not db_path.is_file():
        raise HTTPException(status_code=409, detail="no inventory database; run ingest first")
    return Store(db_path)


def _require_found(result: dict | None, apm_id: str) -> dict:
    if result is None:
        raise HTTPException(status_code=404, detail=f"application {apm_id!r} not found")
    return result


def _sanitize_source_filename(filename: str, *, allow_dirs: bool = True) -> str:
    """Validate and sanitize an uploaded or referenced export filename."""
    if not filename or "\x00" in filename:
        raise HTTPException(status_code=400, detail="invalid filename")
    if not allow_dirs and ("/" in filename or "\\" in filename):
        raise HTTPException(status_code=400, detail="invalid filename")
    safe = Path(filename.replace("\\", "/")).name.strip()
    if not safe or safe in {".", ".."} or safe.startswith("~$"):
        raise HTTPException(status_code=400, detail="invalid filename")
    if Path(safe).suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="unsupported file type; expected .xlsx, .xlsm, or .csv",
        )
    return safe


def _safe_target_path(data_dir: Path, safe_filename: str) -> Path:
    resolved_dir = data_dir.resolve()
    target = (resolved_dir / safe_filename).resolve()
    if target.parent != resolved_dir:
        raise HTTPException(status_code=400, detail="invalid filename")
    return target


# ----- Phase 1: Data Sources & Ingest -----


@router.get("/sources", response_model=SourcesListResponse)
def list_sources() -> SourcesListResponse:
    schemas = [
        SourceSchemaInfo(
            source=schema.key,
            label=schema.label,
            description=schema.description,
            required_columns=list(schema.required_columns),
            allow_multiple=schema.allow_multiple,
        )
        for schema in SOURCE_SCHEMAS.values()
    ]

    data_dir = get_data_dir()
    found, _, sheet_map = scan_data_dir(data_dir)
    inspected_files: list[tuple[Path, str, str | None, int, int]] = []
    for source, paths in found.items():
        req_count = len(SOURCE_SCHEMAS[source].required_columns)
        for path in paths:
            inspected_files.append((path, source, sheet_map.get(path), req_count, req_count))

    files: list[SourceFileInfo] = []
    for path, detected_source, sheet, matched_count, req_count in sorted(
        inspected_files, key=lambda item: item[0].name.lower()
    ):
        stat = path.stat()
        files.append(
            SourceFileInfo(
                filename=path.name,
                detected_source=detected_source,
                sheet=sheet,
                size_bytes=stat.st_size,
                matched_columns_count=matched_count,
                required_columns_count=req_count,
                modified_at=datetime.fromtimestamp(stat.st_mtime, tz=UTC).isoformat(),
            )
        )

    return SourcesListResponse(schemas=schemas, files=files)


@router.post("/sources/upload", response_model=SourceUploadResponse)
async def upload_source(
    request: Request,
    filename: str = Query(default=""),
) -> SourceUploadResponse:
    safe_filename = _sanitize_source_filename(filename, allow_dirs=True)
    data_dir = get_data_dir()
    data_dir.mkdir(parents=True, exist_ok=True)
    target_path = _safe_target_path(data_dir, safe_filename)

    with tempfile.TemporaryDirectory(dir=data_dir, prefix=".upload_") as tmp_dir:
        tmp_path = Path(tmp_dir) / safe_filename
        total_bytes = 0
        with tmp_path.open("wb") as handle:
            async for chunk in request.stream():
                if chunk:
                    total_bytes += len(chunk)
                    handle.write(chunk)

        if total_bytes == 0:
            return SourceUploadResponse(
                accepted=False,
                filename=safe_filename,
                detected_source=None,
                sheet=None,
                closest_source=None,
                matched_columns=[],
                missing_columns=[],
                message="Uploaded file is empty.",
            )

        inspection = await run_in_threadpool(inspect_file_schema, tmp_path)
        if not inspection.accepted or inspection.detected_source is None:
            return SourceUploadResponse(
                accepted=False,
                filename=safe_filename,
                detected_source=None,
                sheet=inspection.sheet,
                closest_source=inspection.closest_source,
                matched_columns=inspection.matched_columns,
                missing_columns=inspection.missing_columns,
                message=inspection.message,
            )

        schema = SOURCE_SCHEMAS[inspection.detected_source]
        if not schema.allow_multiple:
            existing_found, _, _ = await run_in_threadpool(scan_data_dir, data_dir)
            for existing_path in existing_found.get(schema.key, []):
                if existing_path.resolve() != target_path:
                    existing_path.unlink(missing_ok=True)

        os.replace(tmp_path, target_path)

    return SourceUploadResponse(
        accepted=True,
        filename=safe_filename,
        detected_source=inspection.detected_source,
        sheet=inspection.sheet,
        closest_source=inspection.closest_source,
        matched_columns=inspection.matched_columns,
        missing_columns=[],
        message=inspection.message,
    )


@router.delete("/sources/{filename}", response_model=SourceDeleteResponse)
def delete_source(filename: str) -> SourceDeleteResponse:
    safe_filename = _sanitize_source_filename(filename, allow_dirs=False)
    data_dir = get_data_dir()
    target_path = _safe_target_path(data_dir, safe_filename)
    if not target_path.is_file():
        raise HTTPException(status_code=404, detail=f"source file {safe_filename!r} not found")
    target_path.unlink()
    return SourceDeleteResponse(deleted=safe_filename)


@router.post("/ingest", response_model=IngestReport)
def ingest() -> IngestReport:
    return run_ingest()


@router.get("/profile")
def profile() -> dict:
    path = profile_path_for(get_db_path())
    if not path.is_file():
        raise HTTPException(status_code=404, detail="no profile; run ingest first")
    return json.loads(path.read_text(encoding="utf-8"))


@router.get("/inventory/summary", response_model=InventorySummary)
def inventory_summary() -> InventorySummary:
    return InventorySummary(**_existing_store().summary())


@router.get("/inventory/reviews", response_model=list[ReviewItem])
def inventory_reviews() -> list[ReviewItem]:
    return [ReviewItem(**row) for row in _existing_store().list_reviews()]


# ----- Phase 2: Relationship Resolver -----


@router.get("/applications", response_model=list[ApplicationSummary])
def list_applications() -> list[ApplicationSummary]:
    return [ApplicationSummary(**row) for row in _existing_store().list_applications()]


@router.get("/applications/{apm_id}", response_model=ApplicationResolutionResponse)
def get_application(apm_id: str) -> ApplicationResolutionResponse:
    result = _require_found(resolve(_existing_store(), apm_id), apm_id)
    return ApplicationResolutionResponse(**result)


# ----- Phase 3: Shared Infrastructure -----


@router.get("/applications/{apm_id}/shared", response_model=ApplicationSharedResponse)
def get_application_shared_infra(apm_id: str) -> ApplicationSharedResponse:
    result = _require_found(get_application_shared(_existing_store(), apm_id), apm_id)
    return ApplicationSharedResponse(**result)


# ----- Phase 4: Dependency Classification -----


@router.get("/applications/{apm_id}/dependency-matrix", response_model=DependencyMatrixResponse)
def get_application_dependency_matrix(apm_id: str) -> DependencyMatrixResponse:
    result = _require_found(get_dependency_matrix(_existing_store(), apm_id), apm_id)
    return DependencyMatrixResponse(**result)


# ----- Phase 5: Application Decomposition -----


@router.get("/applications/{apm_id}/components", response_model=ApplicationComponentsResponse)
def get_application_component_inventory(apm_id: str) -> ApplicationComponentsResponse:
    result = _require_found(get_application_components(_existing_store(), apm_id), apm_id)
    return ApplicationComponentsResponse(**result)


# ----- Phase 6: Dependency Graph -----


@router.get("/graph/{apm_id}", response_model=DependencyGraphResponse)
def get_dependency_graph(
    apm_id: str,
    depth: int = 2,
    status: str = "all",
) -> DependencyGraphResponse:
    try:
        raw = query_application_graph(_existing_store(), apm_id, depth=depth, status=status)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None
    result = _require_found(raw, apm_id)
    return DependencyGraphResponse(**result)


# ----- Phase 7: Migration Groups & Findings Export -----


@router.get("/applications/{apm_id}/migration-groups", response_model=MigrationGroupsResponse)
def get_migration_groups(apm_id: str) -> MigrationGroupsResponse:
    result = _require_found(get_application_migration_groups(_existing_store(), apm_id), apm_id)
    return MigrationGroupsResponse(**result)


@router.get("/exports/findings.xlsx")
def download_findings_xlsx() -> Response:
    payload = export_findings_xlsx(_existing_store())
    return Response(
        content=payload,
        media_type=_XLSX_MEDIA_TYPE,
        headers={"Content-Disposition": 'attachment; filename="findings.xlsx"'},
    )


# ----- Phase 8: Cost BOM & Spec Adapter -----


@router.get("/applications/{apm_id}/bom", response_model=ApplicationBomResponse)
def get_application_bom(
    apm_id: str,
    include_retired: bool = False,
) -> ApplicationBomResponse:
    result = _require_found(
        build_application_bom(_existing_store(), apm_id, include_retired=include_retired),
        apm_id,
    )
    return ApplicationBomResponse(**result)


@router.get("/applications/{apm_id}/bom/spec", response_model=ArchitectureSpec)
def get_application_bom_spec(
    apm_id: str,
    region: Region = "us-east",
) -> ArchitectureSpec:
    bom = _require_found(build_application_bom(_existing_store(), apm_id), apm_id)
    try:
        return to_architecture_spec(bom, region=region)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
