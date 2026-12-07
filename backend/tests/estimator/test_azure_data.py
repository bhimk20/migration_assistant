"""Tests for app.estimator.providers.azure.data handlers, priced against the recorded fixtures.

Expected numbers are worked out by hand from the fixture rates (see docs/azure_meters.md).
"""

import json
from pathlib import Path

import pytest

from app.estimator.models.spec import (
    ArchitectureSpec,
    CacheComponent,
    CdnComponent,
    LoadBalancerComponent,
    NoSqlDbComponent,
    ObjectStorageComponent,
    QueueComponent,
    SqlDbComponent,
)
from app.estimator.providers.azure.data import HANDLERS
from app.estimator.providers.azure.provider import AzureContext
from tests.estimator.fake_azure import FixtureClient

SIZES = json.loads(
    (Path(__file__).resolve().parents[2] / "app" / "estimator" / "catalog" / "azure_sizes.json").read_text()
)


def make_ctx(client=None, egress_gb=0):
    spec = ArchitectureSpec.model_validate(
        {
            "name": "test",
            "region": "us-east",
            "monthly_egress_gb": egress_gb,
            "components": [{"id": "q", "type": "queue", "operations_per_month": 0}],
        }
    )
    return AzureContext(client or FixtureClient(), "eastus", spec, SIZES)


def items_by_name(pricing):
    return {item.name: item for item in pricing.items}


def test_handlers_registered():
    assert set(HANDLERS) == {
        "sql_db",
        "nosql_db",
        "cache",
        "queue",
        "object_storage",
        "cdn",
        "load_balancer",
        "egress",
    }


# --- egress -----------------------------------------------------------------


def test_egress_1000_gb_uses_first_paid_tier():
    # MGN: first 100 GB free, then 0.087 up to 10335 GB. (1000 - 100) x 0.087 = 78.30
    pricing = HANDLERS["egress"](None, make_ctx(egress_gb=1000))
    item = pricing.items[0]
    assert pricing.component_id == "egress"
    assert pricing.component_type == "egress"
    assert item.meter == "Standard Data Transfer Out"
    assert item.quantity == 1000
    assert item.unit_price == pytest.approx(0.0783)
    assert pricing.monthly_cost == pytest.approx(78.3)
    assert pricing.unpriced is False
    assert any("global network routing" in a for a in pricing.assumptions)


def test_egress_20000_gb_crosses_second_tier():
    # 10235 GB at 0.087 + 9665 GB at 0.083 = 890.445 + 802.195
    pricing = HANDLERS["egress"](None, make_ctx(egress_gb=20000))
    assert pricing.monthly_cost == pytest.approx(1692.64)


def test_egress_missing_rows_are_unpriced_not_zero():
    client = FixtureClient()
    client.items = []
    pricing = HANDLERS["egress"](None, make_ctx(client=client, egress_gb=1000))
    assert pricing.unpriced is True
    assert pricing.items[0].unit_price is None
    assert pricing.items[0].monthly_cost is None


# --- sql_db (postgresql) ----------------------------------------------------


def test_postgres_ha_doubles_compute_and_storage():
    # 2 vCore Ddsv5 at 0.178/h x 1460 h = 259.88; storage 200 GB x 0.115 = 23.00
    component = SqlDbComponent(
        id="db", type="sql_db", engine="postgresql", vcpu=2, ram_gb=8, storage_gb=100, ha=True
    )
    pricing = HANDLERS["sql_db"](component, make_ctx())
    items = items_by_name(pricing)
    assert pricing.sku == "Standard_D2ds_v5"
    assert items["compute"].quantity == 1460
    assert items["compute"].hourly_compute is True
    assert items["compute"].unit_price == pytest.approx(0.178)
    assert items["compute"].commitment_unit_prices["savings_plan_1y"] == pytest.approx(0.1424)
    # Per-vCore reservation row: 468 for 1 year x 2 vCore / 8760 h
    assert items["compute"].commitment_unit_prices["reserved_1y"] == pytest.approx(468 * 2 / 8760)
    # 3-year row: 936 for 3 years x 2 vCore / (8760 h x 3)
    assert items["compute"].commitment_unit_prices["reserved_3y"] == pytest.approx(
        936 * 2 / (8760 * 3)
    )
    assert items["storage"].meter == "Storage Data Stored"
    assert items["storage"].quantity == 200
    assert pricing.monthly_cost == pytest.approx(282.88)
    assert any("second server" in a for a in pricing.assumptions)


