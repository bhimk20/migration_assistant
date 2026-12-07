"""Azure compute handler tests against recorded fixtures. No network."""

import json
from pathlib import Path

import pytest

from app.estimator.models.spec import (
    ArchitectureSpec,
    ContainerComponent,
    ServerlessComponent,
    WebComponent,
)
from app.estimator.providers.azure.compute import HANDLERS
from app.estimator.providers.azure.provider import AzureContext
from tests.estimator.fake_azure import FixtureClient

SIZES = json.loads(
    (Path(__file__).resolve().parents[2] / "app" / "estimator" / "catalog" / "azure_sizes.json").read_text()
)


def _ctx(environment: str = "prod", client=None) -> AzureContext:
    spec = ArchitectureSpec(
        name="test",
        region="us-east",
        environment=environment,
        components=[{"id": "x", "type": "api", "vcpu": 1, "ram_gb": 1}],
    )
    return AzureContext(client or FixtureClient(), "eastus", spec, SIZES)


def _container(vcpu: float = 4, ram_gb: float = 16, **kwargs) -> ContainerComponent:
    return ContainerComponent(id="aks", type="container", vcpu=vcpu, ram_gb=ram_gb, **kwargs)


def _web(vcpu: float = 2, ram_gb: float = 8, **kwargs) -> WebComponent:
    return WebComponent(id="web", type="web", vcpu=vcpu, ram_gb=ram_gb, **kwargs)


def test_handlers_cover_compute_types():
    assert set(HANDLERS) == {"web", "api", "container", "serverless"}


def test_vm_linux_payg_hourly_price():
    pricing = HANDLERS["container"](_container(), _ctx())
    item = pricing.items[0]
    assert item.sku == "Standard_D4s_v5"
    assert item.meter == "D4s v5"
    assert item.unit_price == pytest.approx(0.192)
    assert item.quantity == 730
    assert item.hourly_compute is True
    assert item.monthly_cost == pytest.approx(0.192 * 730)
    assert pricing.unpriced is False


def test_windows_and_devtest_rows_never_chosen():
    # D2s_v5: Linux PAYG 0.096. Windows PAYG 0.188 and Windows DevTest 0.096 share the
    # meterName "D2s v5", so including either one makes the row set ambiguous.
    pricing = HANDLERS["container"](_container(vcpu=2, ram_gb=8), _ctx())
    item = pricing.items[0]
    assert item.sku == "Standard_D2s_v5"
    assert item.meter == "D2s v5"
    assert item.unit_price == pytest.approx(0.096)
    # D4s_v5: Windows PAYG 0.376 must not leak into the price.
    item = HANDLERS["container"](_container(), _ctx()).items[0]
    assert item.meter == "D4s v5"
    assert item.unit_price == pytest.approx(0.192)


def test_reservation_and_spot_commitments():
    item = HANDLERS["container"](_container(), _ctx()).items[0]
    prices = item.commitment_unit_prices
    assert prices["reserved_1y"] == pytest.approx(1038 / 8760)
    assert prices["reserved_3y"] == pytest.approx(1993 / (8760 * 3))
    # Linux Spot. The Windows Spot row (0.079374) and DevTest Windows Spot must not be used.
    assert prices["spot"] == pytest.approx(0.040531)
    assert prices["savings_plan_1y"] == pytest.approx(0.1316736)
    assert prices["savings_plan_3y"] == pytest.approx(0.0883584)


def test_burstable_excluded_in_prod_only():
    prod = HANDLERS["container"](_container(vcpu=2, ram_gb=4), _ctx("prod")).items[0]
    assert prod.sku == "Standard_D2s_v5"
    assert prod.unit_price == pytest.approx(0.096)

    dev = HANDLERS["container"](_container(vcpu=2, ram_gb=4), _ctx("dev")).items[0]
    assert dev.sku == "Standard_B2s"
    assert dev.unit_price == pytest.approx(0.0416)


