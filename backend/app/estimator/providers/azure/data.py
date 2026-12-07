"""Azure handlers for databases, cache, messaging, storage, CDN, load balancing and egress.

Handler signature: handler(component, ctx: AzureContext) -> ComponentPricing.
The "egress" handler receives component=None. Every price comes from ctx.client via
azure_common; nothing is hardcoded except the Managed Redis size table below.
Meter names and unconfirmed points are documented in docs/azure_meters.md.
"""

import math
from collections.abc import Callable

from app.estimator.engine.sizing import candidates
from app.estimator.models.result import ComponentPricing, PriceComponent
from app.estimator.providers.azure.common import HOURS_PER_YEAR, is_consumption, odata, price_item
from app.estimator.providers.azure.provider import AzureContext
from app.estimator.providers.base import QueryResult

HOURS_PER_MONTH = 730
SECONDS_PER_MONTH = HOURS_PER_MONTH * 3600
SIZE_PROBE = 3  # price this many catalog candidates and keep the cheapest

# Cosmos DB provisioned throughput sizing.
RU_READ_COST = 1
RU_WRITE_COST = 5
RU_PEAK_FACTOR = 3
RU_STEP = 100
RU_MIN = 400

# Azure Managed Redis Balanced instance sizes (GB per instance).
# UNVERIFIED: not checked against Microsoft docs or the pricing calculator.
REDIS_BALANCED_GB = {
    "B0": 0.5,
    "B1": 1,
    "B3": 3,
    "B5": 6,
    "B10": 12,
    "B20": 24,
    "B50": 60,
    "B100": 120,
}

# Blob read-operation meters are not named consistently across tiers and redundancy
# (docs/azure_meters.md section 9), so each supported SKU maps to its exact meter.
BLOB_REDUNDANCY = {"local": "LRS", "zone": "ZRS", "geo": "GRS"}
BLOB_READ_METER = {
    "Hot LRS": "Hot Read Operations",
    "Hot ZRS": "Hot ZRS Read Operations",
    "Hot GRS": "Hot Read Operations",
    "Cool LRS": "Cool Read Operations",
    "Cool ZRS": "Cool ZRS Read Operations",
    "Cool GRS": "Cool Read Operations",
    "Archive LRS": "Archive Read Operations",
    "Archive GRS": "Archive Read Operations",
}

PG_SERVICE = "Azure Database for PostgreSQL"
PG_COMPUTE = "Azure Database for PostgreSQL Flexible Server General Purpose Ddsv5 Series Compute"
PG_STORAGE = "Azure Database for PostgreSQL Flex Server Storage"
SQL_SERVICE = "SQL Database"
SQL_COMPUTE = "SQL Database Single/Elastic Pool General Purpose - Compute Gen5"
SQL_STORAGE = "SQL Database Single/Elastic Pool General Purpose - Storage"
FD_SERVICE = "Azure Front Door Service"
FD_PRODUCT = "Azure Front Door"

TIER_NOTE = (
    "Tier boundaries are inferred from API tierMinimumUnits values, not from published "
    "docs [unconfirmed] (docs/azure_meters.md, General gotchas)."
)
RESERVATION_NOTE = (
    "Reserved prices are total-term prices converted to hourly rates (divided by 8760 h per "
    "year per term year). Not checked against Microsoft docs [unconfirmed]."
)
VCORE_RESERVATION_TERMS = {"1 Year": ("reserved_1y", 1), "3 Years": ("reserved_3y", 3)}


def _query(ctx: AzureContext, **fields: str) -> QueryResult:
    return ctx.client.query(odata(**fields))


def _meter(name: str) -> Callable[[dict], bool]:
    """Select consumption rows with exactly this meterName."""
    return lambda row: row.get("meterName") == name and is_consumption(row)


def _result(component, service: str, sku: str, items, assumptions, warnings) -> ComponentPricing:
    return ComponentPricing(
        component_id=component.id,
        component_type=component.type,
        service=service,
        sku=sku,
        items=items,
        assumptions=assumptions,
        warnings=warnings,
    )


# --- sql_db -----------------------------------------------------------------


