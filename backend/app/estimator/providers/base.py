"""Interfaces shared by all cloud providers."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Protocol

from app.estimator.models.result import ComponentPricing, PriceSource
from app.estimator.models.spec import ArchitectureSpec


class ProviderNotSupported(Exception):
    pass


class PriceUnavailable(Exception):
    """Raised when live API, cache and snapshot all fail for a query."""


@dataclass
class QueryResult:
    items: list[dict]
    source: PriceSource
    fetched_at: str  # ISO 8601


class PriceClient(Protocol):
    def query(self, odata_filter: str) -> QueryResult: ...


class PriceProvider(ABC):
    name: str

    @abstractmethod
    def region_name(self, neutral_region: str) -> str: ...

    @abstractmethod
    def price_component(self, component, spec: ArchitectureSpec) -> ComponentPricing:
        """Size and price one component. A component may bill several meters."""

    @abstractmethod
    def price_egress(self, spec: ArchitectureSpec) -> ComponentPricing | None:
        """Internet egress line item, or None when spec.monthly_egress_gb is 0."""
