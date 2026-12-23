# AVM Development Task Board and AI Work Log

> **Purpose:** Give developers and AI coding agents one source of truth for implementation status, next steps, decisions, and who performed each work session.
>
> **Last updated:** 2026-12-23  
> **Board owner:** Project maintainer (TBD)

## How every developer/AI should use this file

1. Read this file, the root [README](README.md), and the relevant product/API documents before changing code.
2. Work on one task ID at a time. Update its status and acceptance criteria in this file as work progresses.
3. Append one entry to the work log for every meaningful AI/developer session. Record the AI/tool and model only when known; otherwise write `not captured` rather than guessing.
4. Mark a task `DONE` only after its acceptance criteria and relevant tests pass. Include test evidence and the commit hash.
5. If blocked by a product/security decision, mark `BLOCKED`, name the decision, and do not invent an approval.
6. Never log passwords, tokens, private keys, customer data, real target lists, or sensitive vulnerability evidence.
7. Keep API/docs and implementation status synchronized. A planned endpoint is not implemented until code and tests prove it.

## Status definitions

| Status | Meaning |
|:---|:---|
| `DONE` | Implemented, reviewed, relevant checks passed, and commit recorded. |
| `IN_PROGRESS` | Work has started; acceptance is not yet complete. |
| `NEXT` | Highest-priority task ready to start. Keep one task at this status. |
| `PLANNED` | Approved direction, but not started or sequenced next. |
| `BLOCKED` | Cannot proceed safely until a named decision/dependency is resolved. |

## Current board

| ID | Task | Priority | Status | Acceptance / dependency |
|:---|:---|:---:|:---|:---|
| DEV-001 | Product documentation baseline and API proposal | P0 | `DONE` | Product/V1 documentation exists; API proposal distinguishes source routes from inferred candidates; links validated. Commit `b8b72d9`. |
| DEV-002 | Django backend foundation and tenant-scoped asset API | P0 | `DONE` | Tenant membership and roles; asset list/create/detail/update; tenant isolation; validation; migrations; 8 tests pass. Commit `9db0d22`. |
| DEV-003 | Enable configured API request throttles | P1 | `DONE` | Anonymous/user throttle classes enabled; Django checks and 8 tests pass. Commit `03e017c`. |
| DEV-004 | Authorization/scope records and approve/revoke workflow | P0 | `DONE` | Tenant-bound evidence, explicit scope/exclusions, validity, approve/reject/revoke, no self-approval, append-only transition events, and tenant/role/transition tests. No scan execution was added. 18 backend tests pass. Commit `3fec93c`. |
| DEV-005 | Audit events and tenant membership API | P0 | `DONE` | Tenant-admin membership read/create/update; last-active-admin protection; tenant-scoped read-only audit API; audit records for asset, membership, and authorization mutations; 26 backend tests pass. Commit `b82d5d0`. |
| DEV-006 | Select and integrate production identity provider (OIDC) | P0 | `BLOCKED` | Product owner must select provider and deployment/redirect/session policy. Current API uses Django sessions only; do not claim OIDC support. |
| DEV-007 | Frontend foundation and asset inventory screens | P1 | `DONE` | Next.js/React/TypeScript workspace; Django same-origin API proxy; tenant selection and CSRF/session bootstrap; asset inventory and authorization request/review UIs; filters, pagination, loading/empty/error/session/mobile states. Frontend lint/build and 31 backend tests pass. Prototype only; OIDC remains separate. Commits `6444714`, `c66e8e8`. |
| DEV-008 | Versioned OpenAPI contract for implemented APIs | P1 | `DONE` | Generated OpenAPI 3.0.3 from implemented routes/serializers; schema route/operation test and CI drift validation pass. Commit `b609eff`. |
| DEV-009 | Safe scan-job orchestration and lab-only adapter | P0 | `BLOCKED` | Requires DEV-004, explicit lab authorization, scanner/tool/license selection, threat review, worker isolation and egress/resource controls. Never scan an unapproved target. |
| DEV-010 | V1.1 vulnerability intelligence, risk priority, and verification | P1 | `IN_PROGRESS` | Vulnerability catalog (`VulnerabilityRecord`), tenant-configurable SLA tiers (`TenantSlaPolicy`, default 7/30/90/180d), explainable `RiskAssessment` + scoring service (kept separate from `Finding.source_severity`), APIs & migration 0007 implemented; 65 backend tests pass. Automated feed sync & rescan verification remain pending (verification awaits DEV-009). |
| DEV-011 | Run local API docs without Docker | P1 | `DONE` | Debug mode uses SQLite; start Django locally and open Swagger/OpenAPI without login; API data routes retain authentication. Both docs endpoints returned HTTP 200. Commit `8d0f0e2`. |
| DEV-012 | Findings API with triage and assignment | P0 | `DONE` | Tenant-scoped finding list/detail/PATCH; source severity, confidence, and provenance read-only; enforced triage status transitions, assignment (active tenant member only), resolution note required on close, reopen path; no scan execution and no "verified" status. 45 backend tests pass, OpenAPI regenerated, API.md evidence synced. Commit `e76cc56`. |
| DEV-013 | Manual remediation API | P1 | `DONE` | Depends on DEV-012. Remediation list/create/detail/PATCH with manual assignment (active tenant member only), enforced status transitions, required resolution note on close, optional manual due_date, reopen path, audit events, and OpenAPI regen; no "verified" status and no automated SLA calculation in V1. 59 backend tests pass. |
| DEV-014 | Asset Management module and 10-section product navigation | P1 | `DONE` | Typed asset views (servers, workstations, network devices, cloud, web applications), discovery/groups placeholders, workstation/network_device backend types with migration and OpenAPI regen, 10-section collapsible nav with Soon badges, full breadcrumbs. 31 backend tests, tsc, and next build pass. Commits `9efa159`, `f9f31f2`. |