def test_container_assumptions_present():
    pricing = HANDLERS["container"](_container(), _ctx())
    assert any("Free tier" in a for a in pricing.assumptions)
    assert any("OS disks" in a for a in pricing.assumptions)


def test_ha_raises_instances_with_assumption():
    client = FixtureClient()
    pricing = HANDLERS["web"](_web(ha=True, instances=1), _ctx(client=client))
    item = pricing.items[0]
    assert any("raised from 1 to 2" in a for a in pricing.assumptions)
    assert item.quantity == 2 * 730
    assert item.unit_price == pytest.approx(0.155)
    assert item.monthly_cost == pytest.approx(0.155 * 1460)


def test_ha_without_raise_has_no_assumption():
    pricing = HANDLERS["web"](_web(ha=True, instances=3), _ctx())
    assert pricing.assumptions == []
    assert pricing.items[0].quantity == 3 * 730


def test_app_service_uses_space_in_sku_name():
    client = FixtureClient()
    pricing = HANDLERS["web"](_web(), _ctx(client=client))
    item = pricing.items[0]
    assert pricing.service == "Azure App Service"
    assert item.sku == "P1 v3"
    assert item.unit_price == pytest.approx(0.155)  # Linux, not the 0.315 Windows row
    assert any("skuName eq 'P1 v3'" in q for q in client.queries)
    assert not any("skuName eq 'P1v3'" in q for q in client.queries)


def test_app_service_spot_warning():
    pricing = HANDLERS["web"](_web(interruptible=True), _ctx())
    assert any("Spot is not available on App Service" in w for w in pricing.warnings)


def test_app_service_too_small_falls_back_to_vm_with_warning():
    pricing = HANDLERS["web"](_web(vcpu=8, ram_gb=64), _ctx())
    assert pricing.service == "Virtual Machines"
    assert any("App Service" in w for w in pricing.warnings)


def test_unpriced_plan_stays_unpriced():
    # P2 v3 and P3 v3 have no rows in the fixtures. They must not get a made-up price.
    pricing = HANDLERS["web"](_web(vcpu=4, ram_gb=16), _ctx())
    item = pricing.items[0]
    assert item.unit_price is None
    assert item.meter == "not found"
    assert pricing.unpriced is True
    assert pricing.monthly_cost == 0


@pytest.mark.parametrize(
    ("requests", "executions_cost", "duration_cost"),
    [
        # 1M executions and 1M GB-s: inside the free grant for executions, and
        # 1M - 400k GB-s above the grant for duration.
        (1_000_000, 0.0, 9.6),
        # 1.5M executions: 50k units above the 100k-unit grant at 0.000002 each.
        (1_500_000, 0.1, 17.6),
    ],
)
def test_functions_free_tier(requests, executions_cost, duration_cost):
    component = ServerlessComponent(
        id="fn",
        type="serverless",
        requests_per_month=requests,
        avg_duration_ms=1000,
        memory_mb=1024,
    )
    pricing = HANDLERS["serverless"](component, _ctx())
    executions, duration = pricing.items
    assert executions.meter == "Standard Total Executions"
    assert executions.unit == "10"
    assert executions.quantity == requests / 10
    assert executions.monthly_cost == pytest.approx(executions_cost)
    assert duration.meter == "Standard Execution Time"
    assert duration.unit == "1 GB Second"
    assert duration.quantity == pytest.approx(requests * 1.0 * 1.0)
    assert duration.monthly_cost == pytest.approx(duration_cost)
    assert any("free grant" in a for a in pricing.assumptions)


def test_functions_selects_only_consumption_standard_meters():
    component = ServerlessComponent(
        id="fn", type="serverless", requests_per_month=1000, avg_duration_ms=100, memory_mb=512
    )
    pricing = HANDLERS["serverless"](component, _ctx())
    assert all(item.unit_price is not None for item in pricing.items)
    assert pricing.unpriced is False
