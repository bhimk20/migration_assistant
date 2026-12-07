# Plan: Dependency Engine — phase docs, progress tracker, Phase 1 backend

## Context
`implementation_plan_application_dependency_analysis_decomposition_engine.md` describes an 8-phase deterministic dependency engine (ServiceNow + VISUAL-GROUP + CMDB + Axonius + ARM + RVTools → normalized inventory → relationships → shared infra → dependency classes → decomposition → graph → migration groups → cost BOM). `source_file_schemas.md` lists raw columns. User wants: split into separate per-phase plan files, a tracker md (done / pending), backend only, then build Phase 1. Real source files are not in repo and must not be. Real app IDs / names / hostnames / domains must be removed from docs and replaced with dummies.

Existing backend: FastAPI (`backend/app/main.py`, `backend/app/api/routes.py`), pricing engine in `backend/app/estimator/engine` + `backend/app/estimator/providers`, pytest + ruff, deps in `backend/pyproject.toml`, venv at `.venv` (py3.14). No pandas/openpyxl/networkx yet.

## Step 0 — Sanitize source docs
Edit `implementation_plan_application_dependency_analysis_decomposition_engine.md` (and check `source_file_schemas.md`) replacing every real application ID, application name, service ID, hostname and domain with dummy values.

Dummy values to use:
- Pilot app `APM0000001` / Sample Monitoring App → service `BSN0000001` / Sample Monitoring App - AS
- Pilot servers `appsrv01`, `appsrv02`, `dbsrv01`, `dbsrv02` (uppercase variant `APPSRV01`, FQDN `appsrv01.example.internal`)
- Shared-infra examples: Alpha Advisor Site / Alpha Balancing Engine on `shrsrv01`; Beta Event Publisher / Beta Audit Service on `shrsrv02`; Gamma Member Service / Gamma Security Service on `shrsrv03`

The real→dummy mapping is intentionally NOT stored in the repo. It lives only in the local plan file outside the repo (`~/.claude/plans/elegant-inventing-comet-of-5904a886-ed3d-4d92-bdc6-448281ebdebd.md`). Never put real identifiers in repo docs, PROGRESS.md, fixtures, test comments or memory.

`source_file_schemas.md` has only column headers — no real IDs found there; leave as-is unless told otherwise.
Verify after edits: case-insensitive grep across repo (excluding .venv) for the real names/IDs/hostnames/domain → must return nothing.

## Step 1 — Phase plan docs + tracker
Location: `backend/docs/dependency_engine/`
- `phase_1_ingest_normalize.md`
- `phase_2_relationship_resolver.md`
- `phase_3_shared_infrastructure.md`
- `phase_4_dependency_classification.md`
- `phase_5_decomposition.md`
- `phase_6_dependency_graph.md`
- `phase_7_migration_groups.md`
- `phase_8_cost_bom_integration.md`
- `PROGRESS.md` — table per phase: status (pending / in progress / done), task checklist, files touched, test command, notes. Updated after every completed task.

Each phase doc: goal, inputs (which source columns from schema md), outputs (tables/endpoints), tasks checklist, rules (evidence required, no inferred app→app edges), tests/acceptance, out of scope. Backend only; frontend explicitly out of scope.

