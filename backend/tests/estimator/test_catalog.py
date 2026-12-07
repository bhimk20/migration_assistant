import json
from pathlib import Path
from typing import get_args

from app.estimator.catalog.mappings import SERVICE_MAP
from app.estimator.models.spec import Component, Region

CATALOG = Path(__file__).resolve().parents[2] / "app" / "estimator" / "catalog"
PROVIDERS = ("azure", "aws", "gcp")


def _load(name: str):
    return json.loads((CATALOG / name).read_text())


def _component_types() -> set[str]:
    union = get_args(Component)[0]
    types = set()
    for model in get_args(union):
        types.update(get_args(model.model_fields["type"].annotation))
    return types


def test_every_neutral_region_is_mapped() -> None:
    regions = _load("regions.json")
    assert set(regions) == set(get_args(Region))
    for neutral, mapped in regions.items():
        for provider in PROVIDERS:
            assert mapped.get(provider), f"{neutral} missing {provider} region"


def test_every_component_type_and_egress_is_mapped() -> None:
    types = _component_types()
    assert types, "no component types found in spec"
    assert types | {"egress"} <= set(SERVICE_MAP)
    for ctype, mapped in SERVICE_MAP.items():
        for provider in PROVIDERS:
            assert mapped.get(provider), f"{ctype} missing {provider} service"


def test_azure_size_entries_have_positive_specs() -> None:
    sizes = _load("azure_sizes.json")
    for group in ("vm", "app_service", "postgres_flexible", "sql_vcore", "redis"):
        assert sizes[group], f"{group} is empty"
        for entry in sizes[group]:
            assert entry["sku"], f"{group} entry without sku"
            assert entry["vcpu"] > 0, f"{group} {entry['sku']} vcpu not positive"
            assert entry["ram_gb"] > 0, f"{group} {entry['sku']} ram_gb not positive"
