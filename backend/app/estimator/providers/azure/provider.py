"""Azure provider: dispatches each component type to a handler.

Handler signature: handler(component, ctx: AzureContext) -> ComponentPricing
The "egress" handler receives component=None.
"""

import json
from dataclasses import dataclass
from pathlib import Path

from app.estimator.models.result import ComponentPricing
from app.estimator.models.spec import ArchitectureSpec
from app.estimator.providers.base import PriceClient, PriceProvider

CATALOG = Path(__file__).resolve().parents[2] / "catalog"


@dataclass
class AzureContext:
    client: PriceClient
    region: str  # Azure armRegionName
    spec: ArchitectureSpec
    sizes: dict  # contents of catalog/azure_sizes.json


class AzureProvider(PriceProvider):
    name = "azure"

    def __init__(self, client: PriceClient):
        self.client = client
        self.regions = json.loads((CATALOG / "regions.json").read_text())
        self.sizes = json.loads((CATALOG / "azure_sizes.json").read_text())

    def region_name(self, neutral_region: str) -> str:
        return self.regions[neutral_region]["azure"]

    def _handlers(self) -> dict:
        from app.estimator.providers.azure import compute as azure_compute
        from app.estimator.providers.azure import data as azure_data

        return {**azure_compute.HANDLERS, **azure_data.HANDLERS}

    def _context(self, spec: ArchitectureSpec) -> AzureContext:
        return AzureContext(self.client, self.region_name(spec.region), spec, self.sizes)

    def price_component(self, component, spec: ArchitectureSpec) -> ComponentPricing:
        handler = self._handlers()[component.type]
        return handler(component, self._context(spec))

    def price_egress(self, spec: ArchitectureSpec) -> ComponentPricing | None:
        if spec.monthly_egress_gb <= 0:
            return None
        return self._handlers()["egress"](None, self._context(spec))
