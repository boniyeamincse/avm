"use client";

import {
  Activity,
  ArrowRight,
  Check,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  LockKeyhole,
  LogIn,
  Plus,
  RefreshCw,
  Search,
  ShieldAlert,
  Sparkles,
  X,
  SlidersHorizontal,
} from "lucide-react";
import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import {
  ApiError,
  Asset,
  AuthorizationAction,
  AuthorizationRequest,
  AuthorizationStatus,
  createAuthorization,
  decideAuthorization,
  fetchAssets,
  fetchAuthorizations,
  fetchCsrfToken,
} from "@/lib/api";

const STATUS_LABELS: Record<AuthorizationStatus, string> = {
  pending: "Pending review",
  approved: "Approved",
  rejected: "Rejected",
  revoked: "Revoked",
};

const STATUS_CLASS: Record<AuthorizationStatus, string> = {
  pending: "status-chip-pending",
  approved: "status-chip-approved",
  rejected: "status-chip-rejected",
  revoked: "status-chip-revoked",
};

type LoadState = "loading" | "ready" | "unauthenticated" | "error";

interface RequestForm {
  asset: string;
  purpose: string;
  evidence_reference: string;
  scope_targets: string;
  excluded_targets: string;
  valid_from: string;
  valid_until: string;
}

const EMPTY_FORM: RequestForm = {
  asset: "",
  purpose: "",
  evidence_reference: "",
  scope_targets: "",
  excluded_targets: "",
  valid_from: "",
  valid_until: "",
};

function getErrorMessage(error: unknown) {
  return error instanceof Error ? error.message : "Something went wrong while contacting AVM.";
}

function detailMessage(error: unknown, fallback: string) {
  if (error instanceof ApiError && error.details && typeof error.details === "object") {
    const details = error.details as Record<string, unknown>;
    const flat: string[] = [];
    for (const value of Object.values(details)) {
      if (typeof value === "string") flat.push(value);
      else if (Array.isArray(value)) flat.push(value.filter((item) => typeof item === "string").join(" "));
    }
    if (flat.length) return flat.join(" ");
  }
  return getErrorMessage(error) || fallback;
}

function formatDateRange(from: string, until: string) {
  const fmt = (value: string) =>
    new Intl.DateTimeFormat("en", { month: "short", day: "numeric", year: "numeric" }).format(new Date(value));
  return `${fmt(from)} → ${fmt(until)}`;
}

function toIso(localValue: string): string {
  return new Date(localValue).toISOString();
}

function RequestFormFields({
  form,
  setForm,
  assets,
}: {
  form: RequestForm;
  setForm: (value: RequestForm) => void;
  assets: Asset[];
}) {
  return (
    <>
      <label>
        Asset
        <select value={form.asset} onChange={(event) => setForm({ ...form, asset: event.target.value })}>
          <option value="">Select an active asset…</option>
          {assets.filter((asset) => asset.is_active).map((asset) => (
            <option key={asset.id} value={asset.id}>{asset.name} ({asset.identifier})</option>
          ))}
        </select>
      </label>
      <label>
        Purpose
        <input
          maxLength={1000}
          value={form.purpose}
          onChange={(event) => setForm({ ...form, purpose: event.target.value })}
          placeholder="e.g. Quarterly external exposure check"
        />
      </label>
      <label>
        Evidence reference
        <input
          maxLength={512}
          value={form.evidence_reference}
          onChange={(event) => setForm({ ...form, evidence_reference: event.target.value })}
          placeholder="Ticket, approval ID, or engagement reference"
        />
        <span className="field-hint">Records why this assessment is authorized. Scanning stays disabled.</span>
      </label>
      <label>
        Scope targets <span className="optional-label">ONE PER LINE</span>
        <textarea
          rows={3}
          value={form.scope_targets}
          onChange={(event) => setForm({ ...form, scope_targets: event.target.value })}
          placeholder={"portal.example.com\n198.51.100.10"}
        />
        <span className="field-hint">Exact hostnames, URLs, or IPs. Wildcards are rejected.</span>
      </label>
      <label>
        Excluded targets <span className="optional-label">OPTIONAL</span>
        <textarea
          rows={2}
          value={form.excluded_targets}
          onChange={(event) => setForm({ ...form, excluded_targets: event.target.value })}
          placeholder="Must exactly match an entry in scope"
        />
      </label>
      <div className="form-grid">
        <label>
          Valid from
          <input type="datetime-local" value={form.valid_from} onChange={(event) => setForm({ ...form, valid_from: event.target.value })} />
        </label>
        <label>
          Valid until
          <input type="datetime-local" value={form.valid_until} onChange={(event) => setForm({ ...form, valid_until: event.target.value })} />
        </label>
      </div>
    </>
  );
}