## Decision log

| ID | Decision / open question | State | Owner / next action |
|:---|:---|:---|:---|
| DEC-001 | Django REST Framework and PostgreSQL are the initial backend direction. | Proposed; code currently uses Django REST Framework and supports PostgreSQL configuration. | Revisit if implementation or deployment evidence requires a change. |
| DEC-002 | Initial API authentication uses Django sessions; production OIDC provider is not selected. | Open | Product/engineering to choose provider and integration model before production authentication work. |
| DEC-003 | Active scanning is prohibited until authorization/scope enforcement, worker isolation, explicit lab approval, and scanner/tool review are complete. | Required safety gate | Security owner to approve DEV-009 acceptance before any scan execution. |
| DEC-004 | Frontend stack remains a proposal from the idea (React/TypeScript/Next.js). | Used as a reversible local prototype; production identity and deployment remain open. | Revisit before external release. |
| DEC-005 | Requesters cannot approve their own authorization; only tenant admins can approve/reject; requester or tenant admin can revoke an approval. | Implemented as the V1 default; product/security owner should confirm before pilot. | Review role separation policy before external deployment. |
| DEC-006 | The tenant must retain at least one active administrator; membership deletion is disabled; only superusers can provision initial tenants/memberships in Django admin. | Enforced by the membership API/admin boundary. | Review before production onboarding and document break-glass ownership. |
| DEC-007 | OpenAPI 3.0.3 is generated from Django REST Framework routes/serializers with drf-spectacular and checked against the committed schema in CI. | Implemented; schema endpoint and CI drift check are active. | Update the contract only with implementation changes and passing schema validation. |

## Work log

Append newest entries at the bottom. Keep each entry concise and link the relevant task IDs/commit.

### Log entry template

```text
### YYYY-MM-DD — <short work summary>
- Task IDs: DEV-xxx
- Contributor: <human name or AI assistant/tool>
- AI model: <exact model if known; otherwise “not captured”>
- Changes: <what changed>
- Files/areas: <workspace-relative paths>
- Validation: <tests/checks and result>
- Commit: <hash or “not committed”>
- Decisions/blockers: <decision ID, blocker, or “none”>
```

