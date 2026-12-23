# Ariba Vulnerability Manager — API Design Draft

> **Purpose:** Explain the generated OpenAPI contract, document implemented API behavior, and track remaining API proposals/decisions.
>
> **Status:** Generated contract for implemented routes; remaining routes are proposals.
> **Version:** 1.0.0
> **Last updated:** 2026-12-23

## 1. Evidence and scope

The repository contains a Django REST backend slice for tenant membership, asset inventory, authorization/scope review, and audit reads. The checked-in [OpenAPI 3.0.3 contract](openapi.yaml) is generated from current routes/serializers and validated in CI. This document distinguishes routes verified in source/tests from endpoint proposals in the [original idea](../idea.md) and inferred candidates. It is not evidence of production deployment/runtime testing.

The implemented backend uses Django REST Framework `SessionAuthentication`, authenticated-user permissions, and active tenant memberships. OIDC is not integrated. See the [V1 PRD](V1/5、Ariba Vulnerability Manager-PRD文档-V1.md) and [system architecture](8、Ariba-Vulnerability-Manager-Architecture.md).

With `DJANGO_DEBUG=true`, the read-only schema and Swagger UI are available without login at `/api/schema/` and `/api/docs/` for local development. In non-debug environments, staff authentication is required. Regenerate the checked-in contract from the `backend/` directory with `python manage.py spectacular --settings=config.test_settings --file ../docs/AVM/openapi.yaml --validate`. CI generates to a temporary file and fails if it differs from the checked-in artifact.

## 2. Original idea endpoint inventory

The paths below are copied from the original project idea. Release mapping is inferred from the current roadmap. Source proposals are not necessarily implemented.

| Method | Proposed path | Purpose in source idea | Target release | Current evidence/status |
|:---|:---|:---|:---|:---|
| `POST` | `/api/v1/assets/` | Register an asset | V1 | Implemented and covered by tests |
| `GET` | `/api/v1/assets/` | List asset inventory | V1 | Implemented and covered by tests |
| `POST` | `/api/v1/scans/` | Create a scan | V1 | Proposed only; not implemented |
| `GET` | `/api/v1/scans/` | List scan history | V1 | Proposed only; not implemented |
| `POST` | `/api/v1/scans/{id}/start/` | Start a scan | V1 | Proposed only; not implemented |
| `POST` | `/api/v1/scans/{id}/cancel/` | Cancel a scan | V1 | Proposed only; not implemented |
| `GET` | `/api/v1/findings/` | List vulnerability findings | V1 | Implemented and covered by tests |
| `GET` | `/api/v1/vulnerabilities/` | List vulnerability records | V1.1 candidate | Proposed only; not implemented |
| `POST` | `/api/v1/remediations/` | Create a remediation record | V1 | Implemented and covered by tests |
| `GET` | `/api/v1/reports/` | Access reports | V1.1 candidate | Proposed only; not implemented |
| `GET` | `/api/v1/integrations/` | Read integration status | V1.2 candidate | Proposed only; not implemented |

**Count:** 11 operations in the original proposal; four routes (assets create/list, findings list, remediations create) are implemented and tested. Release assignments are inferred from the current product roadmap and require approval.

## 3. Implemented API contracts

**Evidence:** `backend/apps/core/urls.py`, `views.py`, `serializers.py`, `tenant_context.py`, `permissions.py`, `authorization_service.py`, `audit.py`, `models.py`, `admin.py`, and `tests.py`. Tests cover tenant boundaries, roles, validation, approval transitions, and audit events. No production runtime was exercised.

### Authentication and tenant context

- Authentication: Django REST Framework `SessionAuthentication`; unsafe session-authenticated requests require a valid CSRF token.
- Every route requires an authenticated user. OIDC/bearer-token authentication is not implemented.
- Tenant context is derived from the user's active `TenantMembership`. If the user has exactly one active membership, it is selected automatically. If there are multiple, send `X-Tenant-ID: <tenant UUID>`.
- Invalid `X-Tenant-ID` format returns `400`; a tenant with no active membership for the user returns `403`.
- Tenant IDs are not serializer fields and cannot select or change the tenant for a write.
- Any active tenant member may read assets. Only `admin` and `analyst` memberships may create or update assets. `asset_owner` and `auditor` are read-only for this API.
- Tenant membership management is restricted to the active tenant `admin` role. Audit-event reads are restricted to `admin` and `auditor` roles.

