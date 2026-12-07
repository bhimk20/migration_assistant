"""AWS provider stub. Every pricing call raises ProviderNotSupported until phase 5."""

from app.estimator.models.result import ComponentPricing
from app.estimator.models.spec import ArchitectureSpec
from app.estimator.providers.base import PriceProvider, ProviderNotSupported


class AwsProvider(PriceProvider):
    name = "aws"

    def region_name(self, neutral_region: str) -> str:
        raise ProviderNotSupported("aws is not supported yet")

    def price_component(self, component, spec: ArchitectureSpec) -> ComponentPricing:
        raise ProviderNotSupported("aws is not supported yet")

    def price_egress(self, spec: ArchitectureSpec) -> ComponentPricing | None:
        raise ProviderNotSupported("aws is not supported yet")