### 2026-12-23 — Product docs and API proposal

- **Task IDs:** DEV-001
- **Contributor:** GitHub Copilot (VS Code coding agent)
- **AI model:** GPT-6 Luna
- **Changes:** Created the product baseline, V1 planning set, API proposal, and delivery handoff documents; reviewed scope consistency and synchronized V1/V1.1 boundaries.
- **Files/areas:** `docs/AVM/`, `docs/idea.md`
- **Validation:** 24 AVM Markdown files; no broken local links; architecture filename validation passed.
- **Commit:** `b8b72d9`
- **Decisions/blockers:** Market sizing, pricing, OIDC provider, release dates, and production requirements remain open.

### 2026-12-23 — Tenant-scoped asset API foundation

- **Task IDs:** DEV-002
- **Contributor:** GitHub Copilot (VS Code coding agent)
- **AI model:** GPT-6 Luna
- **Changes:** Added Django/DRF project setup, tenant and membership models, role-protected asset API, validation, PostgreSQL environment configuration, migrations, and tenant-isolation tests. No scanner execution or OIDC integration was added.
- **Files/areas:** `.gitignore`, `README.md`, `requirements.txt`, `backend/`
- **Validation:** Django system check passed; 8 tests passed; migration drift check passed; workspace diagnostics clear.
- **Commit:** `9db0d22`
- **Decisions/blockers:** Session authentication is initial-only; production OIDC selection remains blocked under DEC-002.

### 2026-12-23 — API throttling

- **Task IDs:** DEV-003
- **Contributor:** GitHub Copilot (VS Code coding agent)
- **AI model:** GPT-6 Luna
- **Changes:** Activated configured DRF anonymous and authenticated-user throttles and synchronized the API draft with implemented asset routes.
- **Files/areas:** `backend/config/settings.py`, `docs/AVM/API.md`
- **Validation:** Django system check passed; 8 tests passed; migration drift check passed; API documentation links validated.
- **Commit:** `03e017c` (throttle change); API doc tracked in `b8b72d9`.
- **Decisions/blockers:** Tune limits with workload evidence before production.

### 2026-12-23 — Authorization and scope approval workflow

- **Task IDs:** DEV-004
- **Contributor:** GitHub Copilot (VS Code coding agent)
- **AI model:** GPT-6 Luna
- **Changes:** Added tenant-bound authorization requests, explicit scope/exclusion validation, validity windows, admin approve/reject, requester/admin revoke, no self-approval, and read-only lifecycle events. No scan execution was added.
- **Files/areas:** `backend/apps/core/`, `docs/AVM/API.md`, `README.md`
- **Validation:** Django system check passed; 18 tests passed; migration drift check passed; workspace diagnostics clear.
- **Commit:** `3fec93c`
- **Decisions/blockers:** DEC-005 is the implemented default and requires product/security review before pilot. Scanner work remains blocked by DEC-003/DEV-009.

### 2026-12-23 — Tenant membership administration and platform audit

- **Task IDs:** DEV-005
- **Contributor:** GitHub Copilot (VS Code coding agent)
- **AI model:** GPT-6 Luna
- **Changes:** Added tenant-admin membership list/create/update, last-active-admin protection, tenant-scoped read-only audit list/detail for admins and auditors, transactional audit records for asset/membership/authorization mutations, and superuser-only provisioning/read-only admin safeguards.
- **Files/areas:** `backend/apps/core/`, `docs/AVM/API.md`, `README.md`
- **Validation:** Django system check passed; 26 tests passed; migration drift check passed; workspace diagnostics clear; 27 Markdown links checked with no broken links.
- **Commit:** `b82d5d0`
- **Decisions/blockers:** DEC-006 requires operational review; audit metadata intentionally avoids raw scope/evidence contents. Scanner remains blocked under DEC-003.

