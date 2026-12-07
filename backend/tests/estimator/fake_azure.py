"""Offline PriceClient that evaluates simple OData filters against recorded fixtures."""

import json
import re
from pathlib import Path

from app.estimator.providers.base import QueryResult

FIXTURES = Path(__file__).parent / "fixtures"
_CLAUSE = re.compile(r"(\w+) eq '((?:[^']|'')*)'")


class FixtureClient:
    def __init__(self, extra_items: list[dict] | None = None):
        self.items = list(extra_items or [])
        for path in sorted(FIXTURES.glob("*.json")):
            self.items.extend(json.loads(path.read_text())["Items"])
        self.queries: list[str] = []

    def query(self, odata_filter: str) -> QueryResult:
        self.queries.append(odata_filter)
        clauses = [(k, v.replace("''", "'")) for k, v in _CLAUSE.findall(odata_filter)]
        rows, seen = [], set()
        for item in self.items:
            # The API names the row type "type"; some filters call it "priceType".
            if all(str(item.get("type" if k == "priceType" else k)) == v for k, v in clauses):
                key = json.dumps(item, sort_keys=True)
                if key not in seen:
                    seen.add(key)
                    rows.append(item)
        return QueryResult(rows, "snapshot", "2026-12-05T00:00:00Z")
