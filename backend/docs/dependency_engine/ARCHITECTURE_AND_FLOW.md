# Dependency Engine — Visual Architecture & Data Flow

## 1. File-to-File System Flow

End-to-end data path from raw Excel/CSV files through ingest, SQLite persistence, analysis modules, FastAPI routes, and the React UI.

```mermaid
flowchart TD
    RAW["data/raw/*.xlsx, *.csv"] -->|"scan_data_dir()"| LDR["ingest/loaders.py"]
    UPLOAD["ExcelUploadSidebar.tsx"] -->|"POST /dependency/sources/upload"| API["api.py (/dependency/*)"]
    API -->|"inspect_file_schema()"| SRC["ingest/sources.py"]
    SRC -->|"Accepted -> atomic replace"| RAW
    API -->|"POST /dependency/ingest"| PIP["ingest/pipeline.py"]

    PIP -->|"1. Discover & read once"| LDR
    LDR -->|"Header & column map"| SRC
    LDR -->|"Normalize fields"| NRM["ingest/normalize.py"]
    PIP -->|"2. Profile stream"| PRF["ingest/profile.py"]
    PRF -->|"Writes"| PJSON["dependency.profile.json"]
    PIP -->|"3. Cluster servers"| MAT["ingest/matching.py"]
    PIP -->|"4. Reset & write"| STR["store.py (dependency.sqlite)"]

    PIP -->|"5. Phase 2 edges"| RES["resolver.py"]
    PIP -->|"6. Phase 3 shared"| SHR["shared.py"]
    PIP -->|"7. Phase 4 matrix"| CLS["classify.py"]
    PIP -->|"8. Phase 5 tiers"| DEC["decompose.py"]
    PIP -->|"9. Phase 7 waves"| GRP["grouping.py"]

    RES <--> STR
    SHR <--> STR
    CLS <--> STR
    DEC <--> STR
    GRP <--> STR

    STR --> GRF["graph.py (Phase 6 BFS)"]
    STR --> BOM["bom.py (Phase 8 BOM & Spec)"]
    BOM -->|"ArchitectureSpec"| EST["estimator/models/spec.py"]

    RES --> API
    SHR --> API
    CLS --> API
    DEC --> API
    GRF --> API
    GRP --> API
    BOM --> API
    PJSON --> API
    STR --> API

    API -->|"HTTP /api/dependency/*"| FE_API["frontend/src/features/dependency/api.ts"]
    FE_API --> WS["DependencyWorkspace.tsx"]
    WS -->|"Open in Estimator"| EST_UI["App.tsx (Estimator Mode)"]
```

---

## 2. Upload & Column-Based Schema Detection

All six sources are detected strictly by row-1 column headers in `inspect_file_schema()`, completely ignoring filenames.

```mermaid
flowchart LR
    UI["ExcelUploadSidebar.tsx"] -->|"POST /dependency/sources/upload?filename=..."| VAL["api.py: _sanitize_source_filename()"]
    VAL -->|"Empty / traversal / non-.xlsx,.xlsm,.csv"| ERR400["HTTP 400"]
    VAL -->|"Stream request.stream() to tmp dir"| ZERO{"total_bytes == 0?"}
    ZERO -->|"Yes"| REJ0["HTTP 200 accepted=false"]
    ZERO -->|"No"| INSP["sources.py: inspect_file_schema()"]

    INSP -->|"xlsx/xlsm: openpyxl read_only=True row 1"| MULTI{"Check preferred_sheet (vInfo), then all sheets"}
    INSP -->|"csv: csv.reader row 1"| MATCH{"All required_columns present?"}
    MULTI --> MATCH

    MATCH -->|"Yes"| SRC_TYPE{"Matched SOURCE_SCHEMAS"}
    SRC_TYPE -->|"cmdb: name, fqdn, ip_address, serial_number, install_status, os, cpu_core_count, ram, disk_space"| SINGLE["allow_multiple=False: unlink older file of same source"]
    SRC_TYPE -->|"baas: u_business_application_1*, u_service_1*, u_server_1* (11 cols)"| SINGLE
    SRC_TYPE -->|"axonius: Aggregated: Preferred * (9 cols)"| SINGLE
    SRC_TYPE -->|"rvtools: VM, DNS Name, Primary IP Address, VM UUID, VI SDK UUID, Powerstate, CPUs, Memory, Total disk capacity MiB"| KEEP["allow_multiple=True (vInfo): keep existing files"]
    SRC_TYPE -->|"arm: Number, Name, Install Status, Environment, Business criticality"| SINGLE
    SRC_TYPE -->|"visual_group: CLASS, OID, Name, Contains_Ref_List, Parents_Ref_List"| SINGLE

    SINGLE --> SAVE["os.replace() to data/raw/ -> HTTP 200 accepted=true"]
    KEEP --> SAVE

    MATCH -->|"No"| CLOSE["_closest_match_across_sheets()"]
    CLOSE --> REJ["Discard tmp -> HTTP 200 accepted=false, closest_source, missing_columns"]
```

