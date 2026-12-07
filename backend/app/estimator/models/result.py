"""Recommendation output."""

from typing import Literal

from pydantic import BaseModel, Field, computed_field

from app.estimator.models.spec import ArchitectureSpec

Provider = Literal["azure", "aws", "gcp"]
PriceSource = Literal["live", "cache", "snapshot"]
CommitmentKind = Literal[
    "reserved_1y", "reserved_3y", "savings_plan_1y", "savings_plan_3y", "spot"
]
SavingsKind = Literal[
    "reserved_1y",
    "reserved_3y",
    "savings_plan_1y",
    "savings_plan_3y",
    "spot",
    "rightsize",
    "dev_schedule",
]


class PriceComponent(BaseModel):
    """One billed meter. unit_price None means unpriced (never use 0 for unknown)."""

    name: str
    sku: str
    meter: str
    unit: str
    quantity: float
    unit_price: float | None = None
    # True for hour-billed compute: quantity is total instance-hours per month.
    hourly_compute: bool = False
    # Alternative effective prices in the same unit as unit_price.
    commitment_unit_prices: dict[CommitmentKind, float] = Field(default_factory=dict)
    price_source: PriceSource | None = None
    fetched_at: str | None = None

    @computed_field
    @property
    def monthly_cost(self) -> float | None:
        if self.unit_price is None:
            return None
        return round(self.unit_price * self.quantity, 4)


class ComponentPricing(BaseModel):
    component_id: str
    component_type: str
    service: str
    sku: str
    items: list[PriceComponent] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)

    @computed_field
    @property
    def monthly_cost(self) -> float:
        """Sum of priced items only. Check `unpriced` before trusting it."""
        return round(sum(i.monthly_cost or 0 for i in self.items), 2)

    @computed_field
    @property
    def unpriced(self) -> bool:
        return not self.items or any(i.unit_price is None for i in self.items)


class SavingsOption(BaseModel):
    component_id: str
    kind: SavingsKind
    description: str
    monthly_savings: float
    monthly_cost_after: float


class ProviderResult(BaseModel):
    provider: Provider
    supported: bool = True
    message: str | None = None
    currency: str = "CAD"
    region: str | None = None
    components: list[ComponentPricing] = Field(default_factory=list)
    total_monthly_cost: float = 0
    unpriced_count: int = 0
    savings: list[SavingsOption] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class RecommendationRequest(BaseModel):
    spec: ArchitectureSpec
    providers: list[Provider] = Field(default_factory=lambda: ["azure"], min_length=1)


class RecommendationResponse(BaseModel):
    architecture: str
    results: list[ProviderResult]
