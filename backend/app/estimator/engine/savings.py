"""Savings options: commitments, spot, rightsizing and dev schedule.

Every option is an alternative to the list-price recommendation. Options are
not additive. Components with any unpriced item never produce savings.
"""

from typing import Any

from app.estimator.models.result import ComponentPricing, SavingsOption
from app.estimator.models.spec import ArchitectureSpec
from app.estimator.providers.base import PriceProvider, PriceUnavailable

FULL_MONTH_HOURS = 730
DEV_SCHEDULE_HOURS = 260
RIGHTSIZE_CPU_THRESHOLD = 40.0
PROD_COMMITMENTS = ("reserved_1y", "reserved_3y", "savings_plan_1y", "savings_plan_3y")
COMMITMENT_ORDER = (*PROD_COMMITMENTS, "spot")


def compute_savings(
    spec: ArchitectureSpec,
    priced: list[tuple[Any, ComponentPricing]],
    provider: PriceProvider,
) -> list[SavingsOption]:
    """priced pairs each sized component spec with its pricing. Egress is excluded."""
    options: list[SavingsOption] = []
    for component, pricing in priced:
        if pricing.unpriced:
            continue
        options.extend(_commitment_options(spec, component, pricing))
        option = _rightsize_option(spec, component, pricing, provider)
        if option is not None:
            options.append(option)
        option = _dev_schedule_option(spec, component, pricing)
        if option is not None:
            options.append(option)
    return options


def _hours(component: Any) -> float:
    return float(getattr(component, "hours_per_month", FULL_MONTH_HOURS))


def _commitment_options(
    spec: ArchitectureSpec, component: Any, pricing: ComponentPricing
) -> list[SavingsOption]:
    allowed: set[str] = set()
    if spec.environment == "prod" and _hours(component) == FULL_MONTH_HOURS:
        allowed.update(PROD_COMMITMENTS)
    if getattr(component, "interruptible", False):
        allowed.add("spot")

    current = pricing.monthly_cost
    options: list[SavingsOption] = []
    for kind in COMMITMENT_ORDER:
        if kind not in allowed:
            continue
        # Alternative prices are in the same unit as unit_price.
        saving = 0.0
        present = False
        for item in pricing.items:
            alt = item.commitment_unit_prices.get(kind)
            if alt is None:
                continue
            present = True
            saving += (item.unit_price - alt) * item.quantity
        saving = round(saving, 2)
        if not present or saving <= 0:
            continue
        options.append(
            SavingsOption(
                component_id=component.id,
                kind=kind,
                description=_commitment_description(kind),
                monthly_savings=saving,
                monthly_cost_after=round(current - saving, 2),
            )
        )
    return options


def _commitment_description(kind: str) -> str:
    if kind == "spot":
        return (
            "Spot (interruptible) pricing. Only valid if the workload tolerates "
            "eviction with no loss of work."
        )
    term = "1-year" if kind.endswith("1y") else "3-year"
    if kind.startswith("reserved"):
        return f"{term} reservation at the committed effective rate. Assumes steady use for the full term."
    return f"{term} savings plan at the committed effective rate. Assumes steady hourly spend for the full term."


def _rightsize_option(
    spec: ArchitectureSpec,
    component: Any,
    pricing: ComponentPricing,
    provider: PriceProvider,
) -> SavingsOption | None:
    cpu = getattr(component, "avg_cpu_percent", None)
    vcpu = getattr(component, "vcpu", None)
    if cpu is None or cpu >= RIGHTSIZE_CPU_THRESHOLD or vcpu is None or vcpu <= 1:
        return None

    smaller = component.model_copy(
        update={"vcpu": vcpu / 2, "ram_gb": component.ram_gb / 2}
    )
    try:
        resized = provider.price_component(smaller, spec)
    except PriceUnavailable:
        return None
    if resized.unpriced:
        return None

    current = pricing.monthly_cost
    saving = round(current - resized.monthly_cost, 2)
    if saving <= 0:
        return None
    return SavingsOption(
        component_id=component.id,
        kind="rightsize",
        description=(
            f"Halve vCPU and RAM (average CPU {cpu:g}%, below "
            f"{RIGHTSIZE_CPU_THRESHOLD:g}%). Memory use must be verified before resizing."
        ),
        monthly_savings=saving,
        monthly_cost_after=round(current - saving, 2),
    )


def _dev_schedule_option(
    spec: ArchitectureSpec, component: Any, pricing: ComponentPricing
) -> SavingsOption | None:
    if spec.environment != "dev":
        return None
    hours = _hours(component)
    if hours <= DEV_SCHEDULE_HOURS:
        return None

    saving = 0.0
    for item in pricing.items:
        if not item.hourly_compute:
            continue
        # quantity is instance-hours, so scaling it scales the run time.
        new_quantity = item.quantity * DEV_SCHEDULE_HOURS / hours
        saving += item.unit_price * (item.quantity - new_quantity)
    saving = round(saving, 2)
    if saving <= 0:
        return None

    current = pricing.monthly_cost
    return SavingsOption(
        component_id=component.id,
        kind="dev_schedule",
        description=(
            f"Stop outside working hours: estimated {DEV_SCHEDULE_HOURS} running hours "
            f"per month instead of {hours:g}. Assumes the service can really be stopped; "
            "this is not true for every PaaS plan."
        ),
        monthly_savings=saving,
        monthly_cost_after=round(current - saving, 2),
    )