---

## 3. Streaming Ingest & Server Identity Matching

`loaders.py` streams rows in O(1) memory with column projection, `normalize.py` standardizes identifiers/units, and `matching.py` clusters records via union-find with strict conflict guards.

```mermaid
flowchart TD
    FILE["Raw .xlsx / .xlsm / .csv"] -->|"open_table_stream()"| PROJ["loaders.py: column projection via COLUMN_MAPS"]
    PROJ -->|"rvtools"| DEDUPE["load_rvtools(): dedupe on (VM UUID, VI SDK UUID)"]
    PROJ -->|"cmdb, baas, axonius"| NORM["normalize.py"]
    DEDUPE --> NORM

    NORM -->|"normalize_hostname / ip / serial / to_gb / normalize_status (1=op, 7=retired, else unknown)"| SORT["matching.py: canonical sort (_record_key)"]
    SORT --> T0["Tier 0: serial (high)"]
    T0 --> T1["Tier 1: config_item cross-source (high)"]
    T1 --> T2["Tier 2: fqdn (high)"]
    T2 --> T3["Tier 3: short_name + ip (medium)"]
    T3 --> T4["Unclustered: single_source (low)"]

    T0 & T1 & T2 & T3 --> GUARD{"_would_conflict(): >1 serial or >1 fqdn?"}
    GUARD -->|"Yes"| REFUSE["Refuse union -> MatchReview(identifier_conflict)"]
    GUARD -->|"No"| UNION["_Clusters.union()"]

    UNION --> REV_CHECK{"Post-cluster checks"}
    REV_CHECK -->|"Unmerged same short_name + diff IP"| REV_IP["MatchReview(ip_conflict)"]
    REV_CHECK -->|"Unmerged same short_name + missing IP"| REV_SN["MatchReview(short_name_only)"]
    REV_CHECK -->|"Merged cluster >1 IP (pipeline.py)"| REV_IP
    REV_CHECK -->|"Operational + Retired in cluster"| REV_ST["status=unknown + MatchReview(status_conflict)"]

    UNION --> CANON["Pick canonical fields (identity: cmdb>baas>axonius>rvtools; sizing: axonius>rvtools>cmdb>baas)"]
    CANON --> DB_SRV["store.py: servers + source_records"]
    REFUSE & REV_IP & REV_SN & REV_ST --> DB_REV["store.py: match_reviews"]
```

---

## 4. Relationship Determination & Classification

Confirmed ServiceNow links, inferred Visual Group links, shared-infrastructure peers, and non-overlapping classification rules flow into SQLite without promoting inferred evidence to confirmed.

