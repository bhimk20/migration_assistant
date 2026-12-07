"""Dependency-analysis API response models (Phases 1-8)."""

from typing import Any

from pydantic import BaseModel, Field


class IngestReport(BaseModel):
    files_found: dict[str, int] = Field(default_factory=dict)
    records_loaded: dict[str, int] = Field(default_factory=dict)
    servers: int = 0
    reviews: int = 0
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


class InventorySummary(BaseModel):
    server_counts_by_status: dict[str, int] = Field(default_factory=dict)
    server_counts_by_method: dict[str, int] = Field(default_factory=dict)
    review_count: int = 0
    reviews_by_reason: dict[str, int] = Field(default_factory=dict)
    source_record_counts_by_source: dict[str, int] = Field(default_factory=dict)
    application_count: int = 0
    service_count: int = 0


class ReviewItem(BaseModel):
    id: int
    reason: str
    short_name: str
    detail: dict[str, Any] = Field(default_factory=dict)


class ServerOut(BaseModel):
    resource_id: str
    hostname: str
    fqdn: str | None = None
    ip_address: str | None = None
    os: str = ""
    status: str
    cpu: float | None = None
    ram_gb: float | None = None
    disk_gb: float | None = None
    match_method: str
    confidence: str


class ApplicationSummary(BaseModel):
    application_id: str
    application_name: str
    environment: str | None = None
    criticality: str | None = None
    disposition: str | None = None


# ----- Phase 2: Relationship resolver -----


class ApplicationResolutionResponse(BaseModel):
    application: dict[str, Any]
    services: list[dict[str, Any]] = Field(default_factory=list)
    servers_current: list[dict[str, Any]] = Field(default_factory=list)
    servers_retired: list[dict[str, Any]] = Field(default_factory=list)
    unresolved: list[dict[str, Any]] = Field(default_factory=list)
    edges: list[dict[str, Any]] = Field(default_factory=list)


# ----- Phase 3: Shared infrastructure -----


class ApplicationSharedResponse(BaseModel):
    application_id: str
    application_name: str
    validation_note: str
    shared_resources: list[dict[str, Any]] = Field(default_factory=list)
    retired_shared_history: list[dict[str, Any]] = Field(default_factory=list)


# ----- Phase 4: Dependency classification -----


class DependencyMatrixResponse(BaseModel):
    application_id: str
    application_name: str
    confirmed: list[dict[str, Any]] = Field(default_factory=list)
    potential: list[dict[str, Any]] = Field(default_factory=list)
    unknown: list[dict[str, Any]] = Field(default_factory=list)


# ----- Phase 5: Decomposition -----


class ApplicationComponentsResponse(BaseModel):
    application_id: str
    application_name: str
    components_by_tier: dict[str, list[dict[str, Any]]] = Field(default_factory=dict)
    total_components: int = 0


# ----- Phase 6: Dependency graph -----


class DependencyGraphResponse(BaseModel):
    application_id: str
    depth: int
    status_filter: str
    nodes: list[dict[str, Any]] = Field(default_factory=list)
    edges: list[dict[str, Any]] = Field(default_factory=list)


# ----- Phase 7: Migration groups -----


class MigrationGroupsResponse(BaseModel):
    application_id: str
    application_name: str
    recommendations: list[dict[str, Any]] = Field(default_factory=list)


# ----- Phase 8: Cost BOM -----


class ApplicationBomResponse(BaseModel):
    application_id: str
    application_name: str
    environment: str | None = None
    criticality: str | None = None
    dedicated_resources: list[dict[str, Any]] = Field(default_factory=list)
    shared_resources: list[dict[str, Any]] = Field(default_factory=list)
    connectivity_requirements: list[dict[str, Any]] = Field(default_factory=list)
    storage_requirements: list[dict[str, Any]] = Field(default_factory=list)
    backup_requirements: list[dict[str, Any]] = Field(default_factory=list)
    accepted_migration_groups: list[dict[str, Any]] = Field(default_factory=list)
    unresolved_sizing: list[dict[str, Any]] = Field(default_factory=list)
    sizing_precedence: list[str] = Field(default_factory=list)


# ----- Data sources & upload management -----


class SourceSchemaInfo(BaseModel):
    source: str
    label: str
    description: str
    required_columns: list[str]
    allow_multiple: bool


class SourceFileInfo(BaseModel):
    filename: str
    detected_source: str
    sheet: str | None = None
    size_bytes: int
    matched_columns_count: int
    required_columns_count: int
    modified_at: str


class SourcesListResponse(BaseModel):
    schemas: list[SourceSchemaInfo]
    files: list[SourceFileInfo]


class SourceUploadResponse(BaseModel):
    accepted: bool
    filename: str
    detected_source: str | None = None
    sheet: str | None = None
    closest_source: str | None = None
    matched_columns: list[str] = Field(default_factory=list)
    missing_columns: list[str] = Field(default_factory=list)
    message: str


class SourceDeleteResponse(BaseModel):
    deleted: str
