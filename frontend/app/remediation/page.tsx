"use client";

import {
  Check,
  ChevronLeft,
  ChevronRight,
  LockKeyhole,
  LogIn,
  Plus,
  RefreshCw,
  ShieldAlert,
  SlidersHorizontal,
  X,
} from "lucide-react";
import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  ApiError,
  Remediation,
  RemediationStatus,
  createRemediation,
  fetchCsrfToken,
  fetchRemediations,
  updateRemediation,
} from "@/lib/api";

type LoadState = "loading" | "ready" | "unauthenticated" | "forbidden" | "error";

const STATUS_LABELS: Record<RemediationStatus, string> = {
  open: "Open",
  in_progress: "In progress",
  resolved: "Resolved",
  accepted_risk: "Accepted risk",
  exception: "Exception",
};

const ALLOWED_TRANSITIONS: Record<RemediationStatus, RemediationStatus[]> = {
  open: ["in_progress", "resolved", "accepted_risk", "exception"],
  in_progress: ["open", "resolved", "accepted_risk", "exception"],
  resolved: ["open", "in_progress"],
  accepted_risk: ["open"],
  exception: ["open"],
};

const CLOSING_STATUSES: RemediationStatus[] = ["resolved", "accepted_risk", "exception"];

function formatDate(value: string | null) {
  if (!value) return "—";
  return new Intl.DateTimeFormat("en", { month: "short", day: "numeric", year: "numeric" }).format(new Date(value));
}

function getErrorMessage(error: unknown) {
  return error instanceof Error ? error.message : "Something went wrong while contacting AVM.";
}

