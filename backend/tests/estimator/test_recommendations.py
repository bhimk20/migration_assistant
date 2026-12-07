"""POST /recommendations, offline: the Azure provider always reads from tests/fake_azure.py clients."""

import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.estimator.api import provider_factory
from app.estimator.providers.azure.provider import AzureProvider
from app.estimator.providers.base import PriceUnavailable, QueryResult
from app.estimator.providers.registry import get_provider
from app.main import app
from tests.estimator.fake_azure import FixtureClient

SAMPLES_DIR = Path(__file__).resolve().parents[2] / "app" / "estimator" / "samples"
SAMPLE_FILES = sorted(SAMPLES_DIR.glob("*.json"))


class _DownClient:
    """Stands in for a price client whose live, cache and snapshot sources all fail."""

    def query(self, odata_filter: str) -> QueryResult:
        raise PriceUnavailable(f"test: no prices for {odata_filter}")


def _install(client: object) -> None:
    def factory(name: str):
        if name == "azure":
            return AzureProvider(client)
        return get_provider(name)  # aws and gcp are stubs; no network involved

    app.dependency_overrides[provider_factory] = lambda: factory


@pytest.fixture(autouse=True)
def _clear_overrides() -> Iterator[None]:
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def client() -> TestClient:
    _install(FixtureClient())
    return TestClient(app)


def _spec_for(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _request(spec: dict, providers: list[str] | None = None) -> dict:
    body: dict = {"spec": spec}
    if providers is not None:
        body["providers"] = providers
    return body


# Only blog_3tier is fully covered by recorded fixtures (eastus). The others use regions or SKUs
# with no fixture rows (westus2, westeurope, App Service P2 v3), so their meters come back
# unpriced. That is the designed behaviour, not a bug, so they only get the structure checks.
FULLY_PRICED_SAMPLES = {"blog_3tier"}


@pytest.mark.parametrize("path", SAMPLE_FILES, ids=lambda p: p.stem)
def test_sample_recommendation_has_sane_structure(client: TestClient, path: Path) -> None:
    spec = _spec_for(path)
    response = client.post("/recommendations", json=_request(spec, ["azure"]))

    assert response.status_code == 200
    body = response.json()
    assert body["architecture"] == spec["name"]
    assert len(body["results"]) == 1

    result = body["results"][0]
    assert result["provider"] == "azure"
    assert result["supported"] is True
    assert result["region"]
    assert result["currency"] == "CAD"

    spec_ids = {c["id"] for c in spec["components"]}
    component_ids = {c["component_id"] for c in result["components"]}
    assert spec_ids <= component_ids
    if spec.get("monthly_egress_gb", 0) > 0:
        assert "egress" in component_ids

    unpriced = [c for c in result["components"] if c["unpriced"]]
    assert result["unpriced_count"] == len(unpriced)
    assert (len(unpriced) == 0) or result["warnings"]

    priced_sum = sum(c["monthly_cost"] for c in result["components"])
    assert result["total_monthly_cost"] == pytest.approx(round(priced_sum, 2))
    assert result["total_monthly_cost"] >= 0

    if path.stem in FULLY_PRICED_SAMPLES:
        assert result["unpriced_count"] == 0
        assert result["total_monthly_cost"] > 0
        assert result["savings"]


def test_aws_is_reported_as_unsupported(client: TestClient) -> None:
    spec = _spec_for(SAMPLE_FILES[0])
    response = client.post("/recommendations", json=_request(spec, ["aws"]))

    assert response.status_code == 200
    result = response.json()["results"][0]
    assert result["provider"] == "aws"
    assert result["supported"] is False
    assert result["message"] == "aws is not supported yet"
    assert result["components"] == []


def test_providers_are_deduplicated_and_keep_order(client: TestClient) -> None:
    spec = _spec_for(SAMPLE_FILES[0])
    response = client.post(
        "/recommendations", json=_request(spec, ["aws", "azure", "aws", "gcp"])
    )

    assert response.status_code == 200
    names = [r["provider"] for r in response.json()["results"]]
    assert names == ["aws", "azure", "gcp"]


def test_invalid_spec_returns_422(client: TestClient) -> None:
    spec = _spec_for(SAMPLE_FILES[0])
    spec["components"][0]["unknown_field"] = 1  # extra fields are forbidden
    response = client.post("/recommendations", json=_request(spec, ["azure"]))
    assert response.status_code == 422


def test_unknown_provider_returns_422(client: TestClient) -> None:
    spec = _spec_for(SAMPLE_FILES[0])
    response = client.post("/recommendations", json=_request(spec, ["oracle"]))
    assert response.status_code == 422


def test_unavailable_prices_give_unpriced_components_not_500() -> None:
    _install(_DownClient())
    client = TestClient(app)
    spec = _spec_for(SAMPLE_FILES[0])
    response = client.post("/recommendations", json=_request(spec, ["azure"]))

    assert response.status_code == 200
    result = response.json()["results"][0]
    assert result["supported"] is True
    assert result["unpriced_count"] > 0
    assert all(c["unpriced"] for c in result["components"] if c["component_id"] != "egress")
    assert result["total_monthly_cost"] == 0
    assert any("unpriced" in w for w in result["warnings"])
    assert all(c["warnings"] for c in result["components"] if c["unpriced"])