def _vcore_compute(ctx, *, service, product, vcpu, hours) -> PriceComponent:
    sku = f"{vcpu:g} vCore"
    return price_item(
        _query(
            ctx, serviceName=service, armRegionName=ctx.region, productName=product, skuName=sku
        ),
        name="compute",
        sku=sku,
        quantity=hours,
        unit="1 Hour",
        select=_meter("vCore"),
        hourly_compute=True,
        with_commitments=True,
    )


def _add_vcore_reservations(ctx, compute: PriceComponent, *, service, product, vcores) -> None:
    """Add reserved_1y / reserved_3y to a priced compute item from per-vCore reservation rows.

    Reservation rows are sold per single vCore: skuName is exactly "vCore" and retailPrice is
    the total term price for ONE vCore. The hourly price for the whole SKU is
    retailPrice * vcores / (8760 * years), the same unit as compute.unit_price.
    Entries already on the item (savings plan) are never overwritten.
    """
    if compute.unit_price is None:
        return
    result = _query(
        ctx, serviceName=service, armRegionName=ctx.region, productName=product, skuName="vCore"
    )
    totals: dict[str, set[float]] = {}
    for row in result.items:
        if (
            row.get("type") != "Reservation"
            or row.get("skuName") != "vCore"
            or row.get("productName") != product
            or row.get("armRegionName") != ctx.region
            or row.get("reservationTerm") not in VCORE_RESERVATION_TERMS
        ):
            continue
        totals.setdefault(row["reservationTerm"], set()).add(row["retailPrice"])
    for term, (key, years) in VCORE_RESERVATION_TERMS.items():
        prices = totals.get(term, set())
        # Two different prices for one term is ambiguous: leave that entry out.
        if len(prices) != 1 or key in compute.commitment_unit_prices:
            continue
        (total,) = prices
        compute.commitment_unit_prices[key] = total * vcores / (HOURS_PER_YEAR * years)


def _scale_vcore_savings_plans(compute: PriceComponent, vcores: float) -> None:
    """SQL Database "<n> vCore" rows carry savings-plan rates for a single vCore.

    A rate at or below the per-vCore list price is treated as per-vCore and scaled.
    """
    if compute.unit_price is None:
        return
    for key, price in list(compute.commitment_unit_prices.items()):
        if key.startswith("savings_plan") and price <= compute.unit_price / vcores:
            compute.commitment_unit_prices[key] = price * vcores


def _cheapest_size(ctx, component, catalog_key, service, product, hours):
    """Price the first SIZE_PROBE catalog candidates; return (size, item) of the cheapest."""
    probes = candidates(ctx.sizes[catalog_key], vcpu=component.vcpu, ram_gb=component.ram_gb)
    priced = []
    for size in probes[:SIZE_PROBE]:
        item = _vcore_compute(ctx, service=service, product=product, vcpu=size["vcpu"], hours=hours)
        priced.append((size, item))
    usable = [pair for pair in priced if pair[1].unit_price is not None]
    if usable:
        return min(usable, key=lambda pair: pair[1].monthly_cost)
    return priced[0] if priced else None


def _postgres(component, ctx: AzureContext) -> ComponentPricing:
    mult = 2 if component.ha else 1
    hours = component.hours_per_month * mult
    assumptions = [
        (
            "Size: cheapest of the first 3 postgres_flexible catalog sizes with at least "
            "vcpu and ram_gb."
        ),
    ]
    warnings = []
    if component.ha:
        assumptions.append(
            "HA: zone-redundant HA modeled as a second server (compute hours and storage doubled)."
        )
    chosen = _cheapest_size(ctx, component, "postgres_flexible", PG_SERVICE, PG_COMPUTE, hours)
    if chosen is None:
        return _result(
            component,
            PG_SERVICE,
            "",
            [],
            assumptions,
            warnings
            + [
                (
                    f"No PostgreSQL Flexible Server size fits {component.vcpu:g} vCPU and "
                    f"{component.ram_gb:g} GB RAM."
                )
            ],
        )
    size, compute = chosen
    # HA doubles quantity, not the hourly rate, so the reserved rate is the same with or without HA.
    _add_vcore_reservations(
        ctx, compute, service=PG_SERVICE, product=PG_COMPUTE, vcores=size["vcpu"]
    )
    storage = price_item(
        _query(
            ctx,
            serviceName=PG_SERVICE,
            armRegionName=ctx.region,
            productName=PG_STORAGE,
            skuName="Storage",
        ),
        name="storage",
        sku="Storage",
        quantity=component.storage_gb * mult,
        unit="1 GB/Month",
        select=_meter("Storage Data Stored"),
    )
    return _result(component, PG_SERVICE, size["sku"], [compute, storage], assumptions, warnings)


