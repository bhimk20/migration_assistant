"""Dependency-analysis API response models."""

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
