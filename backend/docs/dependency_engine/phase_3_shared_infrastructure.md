# Phase 3: Shared Infrastructure

## Goal
For every infrastructure resource, find the application services and business applications that use it. Flag resources used by more than one application, keep the full relationship path, and report the peer applications for each application. Shared infrastructure is recorded as an association, not as a dependency.

## Inputs
Phase 1 and Phase 2 outputs:
- `servers` (canonical `resource_id`, `status`, `hostname`, `fqdn`, `ip_address`)
- `relationships` (BA-AS `APM -> BSN` `CONSUMES_SERVICE` and `BSN -> server` `DEPENDS_ON` rows with evidence)
- `applications`, `application_services`
- `source_records` for evidence lookup (BA-AS `u_server_1`, `u_server_1.serial_number`, `u_server_1.fqdn`)
- `match_reviews`, so that resources with an open identity review can be flagged

No new source columns are required.

## Outputs
**Shared resource table** (`shared_resources`, new in this phase)
- `resource_id`, `distinct_app_count`, `app_ids` (list), `service_ids` (list), `is_shared` (boolean), `identity_status` (matched or in review)

**Peer association rows** (`application_peers`, new in this phase)
- `app_id`, `peer_app_id`, `shared_resource_id`, `path` (APM -> BSN -> server <- BSN <- peer APM), `relationship = SHARED_INFRASTRUCTURE`, `evidence_source`, `evidence_reference`, `validation_status = inferred`

**Endpoint**
- `GET /dependency/applications/{apm_id}/shared` returns, for each shared resource: the resource, peer applications, the full path, evidence, and resource ownership status (`environment`, `support_group` where available).

## Tasks
- [ ] Create `backend/app/dependency/shared.py`.
- [ ] Walk from each current (operational) server to its services, then to the consuming business applications.
- [ ] Count distinct applications per resource and set `is_shared`.
- [ ] Build peer association rows with full paths.
- [ ] Exclude retired and decommissioned servers from current sharing counts, and report them separately as history.
- [ ] Carry resource ownership fields from BA-AS (`u_server_1.environment`, `u_server_1.support_group`) into the response when present.
- [ ] Add response models and the `/shared` endpoint.
- [ ] Extend fixtures with the Alpha, Beta and Gamma application pairs sharing `shrsrv01`, `shrsrv02` and `shrsrv03`, including one resource shared by a retired record only (to test exclusion).
- [ ] Write tests; `ruff` and `pytest` pass; update `PROGRESS.md`.

## Rules
- Shared infrastructure never becomes an `application -> application` dependency. Peer rows use `relationship = SHARED_INFRASTRUCTURE`, not a dependency type.
- Every peer row carries `evidence_source`, `evidence_reference`, `validation_status`, and the full path.
- Shared-resource candidates remain candidates until validated against source records. The response says so.
- Only operational servers count towards sharing. Retired ones are listed as history.
- Resources with an open `match_reviews` item are flagged `identity_status = in review`, not dropped.
- Resolution is by exact ID; no name-based grouping.

## Tests/Acceptance
Test files in `backend/tests/dependency/` (for example `test_shared.py`).
- `shrsrv01` is reported as shared by the Alpha pair; `shrsrv02` by the Beta pair; `shrsrv03` by the Gamma pair.
- Each peer row includes the full path and evidence.
- No `application -> application` row has a dependency relationship type.
- The pilot application `APM0000001` reports no shared resource with a peer application, unless the fixture explicitly adds one.
- A resource shared only through a retired record is not reported as shared.
- A resource in identity review is flagged, not dropped.
- `GET /dependency/applications/{apm_id}/shared` returns the expected structure; unknown ID returns 404.

## Out of scope
- Confirmed versus potential classification (Phase 4), which decides how shared resources are labelled as dependencies.
- Component classification (Phase 5), graph (Phase 6), grouping (Phase 7), BOM and cost (Phase 8).
- Network-level evidence and observed communication.
- Frontend.
