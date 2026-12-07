import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.estimator.models.spec import ArchitectureSpec
from app.main import app

SAMPLES_DIR = Path(__file__).resolve().parents[2] / "app" / "estimator" / "samples"
SAMPLE_FILES = sorted(SAMPLES_DIR.glob("*.json"))
EXPECTED_NAMES = {"blog_3tier", "ecommerce_microservices", "data_pipeline", "saas_ha"}

client = TestClient(app)


def test_expected_samples_present() -> None:
    assert {p.stem for p in SAMPLE_FILES} == EXPECTED_NAMES


@pytest.mark.parametrize("path", SAMPLE_FILES, ids=lambda p: p.stem)
def test_sample_validates_against_spec(path: Path) -> None:
    spec = ArchitectureSpec.model_validate_json(path.read_text(encoding="utf-8"))
    assert spec.components


def test_list_samples() -> None:
    response = client.get("/samples")
    assert response.status_code == 200
    items = response.json()
    assert {item["file"] for item in items} == EXPECTED_NAMES
    for item in items:
        assert set(item) == {"file", "name", "description"}
        spec = json.loads((SAMPLES_DIR / f"{item['file']}.json").read_text(encoding="utf-8"))
        assert item["name"] == spec["name"]
        assert item["description"] == spec["description"]


@pytest.mark.parametrize("name", sorted(EXPECTED_NAMES))
def test_get_sample_returns_spec(name: str) -> None:
    response = client.get(f"/samples/{name}")
    assert response.status_code == 200
    expected = json.loads((SAMPLES_DIR / f"{name}.json").read_text(encoding="utf-8"))
    assert response.json() == expected
    ArchitectureSpec.model_validate(response.json())


@pytest.mark.parametrize(
    "name",
    ["missing", "blog_3tier.json", "..%2Fpyproject", "..%2F..%2Fetc%2Fpasswd"],
)
def test_get_unknown_sample_returns_404(name: str) -> None:
    response = client.get(f"/samples/{name}")
    assert response.status_code == 404
