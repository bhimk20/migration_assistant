# Phase 8: Cost BOM Integration

## Goal
Produce a per-application component bill of materials (BOM) that separates dedicated resources from shared resources, with shared cost allocated and flagged. Adapt the BOM into the existing strict input model (`backend/app/estimator/models/spec.py`) so the existing pricing engine (`/recommendations`) can consume it. The pricing engine itself is not changed.

## Inputs
- `servers` (cpu, memory, disk from matched sources: CMDB `cpu_core_count`, `ram`, `disk_space`; Axonius `Aggregated: Preferred Total CPU Cores`, `Aggregated: Preferred Total RAM (GB)`, `Aggregated: Preferred Total Disk Space (GB)`; RVTools `CPUs`, `Memory`, `Total disk capacity MiB`; BA-AS `u_server_1.ram`)
- `components` (Phase 5) and `application_peers` / `shared_resources` (Phase 3)
- `migration_groups` (Phase 7), used only if the architect has accepted a group
- `applications` (environment, criticality)
- Existing spec model `backend/app/estimator/models/spec.py` (strict, `extra="forbid"`)

## Outputs
**Application BOM** (JSON)
- Per application: `application_id`, `dedicated_resources` (list), `shared_resources` (list with `allocation_share`, `allocation_flag`), `connectivity_requirements`, `storage_requirements`, `backup_requirements` (where data is present), `unresolved_sizing` (list), `source_evidence` for each item.
- Allocation: a shared resource is allocated at `1 / N`, where N is the count of distinct current applications using it. Each allocated item carries `allocation_flag = shared_allocation`.

**Spec adapter**
- `to_architecture_spec(bom) -> ArchitectureSpec` (or the spec input model used by `/recommendations`), with regions and component types mapped to existing neutral names.

**Endpoint**
- `GET /dependency/applications/{apm_id}/bom` returns the BOM JSON.
- Optional, if it is part of the acceptance: `GET /dependency/applications/{apm_id}/bom/spec` returns the adapted spec.

## Tasks
- [ ] Create `backend/app/dependency/bom.py`.
- [ ] Select sizing values from matched sources using a documented precedence. Record which source supplied each value.
- [ ] Leave a value unset and record it in `unresolved_sizing` when no source supplies it. Never substitute zero.
- [ ] Separate dedicated from shared resources; compute `1 / N` allocation for shared resources; exclude retired and decommissioned servers.
- [ ] Implement the adapter to the strict spec model. Run the adapted output through the spec model's validation.
- [ ] Add response models and the BOM endpoint (and spec endpoint if included).
- [ ] Write tests; `ruff` and `pytest` pass; the existing pricing tests still pass unchanged; update `PROGRESS.md`.

## Rules
- A missing sizing value is reported as unpriced or unresolved, never as zero. This follows the repository invariant that unpriced items are never reported as zero.
- Shared resources are never fully attributed to one application. Allocation is `1 / N` and flagged.
- Retired and decommissioned servers are excluded from the BOM unless explicitly requested.
- Every BOM item carries `source_evidence` (source file and record).
- Shared infrastructure allocation is an estimate and is labelled as such in the output.
- The adapter produces only valid input to the existing spec model; it never bypasses validation.
- No change to `backend/app/estimator/engine` or `backend/app/estimator/providers` is made in this phase.

## Tests/Acceptance
Test files in `backend/tests/dependency/` (for example `test_bom.py`).
- Pilot `APM0000001` BOM lists four dedicated servers and no retired servers.
- An Alpha server shared by two applications is allocated at 1/2 and flagged.
- A server with missing CPU or RAM produces an `unresolved_sizing` entry and no zero value.
- Adapted spec validates against the strict spec model (round-trip test).
- Existing pricing tests and the `/recommendations` route still pass with no changes.
- BOM endpoint returns expected structure; unknown ID returns 404.

## Out of scope
- Changes to the pricing engine, price providers or Azure handlers.
- Savings analysis beyond what the existing engine provides.
- Networking and backup price modelling, beyond recording the requirement.
- Architect review workflow (Phase 7 and frontend).
- Frontend.