def test_postgres_sizing_picks_cheapest_of_first_candidates():
    # vcpu 3 / ram 8 -> D4ds_v5, D8ds_v5, D16ds_v5. 4 vCore at 0.356/h is cheapest.
    component = SqlDbComponent(
        id="db", type="sql_db", engine="postgresql", vcpu=3, ram_gb=8, storage_gb=10
    )
    pricing = HANDLERS["sql_db"](component, make_ctx())
    assert pricing.sku == "Standard_D4ds_v5"
    assert items_by_name(pricing)["compute"].unit_price == pytest.approx(0.356)
    assert pricing.monthly_cost == pytest.approx(0.356 * 730 + 10 * 0.115, abs=0.01)


# --- sql_db (sqlserver) -----------------------------------------------------


def test_sqlserver_no_ha():
    # GP_Gen5_2 at 0.304434/h x 730 = 222.23682; storage 100 x 0.115 = 11.5
    component = SqlDbComponent(
        id="db", type="sql_db", engine="sqlserver", vcpu=2, ram_gb=8, storage_gb=100
    )
    pricing = HANDLERS["sql_db"](component, make_ctx())
    assert pricing.sku == "GP_Gen5_2"
    assert [i.meter for i in pricing.items] == ["vCore", "General Purpose Data Stored"]
    assert pricing.monthly_cost == pytest.approx(233.74)
    compute = items_by_name(pricing)["compute"]
    # Per-vCore reservation row: 867 for 1 year x 2 vCore / 8760 h
    assert compute.commitment_unit_prices["reserved_1y"] == pytest.approx(867 * 2 / 8760)
    assert compute.commitment_unit_prices["reserved_3y"] == pytest.approx(1800 * 2 / (8760 * 3))
    assert "savings_plan_1y" in compute.commitment_unit_prices


def test_sqlserver_unpriced_compute_gets_no_reservation():
    # Reservation rows exist but the compute consumption rows do not: nothing to attach to.
    client = FixtureClient()
    client.items = [
        r
        for r in client.items
        if r.get("productName") != "SQL Database Single/Elastic Pool General Purpose - Compute Gen5"
        or r.get("type") == "Reservation"
    ]
    component = SqlDbComponent(
        id="db", type="sql_db", engine="sqlserver", vcpu=2, ram_gb=8, storage_gb=100
    )
    pricing = HANDLERS["sql_db"](component, make_ctx(client=client))
    compute = items_by_name(pricing)["compute"]
    assert compute.unit_price is None
    assert "reserved_1y" not in compute.commitment_unit_prices


def test_sqlserver_ha_adds_zone_redundancy_and_warns():
    # base 222.23682 + ZR vCore 0.18266 x 730 = 133.3418 + ZR storage 100 x 0.23 = 23.00
    component = SqlDbComponent(
        id="db", type="sql_db", engine="sqlserver", vcpu=2, ram_gb=8, storage_gb=100, ha=True
    )
    pricing = HANDLERS["sql_db"](component, make_ctx())
    assert pricing.monthly_cost == pytest.approx(378.58)
    meters = [i.meter for i in pricing.items]
    assert "Zone Redundancy vCore" in meters
    assert "General Purpose Zone Redundancy Data Stored" in meters
    assert "General Purpose Data Stored" not in meters
    zr = next(i for i in pricing.items if i.meter == "Zone Redundancy vCore")
    assert zr.sku == "2 vCore Zone Redundancy"
    assert any("license" in w.lower() for w in pricing.warnings)
    assert any("zone-redundancy interpretation" in w.lower() for w in pricing.warnings)
    assert "reserved_1y" not in zr.commitment_unit_prices
    assert any("zone redundancy vcore charge" in w.lower() for w in pricing.warnings)


# --- nosql_db ----------------------------------------------------------------


def test_nosql_rounds_ru_up_to_next_100():
    # (600e6 x 1 + 55e6 x 5) / (730 x 3600) x 3 = 998.86 -> 1000 RU/s
    # 1000 RU/s -> 10 x 730 = 7300 units at 0.008 = 58.40; storage 100 x 0.25 = 25.00
    component = NoSqlDbComponent(
        id="n",
        type="nosql_db",
        storage_gb=100,
        read_ops_per_month=600_000_000,
        write_ops_per_month=55_000_000,
    )
    pricing = HANDLERS["nosql_db"](component, make_ctx())
    items = items_by_name(pricing)
    assert pricing.sku == "1000 RU/s"
    assert items["provisioned throughput"].meter == "100 RU/s"
    assert items["provisioned throughput"].quantity == 7300
    assert items["data stored"].meter == "Data Stored"
    assert pricing.monthly_cost == pytest.approx(83.4)


