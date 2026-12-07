"""AzurePriceClient tests. No network: httpx.MockTransport, tmp_path, fake clock and sleep."""

import json
from datetime import UTC, datetime, timedelta

import httpx
import pytest

from app.estimator.providers.azure.cache import PriceCache
from app.estimator.providers.azure.client import API_VERSION, AzurePriceClient
from app.estimator.providers.base import PriceUnavailable

FILTER = (
    "serviceName eq 'Virtual Machines' and armRegionName eq 'eastus' "
    "and armSkuName eq 'Standard_D4s_v5'"
)
NEXT = "https://prices.azure.com/api/retail/prices?api-version=2023-01-01-preview&skiptoken=page2"
ROW_A = {"meterName": "D4s v5", "retailPrice": 0.192, "tierMinimumUnits": 0}
ROW_B = {"meterName": "D4s v5 Spot", "retailPrice": 0.040531, "tierMinimumUnits": 0}
START = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)
START_STAMP = "2026-12-05T12:00:00Z"


@pytest.fixture(autouse=True)
def _no_offline_env(monkeypatch):
    monkeypatch.delenv("AZURE_PRICES_OFFLINE", raising=False)


class Clock:
    def __init__(self, start: datetime):
        self.now = start

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **kwargs) -> None:
        self.now += timedelta(**kwargs)


def page(items, next_link=None) -> httpx.Response:
    return httpx.Response(200, json={"Items": items, "NextPageLink": next_link, "Count": len(items)})


def down(request: httpx.Request) -> httpx.Response:
    return httpx.Response(503)


def scripted(*responses):
    """Return a handler that serves the given responses in order, recording requests."""
    queue = list(responses)
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return queue.pop(0) if len(queue) > 1 else queue[0]

    return handler, seen


class Harness:
    def __init__(self, tmp_path, handler, clock=None):
        self.clock = clock or Clock(START)
        self.cache = PriceCache(
            tmp_path / "cache", snapshot_dir=tmp_path / "snapshot", clock=self.clock
        )
        self.sleeps: list[float] = []
        self.seen: list[httpx.Request] = []
        self.handler = handler

        def recording(request: httpx.Request) -> httpx.Response:
            self.seen.append(request)
            return self.handler(request)

        http = httpx.Client(transport=httpx.MockTransport(recording))
        self.client = AzurePriceClient(http=http, cache=self.cache, sleep=self.sleeps.append)

    def write_snapshot(self, odata_filter: str, items: list[dict]) -> None:
        path = self.cache.snapshot_dir / f"{PriceCache.key(odata_filter)}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"filter": odata_filter, "fetched_at": START_STAMP, "items": items}
        path.write_text(json.dumps(payload), encoding="utf-8")

    def cache_path(self, odata_filter: str):
        return self.cache.directory / f"{PriceCache.key(odata_filter)}.json"


def test_follows_next_page_link_until_null(tmp_path):
    def handler(request):
        if str(request.url) == NEXT:
            return page([ROW_B], next_link=None)
        return page([ROW_A], next_link=NEXT)

    h = Harness(tmp_path, handler)
    result = h.client.query(FILTER)

    assert result.items == [ROW_A, ROW_B]
    assert result.source == "live"
    assert result.fetched_at == START_STAMP
    assert len(h.seen) == 2
    assert str(h.seen[1].url) == NEXT


def test_sends_api_version_and_filter_params(tmp_path):
    h = Harness(tmp_path, lambda r: page([ROW_A]))
    h.client.query(FILTER)

    url = h.seen[0].url
    assert url.scheme == "https"
    assert url.host == "prices.azure.com"
    assert url.path == "/api/retail/prices"
    assert url.params.get("api-version") == API_VERSION == "2023-01-01-preview"
    assert url.params.get("currencyCode") == "CAD"
    assert url.params.get("$filter") == FILTER


def test_custom_currency_code_sent_on_live_query(tmp_path):
    h = Harness(tmp_path, lambda r: page([ROW_A]))
    client = AzurePriceClient(http=h.client._http, cache=h.cache, sleep=h.sleeps.append, currency_code="USD")
    client.query(FILTER)

    assert h.seen[0].url.params.get("currencyCode") == "USD"


@pytest.mark.parametrize("status", [429, 500, 503])
def test_retries_transient_status_then_succeeds(tmp_path, status):
    handler, _ = scripted(httpx.Response(status), httpx.Response(status), page([ROW_A]))
    h = Harness(tmp_path, handler)
    result = h.client.query(FILTER)

    assert result.source == "live"
    assert result.items == [ROW_A]
    assert len(h.seen) == 3
    assert h.sleeps == [5.0, 10.0]


def test_gives_up_after_four_attempts(tmp_path):
    h = Harness(tmp_path, lambda r: httpx.Response(429))

    with pytest.raises(PriceUnavailable):
        h.client.query(FILTER)

    assert len(h.seen) == 4
    assert len(h.sleeps) == 3


def test_fresh_cache_hit_skips_network(tmp_path):
    h = Harness(tmp_path, lambda r: page([ROW_A]))
    first = h.client.query(FILTER)
    second = h.client.query(FILTER)

    assert first.source == "live"
    assert second.source == "cache"
    assert second.items == first.items
    assert second.fetched_at == first.fetched_at == START_STAMP
    assert len(h.seen) == 1


def test_ttl_expiry_triggers_live_fetch(tmp_path):
    h = Harness(tmp_path, lambda r: page([ROW_A]))
    h.client.query(FILTER)

    h.clock.advance(hours=23, minutes=59, seconds=59)
    assert h.client.query(FILTER).source == "cache"

    h.clock.advance(seconds=2)
    h.seen.clear()
    later = h.client.query(FILTER)
    assert later.source == "live"
    assert len(h.seen) == 1
    assert later.fetched_at == "2026-12-06T12:00:01Z"


