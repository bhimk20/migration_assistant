"""Engine tests using a fake PriceProvider. No network."""

import pytest

from app.estimator.engine.recommender import recommend
from app.estimator.models.result import ComponentPricing, PriceComponent
from app.estimator.models.spec import ApiComponent, ArchitectureSpec, WebComponent
from app.estimator.providers.base import PriceProvider, PriceUnavailable

RATE = 0.10  # $ per vCPU-hour in the fake
# Effective price as a fraction of list price, per commitment kind.
COMMITMENT_FACTORS = {
    "reserved_1y": 0.6,
    "reserved_3y": 0.4,
    "savings_plan_1y": 0.8,
    "savings_plan_3y": 0.7,
    "spot": 0.2,
}


class FakeProvider(PriceProvider):
    # ProviderResult.provider is a closed Literal, so the fake reuses a valid name.
    name = "azure"

    def __init__(self, *, fail_ids=(), unpriced_ids=(), egress_fails=False):
        self.fail_ids = set(fail_ids)
        self.unpriced_ids = set(unpriced_ids)
        self.egress_fails = egress_fails
        self.calls: list[str] = []

    def region_name(self, neutral_region: str) -> str:
        return f"fake-{neutral_region}"

    def price_component(self, component, spec) -> ComponentPricing:
        self.calls.append(component.id)
        if component.id in self.fail_ids:
            raise PriceUnavailable(f"no price for {component.id}")
        hours = getattr(component, "hours_per_month", 730)
        unit = component.vcpu * RATE
        item = PriceComponent(
            name=f"{component.id} vCPU",
            sku=f"{component.id}-sku",
            meter="vCPU Hour",
            unit="1 Hour",
            quantity=component.instances * hours,
            unit_price=None if component.id in self.unpriced_ids else unit,
            hourly_compute=True,
            commitment_unit_prices={k: unit * f for k, f in COMMITMENT_FACTORS.items()},
        )
        return ComponentPricing(
            component_id=component.id,
            component_type=component.type,
            service="fake-compute",
            sku=f"{component.id}-sku",
            items=[item],
        )

    def price_egress(self, spec) -> ComponentPricing | None:
        if spec.monthly_egress_gb <= 0:
            return None
        if self.egress_fails:
            raise PriceUnavailable("no egress price")
        return ComponentPricing(
            component_id="egress",
            component_type="egress",
            service="fake-bandwidth",
            sku="egress-sku",
            items=[
                PriceComponent(
                    name="egress",
                    sku="egress-sku",
                    meter="Data Transfer Out",
                    unit="1 GB",
                    quantity=spec.monthly_egress_gb,
                    unit_price=0.05,
                )
            ],
        )


def make_spec(components, environment="prod", egress=0.0) -> ArchitectureSpec:
    return ArchitectureSpec(
        name="test",
        region="us-east",
        environment=environment,
        monthly_egress_gb=egress,
        components=components,
    )


def web(**kw) -> WebComponent:
    kw.setdefault("vcpu", 2)
    kw.setdefault("ram_gb", 4)
    return WebComponent(id="web", type="web", **kw)


def api(**kw) -> ApiComponent:
    kw.setdefault("vcpu", 4)
    kw.setdefault("ram_gb", 8)
    kw.setdefault("instances", 2)
    return ApiComponent(id="api", type="api", **kw)


def by_kind(result) -> dict:
    return {o.kind: o for o in result.savings}


# --- totals ---------------------------------------------------------------


def test_total_sums_component_costs_and_egress():
    # web: 0.2 * 730 = 146.0; api: 0.4 * 2 * 730 = 584.0; egress: 100 * 0.05 = 5.0
    spec = make_spec([web(), api()], egress=100)
    result = recommend(spec, FakeProvider())

    assert result.provider == "azure"
    assert result.region == "fake-us-east"
    assert result.currency == "CAD"
    assert result.total_monthly_cost == pytest.approx(735.0)
    assert result.unpriced_count == 0
    assert [c.component_id for c in result.components] == ["web", "api", "egress"]
    assert result.warnings == []
    assert any("730 hours" in a for a in result.assumptions)
    assert any("CAD" in a for a in result.assumptions)
    assert any("not additive" in a for a in result.assumptions)