export default function AssessmentsPage() {
  const [requests, setRequests] = useState<AuthorizationRequest[]>([]);
  const [assets, setAssets] = useState<Asset[]>([]);
  const [total, setTotal] = useState(0);
  const [pageNumber, setPageNumber] = useState(1);
  const [hasNext, setHasNext] = useState(false);
  const [hasPrevious, setHasPrevious] = useState(false);
  const [loadState, setLoadState] = useState<LoadState>("loading");
  const [loadError, setLoadError] = useState("");
  const [tenantInput, setTenantInput] = useState("");
  const [activeTenant, setActiveTenant] = useState("");
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [isFormOpen, setIsFormOpen] = useState(false);
  const [form, setForm] = useState<RequestForm>(EMPTY_FORM);
  const [formError, setFormError] = useState("");
  const [saving, setSaving] = useState(false);
  const [decision, setDecision] = useState<{ request: AuthorizationRequest; action: AuthorizationAction } | null>(null);
  const [decisionReason, setDecisionReason] = useState("");
  const [decisionError, setDecisionError] = useState("");
  const [decisionBusy, setDecisionBusy] = useState(false);
  const [toast, setToast] = useState("");

  const assetName = useCallback(
    (assetId: string) => assets.find((asset) => asset.id === assetId)?.name ?? `Asset ${assetId.slice(0, 8)}…`,
    [assets],
  );

  const loadData = useCallback(async (tenantId?: string, page = 1) => {
    setLoadState("loading");
    setLoadError("");
    try {
      const [requestPage, assetPage] = await Promise.all([
        fetchAuthorizations(tenantId, page),
        fetchAssets(tenantId, 1),
      ]);
      setRequests(requestPage.results);
      setTotal(requestPage.count);
      setPageNumber(page);
      setHasNext(Boolean(requestPage.next));
      setHasPrevious(Boolean(requestPage.previous));
      setAssets(assetPage.results);
      setLoadState("ready");
    } catch (error) {
      setRequests([]);
      setTotal(0);
      setLoadError(getErrorMessage(error));
      setLoadState(error instanceof ApiError && error.status === 403 ? "unauthenticated" : "error");
    }
  }, []);

  useEffect(() => {
    const savedTenant = window.localStorage.getItem("avm.tenantId") ?? "";
    setTenantInput(savedTenant);
    setActiveTenant(savedTenant);
    void loadData(savedTenant || undefined);
  }, [loadData]);

  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(""), 3600);
    return () => window.clearTimeout(timer);
  }, [toast]);

  const filtered = useMemo(() => {
    const query = search.trim().toLowerCase();
    return requests.filter((request) => {
      const matchesStatus = statusFilter === "all" || request.status === statusFilter;
      const matchesQuery =
        !query ||
        request.purpose.toLowerCase().includes(query) ||
        assetName(request.asset).toLowerCase().includes(query) ||
        request.scope_targets.some((target) => target.toLowerCase().includes(query));
      return matchesStatus && matchesQuery;
    });
  }, [requests, search, statusFilter, assetName]);

  const pendingCount = requests.filter((request) => request.status === "pending").length;
  const approvedCount = requests.filter((request) => request.is_currently_valid).length;
  const pageCount = Math.max(1, Math.ceil(total / 50));

  function applyTenant() {
    const nextTenant = tenantInput.trim();
    setActiveTenant(nextTenant);
    if (nextTenant) window.localStorage.setItem("avm.tenantId", nextTenant);
    else window.localStorage.removeItem("avm.tenantId");
    void loadData(nextTenant || undefined, 1);
  }

  function validateForm(): string {
    if (!form.asset) return "Select the asset this assessment covers.";
    if (!form.purpose.trim()) return "Purpose is required.";
    if (!form.evidence_reference.trim()) return "Evidence reference is required.";
    const scope = form.scope_targets.split("\n").map((line) => line.trim()).filter(Boolean);
    if (scope.length === 0) return "Add at least one explicit scope target, one per line.";
    if (!form.valid_from || !form.valid_until) return "Set both the valid-from and valid-until dates.";
    if (new Date(form.valid_until) <= new Date(form.valid_from)) return "Valid until must be later than valid from.";
    return "";
  }

  async function submitRequest(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const error = validateForm();
    if (error) {
      setFormError(error);
      return;
    }
    setFormError("");
    setSaving(true);
    try {
      const csrfToken = await fetchCsrfToken();
      await createAuthorization(
        {
          asset: form.asset,
          purpose: form.purpose.trim(),
          evidence_reference: form.evidence_reference.trim(),
          scope_targets: form.scope_targets.split("\n").map((line) => line.trim()).filter(Boolean),
          excluded_targets: form.excluded_targets.split("\n").map((line) => line.trim()).filter(Boolean),
          valid_from: toIso(form.valid_from),
          valid_until: toIso(form.valid_until),
        },
        csrfToken,
        activeTenant || undefined,
      );
      setIsFormOpen(false);
      setForm(EMPTY_FORM);
      setToast("Assessment authorization requested.");
      await loadData(activeTenant || undefined, 1);
    } catch (error) {
      setFormError(detailMessage(error, "The request could not be created."));
    } finally {
      setSaving(false);
    }
  }

  async function submitDecision(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!decision) return;
    if ((decision.action === "reject" || decision.action === "revoke") && !decisionReason.trim()) {
      setDecisionError("A reason is required for this decision.");
      return;
    }
    setDecisionError("");
    setDecisionBusy(true);
    try {
      const csrfToken = await fetchCsrfToken();
      await decideAuthorization(
        decision.request.id,
        decision.action,
        decisionReason.trim(),
        csrfToken,
        activeTenant || undefined,
      );
      setToast(
        decision.action === "approve"
          ? "Authorization approved."
          : decision.action === "reject"
            ? "Authorization rejected."
            : "Authorization revoked.",
      );
      setDecision(null);
      setDecisionReason("");
      await loadData(activeTenant || undefined, pageNumber);
    } catch (error) {
      setDecisionError(detailMessage(error, "The decision could not be applied."));
    } finally {
      setDecisionBusy(false);
    }
  }

  return (
    <>
      <section className="page-heading">
        <div>
          <div className="eyebrow"><span className="eyebrow-dot" /> SECURITY OPERATIONS <span className="eyebrow-slash">/</span> ASSESSMENTS</div>
          <h1>Assessments<span className="heading-period">.</span></h1>
          <p className="page-subtitle">Authorization first: request explicit scope, review evidence, and approve before any assessment work.</p>
        </div>
        <div className="heading-actions">
          <button className="button button-secondary" onClick={() => void loadData(activeTenant || undefined, pageNumber)} disabled={loadState === "loading"}><RefreshCw size={15} className={loadState === "loading" ? "spin-icon" : ""} /> Refresh</button>
          <button className="button button-primary" onClick={() => { setForm(EMPTY_FORM); setFormError(""); setIsFormOpen(true); }} disabled={loadState !== "ready"} title={loadState !== "ready" ? "Connect an authorized tenant session first" : undefined}><Plus size={17} /> Request assessment</button>
        </div>
      </section>

      <section className="metric-grid" aria-label="Assessment summary">
        <article className="metric-card metric-card-primary">
          <div className="metric-top"><span>Total requests</span><div className="metric-icon metric-icon-blue"><Activity size={17} /></div></div>
          <div className="metric-value">{loadState === "loading" ? <span className="skeleton-value" /> : total.toLocaleString()}</div>
          <div className="metric-foot"><span className="metric-indicator"><span className="live-dot" /> Authorization records</span><span className="metric-caption">Across selected tenant</span></div>
          <div className="metric-decoration" />
        </article>
        <article className="metric-card">
          <div className="metric-top"><span>Pending review</span><div className="metric-icon metric-icon-amber"><ShieldAlert size={17} /></div></div>
          <div className="metric-value">{loadState === "loading" ? <span className="skeleton-value" /> : pendingCount.toLocaleString()}</div>
          <div className="metric-foot"><span className="metric-indicator metric-indicator-amber">Awaiting admin</span><span className="metric-caption">On this page</span></div>
        </article>
        <article className="metric-card">
          <div className="metric-top"><span>Currently valid</span><div className="metric-icon metric-icon-green"><Check size={17} /></div></div>
          <div className="metric-value">{loadState === "loading" ? <span className="skeleton-value" /> : approvedCount.toLocaleString()}</div>
          <div className="metric-foot"><span className="metric-indicator metric-indicator-green">In validity window</span><span className="metric-caption">On this page</span></div>
        </article>
        <article className="metric-card metric-card-status">
          <div className="metric-top"><span>Scan execution</span><div className="metric-icon metric-icon-amber"><LockKeyhole size={17} /></div></div>
          <div className="status-value status-value-pending"><span className="status-pulse" /> Disabled</div>
          <div className="metric-foot"><span className="metric-indicator metric-indicator-amber">Safety gate</span><span className="metric-caption">No scanner is exposed</span></div>
        </article>
      </section>

      <section className="inventory-panel">
        <div className="panel-heading">
          <div><h2>Authorization requests</h2><p>Scope, evidence, and review history for every assessment.</p></div>
          <span className="panel-badge">APPEND-ONLY</span>
        </div>

        <div className="inventory-toolbar">
          <div className="search-box"><Search size={16} /><input aria-label="Search authorization requests" placeholder="Search purpose, asset, or target…" value={search} onChange={(event) => setSearch(event.target.value)} /></div>
          <div className="toolbar-filters">
            <label className="tenant-select"><span>Tenant</span><input aria-label="Tenant UUID" placeholder="Auto-detect" value={tenantInput} onChange={(event) => setTenantInput(event.target.value)} onKeyDown={(event) => event.key === "Enter" && applyTenant()} /><button className="mini-apply" onClick={applyTenant}>Apply</button></label>
            <label className="filter-select filter-status"><SlidersHorizontal size={15} /><select aria-label="Filter by status" value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}><option value="all">All status</option><option value="pending">Pending</option><option value="approved">Approved</option><option value="rejected">Rejected</option><option value="revoked">Revoked</option></select><ChevronDown size={14} /></label>
          </div>
        </div>

        {loadState === "loading" && <div className="table-loading"><span className="spinner" /><span>Loading authorization requests…</span></div>}

        {loadState === "unauthenticated" && (
          <div className="access-state">
            <div className="access-illustration"><LockKeyhole size={24} /></div>
            <div className="access-copy"><span className="state-kicker">SESSION REQUIRED</span><h3>Sign in to your development workspace</h3><p>{loadError || "Your Django session has expired or does not have an active tenant membership."} Sign in through the local Django admin, then refresh this page.</p><div className="access-actions"><a className="button button-primary" href="http://127.0.0.1:8000/admin/login/?next=/admin/" target="_blank" rel="noreferrer"><LogIn size={16} /> Open local sign-in <ArrowRight size={15} /></a><button className="button button-secondary" onClick={() => void loadData(activeTenant || undefined)}><RefreshCw size={15} /> Check session</button></div><span className="access-note">Local prototype only · production OIDC is not configured.</span></div>
          </div>
        )}

        {loadState === "error" && <div className="inline-error"><ShieldAlert size={18} /><div><strong>Couldn’t load authorization requests</strong><span>{loadError}</span></div><button className="button button-secondary" onClick={() => void loadData(activeTenant || undefined)}>Try again</button></div>}

        {loadState === "ready" && requests.length === 0 && (
          <div className="empty-state">
            <div className="empty-art"><div className="empty-art-ring" /><div className="empty-art-icon"><Activity size={24} /></div><Sparkles className="empty-sparkle" size={17} /></div>
            <span className="state-kicker">AUTHORIZED WORK ONLY</span>
            <h3>No assessment requests yet</h3>
            <p>Every assessment starts with an authorization request: pick an asset, state the purpose and evidence, list explicit scope targets, and set a validity window. A tenant administrator reviews it before anything proceeds — and scanning stays disabled.</p>
            <button className="button button-primary" onClick={() => { setForm(EMPTY_FORM); setFormError(""); setIsFormOpen(true); }} disabled={loadState !== "ready"}><Plus size={16} /> Request your first assessment</button>
          </div>
        )}

        {loadState === "ready" && requests.length > 0 && filtered.length === 0 && (
          <div className="filtered-empty"><Search size={20} /><strong>No requests match those filters</strong><span>Try a different search or reset the status filter.</span><button className="text-button" onClick={() => { setSearch(""); setStatusFilter("all"); }}>Clear filters</button></div>
        )}

        {loadState === "ready" && filtered.length > 0 && (
          <div className="table-scroll">
            <table className="asset-table">
              <thead>
                <tr><th>ASSET</th><th>PURPOSE</th><th>SCOPE</th><th>STATUS</th><th>VALIDITY</th><th>REQUESTED BY</th><th><span className="sr-only">Actions</span></th></tr>
              </thead>
              <tbody>
                {filtered.map((request) => (
                  <tr key={request.id}>
                    <td><div className="asset-cell"><div className="asset-icon asset-icon-web"><Activity size={17} /></div><div className="asset-details"><strong>{assetName(request.asset)}</strong><span>{request.scope_targets.length} target{request.scope_targets.length === 1 ? "" : "s"}{request.excluded_targets.length > 0 ? ` · ${request.excluded_targets.length} excluded` : ""}</span></div></div></td>
                    <td><div className="asset-details"><strong>{request.purpose}</strong><span>{request.evidence_reference}</span></div></td>
                    <td><div className="scope-list">{request.scope_targets.slice(0, 3).map((target) => <span key={target} className="scope-chip">{target}</span>)}{request.scope_targets.length > 3 && <span className="scope-chip scope-chip-more">+{request.scope_targets.length - 3} more</span>}</div></td>
                    <td><span className={`status-chip ${STATUS_CLASS[request.status]}`}><i />{STATUS_LABELS[request.status]}</span>{request.is_currently_valid && <span className="status-chip status-chip-approved" style={{ marginLeft: 6 }}><i />In window</span>}</td>
                    <td><span className="date-cell">{formatDateRange(request.valid_from, request.valid_until)}</span></td>
                    <td><span className="owner-cell"><span className="owner-avatar">{String(request.requested_by).slice(0, 2).toUpperCase()}</span>User #{request.requested_by}</span></td>
                    <td>
                      <div className="row-actions">
                        {request.status === "pending" && (
                          <>
                            <button className="action-approve" onClick={() => { setDecision({ request, action: "approve" }); setDecisionReason(""); setDecisionError(""); }}>Approve</button>
                            <button className="action-reject" onClick={() => { setDecision({ request, action: "reject" }); setDecisionReason(""); setDecisionError(""); }}>Reject</button>
                          </>
                        )}
                        {request.status === "approved" && (
                          <button className="action-revoke" onClick={() => { setDecision({ request, action: "revoke" }); setDecisionReason(""); setDecisionError(""); }}>Revoke</button>
                        )}
                        {request.status === "rejected" || request.status === "revoked" ? <span className="unassigned">Closed</span> : null}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <div className="table-footer">
          <span>Page <strong>{pageNumber}</strong> of <strong>{pageCount}</strong> · <strong>{filtered.length}</strong> visible on this page · <strong>{total}</strong> total</span>
          <div className="pagination">
            <button className="page-button" disabled={!hasPrevious || loadState === "loading"} aria-label="Previous page" onClick={() => void loadData(activeTenant || undefined, Math.max(1, pageNumber - 1))}><ChevronLeft size={16} /></button>
            <span className="page-indicator">{pageNumber} / {pageCount}</span>
            <button className="page-button" disabled={!hasNext || loadState === "loading"} aria-label="Next page" onClick={() => void loadData(activeTenant || undefined, pageNumber + 1)}><ChevronRight size={16} /></button>
          </div>
        </div>
      </section>

      <section className="lower-grid">
        <article className="workflow-panel">
          <div className="panel-heading panel-heading-compact"><div><h2>Review rules</h2><p>Enforced by the API, not just this screen.</p></div><div className="workflow-spark"><Sparkles size={16} /></div></div>
          <div className="workflow-steps">
            <div className="workflow-step workflow-step-done"><span className="step-marker"><Check size={12} /></span><div><strong>Explicit scope only</strong><span>Wildcards are rejected; exclusions must match scope entries.</span></div><span className="step-state">ENFORCED</span></div>
            <div className="workflow-step workflow-step-done"><span className="step-marker"><Check size={12} /></span><div><strong>No self-approval</strong><span>Requesters cannot approve their own authorization.</span></div><span className="step-state">ENFORCED</span></div>
            <div className="workflow-step workflow-step-disabled"><span className="step-marker">3</span><div><strong>Scan on approved scope</strong><span>Scanner execution remains blocked pending safety review.</span></div><span className="step-lock"><LockKeyhole size={14} /></span></div>
          </div>
        </article>
        <article className="distribution-panel">
          <div className="panel-heading panel-heading-compact"><div><h2>Request lifecycle</h2><p>Every transition is recorded as an append-only event.</p></div><span className="panel-badge">AUDITED</span></div>
          <div className="distribution-content">
            <div className="distribution-bars">
              <div className="distribution-label"><span>Pending review</span><strong>{pendingCount}</strong></div>
              <div className="distribution-track"><i style={{ width: requests.length ? `${(pendingCount / requests.length) * 100}%` : "0%" }} /></div>
              <div className="distribution-label" style={{ marginTop: 14 }}><span>Currently valid</span><strong>{approvedCount}</strong></div>
              <div className="distribution-track"><i style={{ width: requests.length ? `${(approvedCount / requests.length) * 100}%` : "0%" }} /></div>
            </div>
            <div className="distribution-total"><span>Transitions</span><strong>Append<span> only</span></strong></div>
          </div>
        </article>
      </section>

      {isFormOpen && (
        <div className="modal-backdrop" role="presentation" onMouseDown={(event) => event.target === event.currentTarget && setIsFormOpen(false)}>
          <section className="asset-modal" role="dialog" aria-modal="true" aria-labelledby="request-modal-title">
            <div className="modal-heading">
              <div><span className="state-kicker">ASSESSMENTS</span><h2 id="request-modal-title">Request an assessment</h2><p>An administrator reviews scope and evidence before approval. No scanning starts from this form.</p></div>
              <button className="icon-button" aria-label="Close dialog" onClick={() => setIsFormOpen(false)}><X size={18} /></button>
            </div>
            <form className="asset-form" onSubmit={submitRequest}>
              <RequestFormFields form={form} setForm={setForm} assets={assets} />
              {formError && <p className="form-error" role="alert">{formError}</p>}
              <div className="form-actions">
                <button className="button button-quiet" type="button" onClick={() => setIsFormOpen(false)}>Cancel</button>
                <button className="button button-primary" type="submit" disabled={saving}>
                  {saving ? <><span className="spinner spinner-small" /> Submitting…</> : <><Check size={16} /> Submit request</>}
                </button>
              </div>
            </form>
          </section>
        </div>
      )}

      {decision && (
        <div className="modal-backdrop" role="presentation" onMouseDown={(event) => event.target === event.currentTarget && setDecision(null)}>
          <section className="asset-modal" role="dialog" aria-modal="true" aria-labelledby="decision-modal-title">
            <div className="modal-heading">
              <div>
                <span className="state-kicker">{decision.action.toUpperCase()}</span>
                <h2 id="decision-modal-title">
                  {decision.action === "approve" ? "Approve authorization" : decision.action === "reject" ? "Reject authorization" : "Revoke approval"}
                </h2>
                <p>{assetName(decision.request.asset)} · {decision.request.purpose}</p>
              </div>
              <button className="icon-button" aria-label="Close dialog" onClick={() => setDecision(null)}><X size={18} /></button>
            </div>
            <form className="asset-form" onSubmit={submitDecision}>
              <label>
                Reason {decision.action === "approve" ? <span className="optional-label">OPTIONAL</span> : <span className="optional-label">REQUIRED</span>}
                <textarea
                  rows={3}
                  autoFocus
                  maxLength={500}
                  value={decisionReason}
                  onChange={(event) => setDecisionReason(event.target.value)}
                  placeholder={decision.action === "approve" ? "Optional note for the record" : "Explain this decision for the audit trail"}
                />
              </label>
              {decisionError && <p className="form-error" role="alert">{decisionError}</p>}
              <div className="form-actions">
                <button className="button button-quiet" type="button" onClick={() => setDecision(null)}>Cancel</button>
                <button className="button button-primary" type="submit" disabled={decisionBusy}>
                  {decisionBusy ? <><span className="spinner spinner-small" /> Saving…</> : <><Check size={16} /> Confirm {decision.action}</>}
                </button>
              </div>
            </form>
          </section>
        </div>
      )}

      {toast && <div className="toast-message" role="status"><Check size={16} />{toast}<button aria-label="Dismiss message" onClick={() => setToast("")}><X size={14} /></button></div>}
    </>
  );
}