def test_cache_get_fresh_and_get_stale_are_separate(tmp_path):
    h = Harness(tmp_path, lambda r: page([ROW_A]))
    h.cache.put(FILTER, [ROW_A])
    assert h.cache.get_fresh(FILTER) is not None

    h.clock.advance(hours=25)
    assert h.cache.get_fresh(FILTER) is None
    stale = h.cache.get_stale(FILTER)
    assert stale is not None
    assert stale.items == [ROW_A]


def test_stale_cache_used_when_live_returns_5xx(tmp_path):
    h = Harness(tmp_path, lambda r: page([ROW_A]))
    h.client.query(FILTER)

    h.clock.advance(hours=25)
    h.handler = lambda r: httpx.Response(500)
    result = h.client.query(FILTER)

    assert result.source == "cache"
    assert result.items == [ROW_A]
    assert result.fetched_at == START_STAMP


def test_stale_cache_used_when_network_is_unreachable(tmp_path):
    def unreachable(request):
        raise httpx.ConnectError("no route", request=request)

    h = Harness(tmp_path, lambda r: page([ROW_A]))
    h.client.query(FILTER)

    h.clock.advance(hours=25)
    h.handler = unreachable
    result = h.client.query(FILTER)

    assert result.source == "cache"
    assert result.items == [ROW_A]


def test_snapshot_fallback_when_cache_empty(tmp_path):
    h = Harness(tmp_path, down)
    h.write_snapshot(FILTER, [ROW_B])

    result = h.client.query(FILTER)

    assert result.source == "snapshot"
    assert result.items == [ROW_B]
    assert result.fetched_at == START_STAMP


def test_stale_cache_preferred_over_snapshot(tmp_path):
    h = Harness(tmp_path, down)
    h.cache.put(FILTER, [ROW_A])
    h.write_snapshot(FILTER, [ROW_B])
    h.clock.advance(hours=25)

    result = h.client.query(FILTER)

    assert result.source == "cache"
    assert result.items == [ROW_A]


def test_price_unavailable_when_everything_fails(tmp_path):
    h = Harness(tmp_path, down)

    with pytest.raises(PriceUnavailable):
        h.client.query(FILTER)


def test_partial_pages_are_never_cached(tmp_path):
    def second_page_fails(request):
        if str(request.url) == NEXT:
            return httpx.Response(500)
        return page([ROW_A], next_link=NEXT)

    h = Harness(tmp_path, second_page_fails)

    with pytest.raises(PriceUnavailable):
        h.client.query(FILTER)

    assert h.cache.get_stale(FILTER) is None
    assert not list((tmp_path / "cache").glob("*.json"))


def test_partial_pages_do_not_replace_stale_cache(tmp_path):
    h = Harness(tmp_path, lambda r: page([ROW_A]))
    h.client.query(FILTER)  # complete single-page result cached at START
    h.clock.advance(hours=25)

    def second_page_fails(request):
        if str(request.url) == NEXT:
            return httpx.Response(500)
        return page([ROW_B], next_link=NEXT)

    h.handler = second_page_fails
    result = h.client.query(FILTER)

    assert result.source == "cache"
    assert result.items == [ROW_A]  # the old complete result, not ROW_B from a partial fetch
    assert result.fetched_at == START_STAMP


def test_offline_env_skips_live_calls(tmp_path, monkeypatch):
    monkeypatch.setenv("AZURE_PRICES_OFFLINE", "1")
    h = Harness(tmp_path, lambda r: page([ROW_A]))

    with pytest.raises(PriceUnavailable):
        h.client.query(FILTER)

    assert h.seen == []


def test_offline_env_uses_snapshot(tmp_path, monkeypatch):
    monkeypatch.setenv("AZURE_PRICES_OFFLINE", "1")
    h = Harness(tmp_path, lambda r: page([ROW_A]))
    h.write_snapshot(FILTER, [ROW_B])

    result = h.client.query(FILTER)

    assert result.source == "snapshot"
    assert result.items == [ROW_B]
    assert h.seen == []


def test_offline_env_still_serves_fresh_cache(tmp_path, monkeypatch):
    h = Harness(tmp_path, lambda r: page([ROW_A]))
    h.client.query(FILTER)  # live, cached

    monkeypatch.setenv("AZURE_PRICES_OFFLINE", "1")
    h.seen.clear()
    result = h.client.query(FILTER)

    assert result.source == "cache"
    assert h.seen == []


def test_corrupt_cache_file_is_a_miss(tmp_path):
    h = Harness(tmp_path, lambda r: page([ROW_A]))
    h.cache.directory.mkdir(parents=True, exist_ok=True)
    h.cache_path(FILTER).write_text("{not json", encoding="utf-8")

    assert h.cache.get_fresh(FILTER) is None
    assert h.cache.get_stale(FILTER) is None

    result = h.client.query(FILTER)
    assert result.source == "live"
    assert h.cache.get_fresh(FILTER) is not None  # rewritten with valid content


def test_corrupt_cache_file_falls_through_to_unavailable(tmp_path):
    h = Harness(tmp_path, down)
    h.cache.directory.mkdir(parents=True, exist_ok=True)
    h.cache_path(FILTER).write_text(json.dumps({"filter": FILTER, "items": "nope"}))

    with pytest.raises(PriceUnavailable):
        h.client.query(FILTER)


def test_default_cache_location_and_ttl():
    cache = PriceCache()
    assert cache.directory.parts[-2:] == (".cache", "azure")
    assert cache.ttl == timedelta(hours=24)
