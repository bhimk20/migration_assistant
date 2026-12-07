# Phase 4: Dependency Classification

## Goal
Classify every candidate application-level relationship into one of three evidence categories: Confirmed, Potential, or Unknown. Produce an evidence-based dependency matrix per application. Make clear that a shared resource is not a confirmed dependency.

## Inputs
Outputs of Phases 1 to 3:
- `relationships` (BA-AS `CONSUMES_SERVICE`, `DEPENDS_ON`, and VISUAL-GROUP inferred edges)
- `application_peers` and `shared_resources` (Phase 3)
- `applications`, `application_services`, `servers`
- Source columns for context: BA-AS `u_rel_business_application_1_service_1.type`, `u_rel_service_1_server_1.type`; VISUAL-GROUP `Dependencies_Ref_List`, `Contains_Ref_List`, `Parents_Ref_List`; ARM `Business criticality`
- Monitoring-target data, if present. The source files listed in `source_file_schemas.md` do not contain monitoring-target fields, so Category C is driven by absence of evidence.

## Outputs
**`dependency_classification` table** (new)
- `source_id`, `target_id`, `category` (`confirmed` / `potential` / `unknown`), `relationship_basis` (for example `ServiceNow app-to-app`, `shared server`, `VISUAL-GROUP grouping`, `missing monitoring evidence`), `evidence_source`, `evidence_reference`, `validation_status`, `reason`

**Dependency matrix** (per application)
- Rows: source, target, relationship, evidence status, evidence reference.

**Endpoint** (proposed path)
- `GET /dependency/applications/{apm_id}/dependency-matrix` returns the matrix grouped by category.

## Tasks
- [ ] Create `backend/app/dependency/classify.py`.
- [ ] Define the Confirmed rule: explicit ServiceNow application-to-application or service-to-service relationship with a source row.
- [ ] Define the Potential rule: shared server or shared database instance (from Phase 3), VISUAL-GROUP grouping, or application-to-server association that is not explicit.
- [ ] Define the Unknown rule: expected evidence is missing (for example database monitoring targets not recorded in any source).
- [ ] Store classifications in `dependency_classification`.
- [ ] Add response models and the matrix endpoint.
- [ ] Extend fixtures so that the pilot has no application-to-application ServiceNow relationship, and one fixture case contains an explicit service-to-service relationship to test the Confirmed rule.
- [ ] Write tests; `ruff` and `pytest` pass; update `PROGRESS.md`.

## Rules
- Every classified edge carries `evidence_source`, `evidence_reference`, and `validation_status`.
- A confirmed shared database instance is not a confirmed application-to-application dependency. Shared infrastructure is at most Potential.
- An observed network connection is not automatically a business dependency. It is recorded as evidence and needs validation.
- Absence of evidence is Unknown, never Confirmed and never No dependency.
- The engine never creates a Confirmed application-to-application dependency from shared infrastructure alone.
- Matrix output is labelled with its category; categories are not summed or merged.

## Tests/Acceptance
Test files in `backend/tests/dependency/` (for example `test_classify.py`).
- Pilot `APM0000001` has zero Confirmed application-to-application dependencies.
- Pilot shows Unknown entries for missing database monitoring-target evidence.
- Alpha, Beta and Gamma pairs sharing a server are classified Potential, not Confirmed.
- The explicit service-to-service fixture case is classified Confirmed and carries its source row.
- No classification has an empty `evidence_reference`.
- Matrix endpoint returns grouped output; unknown ID returns 404.

## Out of scope
- Application decomposition into tiers (Phase 5).
- Graph traversal and depth (Phase 6).
- Migration recommendations (Phase 7).
- Network telemetry or endpoint attribution (not in current source set).
- Frontend.