### CSRF bootstrap support route

`GET /api/csrf/` is a public support route outside the versioned API. It sets an HttpOnly `csrftoken` cookie and returns `{"csrfToken":"…"}` with a masked token for `X-CSRFToken` on unsafe session-authenticated requests. It does not authenticate the caller or grant tenant access. Non-GET methods return `405`.

### Routes and behavior

| Method and path | Request | Success response | Access |
|:---|:---|:---|:---|
| `GET /api/v1/assets/` | Optional `page` query parameter; page size is 50. No search/filter query parameters are implemented yet. | `200`; standard DRF page envelope: `count`, `next`, `previous`, `results` | Any active tenant member; results scoped to selected tenant |
| `POST /api/v1/assets/` | JSON fields below | `201`; created asset representation | Tenant `admin` or `analyst` |
| `GET /api/v1/assets/{id}/` | `id` is the asset UUID | `200`; asset representation | Any active tenant member; foreign-tenant asset is returned as `404` |
| `PUT /api/v1/assets/{id}/` | Full writable asset representation | `200`; updated asset representation | Tenant `admin` or `analyst` |
| `PATCH /api/v1/assets/{id}/` | Partial writable asset representation | `200`; updated asset representation | Tenant `admin` or `analyst` |
| `DELETE /api/v1/assets/{id}/` | Not supported | `405 Method Not Allowed` | Hard deletion is disabled; use `is_active=false` to retire an asset |

### Asset JSON fields

| Field | Type | Required on create | Validation / behavior |
|:---|:---|:---:|:---|
| `name` | string | Yes | Maximum 160 characters |
| `identifier` | string | Yes | Trimmed; maximum 512 characters; case-insensitive unique within a tenant |
| `asset_type` | string enum | Yes | `server`, `workstation`, `network_device`, `web_application`, `cloud_resource`, `container_image`, `other` |
| `criticality` | string enum | No | `low`, `medium`, `high`, `critical`; defaults to `medium` |
| `owner` | integer user ID or `null` | No | If supplied, user must have an active membership in this tenant |
| `is_active` | boolean | No | Defaults to `true`; can be set false to retire an asset |
| `id` | UUID | Response only | Server-generated |
| `source` | string | Response only | Server-controlled; currently `manual` |
| `created_at`, `updated_at` | ISO 8601 timestamp | Response only | Server-generated, UTC-aware |

`tenant`/`tenant_id` are not serializer fields. Unknown input keys are not part of the serializer contract and must not be relied on.

### Error behavior observed from implementation

| Condition | Status |
|:---|:---:|
| Invalid field value or malformed tenant UUID | `400` |
| Multiple memberships without `X-Tenant-ID` | `400` |
| No active membership, unpermitted tenant, or write attempted by read-only role | `403` |
| Asset belongs to a different tenant | `404` |
| Unsupported method such as `DELETE` | `405` |
| Missing authentication | Rejected by DRF permission enforcement; exact response may depend on authentication headers/client |

Responses use DRF's standard JSON behavior. A project-wide error envelope has not been defined. Per-user and anonymous throttle rates are configured at 120/minute and 20/minute respectively; tune them from observed workload before production.

### Authorization and scope API

These routes were added after the original idea and are implemented as V1 workflow operations. Authorization approval is an auditable record only; **it does not enqueue or execute a scan**.