export default function RemediationPage() {
  const [tenantId, setTenantId] = useState("");
  const [tenantInput, setTenantInput] = useState("");
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState("");
  const [items, setItems] = useState<Remediation[]>([]);
  const [count, setCount] = useState(0);
  const [hasNext, setHasNext] = useState(false);
  const [hasPrev, setHasPrev] = useState(false);
  const [loadState, setLoadState] = useState<LoadState>("loading");
  const [errorMessage, setErrorMessage] = useState("");

  const [creating, setCreating] = useState(false);
  const [newFindingId, setNewFindingId] = useState("");
  const [newTitle, setNewTitle] = useState("");
  const [newDescription, setNewDescription] = useState("");
  const [newAssignedTo, setNewAssignedTo] = useState("");
  const [newDueDate, setNewDueDate] = useState("");
  const [createError, setCreateError] = useState("");

  const [selected, setSelected] = useState<Remediation | null>(null);
  const [editStatus, setEditStatus] = useState<RemediationStatus>("open");
  const [editAssignedTo, setEditAssignedTo] = useState("");
  const [editDueDate, setEditDueDate] = useState("");
  const [editResolutionNote, setEditResolutionNote] = useState("");
  const [editError, setEditError] = useState("");

  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setLoadState("loading");
    setErrorMessage("");
    try {
      const data = await fetchRemediations(tenantId || undefined, page, {
        status: statusFilter || undefined,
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
  }, [tenantId, page, statusFilter]);

  useEffect(() => {
    void load();
  }, [load]);

  function openEdit(item: Remediation) {
    setSelected(item);
    setEditStatus(item.status);
    setEditAssignedTo(item.assigned_to ? String(item.assigned_to) : "");
    setEditDueDate(item.due_date ?? "");
    setEditResolutionNote(item.resolution_note);
    setEditError("");
  }

  async function handleCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!newFindingId.trim() || !newTitle.trim()) {
      setCreateError("Finding UUID and title are required.");
      return;
    }
    if (newAssignedTo.trim() && !/^\d+$/.test(newAssignedTo.trim())) {
      setCreateError("Assignee must be a numeric user ID from this tenant.");
      return;
    }
    setSaving(true);
    setCreateError("");
    try {
      const csrf = await fetchCsrfToken();
      await createRemediation(
        {
          finding: newFindingId.trim(),
          title: newTitle.trim(),
          description: newDescription.trim(),
          assigned_to: newAssignedTo.trim() ? Number(newAssignedTo.trim()) : null,
          due_date: newDueDate || null,
        },
        csrf,
        tenantId || undefined,
      );
      setCreating(false);
      setNewFindingId("");
      setNewTitle("");
      setNewDescription("");
      setNewAssignedTo("");
      setNewDueDate("");
      await load();
    } catch (error) {
      setCreateError(getErrorMessage(error));
    } finally {
      setSaving(false);
    }
  }

  async function handleUpdate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selected) return;
    if (editAssignedTo.trim() && !/^\d+$/.test(editAssignedTo.trim())) {
      setEditError("Assignee must be a numeric user ID from this tenant.");
      return;
    }
    if (editStatus !== selected.status && CLOSING_STATUSES.includes(editStatus) && !editResolutionNote.trim()) {
      setEditError(`A resolution note is required to mark a remediation as '${editStatus}'.`);
      return;
    }
    setSaving(true);
    setEditError("");
    try {
      const csrf = await fetchCsrfToken();
      await updateRemediation(
        selected.id,
        {
          status: editStatus,
          assigned_to: editAssignedTo.trim() ? Number(editAssignedTo.trim()) : null,
          due_date: editDueDate || null,
          resolution_note: editResolutionNote.trim(),
        },
        csrf,
        tenantId || undefined,
      );
      setSelected(null);
      await load();
    } catch (error) {
      setEditError(getErrorMessage(error));
    } finally {
      setSaving(false);
    }
  }

  const openCount = items.filter((item) => item.status === "open" || item.status === "in_progress").length;

  return (
    <>
      <section className="page-heading">
        <div>
          <div className="eyebrow"><span className="eyebrow-dot" /> REMEDIATION <span className="eyebrow-slash">/</span> TASKS</div>
          <h1>Remediation<span className="heading-period">.</span></h1>
          <p className="page-subtitle">Track manual fixes linked to tenant findings. Automated SLA tiers and rescan verification are planned for V1.1.</p>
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
              setCreateError("");
              setCreating(true);
            }}
          >
            <Plus size={16} /> New task
          </button>
        </div>
      </section>

      <section className="metrics-grid">
        <article className="metric-card">
          <div className="metric-top"><span>Total tasks</span><Check size={17} /></div>
          <strong>{loadState === "ready" ? count : "—"}</strong>
          <small>Scoped to active tenant</small>
        </article>
        <article className="metric-card">
          <div className="metric-top"><span>Active (this page)</span><RefreshCw size={17} /></div>
          <strong>{loadState === "ready" ? openCount : "—"}</strong>
          <small>Open or in progress</small>
        </article>
        <article className="metric-card">
          <div className="metric-top"><span>Verification</span><LockKeyhole size={17} /></div>
          <strong>V1.1</strong>
          <small>Rescan verification not enabled</small>
        </article>
        <article className="metric-card">
          <div className="metric-top"><span>SLA automation</span><LockKeyhole size={17} /></div>
          <strong>Manual</strong>
          <small>Optional due dates only in V1</small>
        </article>
      </section>

      <section className="inventory-panel">
        <div className="panel-heading">
          <div>
            <h2>Remediation tasks</h2>
            <p>Assign tasks to active tenant members and record a resolution note before closing.</p>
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
                {(Object.keys(STATUS_LABELS) as RemediationStatus[]).map((s) => (
                  <option key={s} value={s}>{STATUS_LABELS[s]}</option>
                ))}
              </select>
            </label>
          </div>
        </div>

        {loadState === "loading" && (
          <div className="state-panel"><RefreshCw size={18} /> Loading remediation tasks…</div>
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
            <div><strong>Could not load remediations</strong><p>{errorMessage}</p></div>
          </div>
        )}

        {loadState === "ready" && items.length === 0 && (
          <div className="state-panel">
            <Check size={18} />
            <div>
              <strong>No remediation tasks yet</strong>
              <p>Create a manual task linked to an existing finding UUID in this tenant.</p>
            </div>
          </div>
        )}

        {loadState === "ready" && items.length > 0 && (
          <>
            <div className="table-scroll">
              <table className="asset-table">
                <thead>
                  <tr>
                    <th>TASK</th>
                    <th>STATUS</th>
                    <th>ASSIGNEE</th>
                    <th>DUE DATE</th>
                    <th>UPDATED</th>
                    <th><span className="sr-only">Actions</span></th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((item) => (
                    <tr key={item.id}>
                      <td>
                        <div className="asset-details">
                          <strong>{item.title}</strong>
                          <span>Finding {item.finding.slice(0, 8)}</span>
                        </div>
                      </td>
                      <td>
                        <span className="asset-status asset-status-active">
                          <i />{STATUS_LABELS[item.status]}
                        </span>
                      </td>
                      <td><span className="date-cell">{item.assigned_to ? `User #${item.assigned_to}` : "Unassigned"}</span></td>
                      <td><span className="date-cell">{formatDate(item.due_date)}</span></td>
                      <td><span className="date-cell">{formatDate(item.updated_at)}</span></td>
                      <td>
                        <button className="button button-secondary" type="button" onClick={() => openEdit(item)}>
                          Update
                        </button>
                      </td>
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

      {creating && (
        <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="Create remediation task">
          <div className="modal">
            <div className="modal-header">
              <div>
                <h2>New remediation task</h2>
                <p>Link to an existing finding UUID in the active tenant.</p>
              </div>
              <button className="icon-button" type="button" aria-label="Close" onClick={() => setCreating(false)}>
                <X size={18} />
              </button>
            </div>
            <form className="asset-form" onSubmit={handleCreate}>
              <label>
                Finding UUID
                <input value={newFindingId} onChange={(event) => setNewFindingId(event.target.value)} placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx" />
              </label>
              <label>
                Title
                <input maxLength={200} value={newTitle} onChange={(event) => setNewTitle(event.target.value)} placeholder="e.g. Upgrade OpenSSL to 3.0.15" />
              </label>
              <label>
                Description (optional)
                <textarea rows={2} value={newDescription} onChange={(event) => setNewDescription(event.target.value)} />
              </label>
              <div className="form-grid">
                <label>
                  Assigned user ID (optional)
                  <input value={newAssignedTo} onChange={(event) => setNewAssignedTo(event.target.value)} placeholder="Active tenant member ID" />
                </label>
                <label>
                  Manual due date (optional)
                  <input type="date" value={newDueDate} onChange={(event) => setNewDueDate(event.target.value)} />
                </label>
              </div>
              {createError && <p className="form-error">{createError}</p>}
              <div className="modal-actions">
                <button className="button button-secondary" type="button" onClick={() => setCreating(false)}>Cancel</button>
                <button className="button button-primary" type="submit" disabled={saving}>
                  {saving ? "Creating…" : "Create task"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {selected && (
        <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="Update remediation task">
          <div className="modal">
            <div className="modal-header">
              <div>
                <h2>Update remediation</h2>
                <p>{selected.title}</p>
              </div>
              <button className="icon-button" type="button" aria-label="Close" onClick={() => setSelected(null)}>
                <X size={18} />
              </button>
            </div>
            <form className="asset-form" onSubmit={handleUpdate}>
              <label>
                Status
                <select value={editStatus} onChange={(event) => setEditStatus(event.target.value as RemediationStatus)}>
                  <option value={selected.status}>{STATUS_LABELS[selected.status]} (current)</option>
                  {ALLOWED_TRANSITIONS[selected.status].map((s) => (
                    <option key={s} value={s}>{STATUS_LABELS[s]}</option>
                  ))}
                </select>
              </label>
              <div className="form-grid">
                <label>
                  Assigned user ID (optional)
                  <input value={editAssignedTo} onChange={(event) => setEditAssignedTo(event.target.value)} placeholder="Active tenant member ID" />
                </label>
                <label>
                  Manual due date (optional)
                  <input type="date" value={editDueDate} onChange={(event) => setEditDueDate(event.target.value)} />
                </label>
              </div>
              <label>
                Resolution note
                <textarea
                  rows={3}
                  value={editResolutionNote}
                  onChange={(event) => setEditResolutionNote(event.target.value)}
                  placeholder="Required for resolved, accepted risk, or exception"
                />
              </label>
              {editError && <p className="form-error">{editError}</p>}
              <div className="modal-actions">
                <button className="button button-secondary" type="button" onClick={() => setSelected(null)}>Cancel</button>
                <button className="button button-primary" type="submit" disabled={saving}>
                  {saving ? "Saving…" : "Save changes"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </>
  );
}
