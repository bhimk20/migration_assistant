import json
from collections.abc import Callable
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.estimator.app_store import (
    ArchitectureStore,
    DuplicateApplicationLinkError,
    SaveApplicationRequest,
    SavedApplication,
    SavedApplicationSummary,
    UpsertByAppRequest,
)
from app.estimator.engine.recommender import recommend
from app.estimator.models.result import (
    ProviderResult,
    RecommendationRequest,
    RecommendationResponse,
)
from app.estimator.providers.base import PriceProvider, ProviderNotSupported
from app.estimator.providers.registry import get_provider

router = APIRouter()

SAMPLES_DIR = Path(__file__).resolve().parent / "samples"

ProviderFactory = Callable[[str], PriceProvider]


def provider_factory() -> ProviderFactory:
    """Resolves provider names to providers. Tests override this dependency."""
    return get_provider


def architecture_store() -> ArchitectureStore:
    """Resolves the SQLite store for user-defined cloud architectures."""
    return ArchitectureStore()


def _sample_files() -> dict[str, Path]:
    """Map sample name (file name without .json) to its path, for files present on disk only."""
    return {p.stem: p for p in sorted(SAMPLES_DIR.glob("*.json")) if p.is_file()}


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/samples")
def list_samples() -> list[dict[str, str | None]]:
    items: list[dict[str, str | None]] = []
    for stem, path in _sample_files().items():
        spec = json.loads(path.read_text(encoding="utf-8"))
        items.append(
            {"file": stem, "name": spec.get("name"), "description": spec.get("description")}
        )
    return items


@router.get("/samples/{name}")
def get_sample(name: str) -> dict:
    # Lookup is by dict key over the files actually present, so no client input reaches a path.
    path = _sample_files().get(name)
    if path is None:
        raise HTTPException(status_code=404, detail=f"Unknown sample '{name}'")
    return json.loads(path.read_text(encoding="utf-8"))


# Plain def on purpose: the price client is blocking, so FastAPI runs this in its threadpool.
@router.post("/recommendations", response_model=RecommendationResponse)
def recommendations(
    request: RecommendationRequest,
    factory: Annotated[ProviderFactory, Depends(provider_factory)],
) -> RecommendationResponse:
    results: list[ProviderResult] = []
    for name in dict.fromkeys(request.providers):  # deduplicate, keep request order
        try:
            results.append(recommend(request.spec, factory(name)))
        except ProviderNotSupported:
            results.append(
                ProviderResult(
                    provider=name,
                    supported=False,
                    message=f"{name} is not supported yet",
                )
            )
    return RecommendationResponse(architecture=request.spec.name, results=results)


# ----- Saved Cloud Applications (SQLite) -----


@router.get("/applications", response_model=list[SavedApplicationSummary])
def list_saved_applications(
    store: Annotated[ArchitectureStore, Depends(architecture_store)],
    application_id: str | None = Query(default=None),
) -> list[SavedApplicationSummary]:
    return store.list_all(application_id=application_id)


@router.get("/applications/by-app/{application_id}", response_model=SavedApplication)
def get_saved_application_by_app_id(
    application_id: str,
    store: Annotated[ArchitectureStore, Depends(architecture_store)],
) -> SavedApplication:
    saved = store.get_by_application_id(application_id)
    if saved is None:
        raise HTTPException(
            status_code=404,
            detail=f"No saved cloud architecture for application '{application_id}'",
        )
    return saved


@router.put("/applications/by-app/{application_id}", response_model=SavedApplication)
def upsert_saved_application_by_app_id(
    application_id: str,
    payload: UpsertByAppRequest,
    store: Annotated[ArchitectureStore, Depends(architecture_store)],
) -> SavedApplication:
    try:
        return store.upsert_by_application_id(application_id, payload.spec)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None


@router.get("/applications/{record_id}", response_model=SavedApplication)
def get_saved_application(
    record_id: str,
    store: Annotated[ArchitectureStore, Depends(architecture_store)],
) -> SavedApplication:
    saved = store.get(record_id)
    if saved is None:
        raise HTTPException(status_code=404, detail=f"Unknown saved application '{record_id}'")
    return saved


@router.post(
    "/applications",
    response_model=SavedApplication,
    status_code=status.HTTP_201_CREATED,
)
def create_saved_application(
    payload: SaveApplicationRequest,
    store: Annotated[ArchitectureStore, Depends(architecture_store)],
) -> SavedApplication:
    try:
        return store.create(payload.spec, application_id=payload.application_id)
    except DuplicateApplicationLinkError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None


@router.put("/applications/{record_id}", response_model=SavedApplication)
def update_saved_application(
    record_id: str,
    payload: SaveApplicationRequest,
    store: Annotated[ArchitectureStore, Depends(architecture_store)],
) -> SavedApplication:
    try:
        updated = store.update(record_id, payload.spec, application_id=payload.application_id)
    except DuplicateApplicationLinkError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    if updated is None:
        raise HTTPException(status_code=404, detail=f"Unknown saved application '{record_id}'")
    return updated


@router.delete("/applications/{record_id}")
def delete_saved_application(
    record_id: str,
    store: Annotated[ArchitectureStore, Depends(architecture_store)],
) -> dict[str, str]:
    if not store.delete(record_id):
        raise HTTPException(status_code=404, detail=f"Unknown saved application '{record_id}'")
    return {"deleted": record_id}