| Method and path | Behavior | Access |
|:---|:---|:---|
| `GET /api/v1/authorizations/` | List tenant-scoped requests; standard DRF page envelope, page size 50 | Any active tenant member |
| `POST /api/v1/authorizations/` | Submit a pending request and append a `requested` event; returns `201` | `admin`/`analyst`; `asset_owner` only for an asset assigned to that user |
| `GET /api/v1/authorizations/{id}/` | Read request and its ordered transition events; foreign-tenant IDs return `404` | Any active tenant member |
| `POST /api/v1/authorizations/{id}/approve/` | `pending → approved`; returns `200` and appends an approval event | Tenant `admin` only; requester cannot approve their own request; approval is rejected if `valid_until` has passed |
| `POST /api/v1/authorizations/{id}/reject/` | `pending → rejected`; returns `200` and appends a rejection event | Tenant `admin` only; non-empty `reason` required |
| `POST /api/v1/authorizations/{id}/revoke/` | `approved → revoked`; returns `200` and appends a revocation event | Original requester or tenant `admin`; non-empty `reason` required |

There are no `PUT`, `PATCH`, or `DELETE` operations for authorization requests. Scope, evidence reference, and validity are immutable after submission; a correction requires a new request. Only the listed lifecycle actions can change status.

#### Request fields

| Field | Type | Required | Validation / meaning |
|:---|:---|:---:|:---|
| `asset` | UUID | Yes | Must identify an active asset in the selected tenant; cross-tenant assets are excluded from lookup |
| `purpose` | string | Yes | Trimmed; 1–1000 characters |
| `evidence_reference` | string | Yes | Trimmed reference (for example, an internal change/approval record); AVM does not fetch or upload the referenced evidence |
| `scope_targets` | string array | Yes | 1–100 explicit, non-empty entries; each at most 512 characters; wildcards and case-insensitive duplicates are rejected |
| `excluded_targets` | string array | No | Defaults to `[]`; entries must exactly match included entries (case-insensitive); cannot exclude the complete scope |
| `valid_from` | ISO 8601 timestamp | Yes | Must be earlier than `valid_until` |
| `valid_until` | ISO 8601 timestamp | Yes | Approval is refused if already expired; validity also requires current time to be at/after `valid_from` |
| `reason` | string | Action-specific | Optional for approval; required for rejection and revocation; maximum 500 characters |

The server sets tenant, requester, status, reviewers, timestamps, and audit events. These fields are read-only to callers. `is_currently_valid` is computed as `status=approved` and `valid_from <= now < valid_until`; an expired request may still have stored status `approved`, but this flag is false. Scope entries are recorded and validated as strings only; no scanner currently consumes or executes them.

#### Authorization error behavior

| Condition | Status |
|:---|:---:|
| Invalid/missing fields, invalid time window, wildcard/duplicate scope, or invalid transition | `400` |
| Missing membership, wrong role, or unauthorized tenant | `403` |
| Request object belongs to another tenant | `404` |
| `PUT`, `PATCH`, or `DELETE` | `405` |

Authorization transition events are visible as a read-only nested history on the authorization detail response. The shared audit-event API is documented below.

### Tenant membership and platform audit API

Membership administration and audit access are tenant-scoped. The API does not expose a user directory or OIDC login flow.

| Method and path | Behavior | Access |
|:---|:---|:---|
| `GET /api/v1/memberships/` | List memberships in the active tenant; standard DRF page envelope, page size 50 | Tenant `admin` only |
| `POST /api/v1/memberships/` | Add an existing active user to the tenant; returns `201` and writes `membership.created` audit event | Tenant `admin` only |
| `GET /api/v1/memberships/{id}/` | Read one membership in the active tenant | Tenant `admin` only |
| `PUT /api/v1/memberships/{id}/` | Replace writable role/status fields; user and tenant are immutable | Tenant `admin` only |
| `PATCH /api/v1/memberships/{id}/` | Partially update role or active status; writes `membership.updated` audit event | Tenant `admin` only |
| `DELETE /api/v1/memberships/{id}/` | Not supported; deactivate instead | `405 Method Not Allowed` |
| `GET /api/v1/audit-events/` | List tenant-scoped audit events; page size 50; exact filters: `action`, `object_type`, `object_id` | Tenant `admin` or `auditor` |
| `GET /api/v1/audit-events/{id}/` | Read one event in the active tenant | Tenant `admin` or `auditor` |

