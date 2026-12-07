"""Azure compute handlers: web, api, container, serverless.

Handler signature: handler(component, ctx: AzureContext) -> ComponentPricing.
All row selection and price math goes through app.estimator.providers.azure.common.
See docs/azure_meters.md for meter names and gotchas.
"""

from app.estimator.engine.sizing import candidates
from app.estimator.models.result import ComponentPricing, PriceComponent
from app.estimator.providers.azure.common import is_consumption, odata, price_item
from app.estimator.providers.azure.provider import AzureContext

APP_SERVICE_PRODUCT = "Azure App Service Premium v3 Plan - Linux"
# Catalog size name -> App Service skuName. The API uses "P1 v3" (with a space).
APP_SERVICE_SKUS = {"P0v3": "P0v3", "P1v3": "P1 v3", "P2v3": "P2 v3", "P3v3": "P3 v3"}
MAX_PRICED_CANDIDATES = 3
HA_MIN_INSTANCES = 2
SPOT_NOT_ON_APP_SERVICE = "Spot is not available on App Service; interruptible is not priced."
EXECUTIONS_METER = "Standard Total Executions"
EXECUTION_TIME_METER = "Standard Execution Time"


def _pricing(component, service, sku, items, assumptions, warnings) -> ComponentPricing:
    return ComponentPricing(
        component_id=component.id,
        component_type=component.type,
        service=service,
        sku=sku,
        items=items,
        assumptions=assumptions,
        warnings=warnings,
    )


def _instances(component, assumptions: list[str]) -> int:
    if component.ha and component.instances < HA_MIN_INSTANCES:
        assumptions.append(
            f"HA requires at least {HA_MIN_INSTANCES} instances; "
            f"raised from {component.instances} to {HA_MIN_INSTANCES}."
        )
        return HA_MIN_INSTANCES
    return component.instances


def _cheapest(lines: list[PriceComponent]) -> PriceComponent:
    """Cheapest priced line. If none is priced, the first line is returned still unpriced."""
    priced = [line for line in lines if line.unit_price is not None]
    return min(priced, key=lambda line: line.monthly_cost) if priced else lines[0]


def _vm_compute(component, ctx: AzureContext, instances: int, warnings: list[str]):
    """Cheapest priced VM size among the first candidates. None when no size fits."""
    sizes = ctx.sizes["vm"]
    if ctx.spec.environment == "prod":
        sizes = [s for s in sizes if s.get("family") != "burstable"]
    fits = candidates(sizes, vcpu=component.vcpu, ram_gb=component.ram_gb)
    fits = fits[:MAX_PRICED_CANDIDATES]
    if not fits:
        warnings.append(
            f"No VM size has {component.vcpu} vCPU and {component.ram_gb} GB RAM per instance."
        )
        return None
    lines = []
    for size in fits:
        result = ctx.client.query(
            odata(serviceName="Virtual Machines", armRegionName=ctx.region, armSkuName=size["sku"])
        )
        lines.append(
            price_item(
                result,
                name=f"Compute {size['sku']}",
                sku=size["sku"],
                quantity=instances * component.hours_per_month,
                unit="1 Hour",
                hourly_compute=True,
                with_commitments=True,
            )
        )
    return _cheapest(lines)


def _app_service_compute(component, ctx: AzureContext, instances: int):
    """Cheapest priced App Service plan among the first candidates. None when no plan fits."""
    fits = candidates(ctx.sizes["app_service"], vcpu=component.vcpu, ram_gb=component.ram_gb)
    fits = fits[:MAX_PRICED_CANDIDATES]
    if not fits:
        return None
    lines = []
    for size in fits:
        plan = APP_SERVICE_SKUS[size["sku"]]
        result = ctx.client.query(
            odata(
                serviceName="Azure App Service",
                armRegionName=ctx.region,
                productName=APP_SERVICE_PRODUCT,
                skuName=plan,
            )
        )
        lines.append(
            price_item(
                result,
                name=f"App Service plan {plan}",
                sku=plan,
                quantity=instances * component.hours_per_month,
                unit="1 Hour",
                # Not stoppable for savings: a plan keeps billing when its apps are stopped.
                hourly_compute=False,
                with_commitments=True,
            )
        )
    return _cheapest(lines)


def _web_or_api(component, ctx: AzureContext) -> ComponentPricing:
    assumptions: list[str] = []
    warnings: list[str] = []
    instances = _instances(component, assumptions)
    if component.hosting == "app_service":
        if component.interruptible:
            warnings.append(SPOT_NOT_ON_APP_SERVICE)
        item = _app_service_compute(component, ctx, instances)
        if item is not None:
            return _pricing(component, "Azure App Service", item.sku, [item], assumptions, warnings)
        warnings.append("No App Service plan is large enough; priced on Virtual Machines instead.")
    item = _vm_compute(component, ctx, instances, warnings)
    items = [item] if item is not None else []
    sku = item.sku if item is not None else ""
    return _pricing(component, "Virtual Machines", sku, items, assumptions, warnings)


def _container(component, ctx: AzureContext) -> ComponentPricing:
    assumptions = [
        "AKS Free tier control plane (no control plane charge).",
        "Node OS disks not included.",
    ]
    warnings: list[str] = []
    instances = _instances(component, assumptions)
    item = _vm_compute(component, ctx, instances, warnings)
    items = [item] if item is not None else []
    sku = item.sku if item is not None else ""
    return _pricing(component, "Virtual Machines", sku, items, assumptions, warnings)


def _meter_rows(meter: str):
    return lambda row: is_consumption(row) and row.get("meterName") == meter


def _serverless(component, ctx: AzureContext) -> ComponentPricing:
    assumptions = [
        (
            "Functions free grant is per subscription; this component is priced as if it "
            "has the grant applied (tiers applied by price_item)."
        )
    ]
    result = ctx.client.query(
        odata(serviceName="Functions", armRegionName=ctx.region, productName="Functions", skuName="Standard")
    )
    executions = price_item(
        result,
        name="Total executions",
        sku="Standard",
        quantity=component.requests_per_month / 10,
        unit="10",
        select=_meter_rows(EXECUTIONS_METER),
    )
    gb_seconds = (
        component.requests_per_month
        * component.avg_duration_ms / 1000
        * component.memory_mb / 1024
    )
    duration = price_item(
        result,
        name="Execution time",
        sku="Standard",
        quantity=gb_seconds,
        unit="1 GB Second",
        select=_meter_rows(EXECUTION_TIME_METER),
    )
    return _pricing(component, "Functions", "Standard", [executions, duration], assumptions, [])


HANDLERS = {
    "web": _web_or_api,
    "api": _web_or_api,
    "container": _container,
    "serverless": _serverless,
}
