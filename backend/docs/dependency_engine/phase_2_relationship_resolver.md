# Phase 2: Relationship Resolver

## Goal
Build the normalized application-to-service-to-server relationship set from ServiceNow BA-AS data, supported by VISUAL-GROUP references, and resolve any application ID into its services, current servers, retired servers (history) and unresolved references.

## Inputs
Source columns are from `source_file_schemas.md`. Phase 1 must be complete (normalized `applications`, `application_services`, `servers`, `source_records`).

**BA-AS-A-SERVER** (primary)
- `u_business_application_1.number` (APM ID), `u_business_application_1`
- `u_rel_business_application_1_service_1.type` (raw relationship type, kept as-is)
- `u_service_1`, `u_service_1.number` (BSN ID)
- `u_rel_service_1_server_1.type` (raw relationship type, kept as-is)
- `u_server_1`, `u_server_1.fqdn`, `u_server_1.ip_address`, `u_server_1.serial_number`, `u_server_1.hardware_status`, `u_server_1.environment`
- Source row number for every row used.

**VISUAL-GROUP** (supporting)
- `OID`, `POID`, `Latest_Ref`, `Contains_Ref_List`, `Dependencies_Ref_List`, `Parents_Ref_List`, `Number`, `Hostname`, `Name`

**Phase 1 tables**: `applications`, `application_services`, `servers`, `source_records`, `match_reviews`.

## Outputs
**`relationships` rows** (table created in Phase 1)
- `APM -> BSN`, `rel_type = CONSUMES_SERVICE`, from BA-AS business-application to service rows.
- `BSN -> server`, `rel_type = DEPENDS_ON`, from BA-AS service-to-server rows.
- `OID / POID / Contains_Ref_List / Dependencies_Ref_List / Parents_Ref_List` edges from VISUAL-GROUP, with `validation_status = inferred`.
- Each row keeps `rel_type_raw` and `evidence_reference` (source file and row).

**Resolver result** (`resolve(apm_id)`)
- `application`: ID, name, environment, criticality.
- `services`: list of BSN IDs with names.
- `servers_current`: operational servers linked through those services.
- `servers_retired`: retired or decommissioned servers, shown separately.
- `unresolved`: references that did not match a `servers` or `application_services` record.

**Endpoint**
- `GET /dependency/applications/{apm_id}` returns the resolver result with evidence for each edge.

## Tasks
- [ ] Create `backend/app/dependency/resolver.py`.
- [ ] Parse BA-AS rows into APM-to-BSN and BSN-to-server edges, keeping raw relationship type and source row.
- [ ] Parse VISUAL-GROUP reference lists into supporting edges with `validation_status = inferred`.
- [ ] Implement `resolve(apm_id)` with the split between current and retired servers.
- [ ] Record unresolved references (no matching server or service record) instead of dropping them.
- [ ] Add the Pydantic response models to `backend/app/dependency/models.py`.
- [ ] Add `GET /dependency/applications/{apm_id}` to `dependency_routes.py`.
- [ ] Extend `build_fixtures.py` with BA-AS and VISUAL-GROUP rows for the pilot application and its two retired look-alike servers.
- [ ] Write tests (see Tests/Acceptance).
- [ ] `ruff check` and `pytest` pass; update `PROGRESS.md`.

## Rules
- Every edge carries `evidence_source`, `evidence_reference`, and `validation_status`. BA-AS edges are `confirmed` (explicit ServiceNow relationship). VISUAL-GROUP edges are `inferred`.
- Keep the original relationship type text (`rel_type_raw`) alongside the normalized `rel_type`.
- Retired and decommissioned servers are never removed from the graph data. They are excluded from the current set only.
- An unresolved reference is reported, never silently dropped and never guessed by name similarity.
- The resolver creates no `application -> application` edges.
- Resolution uses exact IDs, not fuzzy name matching.

## Tests/Acceptance
Test files in `backend/tests/dependency/` (for example `test_resolver.py`). Use `tmp_path` databases built from fixtures.
- Pilot application `APM0000001` resolves to exactly one service `BSN0000001`.
- Pilot resolves to four operational servers: `appsrv01`, `appsrv02`, `dbsrv01`, `dbsrv02`.
- The two retired look-alike servers are excluded from `servers_current` and present in `servers_retired`.
- Raw relationship type text is preserved on each edge.
- A reference to a missing server appears in `unresolved`.
- VISUAL-GROUP edges have `validation_status = inferred`.
- No edge in the output connects two application IDs.
- `GET /dependency/applications/APM0000001` returns the expected structure; an unknown ID returns 404.

## Out of scope
- Shared-resource detection across applications (Phase 3).
- Confirmed versus potential classification (Phase 4).
- Component classification (Phase 5), graph traversal (Phase 6), grouping (Phase 7), BOM and cost (Phase 8).
- Validating the join assumptions in Phase 1 (those are checked against real files, not fixtures).
- Frontend.
