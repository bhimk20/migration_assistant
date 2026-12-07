# Phase 7: Migration Groups

## Goal
Produce rule-based, explainable migration group recommendations for each application, based on the dependency evidence from earlier phases. Recommendations are proposals subject to architect review. Shared infrastructure alone never forces applications into the same group.

## Inputs
- `dependency_classification` (Phase 4), including category and evidence
- `shared_resources` and `application_peers` (Phase 3)
- `components` (Phase 5), in particular `Database` and `Shared platform` components
- `relationships` and graph results (Phase 6)
- `applications`, including ARM `Business criticality` and `Architecture type`
- ARM `Application category` and `Platform` where relevant

## Outputs
**`migration_groups` table** (matches the plan's data model)
- `group_id`, `application_id`, `related_application_id`, `reason`, `evidence` (list of `relationships` or `shared_resources` references), `recommendation`, `rule_id`, `review_status` (always `proposed` on creation)

**Recommendation rules** (from the plan, each with a stable `rule_id`)
| Condition | Recommendation |
| :--- | :--- |
| Confirmed critical application dependency | Assess coordinated migration |
| Shared database with tightly coupled data access | Investigate joint migration |
| Shared application server | Evaluate separation or coordinated migration |
| Shared network infrastructure | Assess connectivity and routing impacts |
| Shared monitoring infrastructure | Plan monitoring continuity |
| No identified dependency | Independent migration may be feasible, subject to validation |

**Endpoints** (proposed paths)
- `GET /dependency/applications/{apm_id}/migration-groups` returns recommendations with evidence.
- `GET /dependency/exports/findings.xlsx` returns an Excel export of relationships, shared resources and recommendations (openpyxl).

## Tasks
- [ ] Create `backend/app/dependency/grouping.py`.
- [ ] Implement each rule as a pure function over Phase 3 to 6 outputs, with a stable `rule_id`.
- [ ] Ensure shared infrastructure alone produces only an assessment recommendation, never a group membership.
- [ ] Set `review_status = proposed` on all new rows; no code path sets `reviewed` or `approved`.
- [ ] Add the Excel export using openpyxl; add openpyxl sheets for relationships, shared resources, and recommendations.
- [ ] Add response models and endpoints.
- [ ] Extend fixtures with one confirmed critical application dependency case (synthetic) to test the first rule.
- [ ] Write tests; `ruff` and `pytest` pass; update `PROGRESS.md`.

## Rules
- Every recommendation is explainable: `rule_id`, `reason`, and at least one evidence reference.
- Shared infrastructure alone never forces two applications into the same migration group.
- Multiple applications using the same monitoring platform are not grouped solely for that reason. They receive a monitoring-continuity recommendation.
- Unknown dependencies (Phase 4 Unknown category) do not produce "independent" recommendations; they produce a validation recommendation.
- `review_status` starts as `proposed`. The engine does not approve recommendations.
- Recommendations are not used as inputs to the cost engine without architect review (Phase 8 must only consume reviewed or explicitly accepted groups).

## Tests/Acceptance
Test files in `backend/tests/dependency/` (for example `test_grouping.py`).
- Each rule has a positive test and a negative test.
- A shared server alone between two applications yields an assessment recommendation and no group membership.
- Confirmed critical dependency fixture yields a coordinated-migration recommendation with its evidence.
- Pilot `APM0000001` has no migration group unless a fixture adds one; it yields the "independent, subject to validation" outcome only if no evidence exists and no Unknown entries remain unresolved. (Pilot has Unknown monitoring evidence, so it must not be labelled independent.)
- All new rows have `review_status = proposed`.
- Excel export opens and contains the expected sheets.
- Unknown ID returns 404.

## Out of scope
- Migration sequencing and wave planning.
- Risk scoring beyond rule-based recommendations.
- Approval workflow or any reviewer UI (frontend is out of scope).
- Cost estimation (Phase 8).
