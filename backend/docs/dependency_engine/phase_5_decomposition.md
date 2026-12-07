# Phase 5: Application Decomposition

## Goal
Classify the infrastructure behind each application into infrastructure-oriented technical components: Web, Application, Database, Batch, Integration, and Shared platform. This is deliberately not automatic microservice decomposition. Weak evidence produces a `candidate` classification that requires validation.

## Inputs
Source columns are from `source_file_schemas.md`.
- **Server attributes**: `u_server_1.os`, `u_server_1.os_version`, `u_server_1.sys_class_name`; CMDB `os`, `os_version`, `sys_class_name`, `short_description`, `name`, `host_name`, `environment`
- **Application context**: ARM `Technology stack`, `Application type`, `Architecture type`, `Application category`, `Platform`; BA-AS `u_business_application_1.application_type`, `u_business_application_1.short_description`, `u_service_1.service_classification`
- **Axonius attributes**: `Aggregated: Preferred OS: Full String`, `Aggregated: Preferred Device Type`, `Aggregated: Preferred Is Virtual`, `Aggregated: Preferred Asset Name`
- **Phase 1 and 2 tables**: `servers`, `application_services`, `relationships`, `source_records`

## Outputs
**`components` table** (new, matching the plan's data model)
- `component_id`, `application_id`, `component_type` (`Web` / `Application` / `Database` / `Batch` / `Integration` / `Shared platform`), `technology`, `resource_id`, `validation_status` (`confirmed` / `candidate`), `rule_id`, `evidence_source`, `evidence_reference`

**Rule table** (`decomposition_rules`, defined in code with stable IDs)
- Each rule: `rule_id`, match conditions, output component type, validation level, and source fields used.

**Endpoint**
- `GET /dependency/applications/{apm_id}/components` returns the component inventory grouped by tier.

## Tasks
- [ ] Create `backend/app/dependency/decompose.py`.
- [ ] Define the rule table with stable `rule_id` values. Examples of technology keywords (IIS, Nginx, Apache, Java, .NET, Db2, SQL Server, Oracle, PostgreSQL, API gateway, messaging, Kubernetes) are matched only against the listed source fields.
- [ ] Assign `confirmed` only when a verified technology attribute and a service or role attribute agree. Otherwise assign `candidate`.
- [ ] Persist components and their rule IDs.
- [ ] Add response models and the components endpoint.
- [ ] Extend fixtures with technology attributes for the pilot servers and for one Batch-style server with weak evidence.
- [ ] Write tests; `ruff` and `pytest` pass; update `PROGRESS.md`.

## Rules
- Classification uses verified technology attributes, configuration and deployment metadata. Free-text matches alone produce `candidate`.
- A Java process with no stated application role is a `candidate` Application component requiring validation.
- Each component carries `rule_id`, `evidence_source`, and `evidence_reference`.
- Decomposition does not create dependency edges. It describes what is on each server, not how applications connect.
- Retired servers are excluded from the current component inventory.
- Shared platform components are labelled as shared; they do not become application-owned components.

## Tests/Acceptance
Test files in `backend/tests/dependency/` (for example `test_decompose.py`).
- Each rule has at least one positive and one negative test.
- A keyword appearing only in `short_description` yields `candidate`, not `confirmed`.
- Pilot `APM0000001` servers produce components with `rule_id` and evidence; no component is missing a `rule_id`.
- Retired servers do not appear in the current inventory.
- Endpoint returns grouped output; unknown ID returns 404.

## Out of scope
- Dependency edges between components or applications (Phases 4 and 6).
- Migration groups (Phase 7).
- Automatic microservice or container decomposition.
- AI or LLM-based classification. The engine is rule-based.
- Frontend.
