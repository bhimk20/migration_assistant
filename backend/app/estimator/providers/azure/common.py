"""Shared Azure row selection and price math. See docs/azure_meters.md.

A PriceUnavailable raised by the client propagates to the engine. A query that
succeeds but matches no row (or matches ambiguously) yields an unpriced item.
"""

from collections.abc import Callable

from app.estimator.models.result import PriceComponent
from app.estimator.providers.base import QueryResult

HOURS_PER_YEAR = 8760


def odata(**fields: str) -> str:
    """odata(serviceName="x", skuName="y") -> "serviceName eq 'x' and skuName eq 'y'"."""
    parts = []
    for key, value in fields.items():
        escaped = value.replace("'", "''")
        parts.append(f"{key} eq '{escaped}'")
    return " and ".join(parts)


def is_spot(row: dict) -> bool:
    return row.get("skuName", "").endswith(" Spot")


def is_linux_payg(row: dict) -> bool:
    """Standard pay-as-you-go row: no dev/test, reservation, Windows, Spot or Low Priority."""
    return (
        row.get("type") == "Consumption"
        and not row.get("productName", "").endswith(" Windows")
        and not is_spot(row)
        and not row.get("skuName", "").endswith(" Low Priority")
    )


def is_consumption(row: dict) -> bool:
    return row.get("type") == "Consumption"


def tiered_cost(rows: list[dict], quantity: float) -> float:
    """Each row's price applies to usage above its tierMinimumUnits, up to the next row."""
    tiers = {r.get("tierMinimumUnits", 0): r["retailPrice"] for r in rows}
    bounds = sorted(tiers)
    total = 0.0
    for index, low in enumerate(bounds):
        high = bounds[index + 1] if index + 1 < len(bounds) else float("inf")
        if quantity > low:
            total += (min(quantity, high) - low) * tiers[low]
    return total


def commitment_prices(all_rows: list[dict], payg: dict) -> dict[str, float]:
    """Effective hourly prices for an hourly compute row.

    all_rows: every row returned for the same size (PAYG, Spot, Reservation, ...).
    Reservation retailPrice is the total term price despite unitOfMeasure "1 Hour".
    """
    prices: dict[str, float] = {}
    for plan in payg.get("savingsPlan") or []:
        key = {"1 Year": "savings_plan_1y", "3 Years": "savings_plan_3y"}.get(plan.get("term"))
        if key:
            prices[key] = plan["retailPrice"]
    for row in all_rows:
        if row.get("productName") != payg.get("productName"):
            continue
        if row.get("armRegionName") != payg.get("armRegionName"):
            continue
        if row.get("type") == "Reservation" and row.get("skuName") == payg.get("skuName"):
            term = {"1 Year": ("reserved_1y", 1), "3 Years": ("reserved_3y", 3)}.get(
                row.get("reservationTerm")
            )
            if term:
                prices[term[0]] = row["retailPrice"] / (HOURS_PER_YEAR * term[1])
        elif row.get("type") == "Consumption" and row.get("skuName") == f"{payg.get('skuName')} Spot":
            prices["spot"] = row["retailPrice"]
    return prices


def price_item(
    result: QueryResult,
    *,
    name: str,
    sku: str,
    quantity: float,
    unit: str,
    select: Callable[[dict], bool] = is_linux_payg,
    hourly_compute: bool = False,
    with_commitments: bool = False,
) -> PriceComponent:
    """Build one billed line from query rows.

    quantity must be expressed in the meter's own unit (e.g. operations / 10000
    for a "10K" meter, executions / 10 for a "10" meter). Tiers are applied and
    unit_price is the blended price.
    """
    rows = [r for r in result.items if select(r)]
    meters = {(r.get("productName"), r.get("meterName"), r.get("armRegionName")) for r in rows}
    tier_prices = {(r.get("tierMinimumUnits", 0), r.get("retailPrice")) for r in rows}
    ambiguous = len(meters) > 1 or len({t for t, _ in tier_prices}) != len(tier_prices)
    base = {
        "name": name,
        "sku": sku,
        "unit": unit,
        "quantity": quantity,
        "hourly_compute": hourly_compute,
        "price_source": result.source,
        "fetched_at": result.fetched_at,
    }
    if not rows or ambiguous:
        return PriceComponent(meter="ambiguous" if rows else "not found", **base)

    if quantity > 0:
        unit_price = tiered_cost(rows, quantity) / quantity
    else:
        unit_price = min(rows, key=lambda r: r.get("tierMinimumUnits", 0))["retailPrice"]
    commitments = commitment_prices(result.items, rows[0]) if with_commitments else {}
    return PriceComponent(
        meter=rows[0]["meterName"],
        unit_price=unit_price,
        commitment_unit_prices=commitments,
        **base,
    )