## Step 2 — Phase 1 implementation (ingest + normalize)
New package `backend/app/dependency/` (kept separate from pricing engine):
- `config.py` — `DEPENDENCY_DATA_DIR` env (default `backend/data/raw`, gitignored), `DEPENDENCY_DB_PATH` (default `backend/data/dependency.sqlite`). Filename patterns per source (glob, e.g. `axonius-devices_*.csv`, RVTools `*.xlsx` sheet `vInfo`).
- `sources.py` — per-source column maps (raw header → normalized field) taken from `source_file_schemas.md`; required vs optional columns; missing required → clear error.
- `loaders.py` — read CSV (pandas, dtype=str, keep_default_na=False) / XLSX (openpyxl via pandas); attach `source_file`, `source_row`.
- `normalize.py` — pure functions: `normalize_hostname` (lowercase, strip domain → short name, keep fqdn), `normalize_ip`, `normalize_status` → operational / retired / decommissioned / unknown from install_status / operational_status / hardware_status / Powerstate, `normalize_serial` (VMware serial ↔ SMBIOS UUID formats), memory/disk unit conversion to GB.
- `matching.py` — server identity resolution across sources, tiers built from columns that exist:
  1. serial / UUID: CMDB `serial_number`, BA-AS `u_server_1.serial_number`, Axonius `Preferred Serial Number (VMware formatted)`, RVTools `SMBIOS UUID` / `VM UUID` (normalized to one format)
  2. CMDB `correlation_id` / `object_id` / `asset_tag` ↔ Axonius `Preferred Config Item ID` (if assumption holds)
  3. exact FQDN (CMDB `fqdn`, BA-AS `u_server_1.fqdn`, Axonius `Host Name (FQDN)`, RVTools `DNS Name`)
  4. short hostname + IP agreement
  5. else `needs_review` (conflict list). Never merge on short name or IP alone.
  Output canonical `resource_id`, match method, confidence.
- **Unverified join assumptions** list written into phase 1 doc (user to check against real files): does `u_server_1` hold display name or sys_id; what Axonius Config Item ID refers to; RVTools sheet = `vInfo`; serial format equivalence VMware serial ↔ SMBIOS UUID; status fields exported as labels or numeric codes. Fixtures encode these guesses → passing tests prove self-consistency only.
- Axonius real CSV has duplicate headers (pandas renames to `X.1`) — column map tolerates; fixture includes duplicated headers.
- Status: map both ServiceNow labels and numeric codes (verify code values against ServiceNow docs, not recall); unrecognized → `unknown`, never operational.
- RVTools plural: multiple exports may repeat a VM — dedupe by `VM UUID` + `VI SDK UUID`, record source export per row.
- `profile.py` — per file: columns, row count, null %, duplicate rows, duplicate key values, candidate id columns, hostname/IP format samples → JSON report.
- `store.py` — stdlib `sqlite3`; tables `applications`, `application_services`, `servers` (canonical, with status + cpu/ram/disk), `source_records` (devices / vms raw-normalized rows linked to resource_id), `relationships` (source_id, target_id, rel_type_raw, rel_type, evidence_source, evidence_reference, validation_status), `match_reviews`. Retired servers kept, flagged.
- `pipeline.py` — `run_ingest(data_dir, db_path) -> IngestReport` (profile + load + match + persist).
- CLI: `backend/scripts/ingest_dependency_data.py`.
- API (`backend/app/dependency/api.py`, included in `main.py`): `POST /dependency/ingest` (runs on configured dir), `GET /dependency/profile`, `GET /dependency/inventory/summary` (counts by status, unmatched/review items).
- Pydantic models in `backend/app/dependency/models.py`.

Add `backend/data/` to root `.gitignore`.

Deps: add `pandas`, `openpyxl` to `pyproject.toml` (networkx deferred to Phase 6); install into `.venv`.

Synthetic fixtures: `backend/tests/dependency/fixtures/` built by `build_fixtures.py` (deterministic) — all six sources with schema columns, dummy data only: pilot `APM0000001` → `BSN0000001` → 4 operational servers + 2 retired look-alikes; Alpha/Beta/Gamma pairs sharing `shrsrv01..03`; hostname variants (upper, FQDN), one IP conflict case, one server only in RVTools.

## Phase 2–8 outlines (content for phase docs; build later, one phase per session)
All in `backend/app/dependency/`, each adds tests under `backend/tests/dependency/` on synthetic fixtures, each exposes read endpoints under `/dependency/...`. Rule everywhere: every edge carries evidence_source + evidence_reference + validation_status; shared infra never becomes app→app dependency.

