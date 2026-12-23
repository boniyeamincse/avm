"use client";

import {
  Bug,
  ChevronLeft,
  ChevronRight,
  LockKeyhole,
  LogIn,
  RefreshCw,
  ShieldAlert,
  SlidersHorizontal,
  X,
} from "lucide-react";
import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  ApiError,
  Finding,
  FindingSeverity,
  FindingStatus,
  fetchCsrfToken,
  fetchFindings,
  updateFinding,
} from "@/lib/api";

type LoadState = "loading" | "ready" | "unauthenticated" | "forbidden" | "error";

const STATUS_LABELS: Record<FindingStatus, string> = {
  new: "New",
  triaged: "Triaged",
  assigned: "Assigned",
  in_progress: "In progress",
  resolved: "Resolved",
  false_positive: "False positive",
};

const SEVERITY_LABELS: Record<FindingSeverity, string> = {
  critical: "Critical",
  high: "High",
  medium: "Medium",
  low: "Low",
  info: "Info",
};

const ALLOWED_TRANSITIONS: Record<FindingStatus, FindingStatus[]> = {
  new: ["triaged", "false_positive"],
  triaged: ["assigned", "in_progress", "false_positive"],
  assigned: ["in_progress", "triaged", "false_positive"],
  in_progress: ["resolved", "triaged", "false_positive"],
  resolved: ["triaged"],
  false_positive: ["triaged"],
};

const CLOSING_STATUSES: FindingStatus[] = ["resolved", "false_positive"];

function formatDate(value: string) {
  return new Intl.DateTimeFormat("en", { month: "short", day: "numeric", year: "numeric" }).format(new Date(value));
}

function getErrorMessage(error: unknown) {
  return error instanceof Error ? error.message : "Something went wrong while contacting AVM.";
}