def test_every_component_priced_once():
    provider = FakeProvider()
    recommend(make_spec([web(), api()]), provider)
    assert provider.calls == ["web", "api"]


def test_no_egress_line_when_egress_is_zero():
    result = recommend(make_spec([web()]), FakeProvider())
    assert [c.component_id for c in result.components] == ["web"]
    assert result.total_monthly_cost == pytest.approx(146.0)


# --- unpriced handling ----------------------------------------------------


def test_unpriced_item_excluded_from_total_with_warning():
    result = recommend(make_spec([web(), api()]), FakeProvider(unpriced_ids={"api"}))

    assert result.total_monthly_cost == pytest.approx(146.0)
    assert result.unpriced_count == 1
    api_pricing = next(c for c in result.components if c.component_id == "api")
    assert api_pricing.unpriced is True
    assert any("Total excludes 1 unpriced" in w for w in result.warnings)


def test_price_unavailable_is_isolated_per_component():
    provider = FakeProvider(fail_ids={"api"})
    result = recommend(make_spec([web(), api()]), provider)  # must not raise

    api_pricing = next(c for c in result.components if c.component_id == "api")
    assert api_pricing.items == []
    assert api_pricing.unpriced is True
    assert api_pricing.warnings and "api" in api_pricing.warnings[0]
    assert result.total_monthly_cost == pytest.approx(146.0)
    assert result.unpriced_count == 1
    assert any("Total excludes 1 unpriced" in w for w in result.warnings)


def test_egress_price_unavailable_is_isolated():
    result = recommend(make_spec([web(), api()], egress=100), FakeProvider(egress_fails=True))

    egress = next(c for c in result.components if c.component_id == "egress")
    assert egress.items == []
    assert egress.warnings
    assert result.total_monthly_cost == pytest.approx(730.0)
    assert result.unpriced_count == 1


# --- savings: commitments -------------------------------------------------


def test_prod_full_month_offers_reservations_and_savings_plans():
    # web unit price 0.2 over 730 h: list cost 146.0
    result = recommend(make_spec([web()]), FakeProvider())
    kinds = by_kind(result)

    assert set(kinds) == {"reserved_1y", "reserved_3y", "savings_plan_1y", "savings_plan_3y"}
    # (0.2 - 0.12) * 730, (0.2 - 0.08) * 730, (0.2 - 0.16) * 730, (0.2 - 0.14) * 730
    assert kinds["reserved_1y"].monthly_savings == pytest.approx(58.4)
    assert kinds["reserved_1y"].monthly_cost_after == pytest.approx(87.6)
    assert kinds["reserved_3y"].monthly_savings == pytest.approx(87.6)
    assert kinds["reserved_3y"].monthly_cost_after == pytest.approx(58.4)
    assert kinds["savings_plan_1y"].monthly_savings == pytest.approx(29.2)
    assert kinds["savings_plan_1y"].monthly_cost_after == pytest.approx(116.8)
    assert kinds["savings_plan_3y"].monthly_savings == pytest.approx(43.8)
    assert kinds["savings_plan_3y"].monthly_cost_after == pytest.approx(102.2)
    assert all(o.component_id == "web" for o in result.savings)


def test_savings_are_not_additive_is_stated():
    result = recommend(make_spec([web()]), FakeProvider())
    assert any("not additive" in a for a in result.assumptions)


def test_spot_offered_only_when_interruptible():
    # spot unit 0.2 * 0.2 = 0.04: (0.2 - 0.04) * 730 = 116.8; after 146.0 - 116.8 = 29.2
    result = recommend(make_spec([web(interruptible=True)]), FakeProvider())
    spot = by_kind(result)["spot"]
    assert spot.monthly_savings == pytest.approx(116.8)
    assert spot.monthly_cost_after == pytest.approx(29.2)

    not_interruptible = recommend(make_spec([web()]), FakeProvider())
    assert "spot" not in by_kind(not_interruptible)


def test_no_reservations_for_partial_month_or_dev():
    partial = recommend(make_spec([web(hours_per_month=400)]), FakeProvider())
    assert partial.savings == []

    dev = recommend(make_spec([web()], environment="dev"), FakeProvider())
    assert set(by_kind(dev)) == {"dev_schedule"}