Membership JSON fields: `user` (existing user ID, required on create), `username` (response only), `role` (`admin`, `analyst`, `asset_owner`, `auditor`), and `is_active` (defaults true). The server assigns tenant and membership ID. The user cannot be changed after creation. Duplicate tenant/user membership is rejected. The last active tenant administrator cannot be demoted or deactivated; an administrator must remain active.

The audit serializer is read-only. Event records contain `actor_id`, action, object type/ID, safe metadata, and timestamp. Current action names include `asset.created`, `asset.updated`, `membership.created`, `membership.updated`, `authorization.requested`, `authorization.approved`, `authorization.rejected`, `authorization.revoked`, and `finding.updated`. Metadata records changed field names or non-sensitive role/status details; it does not store raw scope lists, credentials, or evidence contents. Mutations and their corresponding audit writes are in the same database transaction. Tenant/user deletion is protected while audit records refer to them.

For initial setup only, a Django superuser can create a tenant and its first membership through the superuser-only admin. Membership edits and asset changes otherwise go through the audited API; audit and authorization event admin pages are read-only.

Membership/audit errors: invalid user/role, duplicate membership, or last-admin removal returns `400`; non-admin membership management and analyst audit reads return `403`; cross-tenant objects are hidden as `404`; unsupported mutation methods on audit records return `405`.

### Findings triage API

Implemented in `DEV-012`. Findings enter through future assessment intake (not exposed while scanning is gated by `DEC-003`); this API provides tenant-scoped listing, detail inspection, and controlled manual triage updates.

| Method and path | Behavior | Access |
|:---|:---|:---|
| `GET /api/v1/findings/` | List tenant-scoped findings; page size 50; filters: `status`, `severity`, `asset` | Any active tenant member |
| `GET /api/v1/findings/{id}/` | Read one finding in the active tenant; foreign-tenant IDs return `404` | Any active tenant member |
| `PATCH /api/v1/findings/{id}/` | Update `status`, `assigned_to`, or `resolution_note`; writes `finding.updated` audit event with `changed_fields` | `admin`/`analyst` for any finding; `asset_owner` only for findings on owned assets; `auditor` is read-only |
| `POST`, `PUT`, `DELETE` | Not supported | `405 Method Not Allowed` |

#### Finding fields and rules

- **Read-only provenance fields:** `id`, `asset`, `title`, `description`, `source_severity` (`critical`, `high`, `medium`, `low`, `info`), `source_confidence` (`high`, `medium`, `low`), `source`, `source_ref`, `created_at`, `updated_at`.
- **Writable triage fields:** `status`, `assigned_to` (nullable user ID; must have an active membership in the tenant), `resolution_note` (trimmed string).
- **Enforced status transitions** (no `verified` status in V1):
  - `new` → `triaged`, `false_positive`
  - `triaged` → `assigned`, `in_progress`, `false_positive`
  - `assigned` → `in_progress`, `triaged`, `false_positive`
  - `in_progress` → `resolved`, `triaged`, `false_positive`
  - `resolved` → `triaged` (reopen)
  - `false_positive` → `triaged` (reopen)
- **Closing rule:** moving to `resolved` or `false_positive` requires a non-empty `resolution_note`.

### Manual remediation API

Implemented in `DEV-013`. Remediations track manual follow-up work linked to a tenant finding. Automated SLA calculation and rescan verification remain V1.1 scope; there is no `verified` status in V1.

| Method and path | Behavior | Access |
|:---|:---|:---|
| `GET /api/v1/remediations/` | List tenant-scoped remediations; page size 50; filters: `status`, `finding` (UUID), `assigned_to` (user ID) | Any active tenant member |
| `POST /api/v1/remediations/` | Create a remediation task starting at `open`; writes `remediation.created` audit event | Tenant `admin` or `analyst` |
| `GET /api/v1/remediations/{id}/` | Read one remediation in the active tenant; foreign-tenant IDs return `404` | Any active tenant member |
| `PATCH /api/v1/remediations/{id}/` | Update `title`, `description`, `status`, `assigned_to`, `due_date`, or `resolution_note`; writes `remediation.updated` audit event with `changed_fields` | `admin`/`analyst` for any remediation; `asset_owner` only for remediations on owned assets; `auditor` is read-only |
| `PUT`, `DELETE` | Not supported | `405 Method Not Allowed` |

