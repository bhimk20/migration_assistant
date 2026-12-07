# Dependency Engine Progress

Status values: `pending` / `in progress` / `done`. Update after each completed task.
Backend only. Frontend is out of scope for every phase.

| Phase | Doc | Status | Notes |
|---|---|---|---|
| 1 Ingest & normalize | phase_1_ingest_normalize.md | done | 332 tests pass on synthetic fixtures (self-consistency only). Verify join assumptions against real exports. VISUAL-GROUP only counted, used in Phase 2. |
| 2 Relationship resolver | phase_2_relationship_resolver.md | pending | |
| 3 Shared infrastructure | phase_3_shared_infrastructure.md | pending | |
| 4 Dependency classification | phase_4_dependency_classification.md | pending | |
| 5 Decomposition | phase_5_decomposition.md | pending | |
| 6 Dependency graph | phase_6_dependency_graph.md | pending | Adds networkx |
| 7 Migration groups | phase_7_migration_groups.md | pending | Recommendations start as `proposed` |
| 8 Cost BOM integration | phase_8_cost_bom_integration.md | pending | Pricing engine unchanged |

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