export default function FindingsPage() {
  const [tenantId, setTenantId] = useState("");
  const [tenantInput, setTenantInput] = useState("");
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState("");
  const [severityFilter, setSeverityFilter] = useState("");
  const [findings, setFindings] = useState<Finding[]>([]);
  const [count, setCount] = useState(0);
  const [hasNext, setHasNext] = useState(false);
  const [hasPrev, setHasPrev] = useState(false);
  const [loadState, setLoadState] = useState<LoadState>("loading");
  const [errorMessage, setErrorMessage] = useState("");
  const [selected, setSelected] = useState<Finding | null>(null);
  const [nextStatus, setNextStatus] = useState<FindingStatus>("triaged");
  const [assignedTo, setAssignedTo] = useState("");
  const [resolutionNote, setResolutionNote] = useState("");
  const [formError, setFormError] = useState("");
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setLoadState("loading");
    setErrorMessage("");
    try {
      const data = await fetchFindings(tenantId || undefined, page, {
        status: statusFilter || undefined,
        severity: severityFilter || undefined,
      });
      setFindings(data.results);
      setCount(data.count);
      setHasNext(Boolean(data.next));
      setHasPrev(Boolean(data.previous));
      setLoadState("ready");
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        setLoadState("unauthenticated");
      } else if (error instanceof ApiError && error.status === 403) {
        setLoadState("forbidden");
        setErrorMessage(error.message);
      } else {
        setLoadState("error");
        setErrorMessage(getErrorMessage(error));
      }
    }
  }, [tenantId, page, statusFilter, severityFilter]);

  useEffect(() => {
    void load();
  }, [load]);

  function openTriage(finding: Finding) {
    setSelected(finding);
    setNextStatus(finding.status);
    setAssignedTo(finding.assigned_to ? String(finding.assigned_to) : "");
    setResolutionNote(finding.resolution_note);
    setFormError("");
  }

  async function handleSave(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selected) return;
    if (assignedTo.trim() && !/^\d+$/.test(assignedTo.trim())) {
      setFormError("Assignee must be a numeric user ID from this tenant.");
      return;
    }
    if (nextStatus !== selected.status && CLOSING_STATUSES.includes(nextStatus) && !resolutionNote.trim()) {
      setFormError(`A resolution note is required to mark a finding as '${nextStatus}'.`);
      return;
    }
    setSaving(true);
    setFormError("");
    try {
      const csrf = await fetchCsrfToken();
      await updateFinding(
        selected.id,
        {
          status: nextStatus,
          assigned_to: assignedTo.trim() ? Number(assignedTo.trim()) : null,
          resolution_note: resolutionNote.trim(),
        },
        csrf,
        tenantId || undefined,
      );
      setSelected(null);
      await load();
    } catch (error) {
      setFormError(getErrorMessage(error));
    } finally {
      setSaving(false);
    }
  }

  const openCount = findings.filter((f) => !CLOSING_STATUSES.includes(f.status)).length;
  const criticalCount = findings.filter((f) => f.source_severity === "critical").length;

  return (
    <>
      <section className="page-heading">
        <div>
          <div className="eyebrow"><span className="eyebrow-dot" /> VULNERABILITIES <span className="eyebrow-slash">/</span> ALL FINDINGS</div>
          <h1>Findings<span className="heading-period">.</span></h1>
          <p className="page-subtitle">Tenant-scoped vulnerability triage. Source severity and provenance stay read-only; no verified status is exposed in V1.</p>
        </div>
        <div className="heading-actions">
          <button className="button button-secondary" type="button" onClick={() => void load()}>
            <RefreshCw size={15} /> Refresh
          </button>
        </div>
      </section>

      <section className="metrics-grid">
        <article className="metric-card">
          <div className="metric-top"><span>Total findings</span><Bug size={17} /></div>
          <strong>{loadState === "ready" ? count : "—"}</strong>
          <small>Scoped to active tenant</small>
        </article>
        <article className="metric-card">
          <div className="metric-top"><span>Open (this page)</span><ShieldAlert size={17} /></div>
          <strong>{loadState === "ready" ? openCount : "—"}</strong>
          <small>New, triaged, assigned, in progress</small>
        </article>
        <article className="metric-card">
          <div className="metric-top"><span>Critical (this page)</span><ShieldAlert size={17} /></div>
          <strong>{loadState === "ready" ? criticalCount : "—"}</strong>
          <small>Source severity</small>
        </article>
        <article className="metric-card">
          <div className="metric-top"><span>Intake source</span><LockKeyhole size={17} /></div>
          <strong>Gated</strong>
          <small>Active scanning disabled (DEC-003)</small>
        </article>
      </section>

      <section className="inventory-panel">
        <div className="panel-heading">
          <div>
            <h2>Triage queue</h2>
            <p>Review findings, assign active tenant members, and record resolution notes before closing.</p>
          </div>
          <span className="panel-badge">V1 API</span>
        </div>

        <div className="toolbar">
          <form
            className="tenant-form"
            onSubmit={(event) => {
              event.preventDefault();
              setPage(1);
              setTenantId(tenantInput.trim());
            }}
          >
            <input
              aria-label="Tenant ID"
              placeholder="X-Tenant-ID (optional for single tenant)"
              value={tenantInput}
              onChange={(event) => setTenantInput(event.target.value)}
            />
            <button className="button button-secondary" type="submit">Apply tenant</button>
          </form>

          <div className="toolbar-controls">
            <label className="select-wrap">
              <SlidersHorizontal size={14} />
              <select
                aria-label="Filter by status"
                value={statusFilter}
                onChange={(event) => {
                  setPage(1);
                  setStatusFilter(event.target.value);
                }}
              >
                <option value="">All statuses</option>
                {(Object.keys(STATUS_LABELS) as FindingStatus[]).map((s) => (
                  <option key={s} value={s}>{STATUS_LABELS[s]}</option>
                ))}
              </select>
            </label>
            <select
              aria-label="Filter by severity"
              value={severityFilter}
              onChange={(event) => {
                setPage(1);
                setSeverityFilter(event.target.value);
              }}
            >
              <option value="">All severities</option>
              {(Object.keys(SEVERITY_LABELS) as FindingSeverity[]).map((s) => (
                <option key={s} value={s}>{SEVERITY_LABELS[s]}</option>
              ))}
            </select>
          </div>
        </div>

        {loadState === "loading" && (
          <div className="state-panel"><RefreshCw size={18} /> Loading tenant findings…</div>
        )}

        {(loadState === "unauthenticated" || loadState === "forbidden") && (
          <div className="state-panel">
            <LockKeyhole size={18} />
            <div>
              <strong>Session or tenant access required</strong>
              <p>{errorMessage || "Sign in through Django admin with an active tenant membership, then refresh this page."}</p>
            </div>
            <a className="button button-primary" href="/admin/" target="_blank" rel="noreferrer"><LogIn size={15} /> Sign in</a>
          </div>
        )}

        {loadState === "error" && (
          <div className="state-panel state-error">
            <ShieldAlert size={18} />
            <div><strong>Could not load findings</strong><p>{errorMessage}</p></div>
          </div>
        )}

        {loadState === "ready" && findings.length === 0 && (
          <div className="state-panel">
            <Bug size={18} />
            <div>
              <strong>No findings found</strong>
              <p>Findings appear here once imported or created via approved assessment intake.</p>
            </div>
          </div>
        )}

        {loadState === "ready" && findings.length > 0 && (
          <>
            <div className="table-scroll">
              <table className="asset-table">
                <thead>
                  <tr>
                    <th>FINDING</th>
                    <th>SEVERITY</th>
                    <th>STATUS</th>
                    <th>SOURCE</th>
                    <th>ASSIGNEE</th>
                    <th>UPDATED</th>
                    <th><span className="sr-only">Actions</span></th>
                  </tr>
                </thead>
                <tbody>
                  {findings.map((finding) => (
                    <tr key={finding.id}>
                      <td>
                        <div className="asset-details">
                          <strong>{finding.title}</strong>
                          <span>{finding.source_ref || finding.id.slice(0, 8)}</span>
                        </div>
                      </td>
                      <td>
                        <span className={`severity-chip severity-${finding.source_severity}`}>
                          {SEVERITY_LABELS[finding.source_severity]}
                        </span>
                      </td>
                      <td>
                        <span className="asset-status asset-status-active">
                          <i />{STATUS_LABELS[finding.status]}
                        </span>
                      </td>
                      <td><span className="date-cell">{finding.source}</span></td>
                      <td><span className="date-cell">{finding.assigned_to ? `User #${finding.assigned_to}` : "Unassigned"}</span></td>
                      <td><span className="date-cell">{formatDate(finding.updated_at)}</span></td>
                      <td>
                        <button className="button button-secondary" type="button" onClick={() => openTriage(finding)}>
                          Triage
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="pagination">
              <span>Showing {findings.length} of {count}</span>
              <div>
                <button className="button button-secondary" type="button" disabled={!hasPrev} onClick={() => setPage((p) => p - 1)}>
                  <ChevronLeft size={15} /> Previous
                </button>
                <button className="button button-secondary" type="button" disabled={!hasNext} onClick={() => setPage((p) => p + 1)}>
                  Next <ChevronRight size={15} />
                </button>
              </div>
            </div>
          </>
        )}
      </section>

      {selected && (
        <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="Triage finding">
          <div className="modal">
            <div className="modal-header">
              <div>
                <h2>Triage finding</h2>
                <p>{selected.title} · {SEVERITY_LABELS[selected.source_severity]} ({selected.source})</p>
              </div>
              <button className="icon-button" type="button" aria-label="Close" onClick={() => setSelected(null)}>
                <X size={18} />
              </button>
            </div>
            <form className="asset-form" onSubmit={handleSave}>
              <label>
                Status
                <select value={nextStatus} onChange={(event) => setNextStatus(event.target.value as FindingStatus)}>
                  <option value={selected.status}>{STATUS_LABELS[selected.status]} (current)</option>
                  {ALLOWED_TRANSITIONS[selected.status].map((s) => (
                    <option key={s} value={s}>{STATUS_LABELS[s]}</option>
                  ))}
                </select>
              </label>
              <label>
                Assigned user ID (optional)
                <input
                  value={assignedTo}
                  onChange={(event) => setAssignedTo(event.target.value)}
                  placeholder="Active tenant member user ID"
                />
              </label>
              <label>
                Resolution note
                <textarea
                  rows={3}
                  value={resolutionNote}
                  onChange={(event) => setResolutionNote(event.target.value)}
                  placeholder="Required when marking resolved or false positive"
                />
              </label>
              {formError && <p className="form-error">{formError}</p>}
              <div className="modal-actions">
                <button className="button button-secondary" type="button" onClick={() => setSelected(null)}>Cancel</button>
                <button className="button button-primary" type="submit" disabled={saving}>
                  {saving ? "Saving…" : "Save triage"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </>
  );
}
