# Dependency Engine Progress

Status values: `pending` / `in progress` / `done`. Update after each completed task.
Backend only. Frontend is out of scope for every phase.

| Phase | Doc | Status | Notes |
|---|---|---|---|
| 1 Ingest & normalize | phase_1_ingest_normalize.md | done | 332 tests pass on synthetic fixtures (self-consistency only). Verify join assumptions against real exports. VISUAL-GROUP only counted, used in Phase 2. |
| 2 Relationship resolver | phase_2_relationship_resolver.md | done | `resolver.py` + `GET /dependency/applications/{apm_id}` + `test_resolver.py` (6 tests). |
| 3 Shared infrastructure | phase_3_shared_infrastructure.md | done | `shared.py` + `GET /dependency/applications/{apm_id}/shared` + `test_shared.py` (2 tests). |
| 4 Dependency classification | phase_4_dependency_classification.md | done | `classify.py` + `GET /dependency/applications/{apm_id}/dependency-matrix` + `test_classify.py` (7 tests). |
| 5 Decomposition | phase_5_decomposition.md | done | `decompose.py` + `GET /dependency/applications/{apm_id}/components` + `test_decompose.py` (21 tests). |
| 6 Dependency graph | phase_6_dependency_graph.md | done | Added `networkx`; `graph.py` + `GET /dependency/graph/{apm_id}` + `test_graph.py` (10 tests). |
| 7 Migration groups | phase_7_migration_groups.md | done | `grouping.py` + `GET /dependency/applications/{apm_id}/migration-groups` + `GET /dependency/exports/findings.xlsx` + `test_grouping.py` (16 tests). All recommendations start as `proposed`. |
| 8 Cost BOM integration | phase_8_cost_bom_integration.md | done | `bom.py` + `GET /dependency/applications/{apm_id}/bom` + `GET /dependency/applications/{apm_id}/bom/spec` + `test_bom.py` (7 tests). Pricing engine unchanged; 408 total backend tests pass. |

## Phase 1 tasks
- [x] fixtures (`backend/tests/dependency/fixtures/`, `build_fixtures.py`)
- [x] normalize.py
- [x] sources.py
- [x] loaders.py
- [x] matching.py
- [x] profile.py
- [x] store.py
- [x] pipeline.py
- [x] CLI script (`backend/scripts/ingest_dependency_data.py`)
- [x] API routes (`backend/app/dependency/api.py`, included in `main.py`)
- [x] tests (`backend/tests/dependency/`)
- [x] ruff + pytest pass (`cd backend && ../.venv/bin/ruff check . && ../.venv/bin/pytest`)

## Phases 2-8 tasks
- [x] Phase 2: `resolver.py`, `GET /dependency/applications/{apm_id}`, `test_resolver.py`
- [x] Phase 3: `shared.py`, `GET /dependency/applications/{apm_id}/shared`, `test_shared.py`
- [x] Phase 4: `classify.py`, `GET /dependency/applications/{apm_id}/dependency-matrix`, `test_classify.py`
- [x] Phase 5: `decompose.py`, `GET /dependency/applications/{apm_id}/components`, `test_decompose.py`
- [x] Phase 6: `networkx` in `pyproject.toml`, `graph.py`, `GET /dependency/graph/{apm_id}`, `test_graph.py`
- [x] Phase 7: `grouping.py`, `GET /dependency/applications/{apm_id}/migration-groups`, `GET /dependency/exports/findings.xlsx`, `test_grouping.py`
- [x] Phase 8: `bom.py`, `GET /dependency/applications/{apm_id}/bom`, `GET /dependency/applications/{apm_id}/bom/spec`, `test_bom.py`
- [x] End-to-end pipeline & API integration tests (`test_dependency_api.py`), `ruff check .` + `pytest` pass (408 passed)
