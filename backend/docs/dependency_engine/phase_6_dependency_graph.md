# Phase 6: Dependency Graph

## Goal
Combine the normalized relationship, shared-infrastructure, and classification tables into an application dependency graph using NetworkX. Support configurable traversal depth and filtering by evidence status. Keep traversal depth and dependency strength as separate concepts.

## Inputs
- `relationships` (Phase 2)
- `shared_resources` and `application_peers` (Phase 3)
- `dependency_classification` (Phase 4)
- `components` (Phase 5)
- `applications`, `application_services`, `servers`

NetworkX is added in this phase only (`backend/pyproject.toml`).

## Outputs
**Graph** (in memory, built per request or cached per ingest run)
- Node types: `Business Application`, `Application Service`, `Server`, `Virtual Machine`, `Database`, `Network Endpoint`, `Shared Infrastructure`.
- Edge types: `CONSUMES_SERVICE`, `DEPENDS_ON`, `HOSTED_ON`, `CONNECTS_TO`, `ACCESSES_DATABASE`, `SHARES_RESOURCE`.
- Each edge attribute: `evidence_source`, `evidence_reference`, `validation_status`.

**Endpoint**
- `GET /dependency/graph/{apm_id}?depth=<int>&status=<confirmed|inferred|all>` returns `{nodes, edges}` JSON.

**Depth semantics** (from the plan)
| Depth | Analysis |
| :--- | :--- |
| 1 | Direct application relationships |
| 2 | Application services and immediate resources |
| 3 | Related infrastructure and other associated services |
| 4+ | Wider dependency network |

## Tasks
- [ ] Add `networkx` to `backend/pyproject.toml` and install into `.venv`.
- [ ] Create `backend/app/dependency/graph.py`.
- [ ] Build nodes and typed edges from Phases 2 to 5 tables, carrying evidence attributes.
- [ ] Implement bounded traversal from an application node by `depth`.
- [ ] Implement `status` filtering (confirmed only, inferred only, or all).
- [ ] Mark each traversed path with the weakest validation status along it.
- [ ] Add response models and the graph endpoint.
- [ ] Write tests; `ruff` and `pytest` pass; update `PROGRESS.md`.

## Rules
- The graph never contains a direct `DEPENDS_ON` edge between two business applications without a Confirmed source relationship from Phase 4.
- A shared resource produces a path through the shared node (`APP -> SERVICE -> SERVER <- SERVICE <- APP`) and a `SHARES_RESOURCE` association. It is not a dependency.
- Depth does not imply strength. A path's strength is its weakest `validation_status`, not its length.
- Every edge carries `evidence_source`, `evidence_reference`, and `validation_status`.
- Depth must be bounded by a configured maximum, so that a shared hub cannot cause unbounded traversal.
- Graph output is derived; it does not write new facts back into the source tables.

## Tests/Acceptance
Test files in `backend/tests/dependency/` (for example `test_graph.py`).
- Pilot `APM0000001` at depth 2 contains its service `BSN0000001` and the four operational servers, and no retired servers.
- Alpha and Beta pairs share a server node; there is no direct application-to-application `DEPENDS_ON` edge between them.
- `status=confirmed` removes inferred edges; `status=inferred` returns only inferred edges.
- Depth 1 returns only direct application relationships.
- Depth above the configured maximum is rejected with a clear error.
- Each returned edge includes evidence attributes.
- Unknown ID returns 404.

## Out of scope
- Migration groups (Phase 7) and BOM (Phase 8).
- Visualization. The interactive HTML graph is a frontend task and is out of scope.
- Graph database or persistent graph store (NetworkX in memory is sufficient for the prototype).
- Observed network communication ingestion.
