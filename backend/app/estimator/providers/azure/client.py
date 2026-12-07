"""Azure Retail Prices client: live API, then cache, stale cache, bundled snapshot.

Resolution order for query(odata_filter):
1. fresh cache entry              -> source "cache"
2. live API (all pages), then cache write -> source "live"
   (skipped when AZURE_PRICES_OFFLINE=1)
3. stale cache entry (any age)    -> source "cache"
4. bundled snapshot               -> source "snapshot"
5. otherwise                      -> PriceUnavailable

Only a complete, fully paged live result is written to the cache.
See docs/azure_meters.md for API gotchas.
"""

import os
import time
from collections.abc import Callable
from urllib.parse import urlsplit

import httpx

from app.estimator.providers.azure.cache import PriceCache
from app.estimator.providers.base import PriceUnavailable, QueryResult

API_URL = "https://prices.azure.com/api/retail/prices"
API_HOST = "prices.azure.com"
API_VERSION = "2023-01-01-preview"
MAX_ATTEMPTS = 4
MAX_PAGES = 500
REQUEST_TIMEOUT = 30.0
OFFLINE_ENV = "AZURE_PRICES_OFFLINE"


class _LiveFailure(Exception):
    """Any live-fetch failure. query() turns it into a fallback, never into a caller error."""


def _backoff(attempt: int) -> float:
    """Seconds to wait after the given zero-based failed attempt: 5, 10, 10."""
    return min(5.0 * 2**attempt, 10.0)


def _offline() -> bool:
    return os.environ.get(OFFLINE_ENV) == "1"


def _checked_next_link(link: object) -> str:
    if not isinstance(link, str):
        raise _LiveFailure("NextPageLink is not a string")
    parts = urlsplit(link)
    if parts.scheme != "https" or parts.hostname != API_HOST:
        raise _LiveFailure("NextPageLink points outside the Retail Prices API")
    return link


class AzurePriceClient:
    def __init__(
        self,
        http: httpx.Client | None = None,
        cache: PriceCache | None = None,
        sleep: Callable[[float], None] = time.sleep,
        currency_code: str = "CAD",
    ):
        self._owns_http = http is None
        self._http = http if http is not None else httpx.Client(timeout=REQUEST_TIMEOUT)
        self._cache = cache if cache is not None else PriceCache()
        self._sleep = sleep
        self._currency = currency_code

    def close(self) -> None:
        if self._owns_http:
            self._http.close()

    def query(self, odata_filter: str) -> QueryResult:
        fresh = self._cache.get_fresh(odata_filter)
        if fresh is not None:
            return QueryResult(fresh.items, "cache", fresh.fetched_at)

        if not _offline():
            try:
                items = self._fetch_all(odata_filter)
            except _LiveFailure:
                pass
            else:
                fetched_at = self._cache.put(odata_filter, items)
                return QueryResult(items, "live", fetched_at)

        stale = self._cache.get_stale(odata_filter)
        if stale is not None:
            return QueryResult(stale.items, "cache", stale.fetched_at)

        snapshot = self._cache.get_snapshot(odata_filter)
        if snapshot is not None:
            return QueryResult(snapshot.items, "snapshot", snapshot.fetched_at)

        raise PriceUnavailable(
            f"no live, cached or snapshot prices for filter: {odata_filter}"
        )

    def _fetch_all(self, odata_filter: str) -> list[dict]:
        items: list[dict] = []
        url = API_URL
        params: dict[str, str] | None = {
            "api-version": API_VERSION,
            "currencyCode": self._currency,
            "$filter": odata_filter,
        }
        for _ in range(MAX_PAGES):
            page = self._get_json(url, params)
            rows = page.get("Items")
            if not isinstance(rows, list):
                raise _LiveFailure("response page has no Items list")
            items.extend(rows)
            next_link = page.get("NextPageLink")
            if not next_link:
                return items
            url = _checked_next_link(next_link)
            params = None  # the next link already carries its query string
        raise _LiveFailure(f"more than {MAX_PAGES} pages")

    def _get_json(self, url: str, params: dict[str, str] | None) -> dict:
        for attempt in range(MAX_ATTEMPTS):
            try:
                response = self._http.get(url, params=params)
            except httpx.HTTPError as exc:
                raise _LiveFailure(f"request failed: {exc}") from exc

            status = response.status_code
            if status == 429 or status >= 500:
                if attempt + 1 < MAX_ATTEMPTS:
                    self._sleep(_backoff(attempt))
                    continue
                raise _LiveFailure(f"HTTP {status} after {MAX_ATTEMPTS} attempts")
            if status != 200:
                raise _LiveFailure(f"HTTP {status}")
            try:
                data = response.json()
            except ValueError as exc:
                raise _LiveFailure("response is not valid JSON") from exc
            if not isinstance(data, dict):
                raise _LiveFailure("response JSON is not an object")
            return data
        raise _LiveFailure("no attempts made")  # unreachable: loop always returns or raises