def test_no_savings_from_unpriced_component():
    spec = make_spec([web(), api(interruptible=True)])
    result = recommend(spec, FakeProvider(unpriced_ids={"api"}))

    assert [o for o in result.savings if o.component_id == "api"] == []
    assert any(o.component_id == "web" for o in result.savings)


# --- savings: rightsize ---------------------------------------------------


def test_rightsize_halves_vcpu_and_ram_and_reprices():
    # current 0.4 * 730 = 292.0; halved to 2 vCPU: 0.2 * 730 = 146.0
    spec = make_spec([web(vcpu=4, ram_gb=8, avg_cpu_percent=20)])
    result = recommend(spec, FakeProvider())

    rightsize = by_kind(result)["rightsize"]
    assert rightsize.monthly_savings == pytest.approx(146.0)
    assert rightsize.monthly_cost_after == pytest.approx(146.0)
    assert "verified" in rightsize.description
    # The spec component is not mutated by the copy.
    assert spec.components[0].vcpu == 4
    assert spec.components[0].ram_gb == 8


@pytest.mark.parametrize(
    "kwargs",
    [
        {"vcpu": 4, "avg_cpu_percent": 40},  # threshold is strict: < 40
        {"vcpu": 1, "avg_cpu_percent": 10},  # must have more than 1 vCPU
        {"vcpu": 4},  # no utilisation data
    ],
)
def test_rightsize_not_offered_outside_rule(kwargs):
    result = recommend(make_spec([web(**kwargs)]), FakeProvider())
    assert "rightsize" not in by_kind(result)


# --- savings: dev schedule ------------------------------------------------


def test_dev_schedule_runs_260_hours():
    # 730 h: 0.2 * 730 = 146.0; 260 h: 0.2 * 260 = 52.0; saving 94.0
    result = recommend(make_spec([web()], environment="dev"), FakeProvider())

    dev = by_kind(result)["dev_schedule"]
    assert dev.monthly_savings == pytest.approx(94.0)
    assert dev.monthly_cost_after == pytest.approx(52.0)
    assert "stopped" in dev.description
    assert "not true for every PaaS plan" in dev.description


def test_dev_schedule_scales_with_instances():
    # 2 instances: 0.4 * 2 * 730 = 584.0 before; 0.4 * 2 * 260 = 208.0 after; saving 376.0
    result = recommend(
        make_spec([web(vcpu=4, instances=2)], environment="dev"), FakeProvider()
    )
    dev = by_kind(result)["dev_schedule"]
    assert dev.monthly_savings == pytest.approx(376.0)
    assert dev.monthly_cost_after == pytest.approx(208.0)


def test_dev_schedule_not_offered_in_prod_or_under_260_hours():
    prod = recommend(make_spec([web()], environment="prod"), FakeProvider())
    assert "dev_schedule" not in by_kind(prod)

    short = recommend(make_spec([web(hours_per_month=200)], environment="dev"), FakeProvider())
    assert short.savings == []


# --- savings: guards ------------------------------------------------------


class _CustomCommitments(FakeProvider):
    """Replaces the commitment prices on the first item of each component."""

    def __init__(self, commitments):
        super().__init__()
        self.commitments = commitments

    def price_component(self, component, spec):
        pricing = super().price_component(component, spec)
        pricing.items[0].commitment_unit_prices = self.commitments(pricing.items[0].unit_price)
        return pricing


def test_only_kinds_present_on_item_are_offered():
    provider = _CustomCommitments(lambda unit: {"reserved_1y": unit * 0.6})
    result = recommend(make_spec([web()]), provider)
    assert set(by_kind(result)) == {"reserved_1y"}


def test_alternative_at_or_above_list_price_not_offered():
    provider = _CustomCommitments(lambda unit: {"reserved_1y": unit, "spot": unit + 0.01})
    result = recommend(make_spec([web(interruptible=True)]), provider)
    assert result.savings == []


def test_rightsize_skipped_when_reprice_raises():
    class NoSmallerSize(FakeProvider):
        def price_component(self, component, spec):
            if component.vcpu < 4:
                raise PriceUnavailable("no smaller size")
            return super().price_component(component, spec)

    result = recommend(
        make_spec([web(vcpu=4, avg_cpu_percent=20)]), NoSmallerSize()
    )  # must not raise
    assert "rightsize" not in by_kind(result)
