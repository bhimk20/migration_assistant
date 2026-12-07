import json
from collections.abc import Callable
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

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