### 2026-12-23 — OpenAPI contract and CI drift validation

- **Task IDs:** DEV-008
- **Contributor:** GitHub Copilot (VS Code coding agent)
- **AI model:** GPT-6 Luna
- **Changes:** Added drf-spectacular OpenAPI 3.0.3 generation, staff-only schema/Swagger routes, stable operation IDs, tenant/CSRF header documentation, a checked-in schema artifact, and CI schema drift validation.
- **Files/areas:** `backend/config/`, `backend/apps/core/`, `docs/AVM/openapi.yaml`, `docs/AVM/API.md`, `.github/workflows/backend.yml`
- **Validation:** Django check passed; 27 tests passed; migration drift check passed; schema validation and generated-file diff passed; workflow YAML parsed; 27 Markdown links checked with no broken links.
- **Commit:** `b609eff`
- **Decisions/blockers:** OIDC and scan execution remain out of contract until their blocked decisions/acceptance gates are resolved.

### 2026-12-23 — V1 asset inventory frontend prototype

- **Task IDs:** DEV-007
- **Contributor:** GitHub Copilot (VS Code coding agent)
- **AI model:** GPT-6 Luna
- **Changes:** Added a responsive Next.js/React workspace backed by Django APIs, CSRF/session bootstrap, tenant selector, asset create/update and authorization request/review screens, type/status filters, client text filter, criticality sort, backend pagination, and API/session/empty/error states. Fixed a missing assessment-page icon import found in browser verification. No OIDC or scanner UI was added.
- **Files/areas:** `frontend/`, `backend/config/`, `backend/apps/core/tests.py`, `.github/workflows/backend.yml`, `README.md`, `docs/AVM/API.md`
- **Validation:** `npm run lint` and `npm run build` passed; Django checks and 31 tests passed; migration parity and OpenAPI drift passed; asset and assessment routes checked at desktop/mobile sizes; API docs endpoints returned HTTP 200; no broken Markdown links.
- **Commit:** `6444714`.
- **Decisions/blockers:** DEC-004 is a reversible prototype selection only. OIDC stays blocked under DEC-002; no API write can work until a session and tenant membership exist.

### 2026-12-23 — Run local API and Swagger docs without Docker

- **Task IDs:** DEV-011
- **Contributor:** GitHub Copilot (VS Code coding agent)
- **AI model:** GPT-6 Luna
- **Changes:** Enabled anonymous read-only schema/Swagger access only in `DEBUG=true`, kept non-debug access staff-only, documented a SQLite-based local run flow, and started the development server.
- **Files/areas:** `backend/config/urls.py`, `backend/apps/core/tests.py`, `README.md`
- **Validation:** Django system check passed; 28 tests passed; migration check passed; Swagger UI and OpenAPI schema both returned HTTP 200 locally.
- **Commit:** `8d0f0e2`.
- **Decisions/blockers:** Development server is running at `http://127.0.0.1:8000/`; stop the process with Ctrl+C in its terminal when finished.

### 2026-12-23 — Gate asset writes on an authenticated tenant session

- **Task IDs:** DEV-007
- **Contributor:** GitHub Copilot (VS Code coding agent)
- **AI model:** GPT-6 Luna
- **Changes:** Disabled asset-create entry points until the tenant inventory request succeeds; this avoids presenting an available write action to unauthenticated users.
- **Files/areas:** `frontend/app/assets/page.tsx`
- **Validation:** Frontend lint/build passed; browser confirms session prompt, no runtime crash, and disabled create action without a session.
- **Commit:** `c66e8e8`.
- **Decisions/blockers:** API continues to enforce authentication and tenant permissions server-side; this is only a usability guard.

### 2026-12-23 — README screenshot gallery