def _sqlserver(component, ctx: AzureContext) -> ComponentPricing:
    hours = component.hours_per_month
    assumptions = [
        "Size: cheapest of the first 3 sql_vcore catalog sizes with at least vcpu and ram_gb.",
    ]
    warnings = [
        (
            "Compute price may exclude the SQL Server license: the API returns no license meter "
            "for SQL Database [unconfirmed] (docs/azure_meters.md, section 4). Confirm before "
            "treating the vCore price as license-included."
        ),
    ]
    chosen = _cheapest_size(ctx, component, "sql_vcore", SQL_SERVICE, SQL_COMPUTE, hours)
    if chosen is None:
        return _result(
            component,
            SQL_SERVICE,
            "",
            [],
            assumptions,
            warnings
            + [f"No SQL vCore size fits {component.vcpu:g} vCPU and {component.ram_gb:g} GB RAM."],
        )
    size, compute = chosen
    _scale_vcore_savings_plans(compute, size["vcpu"])
    _add_vcore_reservations(
        ctx, compute, service=SQL_SERVICE, product=SQL_COMPUTE, vcores=size["vcpu"]
    )
    items = [compute]
    if component.ha:
        assumptions.append(
            "HA: zone-redundant HA adds the Zone Redundancy vCore charge for the same vCore count "
            "and replaces the normal storage meter with the zone-redundant storage meter."
        )
        warnings.append(
            "Zone-redundancy interpretation is unconfirmed: the ZR vCore rate is 0.6x the base "
            "rate (lower than base, which is unexpected) and it is unclear whether it is a "
            "surcharge or a replacement price [unconfirmed] (docs/azure_meters.md, section 4)."
        )
        warnings.append(
            "No reserved price is applied to the Zone Redundancy vCore charge: reservation rows "
            "for it use skuName 'vCore ZR Zone Redundancy' and the charge itself is unconfirmed "
            "[unconfirmed] (docs/azure_meters.md, section 4)."
        )
        zr_sku = f"{size['vcpu']:g} vCore Zone Redundancy"
        items.append(
            price_item(
                _query(
                    ctx,
                    serviceName=SQL_SERVICE,
                    armRegionName=ctx.region,
                    productName=SQL_COMPUTE,
                    skuName=zr_sku,
                ),
                name="zone redundancy compute",
                sku=zr_sku,
                quantity=hours,
                unit="1 Hour",
                select=_meter("Zone Redundancy vCore"),
                hourly_compute=True,
            )
        )
        storage_sku = "General Purpose Zone Redundancy"
        storage_meter = "General Purpose Zone Redundancy Data Stored"
    else:
        storage_sku = "General Purpose"
        storage_meter = "General Purpose Data Stored"
    items.append(
        price_item(
            _query(
                ctx,
                serviceName=SQL_SERVICE,
                armRegionName=ctx.region,
                productName=SQL_STORAGE,
                skuName=storage_sku,
            ),
            name="storage",
            sku=storage_sku,
            quantity=component.storage_gb,
            unit="1 GB/Month",
            select=_meter(storage_meter),
        )
    )
    return _result(component, SQL_SERVICE, size["sku"], items, assumptions, warnings)


def sql_db(component, ctx: AzureContext) -> ComponentPricing:
    if component.engine == "postgresql":
        return _postgres(component, ctx)
    return _sqlserver(component, ctx)


# --- nosql_db ---------------------------------------------------------------


