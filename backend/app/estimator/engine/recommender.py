"""Provider-neutral recommendation engine.

Uses only the PriceProvider interface. No provider-specific code lives here.
"""

from typing import Any

from app.estimator.engine.savings import compute_savings
from app.estimator.models.result import ComponentPricing, ProviderResult
from app.estimator.models.spec import ArchitectureSpec
from app.estimator.providers.base import PriceProvider, PriceUnavailable

ASSUMPTIONS = [
    "Prices are public list prices in USD. No taxes, discounts or enterprise agreements applied.",
    "Monthly cost assumes 730 hours per month unless a component sets hours_per_month.",
    "Savings options are alternatives to the list-price total. They are not additive; do not sum them.",
]


def _unavailable(component_id: str, component_type: str, error: Exception) -> ComponentPricing:
    return ComponentPricing(
        component_id=component_id,
        component_type=component_type,
        service="unavailable",
        sku="",
        items=[],
        warnings=[f"No price available for {component_id}: {error}"],
    )


def recommend(spec: ArchitectureSpec, provider: PriceProvider) -> ProviderResult:
    priced: list[tuple[Any, ComponentPricing]] = []
    for component in spec.components:
        try:
            pricing = provider.price_component(component, spec)
        except PriceUnavailable as exc:
            pricing = _unavailable(component.id, component.type, exc)
        priced.append((component, pricing))

    components = [pricing for _, pricing in priced]
    try:
        egress = provider.price_egress(spec)
    except PriceUnavailable as exc:
        egress = _unavailable("egress", "egress", exc)
    if egress is not None:
        components.append(egress)

    unpriced_ids = [c.component_id for c in components if c.unpriced]
    unpriced_count = len(unpriced_ids)
    total = round(sum(c.monthly_cost for c in components), 2)

    warnings: list[str] = []
    if unpriced_count:
        warnings.append(
            f"Total excludes {unpriced_count} unpriced item(s): {', '.join(unpriced_ids)}. "
            "The total is a lower bound."
        )

    return ProviderResult(
        provider=provider.name,
        region=provider.region_name(spec.region),
        currency="USD",
        components=components,
        total_monthly_cost=total,
        unpriced_count=unpriced_count,
        savings=compute_savings(spec, priced, provider),
        assumptions=list(ASSUMPTIONS),
        warnings=warnings,
    )