#### Remediation fields and rules

- **Read-only fields:** `id`, `created_by`, `created_at`, `updated_at`; `finding` is immutable after creation.
- **Writable fields:** `finding` (UUID in same tenant, required on create), `title` (trimmed, max 200 chars), `description`, `status`, `assigned_to` (nullable active tenant member), `due_date` (optional manual date), `resolution_note` (trimmed string).
- **Enforced status transitions** (new tasks must start at `open`; no `verified` status in V1):
  - `open` → `in_progress`, `resolved`, `accepted_risk`, `exception`
  - `in_progress` → `open`, `resolved`, `accepted_risk`, `exception`
  - `resolved` → `open`, `in_progress` (reopen)
  - `accepted_risk` → `open` (reopen)
  - `exception` → `open` (reopen)
- **Closing rule:** moving to `resolved`, `accepted_risk`, or `exception` requires a non-empty `resolution_note`.

## 4. Remaining cross-cutting contract requirements

The following requirements come from planning documents. Tenant membership, asset, authorization, audit, and finding-triage enforcement are implemented for the documented routes; scan, remediation, reporting, and integration APIs do not exist yet.

- Derive tenant context from authenticated membership; do not trust a tenant ID supplied by the caller as authorization. This is implemented for current asset, authorization, membership, and audit routes.
- Authorize every object read/write and every list/export operation within the tenant boundary.
- Creating or starting an assessment must require valid authorization, explicit approved scope, exclusions, and an allowed profile. The server and worker must enforce this independently.
- Validate all inputs with typed schemas. Never turn request values into shell command strings or unrestricted scanner options.
- Keep source observation, confidence, severity, optional vulnerability match, finding status, and remediation status as distinct data.
- Record successful security-relevant mutations in an audit trail without logging credentials or raw sensitive evidence. Central logging for denied requests is not implemented yet.
- Apply idempotency and bounded retry behavior to asynchronous job creation/dispatch; expose job and run states without claiming completion prematurely.

The source list does not define scan-profile, scan-run, finding, or remediation object operations. Section 6 records candidate paths inferred from V1 journeys; owners, resource semantics, and final paths still require approval.

## 5. Contract details intentionally left open

| Contract area | Decision needed |
|:---|:---|
| Authentication | Session authentication is implemented for the initial backend. Select the production OIDC provider and define session/token lifecycle and federation behavior. |
| Authorization | Current roles are `admin`, `analyst`, `asset_owner`, and `auditor`; production OIDC mapping, separation-of-duty approval, and role policies for future scanner/finding/remediation endpoints remain open |
| Request/response | Required/optional fields, nullability, validation limits, canonical envelopes, timestamps and identifier formats |
| HTTP behavior | Success and error status codes, content types, retry guidance, conflict semantics, cancellation acknowledgement |
| Lists | Pagination model, stable ordering, filter grammar, maximum page size, total-count behavior |
| Scan creation | How asset IDs and approved scope are referenced; approval evidence; immutable profile/scope snapshot; scheduling and rate limits |
| Async lifecycle | Whether create queues immediately or requires `/start/`; job vs run identifiers; idempotency key and retry semantics |
| Findings | Finding identity, source provenance, confidence, severity, optional CVE match, evidence-reference authorization |
| Remediation | V1 manual status transitions, assignment permissions, resolution note, and future V1.1 verification/exception, SLA, and recommended-fix contracts |
| Reports | Synchronous vs asynchronous generation, file formats, retention, tenant-safe download URLs |
| Integrations | Which providers are supported, credential references, sync state, and health semantics |
| Versioning | Compatibility policy, deprecation window, schema evolution, OpenAPI publication path |

