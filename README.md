# Migration Assistant: cloud pricing recommendations

FastAPI backend that takes a cloud-neutral description of an application and returns
recommended services, SKUs, monthly cost and savings options. Azure is implemented.
AWS and GCP are stubs.

## Run

### Backend
```bash
cd backend
python3 -m venv ../.venv
../.venv/bin/pip install fastapi uvicorn 'pydantic>=2.12' httpx pytest ruff
../.venv/bin/uvicorn app.main:app --reload
```

### Frontend (React + TypeScript + Vite)
```bash
cd frontend
npm install
npm run dev
```

Frontend UI: http://127.0.0.1:5173 (proxies `/api` to `http://127.0.0.1:8000`)
API docs: http://127.0.0.1:8000/docs

| Endpoint | Purpose |
|---|---|
| `GET /health` | Liveness |
| `GET /samples`, `GET /samples/{name}` | Sample architectures |
| `POST /recommendations` | Body: `{"spec": {...}, "providers": ["azure"]}` |

```bash
curl -s http://127.0.0.1:8000/samples/saas_ha \
  | python3 -c 'import json,sys; print(json.dumps({"spec": json.load(sys.stdin)}))' \
  | curl -s -X POST http://127.0.0.1:8000/recommendations \
      -H 'Content-Type: application/json' -d @-
```

## Samples

| File | Application |
|---|---|
| `blog_3tier.json` | Small three-tier blog (dev) |
| `ecommerce_microservices.json` | E-commerce on containers |
| `data_pipeline.json` | Ingest and batch analytics |
| `saas_ha.json` | Highly available multi-tenant SaaS |

## Prices

Live from the public Azure Retail Prices API (no credentials), cached for 24 hours in
`backend/.cache/azure`. If the API fails, the stale cache is used, then the bundled snapshot in
`backend/app/estimator/providers/azure/snapshot` (covers the samples only). Each line reports `price_source` and
`fetched_at`. Set `AZURE_PRICES_OFFLINE=1` to skip live calls. A meter that cannot be
found is reported as unpriced, never as zero.

Refresh the snapshot with `cd backend && ../.venv/bin/python scripts/build_snapshot.py`.

## Verify before relying on the numbers

Figures are estimates from public list prices in USD. These points are not confirmed
(details in `backend/docs/estimator/azure_meters.md`):

- Nothing has been compared with the Azure pricing calculator.
- VM, database and cache size tables in the code and catalog were written from memory.
- SQL Database compute price may exclude the SQL Server license.
- SQL zone-redundancy pricing is an interpretation of the meters.
- Front Door billing zone is assumed to be Zone 1.
- Managed Redis HA is assumed to bill two instances.
- Egress assumes Microsoft global network routing.
- Tier boundaries are inferred from `tierMinimumUnits`.
- Cosmos DB and Application Gateway capacity are sizing estimates.

## Test

```bash
cd backend
../.venv/bin/pytest
../.venv/bin/ruff check .
```

Tests use recorded responses and never touch the network.
