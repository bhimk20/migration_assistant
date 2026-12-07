"""Maps a provider name to its PriceProvider. The Azure provider is created once and reused."""

from functools import cache

from app.estimator.models.result import Provider
from app.estimator.providers.aws import AwsProvider
from app.estimator.providers.azure.client import AzurePriceClient
from app.estimator.providers.azure.provider import AzureProvider
from app.estimator.providers.base import PriceProvider
from app.estimator.providers.gcp import GcpProvider


@cache
def _azure() -> AzureProvider:
    return AzureProvider(AzurePriceClient())


def get_provider(name: Provider) -> PriceProvider:
    if name == "azure":
        return _azure()
    if name == "aws":
        return AwsProvider()
    if name == "gcp":
        return GcpProvider()
    raise ValueError(f"unknown provider '{name}'")