- **Task IDs:** DEV-007
- **Contributor:** OpenCode
- **AI model:** opencode/mimo-v2.6-flash-free
- **Changes:** Added product screenshots to the README (overview, asset inventory, assessments, assessments session state, and mobile views), corrected swapped screenshot filenames with `git rename`, and referenced every image from the "What it looks like" section.
- **Files/areas:** `README.md`, `images/`
- **Validation:** Relative image links verified in rendered README; pushed to `main`.
- **Commit:** `5f53f91`, `59fbc9d`
- **Decisions/blockers:** none

### 2026-12-23 — Docs capability-gap closure

- **Task IDs:** DEV-001
- **Contributor:** OpenCode
- **AI model:** opencode/mimo-v2.6-flash-free
- **Changes:** Audited the eight must-have product capabilities against the docs and closed three gaps: Smart remediation (CVE-derived recommended fixes), continuous network/cloud discovery wording, and severity-based SLA tiers (Critical 7d / High 30d / Medium 90d / Low 180d). Updated idea.md, product/release plan, feature menu, and API boundary consistently.
- **Files/areas:** `docs/idea.md`, `docs/AVM/6、Ariba Vulnerability Manager-产品与版本规划.md`, `docs/AVM/10、Ariba Vulnerability Manager-功能菜单与版本规划.md`, `docs/AVM/API.md`
- **Validation:** Grep confirms all eight capabilities are now documented across the planning set; no link changes.
- **Commit:** `3fdfe2b`
- **Decisions/blockers:** SLA day values are source-idea proposals and tenant-configurable; they are not customer commitments.

### 2026-12-23 — Asset Management module and manager plan doc

- **Task IDs:** DEV-014, DEV-001
- **Contributor:** OpenCode + GitHub Copilot (VS Code coding agent)
- **AI model:** opencode/mimo-v2.6-flash-free; GPT-6 Luna
- **Changes:** Added workstation/network_device asset types (migration + OpenAPI regen); extracted shared AssetInventory with typed views (servers, workstations, network-devices, cloud, web-applications) plus discovery/groups placeholders; landed the 10-section collapsible product navigation with Soon badges and full breadcrumbs; wrote management review doc 11 (10-module IA, Infrastructure VM vs Web App & API Security two-layer plan, release mapping, implementation status, six open decisions) and synced docs index.
- **Files/areas:** `backend/apps/core/`, `frontend/`, `docs/AVM/`
- **Validation:** 31 backend tests pass; `tsc --noEmit` and `next build` pass (14 routes); local doc links validated.
- **Commit:** `9efa159`, `f9f31f2`
- **Decisions/blockers:** Doc 11 decision items: two-layer confirmation, brand unification (AVM vs "Ariba Web Security" UI copy), OIDC selection, lab/scanner approval, SLA values, release dates.

### 2026-12-23 — Findings triage API (DEV-012)

- **Task IDs:** DEV-012
- **Contributor:** OpenCode
- **AI model:** opencode/mimo-v2.6-flash-free
- **Changes:** Added the Finding model (immutable source provenance fields, triage status lifecycle with enforced transitions, required resolution note on resolved/false_positive, reopen to triaged, no "verified" status in V1) with migration 0005; FindingSerializer (PATCH-only: status/assignee/resolution note; assignee must be an active tenant member); FindingRolePermission (members read, admin/analyst write, asset owner on owned assets); FindingViewSet with tenant-scoped list/detail/PATCH, status/severity/asset filters, and finding.updated audit carrying changed_fields; registered the router with findings_list/findings_retrieve/findings_partial_update operation IDs; 14 new tests; regenerated OpenAPI and synced API.md evidence statuses.
- **Files/areas:** `backend/apps/core/` (models, migrations, serializers, permissions, views, urls, tests), `docs/AVM/openapi.yaml`, `docs/AVM/API.md`
- **Validation:** 45 backend tests pass; `spectacular --validate` passes and the regenerated contract matches the checked-in artifact.
- **Commit:** `e76cc56`
- **Decisions/blockers:** No create endpoint (findings enter via assessment intake once scanning is approved under DEC-003); verification status remains V1.1 per DEV-010.