Do not infer response status codes, success wrappers, field names, example IDs, or error codes from this draft. Add them only after the API contract or implementation defines them.

## 6. V1 contract boundary and missing operation coverage

The V1 PRD limits the first release to authenticated tenant-aware access, assets, authorization/scope checks, one approved assessment adapter, asynchronous job/run state, normalized observations, manual triage/assignment, and audit. External CVE/KEV/EPSS enrichment, computed AVM risk priority, risk acceptance/exception approvals, due-date workflow with severity-based SLA tiers, recommended fix guidance, and rescan verification are planned for V1.1.

The original route list is not sufficient to complete the V1 journeys in the PRD. The following **candidate operations are inferred from those user journeys**; the paths are suggestions for review, not approved routes or evidence of implementation.

| V1 workflow gap | Candidate method/path | Why it is needed | Status |
|:---|:---|:---|:---|
| List allowed scan profiles | `GET /api/v1/scan-profiles/` | The UI must select only server-approved profiles; client-supplied arbitrary scanner options are not allowed. | Inferred; profile ownership TBD |
| Inspect job and run state | `GET /api/v1/scans/{scan_id}/`, `GET /api/v1/scans/{scan_id}/runs/`, `GET /api/v1/scans/{scan_id}/runs/{run_id}/` | Users need job/run state and safe failure details after create/start/cancel. | Inferred; decide whether `id` is a job or run ID |
| Read/update a finding | `GET /api/v1/findings/{finding_id}/`, `PATCH /api/v1/findings/{finding_id}/` | V1 triage, assignment, disposition, and resolution notes need detail and controlled updates. | Implemented; status transitions and resolution-note rules enforced; no create endpoint (intake only) |
| List/read/update remediation | `GET /api/v1/remediations/`, `GET /api/v1/remediations/{remediation_id}/`, `PATCH /api/v1/remediations/{remediation_id}/` | V1 supports manual assignment/status and resolution notes; verification remains V1.1. | Implemented (`DEV-013`); `POST` also supported; no `verified` status or automated SLA |

The candidate paths use the existing `/api/v1/` convention but remain subject to resource-model review. The initial backend uses Django sessions and exposes no API login endpoint. When OIDC is selected, decide whether authentication remains at a reverse proxy/identity gateway or whether AVM needs explicit callback/session endpoints.

### Release placement requiring confirmation

- V1: assets, authorization/scope review, membership administration, tenant-scoped audit reads, finding triage, and manual remediation are implemented; scan jobs/runs remain to be implemented.
- V1.1 candidate: vulnerability-intelligence query, reports, risk-priority details, recommended fix guidance, severity-based SLA due dates, and verification operations.
- V1.2 candidate: Wazuh and other connector management/status operations. A generic integration-status route should not imply that every provider is available in V1.

These release assignments align with the [product release plan](6、Ariba Vulnerability Manager-产品与版本规划.md), but are still proposals. Confirm each operation before publishing an approved API contract.

## 7. Required next steps

1. Review and approve/reject the inferred V1 candidate operations in section 6.
2. Approve the resource model and decide whether `/scans/` represents a scan job, a run, or both.
3. Approve authentication, permission matrix, request/response schemas, errors, pagination, and idempotency behavior.
4. Keep the checked-in OpenAPI 3.0.3 artifact in sync with routes/serializers; CI validates it against regenerated output.
5. Implement remaining V1 routes and contract tests before adding them to the OpenAPI contract.

## 8. Related documents

- [V1 PRD](V1/5、Ariba Vulnerability Manager-PRD文档-V1.md)
- [V1 requirements analysis](V1/2、Ariba Vulnerability Manager-需求分析文档-V1.md)
- [Product architecture](8、Ariba-Vulnerability-Manager-Architecture.md)
- [Original project idea](../idea.md)

---

**Document version:** 1.0.0
**Created:** 2026-12-23  
**Last updated:** 2026-12-23  
**Status:** Implemented-route contract generated; remaining V1 routes are proposals