```mermaid
flowchart TD
    BAAS["baas_rows (single read)"] --> SVC_CHK{"u_service_1.number in application_services?"}
    SVC_CHK -->|"No"| UNRES_S["unresolved_references (ref_type=service)"]
    SVC_CHK -->|"Yes + apm_id"| EDGE_CS["relationships: CONSUMES_SERVICE (confirmed)"]

    BAAS --> SRV_MATCH["match_baas(): 1. by_baas_row -> 2. by_serial -> 3. by_fqdn -> 4. by_short_ip"]
    SRV_MATCH -->|"None"| UNRES_V["unresolved_references (ref_type=server)"]
    SRV_MATCH -->|"Matched resource_id"| EDGE_DO["relationships: DEPENDS_ON (confirmed)"]

    VG["visual_group rows"] --> VG_MAP["match_visual_server(): OID -> by_fqdn -> by_short_unique"]
    VG_MAP --> VG_EDGE["Contains/Dependencies/Parents/POID -> CONTAINS, VISUAL_DEPENDENCY, PARENT_OF (inferred, no app->app)"]

    EDGE_CS & EDGE_DO --> SHR_CALC["shared.py: group by resource_id -> distinct_app_count > 1?"]
    SHR_CALC -->|"operational"| SHR_ACT["shared_resources (is_shared=1) + application_peers (SHARED_INFRASTRUCTURE, inferred)"]
    SHR_CALC -->|"retired / decommissioned"| SHR_RET["shared_resources (is_retired_only=1) + application_peers (is_retired_history=1)"]

    EDGE_CS & EDGE_DO & VG_EDGE & SHR_ACT --> CLS["classify.py: dependency_classification"]
    CLS -->|"ServiceNow app-to-app or svc-to-svc (confirmed)"| CAT_C["category: confirmed"]
    CLS -->|"Active shared_server / shared_db or VISUAL-GROUP grouping"| CAT_P["category: potential (never promoted to confirmed)"]
    CLS -->|"Apps without monitoring evidence"| CAT_U["category: unknown (UNOBSERVED_*_MONITORING_TARGETS)"]
```

---

## 5. Query, Graph, Decomposition & Cost BOM Handoff

FastAPI routes query SQLite (plus the on-demand NetworkX graph and BOM adapter) and feed each React view in `DependencyWorkspace.tsx`.

```mermaid
flowchart LR
    DB[("store.py SQLite + profile.json")] --> R_INV["store.summary / list_reviews / profile.json"]
    DB --> R_RES["resolver.py: resolve()"]
    DB --> R_GRF["graph.py: build_dependency_graph() + BFS (depth 1..6, status)"]
    DB --> R_CLS["classify.py: get_dependency_matrix()"]
    DB --> R_SHR["shared.py: get_application_shared()"]
    DB --> R_DEC["decompose.py: get_application_components()"]
    DB --> R_GRP["grouping.py: recommendations + export_findings_xlsx()"]
    DB --> R_BOM["bom.py: build_application_bom() (1/N shared) -> to_architecture_spec()"]

    R_INV -->|"GET /dependency/inventory/summary, /reviews, /profile"| UI_HDR["DependencyHeader & ReviewsDrawer"]
    R_RES -->|"GET /dependency/applications, /applications/{id}"| UI_OV["ApplicationIdSearch & Overview Tab"]
    R_GRF -->|"GET /dependency/graph/{id}"| UI_GRF["Dependencies -> Graph Tab"]
    R_CLS -->|"GET /dependency/applications/{id}/dependency-matrix"| UI_MAT["Dependencies -> Evidence Matrix Tab"]
    R_SHR -->|"GET /dependency/applications/{id}/shared"| UI_SHR["Dependencies -> Shared Infra Tab"]
    R_DEC -->|"GET /dependency/applications/{id}/components"| UI_CMP["Components Tab"]
    R_GRP -->|"GET /dependency/applications/{id}/migration-groups & /exports/findings.xlsx"| UI_GRP["MigrationGroupsPanel & Export Excel"]
    R_BOM -->|"GET /dependency/applications/{id}/bom & /bom/spec"| UI_BOM["Cost BOM Tab -> App.tsx Estimator"]
```
