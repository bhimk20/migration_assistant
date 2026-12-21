# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

Cloud migration cost estimator. A cloud-neutral `ArchitectureSpec` (components + connections) goes in;
per-provider recommended services/SKUs, monthly cost and savings options come out. Azure is
implemented; AWS and GCP are stubs that raise `ProviderNotSupported`.

`implementation_plan_application_dependency_analysis_decomposition_engine.md` and
`source_file_schemas.md` describe a planned second engine (application dependency analysis from
ServiceNow/CMDB/Axonius/RVTools exports) that will feed this estimator. Phase 1 (ingest) is built; see `backend/docs/dependency_engine/PROGRESS.md`.

## Commands

Python venv lives at repo root (`.venv`), but backend commands run from `backend/`.

```bash
# Backend (from backend/)
../.venv/bin/uvicorn app.main:app --reload          # API on :8000, docs at /docs
../.venv/bin/pytest                                  # all tests (offline, fixture-based)
../.venv/bin/pytest tests/test_engine.py::test_name  # single test
../.venv/bin/ruff check .                            # lint (line-length 100)
../.venv/bin/python scripts/build_snapshot.py        # refresh pricing snapshot from live API

# Frontend (from frontend/)
npm run dev          # Vite on :5173, proxies /api -> http://127.0.0.1:8000 (prefix stripped)
npm test             # vitest run (jsdom)
npx vitest run src/store/specStore.test.ts   # single test file
npm run typecheck
npm run build
```

Env vars: `AZURE_PRICES_OFFLINE=1` skips live price calls; `CORS_ORIGINS` (comma-separated)
overrides allowed origins.

## Backend architecture

Three feature packages under `backend/app/`, each owning its API, models and logic. `main.py` wires routers and lifespan seeding.

```
app/
  main.py                      FastAPI app, CORS, lifespan seeding, includes all routers
  estimator/                   cost estimator (spec in -> priced result out)
    api.py                     /recommendations, /samples
    models/{spec,result}.py
    engine/                    recommender, savings, sizing (provider-neutral)
    catalog/                   regions.json, azure_sizes.json, mappings.py
    providers/                 base.py (PriceProvider), registry.py, aws.py, gcp.py (stubs)
      azure/                   provider, client, cache, common, compute, data, snapshot/
    samples/*.json             sample specs served by /samples
  dependency/                  dependency analysis engine (see backend/docs/dependency_engine/)
    api.py, models.py          /dependency routes + response models
    config.py, records.py, store.py   shared across phases (settings, dataclasses, sqlite)
    ingest/                    phase 1: loaders, sources, normalize, matching, profile, pipeline
    <resolver|shared|classify|...>.py   later phases land as new modules here
  assessment/                  AMIP discovery & 6R cloud assessment engine
    api.py                     aggregates routes_{core,discovery,assessment}.py under /assessment
    config.py, store.py        SQLite doc store (assessment.sqlite) + local blob uploads dir
    auth.py                    JWT + RBAC (optional by default via ASSESSMENT_AUTH_REQUIRED=false)
    engine.py, extraction.py, questionnaires.py, connectors.py, reports.py, services.py, seed.py
```

Tests mirror it: `tests/estimator/` (fixtures in `tests/estimator/fixtures/`), `tests/dependency/`
(fixtures in `tests/dependency/fixtures/`). Docs: `docs/estimator/`, `docs/dependency_engine/`.
New feature areas get their own package + test dir + docs dir; do not import across the two
packages except through a deliberate adapter (planned: phase 8 BOM -> `ArchitectureSpec`).

### Estimator

Flow: `estimator/api.py` → `engine/recommender.recommend(spec, provider)` → `PriceProvider`.

- **`models/spec.py`**: strict (`extra="forbid"`) Pydantic input models. Components are a
  discriminated union on `type` (web, api, container, serverless, sql_db, nosql_db, cache, queue,
  object_storage, cdn, load_balancer). Regions are neutral names (`us-east`, ...) mapped per
  provider via `catalog/regions.json`.
- **`models/result.py`**: output models (`ComponentPricing`, `SavingsOption`, `ProviderResult`).
- **`engine/`**: provider-neutral. Must only use the `PriceProvider` interface
  (`providers/base.py`); no provider-specific code here. `savings.py` computes alternatives
  (commitments, spot, rightsizing, dev schedule) — options are not additive, and components with
  any unpriced item never get savings.
- **`providers/registry.py`**: provider name → instance. Azure provider is a cached singleton.
  Routes get it via the `provider_factory` FastAPI dependency, which tests override.
- **Azure provider** (`providers/azure/`): `provider.py` dispatches `component.type` to a handler
  from the `HANDLERS` dicts in `compute.py` and `data.py` (signature
  `handler(component, AzureContext)`; the `"egress"` handler gets `component=None`). Shared helpers
  in `common.py`. VM/DB/cache size tables in `catalog/azure_sizes.json`. Adding a component type
  means: spec model + handler + frontend types.
- **Price resolution** (`providers/azure/client.py`): fresh cache → live Azure Retail Prices API
  (fully paged) → stale cache → bundled snapshot (`providers/azure/snapshot/`, covers samples
  only) → `PriceUnavailable`. Cache is `backend/.cache/azure` (24h). Each line item carries
  `price_source` and `fetched_at`.
- **Invariant**: a meter that can't be found is reported as *unpriced*, never as zero. Totals
  exclude unpriced items and emit a "lower bound" warning. Preserve this.
- `backend/docs/estimator/azure_meters.md` documents Retail Prices API gotchas and unverified
  pricing assumptions (see README "Verify before relying on the numbers"); read it before changing
  meter queries.

Tests never hit the network: `tests/estimator/fake_azure.py` `FixtureClient` evaluates simple
`field eq 'value'` OData filters against recorded responses in `tests/estimator/fixtures/*.json`.
A new meter query needs matching fixture rows.

Sample specs live in `backend/app/estimator/samples/*.json` and are served by `/samples`.

### Dependency engine

Phase 1 (ingest + normalize) is built; phases 2-8 are specified in
`backend/docs/dependency_engine/` (`PROGRESS.md` tracks status). Data dir / sqlite path come from
`DEPENDENCY_DATA_DIR` / `DEPENDENCY_DB_PATH` (default `backend/data/`, gitignored). CLI:
`scripts/ingest_dependency_data.py`.

## Frontend architecture

React 19 + TS + Vite + Tailwind v4. `@` alias → `src/`. Mirrors the backend: one folder per
feature under `src/features/`, cross-feature code in `src/shared/`.

```
src/
  main.tsx, App.tsx, index.css     app shell
  shared/api/http.ts               fetch wrapper (`request`), ApiError, API_BASE=/api
  features/
    estimator/
      types.ts                     hand-mirrors backend app/estimator/models/{spec,result}.py
      api.ts                       estimator endpoints (samples, recommendations)
      store/specStore.ts           Zustand + zundo
      lib/components.ts
      components/{spec,diagram,pricing,layout,icons}/
    dependency/                    (not built yet; add as its own feature folder)
  test/setup.ts
```

- `features/estimator/types.ts` must stay in sync with the backend estimator models.
- `shared/` must not import from `features/`; a feature must not import from another feature.
- `store/specStore.ts`: Zustand store (with zundo undo/redo) holding the spec being edited,
  selected providers, active tab (pricing | spec | diagram), and selected savings options.
- `components/`: `spec/` (form + JSON editor), `diagram/` (React Flow + dagre layout, Mermaid
  export), `pricing/` (dashboard, Recharts charts, savings explorer), `layout/` (header, sidebar).
