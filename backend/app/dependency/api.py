"""HTTP routes for the dependency-analysis ingest and inventory."""

from __future__ import annotations

import json

from fastapi import APIRouter, HTTPException

from app.dependency.config import get_db_path
from app.dependency.ingest.pipeline import profile_path_for, run_ingest
from app.dependency.models import IngestReport, InventorySummary, ReviewItem
from app.dependency.store import Store

router = APIRouter(prefix="/dependency", tags=["dependency"])


def _existing_store() -> Store:
    """Store for the configured database; 409 when ingest has never produced one."""
    db_path = get_db_path()
    if not db_path.is_file():
        raise HTTPException(status_code=409, detail="no inventory database; run ingest first")
    return Store(db_path)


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
