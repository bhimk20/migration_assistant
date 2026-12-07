"""GCP provider stub. Every pricing call raises ProviderNotSupported until phase 6."""

from app.estimator.models.result import ComponentPricing
from app.estimator.models.spec import ArchitectureSpec
from app.estimator.providers.base import PriceProvider, ProviderNotSupported


class GcpProvider(PriceProvider):
    name = "gcp"

    def region_name(self, neutral_region: str) -> str:
        raise ProviderNotSupported("gcp is not supported yet")

    def price_component(self, component, spec: ArchitectureSpec) -> ComponentPricing:
        raise ProviderNotSupported("gcp is not supported yet")

    def price_egress(self, spec: ArchitectureSpec) -> ComponentPricing | None:
        raise ProviderNotSupported("gcp is not supported yet")
