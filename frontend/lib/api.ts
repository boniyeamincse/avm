export type AssetType =
  | "server"
  | "workstation"
  | "network_device"
  | "web_application"
  | "cloud_resource"
  | "container_image"
  | "other";

export type Criticality = "low" | "medium" | "high" | "critical";

export interface Asset {
  id: string;
  name: string;
  identifier: string;
  asset_type: AssetType;
  criticality: Criticality;
  owner: number | null;
  source: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface Page<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface AssetInput {
  name: string;
  identifier: string;
  asset_type: AssetType;
  criticality: Criticality;
  is_active: boolean;
  owner: number | null;
}

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
    public readonly details?: unknown,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

function detailMessage(body: unknown, fallback: string): string {
  if (typeof body === "object" && body !== null && "detail" in body) {
    const detail = (body as { detail?: unknown }).detail;
    if (typeof detail === "string") return detail;
  }
  return fallback;
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(path, {
    ...init,
    credentials: "include",
    headers: {
      Accept: "application/json",
      ...(init.body ? { "Content-Type": "application/json" } : {}),
      ...init.headers,
    },
    cache: "no-store",
  });

  const body: unknown = response.status === 204 ? undefined : await response.json().catch(() => undefined);
  if (!response.ok) {
    const fallback = response.status === 403
      ? "Your session is missing, or you do not have access to this tenant."
      : `The API request failed (${response.status}).`;
    throw new ApiError(detailMessage(body, fallback), response.status, body);
  }
  return body as T;
}

export async function fetchAssets(tenantId?: string, page = 1): Promise<Page<Asset>> {
  const headers = tenantId ? { "X-Tenant-ID": tenantId } : undefined;
  return request<Page<Asset>>(`/api/v1/assets/?page=${page}`, { headers });
}

export async function fetchCsrfToken(): Promise<string> {
  const result = await request<{ csrfToken: string }>("/api/csrf/");
  return result.csrfToken;
}

export async function createAsset(input: AssetInput, csrfToken: string, tenantId?: string) {
  const headers: Record<string, string> = { "X-CSRFToken": csrfToken };
  if (tenantId) headers["X-Tenant-ID"] = tenantId;
  return request<Asset>("/api/v1/assets/", {
    method: "POST",
    headers,
    body: JSON.stringify(input),
  });
}

export async function updateAsset(
  id: string,
  input: Partial<AssetInput>,
  csrfToken: string,
  tenantId?: string,
) {
  const headers: Record<string, string> = { "X-CSRFToken": csrfToken };
  if (tenantId) headers["X-Tenant-ID"] = tenantId;
  return request<Asset>(`/api/v1/assets/${id}/`, {
    method: "PATCH",
    headers,
    body: JSON.stringify(input),
  });
}

export type AuthorizationStatus = "pending" | "approved" | "rejected" | "revoked";

export type AuthorizationAction = "approve" | "reject" | "revoke";

export interface AuthorizationEvent {
  id: string;
  actor_id: number;
  event_type: string;
  from_status: string;
  to_status: string;
  reason: string;
  created_at: string;
}

export interface AuthorizationRequest {
  id: string;
  asset: string;
  purpose: string;
  evidence_reference: string;
  scope_targets: string[];
  excluded_targets: string[];
  valid_from: string;
  valid_until: string;
  status: AuthorizationStatus;
  is_currently_valid: boolean;
  requested_by: number;
  reviewed_by: number | null;
  revoked_by: number | null;
  created_at: string;
  updated_at: string;
  reviewed_at: string | null;
  revoked_at: string | null;
  events: AuthorizationEvent[];
}

export interface AuthorizationInput {
  asset: string;
  purpose: string;
  evidence_reference: string;
  scope_targets: string[];
  excluded_targets: string[];
  valid_from: string;
  valid_until: string;
}

export async function fetchAuthorizations(
  tenantId?: string,
  page = 1,
): Promise<Page<AuthorizationRequest>> {
  const headers = tenantId ? { "X-Tenant-ID": tenantId } : undefined;
  return request<Page<AuthorizationRequest>>(`/api/v1/authorizations/?page=${page}`, { headers });
}

export async function createAuthorization(
  input: AuthorizationInput,
  csrfToken: string,
  tenantId?: string,
): Promise<AuthorizationRequest> {
  const headers: Record<string, string> = { "X-CSRFToken": csrfToken };
  if (tenantId) headers["X-Tenant-ID"] = tenantId;
  return request<AuthorizationRequest>("/api/v1/authorizations/", {
    method: "POST",
    headers,
    body: JSON.stringify(input),
  });
}

export async function decideAuthorization(
  id: string,
  action: AuthorizationAction,
  reason: string,
  csrfToken: string,
  tenantId?: string,
): Promise<AuthorizationRequest> {
  const headers: Record<string, string> = { "X-CSRFToken": csrfToken };
  if (tenantId) headers["X-Tenant-ID"] = tenantId;
  return request<AuthorizationRequest>(`/api/v1/authorizations/${id}/${action}/`, {
    method: "POST",
    headers,
    body: JSON.stringify({ reason }),
  });
}

export type FindingStatus =
  | "new"
  | "triaged"
  | "assigned"
  | "in_progress"
  | "resolved"
  | "false_positive";

export type FindingSeverity = "critical" | "high" | "medium" | "low" | "info";

export type FindingConfidence = "high" | "medium" | "low";

export interface Finding {
  id: string;
  asset: string;
  title: string;
  description: string;
  source_severity: FindingSeverity;
  source_confidence: FindingConfidence;
  source: string;
  source_ref: string;
  status: FindingStatus;
  assigned_to: number | null;
  resolution_note: string;
  created_at: string;
  updated_at: string;
}

export interface FindingUpdateInput {
  status?: FindingStatus;
  assigned_to?: number | null;
  resolution_note?: string;
}

export async function fetchFindings(
  tenantId?: string,
  page = 1,
  filters?: { status?: string; severity?: string; asset?: string },
): Promise<Page<Finding>> {
  const params = new URLSearchParams({ page: String(page) });
  if (filters?.status) params.set("status", filters.status);
  if (filters?.severity) params.set("severity", filters.severity);
  if (filters?.asset) params.set("asset", filters.asset);
  const headers = tenantId ? { "X-Tenant-ID": tenantId } : undefined;
  return request<Page<Finding>>(`/api/v1/findings/?${params.toString()}`, { headers });
}

export async function updateFinding(
  id: string,
  input: FindingUpdateInput,
  csrfToken: string,
  tenantId?: string,
): Promise<Finding> {
  const headers: Record<string, string> = { "X-CSRFToken": csrfToken };
  if (tenantId) headers["X-Tenant-ID"] = tenantId;
  return request<Finding>(`/api/v1/findings/${id}/`, {
    method: "PATCH",
    headers,
    body: JSON.stringify(input),
  });
}

export type RemediationStatus =
  | "open"
  | "in_progress"
  | "resolved"
  | "accepted_risk"
  | "exception";

export interface Remediation {
  id: string;
  finding: string;
  title: string;
  description: string;
  status: RemediationStatus;
  assigned_to: number | null;
  due_date: string | null;
  resolution_note: string;
  created_by: number;
  created_at: string;
  updated_at: string;
}

export interface RemediationCreateInput {
  finding: string;
  title: string;
  description?: string;
  assigned_to?: number | null;
  due_date?: string | null;
}

export interface RemediationUpdateInput {
  title?: string;
  description?: string;
  status?: RemediationStatus;
  assigned_to?: number | null;
  due_date?: string | null;
  resolution_note?: string;
}

export async function fetchRemediations(
  tenantId?: string,
  page = 1,
  filters?: { status?: string; finding?: string; assigned_to?: string },
): Promise<Page<Remediation>> {
  const params = new URLSearchParams({ page: String(page) });
  if (filters?.status) params.set("status", filters.status);
  if (filters?.finding) params.set("finding", filters.finding);
  if (filters?.assigned_to) params.set("assigned_to", filters.assigned_to);
  const headers = tenantId ? { "X-Tenant-ID": tenantId } : undefined;
  return request<Page<Remediation>>(`/api/v1/remediations/?${params.toString()}`, { headers });
}

export async function createRemediation(
  input: RemediationCreateInput,
  csrfToken: string,
  tenantId?: string,
): Promise<Remediation> {
  const headers: Record<string, string> = { "X-CSRFToken": csrfToken };
  if (tenantId) headers["X-Tenant-ID"] = tenantId;
  return request<Remediation>("/api/v1/remediations/", {
    method: "POST",
    headers,
    body: JSON.stringify(input),
  });
}

export async function updateRemediation(
  id: string,
  input: RemediationUpdateInput,
  csrfToken: string,
  tenantId?: string,
): Promise<Remediation> {
  const headers: Record<string, string> = { "X-CSRFToken": csrfToken };
  if (tenantId) headers["X-Tenant-ID"] = tenantId;
  return request<Remediation>(`/api/v1/remediations/${id}/`, {
    method: "PATCH",
    headers,
    body: JSON.stringify(input),
  });
}

export type RiskPriority = "critical" | "high" | "medium" | "low";

export interface RiskAssessment {
  id: string;
  finding: string;
  vulnerability: string | null;
  cve_id: string | null;
  priority: RiskPriority;
  score: number;
  policy_version: string;
  rationale: string[];
  recommended_due_date: string | null;
  created_at: string;
}

export interface TenantSlaPolicy {
  id: string;
  critical_days: number;
  high_days: number;
  medium_days: number;
  low_days: number;
  updated_by: number | null;
  updated_at: string;
}

export async function fetchRiskAssessments(
  tenantId?: string,
  page = 1,
  filters?: { finding?: string; priority?: string },
): Promise<Page<RiskAssessment>> {
  const params = new URLSearchParams({ page: String(page) });
  if (filters?.finding) params.set("finding", filters.finding);
  if (filters?.priority) params.set("priority", filters.priority);
  const headers = tenantId ? { "X-Tenant-ID": tenantId } : undefined;
  return request<Page<RiskAssessment>>(`/api/v1/risk-assessments/?${params.toString()}`, { headers });
}

export async function evaluateRisk(
  input: { finding: string; cve_id?: string },
  csrfToken: string,
  tenantId?: string,
): Promise<RiskAssessment> {
  const headers: Record<string, string> = { "X-CSRFToken": csrfToken };
  if (tenantId) headers["X-Tenant-ID"] = tenantId;
  return request<RiskAssessment>("/api/v1/risk-assessments/evaluate/", {
    method: "POST",
    headers,
    body: JSON.stringify(input),
  });
}

export async function fetchSlaPolicies(tenantId?: string): Promise<Page<TenantSlaPolicy>> {
  const headers = tenantId ? { "X-Tenant-ID": tenantId } : undefined;
  return request<Page<TenantSlaPolicy>>("/api/v1/sla-policies/", { headers });
}

export async function updateSlaPolicy(
  id: string,
  input: Pick<TenantSlaPolicy, "critical_days" | "high_days" | "medium_days" | "low_days">,
  csrfToken: string,
  tenantId?: string,
): Promise<TenantSlaPolicy> {
  const headers: Record<string, string> = { "X-CSRFToken": csrfToken };
  if (tenantId) headers["X-Tenant-ID"] = tenantId;
  return request<TenantSlaPolicy>(`/api/v1/sla-policies/${id}/`, {
    method: "PATCH",
    headers,
    body: JSON.stringify(input),
  });
}