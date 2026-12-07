"""Refresh app/estimator/providers/azure/snapshot/ by pricing every sample against the live Azure API.

Run from the project root: .venv/bin/python scripts/build_snapshot.py
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.estimator.engine.recommender import recommend
from app.estimator.models.spec import ArchitectureSpec
from app.estimator.providers.azure.cache import PriceCache
from app.estimator.providers.azure.client import AzurePriceClient
from app.estimator.providers.azure.provider import AzureProvider


def main() -> int:
    snapshot = ROOT / "app" / "estimator" / "providers" / "azure" / "snapshot"
    # Writing the cache straight into the snapshot directory keeps one file format.
    provider = AzureProvider(AzurePriceClient(cache=PriceCache(snapshot)))
    unpriced = 0
    for path in sorted((ROOT / "app" / "estimator" / "samples").glob("*.json")):
        spec = ArchitectureSpec.model_validate(json.loads(path.read_text()))
        result = recommend(spec, provider)
        unpriced += result.unpriced_count
        print(f"{path.stem}: {result.total_monthly_cost} {result.currency}, unpriced {result.unpriced_count}")
    return 1 if unpriced else 0


if __name__ == "__main__":
    raise SystemExit(main())
