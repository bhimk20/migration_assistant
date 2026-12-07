# Phase 1: Ingest and Normalize

## Goal
Load the six source exports (ServiceNow ARM, BA-AS-A-SERVER, CMDB `cmdb_ci_server`, VISUAL-GROUP, Axonius devices, RVTools) into a normalized, profiled inventory in SQLite. Establish canonical server identities with an explicit match tier and evidence for each match, and flag anything that cannot be matched safely for review. No dependency edges are produced in this phase.

## Inputs
Column names below are taken from `source_file_schemas.md`. Use the exact header text from that file in `sources.py`.

**ServiceNow ARM** (`ARM ServiceNow Data.xlsx`)
- `Number`, `Name`, `Short name`, `Install Status`, `Business criticality`, `Application type`, `Architecture type`, `Technology stack`, `Environment`, `DNS Domain`, `Application category`, `Platform`, `Portfolio`, `Business Unit`, `Company`

**BA-AS-A-SERVER** (`BA_AS_Server_No_Filter==DO_NOT_RUN==.csv`)
- Business application: `u_business_application_1`, `u_business_application_1.number`, `u_business_application_1.serial_number`, `u_business_application_1.install_status`, `u_business_application_1.operational_status`, `u_business_application_1.short_description`, `u_business_application_1.application_type`, `u_business_application_1.sys_class_name`
- Service: `u_service_1`, `u_service_1.number`, `u_service_1.serial_number`, `u_service_1.service_classification`, `u_service_1.sys_class_name`
- Server: `u_server_1`, `u_server_1.serial_number`, `u_server_1.virtual`, `u_server_1.hardware_status`, `u_server_1.hardware_substatus`, `u_server_1.fqdn`, `u_server_1.ip_address`, `u_server_1.ram`, `u_server_1.os`, `u_server_1.os_version`, `u_server_1.environment`, `u_server_1.location`, `u_server_1.sys_class_name`
- Relationship type (kept raw, used in Phase 2): `u_rel_business_application_1_service_1.type`, `u_rel_service_1_server_1.type`

**CMDB** (`cmdb_ci_server.csv`)
- `name`, `host_name`, `fqdn`, `ip_address`, `dns_domain`, `install_status`, `operational_status`, `hardware_status`, `os`, `os_version`, `cpu_core_count`, `ram`, `disk_space`, `serial_number`, `correlation_id`, `object_id`, `asset_tag`, `virtual`, `sys_class_name`, `short_description`, `environment`, `location`, `sys_created_on`, `sys_updated_on`

**VISUAL-GROUP** (`VISUAL-GROUP.csv`)
- Stored as raw source records only in this phase: `CLASS`, `OID`, `POID`, `Latest_Ref`, `Older_Ref`, `Parents_Ref_List`, `Contains_Ref_List`, `Dependencies_Ref_List`, `Hostname`, `Name`, `Number`, `Environment`, `Business Criticality`, `Portfolio`, `DNS Domain`, `Architecture Type`, `IT Application owner`

**Axonius devices** (`axonius-devices_<timestamp>.csv`)
- Headers carry the `Aggregated: ` prefix in the schema file: `Aggregated: Preferred Asset Name`, `Aggregated: Preferred Config Item ID`, `Aggregated: Preferred Host Name`, `Aggregated: Preferred Host Name (FQDN)`, `Aggregated: Preferred Serial Number`, `Aggregated: Preferred Serial Number (VMware formatted)`, `Aggregated: Preferred Status`, `Aggregated: Preferred Is Virtual`, `Aggregated: Preferred Device Type`, `Aggregated: Preferred Domain`, `Aggregated: Preferred Total CPU Cores`, `Aggregated: Preferred Total RAM (GB)`, `Aggregated: Preferred Total Disk Space (GB)`, `Aggregated: Preferred Latest Last Seen`, `Aggregated: Preferred OS: Full String`
- The raw export has duplicate CPU headers. pandas renames duplicates to `X.1`. The column map must tolerate this.