- **Phase 2 Relationship resolver** (`resolver.py`): from BA-AS rows build APM→BSN (`CONSUMES_SERVICE`) and BSN→server (`DEPENDS_ON`) edges keeping raw `u_rel_*.type`; VISUAL-GROUP `Contains_Ref_List` / `Dependencies_Ref_List` / `Parents_Ref_List` as supporting edges (validation `inferred`). `resolve(apm_id)` → app, services, servers (operational vs retired split), unresolved refs. Endpoint `GET /dependency/applications/{apm_id}`. Acceptance: pilot `APM0000001` → 1 service, 4 operational servers, 2 retired excluded from current set but kept in history.
- **Phase 3 Shared infrastructure** (`shared.py`): per resource → services → apps; flag resources with >1 app; keep paths. `GET /dependency/applications/{apm_id}/shared` → peer app, shared resource, path, evidence. Acceptance: Alpha/Beta/Gamma pairs found via `shrsrv01..03`.
- **Phase 4 Dependency classification** (`classify.py`): Confirmed (explicit ServiceNow app→app / service→service rels), Potential (shared server/DB instance, VISUAL-GROUP grouping), Unknown (missing evidence, e.g. monitoring targets absent). Dependency matrix endpoint. Acceptance: pilot has zero confirmed app→app deps.
- **Phase 5 Decomposition** (`decompose.py`): rule table classifying servers into Web / Application / Database / Batch / Integration / Shared platform from OS, CMDB `sys_class_name`, `short_description`, ARM `Technology stack`, Axonius attributes; weak evidence → `candidate` validation. Component inventory endpoint.
- **Phase 6 Dependency graph** (`graph.py`, add `networkx`): node types app/service/server/vm/database/endpoint; edge types CONSUMES_SERVICE, DEPENDS_ON, HOSTED_ON, CONNECTS_TO, ACCESSES_DATABASE, SHARES_RESOURCE; traversal with configurable depth, filter confirmed/inferred; depth ≠ strength. `GET /dependency/graph/{apm_id}?depth=&status=` returns nodes/edges JSON.
- **Phase 7 Migration groups** (`grouping.py`): rule-based recommendations per section 9 table of source plan (confirmed critical dep → coordinated; shared DB → investigate; shared app server → evaluate separation; shared monitoring → continuity; none → independent subject to validation). Shared infra alone never forces a group. `review_status` proposed. Excel export (openpyxl) of findings.
- **Phase 8 Cost BOM integration** (`bom.py`): per app component BOM JSON — dedicated vs shared resources (shared cost allocation share = 1/N apps, flagged), cpu/ram/disk from matched sources; adapter to existing `app/models/spec.py` input so `/recommendations` pricing engine can consume. Endpoint `GET /dependency/applications/{apm_id}/bom`.

## PROGRESS.md format
```
| Phase | Doc | Status | Notes |
|---|---|---|---|
| 1 Ingest & normalize | phase_1_ingest_normalize.md | pending | |
...
## Phase 1 tasks
- [ ] sanitize source docs
- [ ] fixtures
...
```
Status values: pending / in progress / done. Update after each task.

## Next-session execution order
1. Step 0 sanitize + grep check.
2. Write 8 phase docs + PROGRESS.md (all pending).
3. Build Phase 1, run tests/ruff, mark done in PROGRESS.md.

## Tests (Phase 1)
`backend/tests/dependency/`: `test_normalize.py` (hostname/IP/status/serial), `test_matching.py` (each hierarchy level, short-name-only conflict → review), `test_profile.py`, `test_pipeline.py` (fixture ingest → expected counts, retired flagged, pilot servers present), `test_dependency_api.py` (TestClient on fixture dir via env override). Extra cases: numeric retired status code, Axonius duplicate headers, duplicate VM across two RVTools exports. All DBs in `tmp_path`.

## Verification
```
cd backend
../.venv/bin/pytest
../.venv/bin/ruff check .
DEPENDENCY_DATA_DIR=tests/fixtures/dependency ../.venv/bin/python scripts/ingest_dependency_data.py
```
Existing pricing tests must still pass. Then tick Phase 1 tasks in `PROGRESS.md`.