### 2026-12-23 — Manual remediation API (DEV-013)

- **Task IDs:** DEV-013
- **Contributor:** Antigravity
- **AI model:** Gemini Helium (Medium)
- **Changes:** Added the Remediation model (linked to Finding, manual due_date, enforced status transitions, required resolution note on resolved/accepted_risk/exception, reopen path, no "verified" status in V1) with migration 0006; RemediationSerializer (finding immutable after create, active-tenant-member assignee check, new tasks must start as open); RemediationRolePermission (members read, admin/analyst create & update, asset owner updates remediations for owned assets); RemediationViewSet with tenant-scoped list/create/detail/PATCH, validated status/finding/assigned_to filters, and remediation.created/remediation.updated audit events; registered router with OpenAPI operation IDs; 14 new tests; regenerated OpenAPI and synced API.md.
- **Files/areas:** `backend/apps/core/` (models, migrations, serializers, permissions, views, urls, tests), `docs/AVM/openapi.yaml`, `docs/AVM/API.md`, `DEV_TASKS.md`
- **Validation:** 59 backend tests pass (0.869s); Django system check clean; `spectacular --validate` passes and updated `docs/AVM/openapi.yaml`.
- **Commit:** not committed
- **Decisions/blockers:** Automated SLA calculation and rescan verification remain V1.1 per DEV-010.

### 2026-12-23 — Connect /findings and /remediation UI to real APIs

- **Task IDs:** DEV-012, DEV-013
- **Contributor:** Antigravity
- **AI model:** Gemini Helium (Medium)
- **Changes:** Added Finding and Remediation types and API client helpers to `frontend/lib/api.ts`; replaced `/findings` and `/remediation` placeholders with tenant-scoped Next.js pages featuring filters, pagination, triage/update modals enforcing status transitions and resolution notes, and task creation for remediations; marked both routes as implemented in `AppShell.tsx` (and removed unused `Activity`/`Database` imports); added both modules to the Overview table.
- **Files/areas:** `frontend/lib/api.ts`, `frontend/app/findings/page.tsx`, `frontend/app/remediation/page.tsx`, `frontend/components/AppShell.tsx`, `frontend/app/page.tsx`, `DEV_TASKS.md`
- **Validation:** `npm run lint` (`tsc --noEmit`) passed; `npm run build` passed (16/16 static routes).
- **Commit:** not committed
- **Decisions/blockers:** Findings intake remains gated on DEC-003/DEV-009; automated SLA tiers and rescan verification remain V1.1 (DEV-010).

### 2026-12-23 — V1.1 vulnerability intelligence, risk scoring, and SLA policy foundation (DEV-010)

- **Task IDs:** DEV-010
- **Contributor:** Antigravity
- **AI model:** Gemini Helium (Medium)
- **Changes:** Added `VulnerabilityRecord`, `TenantSlaPolicy` (defaults: 7d/30d/90d/180d, ordering defined), and `RiskAssessment` models; added `backend/apps/core/risk_service.py` with deterministic, explainable scoring that keeps `Finding.source_severity` untouched; added serializers and API endpoints (`/api/v1/vulnerabilities/`, `/api/v1/sla-policies/`, `/api/v1/risk-assessments/`, `POST /api/v1/risk-assessments/evaluate/`) with audit events; added `RiskPriorityEnum` OpenAPI override; added 5 tests; regenerated OpenAPI contract.
- **Files/areas:** `backend/apps/core/` (models, risk_service, serializers, views, urls, migrations, tests), `backend/config/settings.py`, `docs/AVM/openapi.yaml`, `DEV_TASKS.md`
- **Validation:** 65 backend tests pass; `spectacular --validate` passes cleanly with 0 errors and 0 warnings.
- **Commit:** not committed
- **Decisions/blockers:** External feed sync (NVD/CISA KEV/EPSS) and rescan verification remain pending (verification awaits DEV-009/DEC-003).