**RVTools** (`*.xlsx`, sheet `vInfo` — unverified, see below)
- `VM`, `Powerstate`, `Template`, `SRM Placeholder`, `Connection state`, `Config status`, `DNS Name`, `Primary IP Address`, `CPUs`, `Memory`, `Total disk capacity MiB`, `OS according to the configuration file`, `OS according to the VMware Tools`, `VM UUID`, `SMBIOS UUID`, `VI SDK UUID`, `VI SDK Server`, `Datacenter`, `Cluster`, `Host`

## Outputs
**SQLite tables** (`backend/data/dependency.sqlite`, path from `DEPENDENCY_DB_PATH`)
- `applications` — from ARM and BA-AS business-application fields. Key: APM ID.
- `application_services` — from BA-AS `u_service_1*`. Key: BSN ID.
- `servers` — canonical infrastructure. Columns include `resource_id`, `hostname`, `fqdn`, `ip_address`, `os`, `status` (`operational` / `retired` / `decommissioned` / `unknown`), `cpu`, `memory_gb`, `disk_gb`, `match_method`, `confidence`.
- `source_records` — one row per raw source row (devices, VMs, CMDB, BA-AS, VISUAL-GROUP, ARM), with `source_file`, `source_row`, `source_export` (RVTools export name), and `resource_id` link when matched.
- `relationships` — table created in this phase with the Phase 2 schema (`source_id`, `target_id`, `rel_type_raw`, `rel_type`, `evidence_source`, `evidence_reference`, `validation_status`). No rows are written in Phase 1.
- `match_reviews` — unresolved or conflicting identity candidates, with reason.

**Profile report** (JSON, from `profile.py`): per file — sheets/columns, row count, null %, duplicate rows, duplicate key values, candidate ID columns, hostname and IP format samples.

**Ingest report** (`IngestReport`, from `pipeline.py`): counts per table, match counts per tier, review count, load warnings.

**Pydantic models** in `backend/app/dependency/models.py`.

**Endpoints** (mounted from `backend/app/dependency/api.py`)
- `POST /dependency/ingest` — runs on the configured data directory.
- `GET /dependency/profile` — returns the latest profile report.
- `GET /dependency/inventory/summary` — counts by status, plus unmatched and review items.

## Tasks
- [ ] Add `backend/data/` to the root `.gitignore`.
- [ ] Add `pandas` and `openpyxl` to `backend/pyproject.toml` and install into `.venv`.
- [ ] Create `backend/app/dependency/config.py` (`DEPENDENCY_DATA_DIR`, default `backend/data/raw`; `DEPENDENCY_DB_PATH`, default `backend/data/dependency.sqlite`; glob pattern per source).
- [ ] Create `backend/app/dependency/ingest/sources.py` with per-source column maps (raw header to normalized field), required vs optional columns. A missing required column raises a clear error naming the file and column.
- [ ] Create `backend/app/dependency/ingest/normalize.py` as pure functions: `normalize_hostname` (lowercase, keep FQDN, derive short name), `normalize_ip`, `normalize_status`, `normalize_serial` (VMware serial and SMBIOS UUID to one format), `to_gb` (MiB/GiB/GB to GB).
- [ ] Create `backend/app/dependency/ingest/loaders.py` (CSV via pandas with `dtype=str, keep_default_na=False`; XLSX via pandas/openpyxl; attach `source_file` and `source_row`).
- [ ] Create `backend/app/dependency/ingest/matching.py` implementing the tiers in the Rules section.
- [ ] Create `backend/app/dependency/ingest/profile.py`.
- [ ] Create `backend/app/dependency/store.py` (stdlib `sqlite3`; schema for all tables above).
- [ ] Create `backend/app/dependency/ingest/pipeline.py` with `run_ingest(data_dir, db_path) -> IngestReport`.
- [ ] Create `backend/scripts/ingest_dependency_data.py` (CLI wrapper over `run_ingest`).
- [ ] Create `backend/app/dependency/models.py` and `backend/app/dependency/api.py`; include the router in `backend/app/main.py`.
- [ ] Build `backend/tests/dependency/fixtures/` with `build_fixtures.py` (deterministic, dummy data, all six sources with schema headers).
- [ ] Write tests (see Tests/Acceptance).
- [ ] Verify the Unverified join assumptions list is recorded in this doc and the fixture comments state which guesses they encode.
- [ ] `../.venv/bin/ruff check .` and `../.venv/bin/pytest` pass from `backend/`; existing pricing tests still pass.
- [ ] Update `PROGRESS.md`.