def nosql_db(component, ctx: AzureContext) -> ComponentPricing:
    ops_units = (
        component.read_ops_per_month * RU_READ_COST + component.write_ops_per_month * RU_WRITE_COST
    )
    raw_ru = ops_units / SECONDS_PER_MONTH * RU_PEAK_FACTOR
    ru = max(RU_MIN, math.ceil(raw_ru / RU_STEP) * RU_STEP)
    query = _query(
        ctx,
        serviceName="Azure Cosmos DB",
        armRegionName=ctx.region,
        productName="Azure Cosmos DB",
        skuName="RUs",
    )
    items = [
        price_item(
            query,
            name="provisioned throughput",
            sku="RUs",
            quantity=ru / 100 * HOURS_PER_MONTH,
            unit="1/Hour",
            select=_meter("100 RU/s"),
        ),
        price_item(
            query,
            name="data stored",
            sku="RUs",
            quantity=component.storage_gb,
            unit="1 GB/Month",
            select=_meter("Data Stored"),
        ),
    ]
    assumptions = [
        (
            f"RU/s = ({component.read_ops_per_month} reads x 1 + {component.write_ops_per_month} "
            f"writes x 5) / (730 h x 3600 s) x 3 peak factor = {raw_ru:.2f}, rounded up to the next "
            f"100 with a minimum of 400: {ru} RU/s."
        ),
        (
            "Provisioned (manual) throughput in a single write region (skuName RUs). Quantity for "
            "the 100 RU/s meter is RU/s / 100 x 730 hours."
        ),
    ]
    warnings = []
    if component.ha:
        warnings.append("ha is not priced: only single-region provisioned throughput is modeled.")
    return _result(component, "Azure Cosmos DB", f"{ru} RU/s", items, assumptions, warnings)


# --- cache ------------------------------------------------------------------


def cache(component, ctx: AzureContext) -> ComponentPricing:
    instances = 2 if component.ha else 1
    sku = next((name for name, gb in REDIS_BALANCED_GB.items() if gb >= component.memory_gb), None)
    assumptions = [
        "Azure Managed Redis Balanced, one '<sku> Cache Instance' per instance per hour.",
    ]
    warnings = [
        "Balanced size table (REDIS_BALANCED_GB) is unverified against Microsoft docs.",
        RESERVATION_NOTE,
    ]
    if component.ha:
        assumptions.append("HA: 2 instances.")
        warnings.append("HA as 2 instances is unconfirmed.")
    if sku is None:
        return _result(
            component,
            "Azure Managed Redis - Balanced",
            "",
            [],
            assumptions,
            warnings + [f"No Balanced size holds {component.memory_gb:g} GB."],
        )
    item = price_item(
        _query(
            ctx,
            serviceName="Redis Cache",
            armRegionName=ctx.region,
            productName="Azure Managed Redis - Balanced",
            skuName=sku,
        ),
        name="cache instance",
        sku=sku,
        quantity=instances * component.hours_per_month,
        unit="1 Hour",
        select=_meter(f"{sku} Cache Instance"),
        hourly_compute=True,
        with_commitments=True,
    )
    return _result(component, "Azure Managed Redis - Balanced", sku, [item], assumptions, warnings)


# --- queue ------------------------------------------------------------------


def queue(component, ctx: AzureContext) -> ComponentPricing:
    base = {
        "serviceName": "Service Bus",
        "armRegionName": ctx.region,
        "productName": "Service Bus",
        "skuName": "Standard",
    }
    base_item = price_item(
        _query(ctx, **base, meterName="Standard Base Unit"),
        name="base unit",
        sku="Standard",
        quantity=1,
        unit="1/Month",
        select=lambda row: (
            row.get("meterName") == "Standard Base Unit"
            and row.get("unitOfMeasure") == "1/Month"
            and is_consumption(row)
        ),
    )
    ops_item = price_item(
        _query(ctx, **base, meterName="Standard Messaging Operations"),
        name="messaging operations",
        sku="Standard",
        quantity=component.operations_per_month / 1_000_000,
        unit="1M operations",
        select=_meter("Standard Messaging Operations"),
    )
    assumptions = [
        "Standard tier. Base unit billed once per month (1/Month row; equals the 1/Hour row).",
    ]
    warnings = [
        TIER_NOTE,
        "First 13M messaging operations free is inferred from tier values, not docs [unconfirmed].",
    ]
    return _result(
        component, "Service Bus", "Standard", [base_item, ops_item], assumptions, warnings
    )