def test_nosql_minimum_400_ru():
    # No operations -> 400 RU/s -> 4 x 730 = 2920 units at 0.008 = 23.36; storage 10 x 0.25
    component = NoSqlDbComponent(
        id="n", type="nosql_db", storage_gb=10, read_ops_per_month=0, write_ops_per_month=0
    )
    pricing = HANDLERS["nosql_db"](component, make_ctx())
    assert items_by_name(pricing)["provisioned throughput"].quantity == 2920
    assert pricing.monthly_cost == pytest.approx(23.36 + 2.5)


# --- cache ------------------------------------------------------------------


def test_cache_picks_smallest_size_that_fits():
    # 5 GB -> B5 (6 GB). 0.156/h x 730 = 113.88
    component = CacheComponent(id="c", type="cache", memory_gb=5)
    pricing = HANDLERS["cache"](component, make_ctx())
    item = pricing.items[0]
    assert pricing.sku == "B5"
    assert item.meter == "B5 Cache Instance"
    assert item.unit_price == pytest.approx(0.156)
    assert pricing.monthly_cost == pytest.approx(113.88)
    assert item.commitment_unit_prices["reserved_1y"] == pytest.approx(888 / 8760)


def test_cache_ha_is_two_instances():
    component = CacheComponent(id="c", type="cache", memory_gb=5, ha=True)
    pricing = HANDLERS["cache"](component, make_ctx())
    assert pricing.items[0].quantity == 1460
    assert pricing.monthly_cost == pytest.approx(227.76)
    assert any("unconfirmed" in w for w in pricing.warnings)


def test_cache_no_size_is_unpriced():
    component = CacheComponent(id="c", type="cache", memory_gb=200)
    pricing = HANDLERS["cache"](component, make_ctx())
    assert pricing.unpriced is True
    assert any("200 GB" in w for w in pricing.warnings)


# --- queue ------------------------------------------------------------------


def test_queue_base_unit_and_tiered_operations():
    # Base unit 1/Month = 10.00. 20M ops: (20 - 13) x 0.8 = 5.60.
    component = QueueComponent(id="q", type="queue", operations_per_month=20_000_000)
    pricing = HANDLERS["queue"](component, make_ctx())
    items = items_by_name(pricing)
    assert items["base unit"].unit_price == pytest.approx(10.0)
    assert items["messaging operations"].quantity == 20
    assert items["messaging operations"].monthly_cost == pytest.approx(5.6)
    assert pricing.monthly_cost == pytest.approx(15.6)


def test_queue_operations_cross_second_tier():
    # 150M ops: (100 - 13) x 0.8 = 69.60 + (150 - 100) x 0.5 = 25.00
    component = QueueComponent(id="q", type="queue", operations_per_month=150_000_000)
    pricing = HANDLERS["queue"](component, make_ctx())
    assert items_by_name(pricing)["messaging operations"].monthly_cost == pytest.approx(94.6)


# --- object_storage ---------------------------------------------------------


def test_blob_data_tiers_above_51200_gb():
    # Hot LRS: 51200 x 0.0208 = 1064.96; 8800 x 0.019968 = 175.7184; total 1240.6784
    # Writes 1M / 10K = 100 x 0.05 = 5.00; reads 10M / 10K = 1000 x 0.004 = 4.00
    component = ObjectStorageComponent(
        id="o",
        type="object_storage",
        storage_gb=60000,
        tier="hot",
        redundancy="local",
        read_ops_per_month=10_000_000,
        write_ops_per_month=1_000_000,
    )
    pricing = HANDLERS["object_storage"](component, make_ctx())
    items = items_by_name(pricing)
    assert pricing.sku == "Hot LRS"
    assert items["data stored"].meter == "Hot LRS Data Stored"
    assert items["data stored"].monthly_cost == pytest.approx(1240.6784)
    assert items["write operations"].monthly_cost == pytest.approx(5.0)
    assert items["read operations"].meter == "Hot Read Operations"
    assert items["read operations"].monthly_cost == pytest.approx(4.0)
    assert any("retrieval" in w and "early deletion" in w for w in pricing.warnings)


def test_blob_no_ops_adds_no_operation_items():
    component = ObjectStorageComponent(
        id="o", type="object_storage", storage_gb=100, tier="cool", redundancy="geo"
    )
    pricing = HANDLERS["object_storage"](component, make_ctx())
    assert [i.name for i in pricing.items] == ["data stored"]
    assert pricing.items[0].meter == "Cool GRS Data Stored"
    assert pricing.items[0].unit_price == pytest.approx(0.0334)


