"use client";

import {
  ChevronLeft,
  ChevronRight,
  LockKeyhole,
  LogIn,
  Plus,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  SlidersHorizontal,
  X,
} from "lucide-react";
import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  ApiError,
  RiskAssessment,
  RiskPriority,
  evaluateRisk,
  fetchCsrfToken,
  fetchRiskAssessments,
} from "@/lib/api";

type LoadState = "loading" | "ready" | "unauthenticated" | "forbidden" | "error";

const PRIORITY_LABELS: Record<RiskPriority, string> = {
  critical: "Critical",
  high: "High",
  medium: "Medium",
  low: "Low",
};

function formatDate(value: string | null) {
  if (!value) return "—";
  return new Intl.DateTimeFormat("en", { month: "short", day: "numeric", year: "numeric" }).format(new Date(value));
}

function getErrorMessage(error: unknown) {
  return error instanceof Error ? error.message : "Something went wrong while contacting AVM.";
}

export default function RiskPage() {
  const [tenantId, setTenantId] = useState("");
  const [tenantInput, setTenantInput] = useState("");
  const [page, setPage] = useState(1);
  const [priorityFilter, setPriorityFilter] = useState("");
  const [items, setItems] = useState<RiskAssessment[]>([]);
  const [count, setCount] = useState(0);
  const [hasNext, setHasNext] = useState(false);
  const [hasPrev, setHasPrev] = useState(false);
  const [loadState, setLoadState] = useState<LoadState>("loading");
  const [errorMessage, setErrorMessage] = useState("");

  const [evaluating, setEvaluating] = useState(false);
  const [findingId, setFindingId] = useState("");
  const [cveId, setCveId] = useState("");
  const [evalError, setEvalError] = useState("");
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setLoadState("loading");
    setErrorMessage("");
    try {
      const data = await fetchRiskAssessments(tenantId || undefined, page, {
        priority: priorityFilter || undefined,
      });
      setItems(data.results);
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
  }, [tenantId, page, priorityFilter]);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleEvaluate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!findingId.trim()) {
      setEvalError("Finding UUID is required.");
      return;
    }
    setSaving(true);
    setEvalError("");
    try {
      const csrf = await fetchCsrfToken();
      await evaluateRisk(
        { finding: findingId.trim(), cve_id: cveId.trim() || undefined },
        csrf,
        tenantId || undefined,
      );
      setEvaluating(false);
      setFindingId("");
      setCveId("");
      await load();
    } catch (error) {
      setEvalError(getErrorMessage(error));
    } finally {
      setSaving(false);
    }
  }

  const criticalCount = items.filter((item) => item.priority === "critical").length;

  return (
    <>
      <section className="page-heading">
        <div>
          <div className="eyebrow"><span className="eyebrow-dot" /> RISK MANAGEMENT <span className="eyebrow-slash">/</span> PRIORITIZATION</div>
          <h1>Risk prioritization<span className="heading-period">.</span></h1>
          <p className="page-subtitle">Explainable, versioned risk scores computed from CVSS/source severity, asset criticality, CISA KEV, and EPSS — separate from source severity.</p>
        </div>
        <div className="heading-actions">
          <button className="button button-secondary" type="button" onClick={() => void load()}>
            <RefreshCw size={15} /> Refresh
          </button>
          <button
            className="button button-primary"
            type="button"
            disabled={loadState !== "ready"}
            onClick={() => {
              setEvalError("");
              setEvaluating(true);
            }}
          >
            <Plus size={16} /> Evaluate finding
          </button>
        </div>
      </section>

      <section className="metrics-grid">
        <article className="metric-card">
          <div className="metric-top"><span>Evaluations</span><ShieldCheck size={17} /></div>
          <strong>{loadState === "ready" ? count : "—"}</strong>
          <small>Scoped to active tenant</small>
        </article>
        <article className="metric-card">
          <div className="metric-top"><span>Critical priority</span><ShieldAlert size={17} /></div>
          <strong>{loadState === "ready" ? criticalCount : "—"}</strong>
          <small>On this page</small>
        </article>
        <article className="metric-card">
          <div className="metric-top"><span>Policy version</span><ShieldCheck size={17} /></div>
          <strong>v1.1</strong>
          <small>v1.1-default deterministic</small>
        </article>
        <article className="metric-card">
          <div className="metric-top"><span>Source severity</span><LockKeyhole size={17} /></div>
          <strong>Immutable</strong>
          <small>Never overwritten by risk score</small>
        </article>
      </section>

      <section className="inventory-panel">
        <div className="panel-heading">
          <div>
            <h2>Risk assessments</h2>
            <p>Each evaluation records its scoring rationale and recommended SLA due date.</p>
          </div>
          <span className="panel-badge">V1.1</span>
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
                aria-label="Filter by priority"
                value={priorityFilter}
                onChange={(event) => {
                  setPage(1);
                  setPriorityFilter(event.target.value);
                }}
              >
                <option value="">All priorities</option>
                {(Object.keys(PRIORITY_LABELS) as RiskPriority[]).map((p) => (
                  <option key={p} value={p}>{PRIORITY_LABELS[p]}</option>
                ))}
              </select>
            </label>
          </div>
        </div>

        {loadState === "loading" && (
          <div className="state-panel"><RefreshCw size={18} /> Loading risk assessments…</div>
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
            <div><strong>Could not load risk assessments</strong><p>{errorMessage}</p></div>
          </div>
        )}

        {loadState === "ready" && items.length === 0 && (
          <div className="state-panel">
            <ShieldCheck size={18} />
            <div>
              <strong>No risk assessments yet</strong>
              <p>Evaluate a finding (optionally linked to a CVE record) to generate an explainable priority score.</p>
            </div>
          </div>
        )}

        {loadState === "ready" && items.length > 0 && (
          <>
            <div className="table-scroll">
              <table className="asset-table">
                <thead>
                  <tr>
                    <th>FINDING / CVE</th>
                    <th>PRIORITY</th>
                    <th>SCORE</th>
                    <th>RATIONALE</th>
                    <th>REC. DUE</th>
                    <th>EVALUATED</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((item) => (
                    <tr key={item.id}>
                      <td>
                        <div className="asset-details">
                          <strong>{item.cve_id || "No CVE linked"}</strong>
                          <span>Finding {item.finding.slice(0, 8)}</span>
                        </div>
                      </td>
                      <td>
                        <span className={`severity-chip severity-${item.priority}`}>
                          {PRIORITY_LABELS[item.priority]}
                        </span>
                      </td>
                      <td><strong>{item.score}</strong><span className="date-cell"> / 100</span></td>
                      <td><span className="date-cell">{item.rationale.join(" · ")}</span></td>
                      <td><span className="date-cell">{formatDate(item.recommended_due_date)}</span></td>
                      <td><span className="date-cell">{formatDate(item.created_at)}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="pagination">
              <span>Showing {items.length} of {count}</span>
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

      {evaluating && (
        <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="Evaluate finding risk">
          <div className="modal">
            <div className="modal-header">
              <div>
                <h2>Evaluate finding risk</h2>
                <p>Computes a versioned priority score without modifying source severity.</p>
              </div>
              <button className="icon-button" type="button" aria-label="Close" onClick={() => setEvaluating(false)}>
                <X size={18} />
              </button>
            </div>
            <form className="asset-form" onSubmit={handleEvaluate}>
              <label>
                Finding UUID
                <input value={findingId} onChange={(event) => setFindingId(event.target.value)} placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx" />
              </label>
              <label>
                CVE ID (optional)
                <input value={cveId} onChange={(event) => setCveId(event.target.value)} placeholder="e.g. CVE-2026-9999" />
                <span className="field-hint">Must exist in the vulnerability intelligence catalog if supplied.</span>
              </label>
              {evalError && <p className="form-error">{evalError}</p>}
              <div className="modal-actions">
                <button className="button button-secondary" type="button" onClick={() => setEvaluating(false)}>Cancel</button>
                <button className="button button-primary" type="submit" disabled={saving}>
                  {saving ? "Evaluating…" : "Run evaluation"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </>
  );
}