# --- object_storage ---------------------------------------------------------


def object_storage(component, ctx: AzureContext) -> ComponentPricing:
    tier = component.tier.capitalize()
    sku = f"{tier} {BLOB_REDUNDANCY[component.redundancy]}"
    assumptions = [
        (
            "General Block Blob v2 (non-hierarchical-namespace) pricing; data stored is tiered "
            "by volume, operations are per 10K."
        ),
    ]
    warnings = [
        "Cool, cold and archive retrieval fees and early deletion fees are not included.",
        TIER_NOTE,
    ]
    base = {
        "serviceName": "Storage",
        "armRegionName": ctx.region,
        "productName": "General Block Blob v2",
        "skuName": sku,
    }
    if sku == "Archive ZRS":
        unpriced = PriceComponent(
            name="data stored",
            sku=sku,
            meter="not offered",
            unit="1 GB/Month",
            quantity=component.storage_gb,
        )
        return _result(
            component,
            "Storage",
            sku,
            [unpriced],
            assumptions,
            warnings + ["Archive ZRS is not offered by Azure, so this line is unpriced."],
        )

    items = [
        price_item(
            _query(ctx, **base),
            name="data stored",
            sku=sku,
            quantity=component.storage_gb,
            unit="1 GB/Month",
            select=_meter(f"{sku} Data Stored"),
        )
    ]
    if component.write_ops_per_month > 0:
        items.append(
            price_item(
                _query(ctx, **base),
                name="write operations",
                sku=sku,
                quantity=component.write_ops_per_month / 10_000,
                unit="10K",
                select=_meter(f"{sku} Write Operations"),
            )
        )
    if component.read_ops_per_month > 0:
        items.append(
            price_item(
                _query(ctx, **base),
                name="read operations",
                sku=sku,
                quantity=component.read_ops_per_month / 10_000,
                unit="10K",
                select=_meter(BLOB_READ_METER[sku]),
            )
        )
    return _result(component, "Storage", sku, items, assumptions, warnings)


# --- cdn --------------------------------------------------------------------


def cdn(component, ctx: AzureContext) -> ComponentPricing:
    base = {
        "serviceName": FD_SERVICE,
        "armRegionName": "Zone 1",
        "productName": FD_PRODUCT,
        "skuName": "Standard",
    }
    items = [
        price_item(
            _query(ctx, **base, meterName="Standard Base Fees"),
            name="base fee",
            sku="Standard",
            quantity=1,
            unit="1/Month",
            select=_meter("Standard Base Fees"),
        ),
        price_item(
            _query(ctx, **base, meterName="Standard Requests"),
            name="requests",
            sku="Standard",
            quantity=component.requests_per_month / 10_000,
            unit="10K",
            select=_meter("Standard Requests"),
        ),
        price_item(
            _query(ctx, **base, meterName="Standard Data Transfer Out"),
            name="data transfer out",
            sku="Standard",
            quantity=component.data_transfer_gb,
            unit="1 GB",
            select=_meter("Standard Data Transfer Out"),
        ),
    ]
    assumptions = [
        "Front Door Standard. Data transfer in is not priced.",
    ]
    warnings = [
        (
            f"Billing zone mapping is unconfirmed: all regions are priced with 'Zone 1', and "
            f"region {ctx.region} may belong to a different zone (especially ap- regions) [unconfirmed]."
        ),
        (
            "Standard prices are read from productName 'Azure Front Door'; the 'Azure Front Door "
            "Service' product carries different Standard rates, and which set applies is unconfirmed."
        ),
        (
            "The data transfer out step at 150000 GB is a large drop from the 50000 GB step and is "
            "unconfirmed [unconfirmed]."
        ),
        TIER_NOTE,
    ]
    return _result(component, FD_SERVICE, "Standard", items, assumptions, warnings)


# --- load_balancer ----------------------------------------------------------