## Rules
- Identity matching hierarchy (first tier that yields a single unambiguous candidate wins):
  1. Serial or UUID: CMDB `serial_number`, BA-AS `u_server_1.serial_number`, Axonius `Aggregated: Preferred Serial Number (VMware formatted)`, RVTools `SMBIOS UUID` / `VM UUID` (normalized to one format).
  2. CMDB `correlation_id` / `object_id` / `asset_tag` against Axonius `Aggregated: Preferred Config Item ID` (only if the assumption below holds).
  3. Exact FQDN: CMDB `fqdn`, BA-AS `u_server_1.fqdn`, Axonius `Aggregated: Preferred Host Name (FQDN)`, RVTools `DNS Name`.
  4. Short hostname plus IP agreement.
  5. Otherwise `needs_review` and a row in `match_reviews`.
- Never merge records on short hostname alone or IP alone.
- Status: map ServiceNow labels and numeric codes. Numeric code values must be checked against ServiceNow documentation, not recalled. Any unrecognized value maps to `unknown`, never `operational`.
- Retired and decommissioned servers are kept and flagged. They are excluded from the current set but remain in history.
- RVTools may contain the same VM in more than one export. Dedupe by `VM UUID` plus `VI SDK UUID`, and record the source export on each row.
- Every row in `relationships` (once Phase 2 writes it) must carry `evidence_source`, `evidence_reference`, and `validation_status`. Phase 1 writes no relationships.
- Raw inputs are never committed. Fixtures are synthetic.

## Unverified join assumptions
These are guesses encoded in fixtures. Passing tests prove only that the code is self-consistent with these guesses, not that the joins are correct against real exports. Confirm each against the real files before relying on the output.

1. Whether `u_server_1` holds a display name or a `sys_id`.
2. What the Axonius `Aggregated: Preferred Config Item ID` value refers to (CMDB `correlation_id`, `object_id`, `asset_tag`, or other).
3. That the RVTools sheet is named `vInfo`.
4. Serial format equivalence between the VMware serial (Axonius VMware-formatted) and the SMBIOS UUID (RVTools).
5. Whether status fields are exported as labels or as numeric codes.
6. Header naming: `source_file_schemas.md` lists Axonius headers with an `Aggregated: ` prefix, while the implementation plan text omits it. The column map uses the schema form; confirm against the real export.

## Tests/Acceptance
Test files in `backend/tests/dependency/`. All SQLite databases are created in `tmp_path`.
- `test_normalize.py` — hostname (case, FQDN to short name), IP, status (labels, numeric retired code, unknown never operational), serial and UUID format, unit conversion.
- `test_matching.py` — each tier resolves its intended case; short-name-only and IP-only conflicts go to review; no merge without a stated tier.
- `test_profile.py` — column, null, duplicate and format-sample output for each fixture file.
- `test_pipeline.py` — fixture ingest produces expected counts; retired look-alike servers are flagged retired; pilot application's four operational servers are present in `servers`.
- `test_dependency_api.py` — TestClient against the fixture directory via env override; the three endpoints return expected shapes.
- Extra cases: numeric retired status code; Axonius duplicate headers; duplicate VM across two RVTools exports; one IP-conflict case; one server present only in RVTools.

Acceptance: `DEPENDENCY_DATA_DIR=tests/fixtures/dependency ../.venv/bin/python scripts/ingest_dependency_data.py` completes and prints a report; no unmatched record is silently dropped; every unresolved identity appears in `match_reviews`.

## Out of scope
- Frontend (all phases).
- Writing relationship edges (Phase 2).
- Shared-resource analysis (Phase 3), classification (Phase 4), decomposition (Phase 5), graph (Phase 6), grouping (Phase 7), BOM and cost (Phase 8).
- Any real source data or real identifiers in the repository.