BLOB_COMBOS = [
    ("hot", "local", "Hot LRS", "Hot Read Operations"),
    ("hot", "zone", "Hot ZRS", "Hot ZRS Read Operations"),
    ("hot", "geo", "Hot GRS", "Hot Read Operations"),
    ("cool", "local", "Cool LRS", "Cool Read Operations"),
    ("cool", "zone", "Cool ZRS", "Cool ZRS Read Operations"),
    ("cool", "geo", "Cool GRS", "Cool Read Operations"),
    ("archive", "local", "Archive LRS", "Archive Read Operations"),
    ("archive", "geo", "Archive GRS", "Archive Read Operations"),
]


@pytest.mark.parametrize("tier,redundancy,sku,read_meter", BLOB_COMBOS)
def test_blob_every_supported_sku_resolves_all_meters(tier, redundancy, sku, read_meter):
    component = ObjectStorageComponent(
        id="o",
        type="object_storage",
        storage_gb=100,
        tier=tier,
        redundancy=redundancy,
        read_ops_per_month=10_000,
        write_ops_per_month=10_000,
    )
    pricing = HANDLERS["object_storage"](component, make_ctx())
    items = items_by_name(pricing)
    assert pricing.sku == sku
    assert pricing.unpriced is False
    assert items["data stored"].meter == f"{sku} Data Stored"
    assert items["write operations"].meter == f"{sku} Write Operations"
    assert items["read operations"].meter == read_meter
    for item in pricing.items:
        assert item.unit_price is not None, item.name


def test_blob_archive_zrs_is_unpriced_with_warning():
    component = ObjectStorageComponent(
        id="o", type="object_storage", storage_gb=100, tier="archive", redundancy="zone"
    )
    pricing = HANDLERS["object_storage"](component, make_ctx())
    assert pricing.unpriced is True
    assert pricing.items[0].unit_price is None
    assert any("Archive ZRS" in w for w in pricing.warnings)


# --- cdn --------------------------------------------------------------------


def test_cdn_base_requests_and_tiered_transfer():
    # Base 35.00. Requests 2M / 10K = 200 x 0.009 = 1.80.
    # Transfer 60000 GB: 10000 x 0.0825 + 40000 x 0.065002 + 10000 x 0.056001 = 3985.09
    component = CdnComponent(
        id="cdn", type="cdn", data_transfer_gb=60000, requests_per_month=2_000_000
    )
    pricing = HANDLERS["cdn"](component, make_ctx())
    items = items_by_name(pricing)
    assert items["base fee"].monthly_cost == pytest.approx(35.0)
    assert items["requests"].monthly_cost == pytest.approx(1.8)
    assert items["data transfer out"].monthly_cost == pytest.approx(3985.09)
    assert pricing.monthly_cost == pytest.approx(4021.89)
    assert any("Zone 1" in w and "ap-" in w for w in pricing.warnings)


# --- load_balancer ----------------------------------------------------------


def test_load_balancer_layer4():
    # Included rules 730 x 0.025 = 18.25; data 100 GB x 0.005 = 0.50
    component = LoadBalancerComponent(id="lb", type="load_balancer", layer=4, data_processed_gb=100)
    pricing = HANDLERS["load_balancer"](component, make_ctx())
    assert pricing.monthly_cost == pytest.approx(18.75)
    assert pricing.items[0].quantity == 730


def test_load_balancer_layer7_capacity_units():
    # Fixed 730 x 0.2 = 146.00. 1000 GB -> ceil(1000/730) = 2 CU -> 1460 x 0.008 = 11.68
    component = LoadBalancerComponent(
        id="lb", type="load_balancer", layer=7, data_processed_gb=1000
    )
    pricing = HANDLERS["load_balancer"](component, make_ctx())
    items = items_by_name(pricing)
    assert items["capacity units"].quantity == 1460
    assert pricing.monthly_cost == pytest.approx(157.68)
    assert any("2 capacity unit" in a for a in pricing.assumptions)


def test_load_balancer_layer7_minimum_one_cu():
    # 100 GB -> max(1, ceil(100/730)) = 1 CU -> 730 x 0.008 = 5.84; total 151.84
    component = LoadBalancerComponent(id="lb", type="load_balancer", layer=7, data_processed_gb=100)
    pricing = HANDLERS["load_balancer"](component, make_ctx())
    assert pricing.monthly_cost == pytest.approx(151.84)


def test_sql_savings_plan_scaled_from_single_vcore_rate():
    from app.estimator.models.result import PriceComponent
    from app.estimator.providers.azure.data import _scale_vcore_savings_plans

    item = PriceComponent(
        name="compute",
        sku="2 vCore",
        meter="vCore",
        unit="1 Hour",
        quantity=730,
        unit_price=0.304434,
        commitment_unit_prices={"savings_plan_1y": 0.1217736},
    )
    _scale_vcore_savings_plans(item, 2)
    assert abs(item.commitment_unit_prices["savings_plan_1y"] - 0.2435472) < 1e-9