def load_balancer(component, ctx: AzureContext) -> ComponentPricing:
    if component.layer == 4:
        lb = {
            "serviceName": "Load Balancer",
            "armRegionName": "Global",
            "productName": "Load Balancer",
            "skuName": "Standard",
        }
        items = [
            price_item(
                _query(ctx, **lb, meterName="Standard Included LB Rules and Outbound Rules"),
                name="included rules",
                sku="Standard",
                quantity=HOURS_PER_MONTH,
                unit="1 Hour",
                select=_meter("Standard Included LB Rules and Outbound Rules"),
            ),
            price_item(
                _query(ctx, **lb, meterName="Standard Data Processed"),
                name="data processed",
                sku="Standard",
                quantity=component.data_processed_gb,
                unit="1 GB",
                select=_meter("Standard Data Processed"),
            ),
        ]
        service, sku = "Load Balancer", "Standard"
        assumptions = [
            "Layer 4: one included rule set for 730 hours; overage rules are not priced.",
        ]
        warnings = [
            (
                "Rule-counting semantics (how many rules are included) are unconfirmed: the API "
                "does not state them [unconfirmed]."
            ),
            "Load Balancer meters use armRegionName Global regardless of the spec region.",
        ]
    else:
        gw = {
            "serviceName": "Application Gateway",
            "armRegionName": ctx.region,
            "productName": "Application Gateway Standard v2",
            "skuName": "Standard",
        }
        capacity_units = max(1, math.ceil(component.data_processed_gb / HOURS_PER_MONTH))
        items = [
            price_item(
                _query(ctx, **gw, meterName="Standard Fixed Cost"),
                name="fixed cost",
                sku="Standard",
                quantity=HOURS_PER_MONTH,
                unit="1/Hour",
                select=_meter("Standard Fixed Cost"),
            ),
            price_item(
                _query(ctx, **gw, meterName="Standard Capacity Units"),
                name="capacity units",
                sku="Standard",
                quantity=HOURS_PER_MONTH * capacity_units,
                unit="1/Hour",
                select=_meter("Standard Capacity Units"),
            ),
        ]
        service, sku = "Application Gateway Standard v2", "Standard"
        assumptions = [
            (
                f"Estimate: {capacity_units} capacity unit(s) for {component.data_processed_gb:g} GB "
                f"processed per month, at 1 CU per 730 GB per month (max with 1 CU). "
                f"Quantity = 730 h x {capacity_units} CU."
            ),
        ]
        warnings = [
            (
                "The real capacity unit count is an input the API does not provide; the estimate "
                "above may differ from billed units."
            ),
            (
                "Docs note that billing uses the greater of the CU counts; this is not modeled "
                "[unconfirmed]."
            ),
        ]
    return _result(component, service, sku, items, assumptions, warnings)


# --- egress -----------------------------------------------------------------


def egress(component, ctx: AzureContext) -> ComponentPricing:
    item = price_item(
        _query(
            ctx,
            serviceName="Bandwidth",
            armRegionName=ctx.region,
            productName="Rtn Preference: MGN",
            skuName="Standard",
            meterName="Standard Data Transfer Out",
        ),
        name="internet egress",
        sku="Standard",
        quantity=ctx.spec.monthly_egress_gb,
        unit="1 GB",
        select=_meter("Standard Data Transfer Out"),
    )
    return ComponentPricing(
        component_id="egress",
        component_type="egress",
        service="Bandwidth",
        sku="Standard",
        items=[item],
        assumptions=[
            "Routing preference: Microsoft global network routing (Rtn Preference: MGN).",
        ],
        warnings=[
            (
                "Default routing preference is unconfirmed. Internet routing has a different, "
                "cheaper tier table in the same serviceName [unconfirmed]."
            ),
            (
                "The MGN rows are API values, but matching them to Azure's usually published "
                "Microsoft-network egress table is from memory and not confirmed [unconfirmed]."
            ),
            "The first 100 GB free allowance is inferred from the 0-price row [unconfirmed].",
            TIER_NOTE,
        ],
    )


HANDLERS = {
    "sql_db": sql_db,
    "nosql_db": nosql_db,
    "cache": cache,
    "queue": queue,
    "object_storage": object_storage,
    "cdn": cdn,
    "load_balancer": load_balancer,
    "egress": egress,
}
