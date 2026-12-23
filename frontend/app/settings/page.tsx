"use client";

import {
  LockKeyhole,
  LogIn,
  RefreshCw,
  Settings2,
  ShieldAlert,
} from "lucide-react";
import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  ApiError,
  TenantSlaPolicy,
  fetchCsrfToken,
  fetchSlaPolicies,
  updateSlaPolicy,
} from "@/lib/api";

type LoadState = "loading" | "ready" | "unauthenticated" | "forbidden" | "error";

function getErrorMessage(error: unknown) {
  return error instanceof Error ? error.message : "Something went wrong while contacting AVM.";
}

export default function SettingsPage() {
  const [tenantId, setTenantId] = useState("");
  const [tenantInput, setTenantInput] = useState("");
  const [policy, setPolicy] = useState<TenantSlaPolicy | null>(null);
  const [criticalDays, setCriticalDays] = useState("7");
  const [highDays, setHighDays] = useState("30");
  const [mediumDays, setMediumDays] = useState("90");
  const [lowDays, setLowDays] = useState("180");
  const [loadState, setLoadState] = useState<LoadState>("loading");
  const [errorMessage, setErrorMessage] = useState("");
  const [saveMessage, setSaveMessage] = useState("");
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setLoadState("loading");
    setErrorMessage("");
    setSaveMessage("");
    try {
      const data = await fetchSlaPolicies(tenantId || undefined);
      const current = data.results[0] ?? null;
      setPolicy(current);
      if (current) {
        setCriticalDays(String(current.critical_days));
        setHighDays(String(current.high_days));
        setMediumDays(String(current.medium_days));
        setLowDays(String(current.low_days));
      }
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
  }, [tenantId]);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleSave(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!policy) return;
    const values = {
      critical_days: Number(criticalDays),
      high_days: Number(highDays),
      medium_days: Number(mediumDays),
      low_days: Number(lowDays),
    };
    if (Object.values(values).some((v) => !Number.isInteger(v) || v < 1)) {
      setErrorMessage("All SLA tiers must be positive integers (at least 1 day).");
      return;
    }
    setSaving(true);
    setErrorMessage("");
    setSaveMessage("");
    try {
      const csrf = await fetchCsrfToken();
      const updated = await updateSlaPolicy(policy.id, values, csrf, tenantId || undefined);
      setPolicy(updated);
      setSaveMessage("SLA policy saved and recorded in the tenant audit log.");
    } catch (error) {
      setErrorMessage(getErrorMessage(error));
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
      <section className="page-heading">
        <div>
          <div className="eyebrow"><span className="eyebrow-dot" /> ADMINISTRATION <span className="eyebrow-slash">/</span> SETTINGS</div>
          <h1>Settings<span className="heading-period">.</span></h1>
          <p className="page-subtitle">Tenant SLA tier configuration. Membership provisioning remains in the API and Django admin until OIDC (DEV-006) is selected.</p>
        </div>
        <div className="heading-actions">
          <button className="button button-secondary" type="button" onClick={() => void load()}>
            <RefreshCw size={15} /> Refresh
          </button>
        </div>
      </section>

      <section className="inventory-panel">
        <div className="panel-heading">
          <div>
            <h2>Remediation SLA policy</h2>
            <p>Tenant-configurable day limits used by risk prioritization for recommended due dates. Only tenant administrators can save changes.</p>
          </div>
          <span className="panel-badge">V1.1</span>
        </div>

        <div className="toolbar">
          <form
            className="tenant-form"
            onSubmit={(event) => {
              event.preventDefault();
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
        </div>

        {loadState === "loading" && (
          <div className="state-panel"><RefreshCw size={18} /> Loading tenant SLA policy…</div>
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
            <div><strong>Could not load SLA policy</strong><p>{errorMessage}</p></div>
          </div>
        )}

        {loadState === "ready" && policy && (
          <form className="asset-form" style={{ padding: "20px 24px 24px" }} onSubmit={handleSave}>
            <div className="form-grid">
              <label>
                Critical (days)
                <input type="number" min={1} value={criticalDays} onChange={(e) => setCriticalDays(e.target.value)} />
              </label>
              <label>
                High (days)
                <input type="number" min={1} value={highDays} onChange={(e) => setHighDays(e.target.value)} />
              </label>
              <label>
                Medium (days)
                <input type="number" min={1} value={mediumDays} onChange={(e) => setMediumDays(e.target.value)} />
              </label>
              <label>
                Low (days)
                <input type="number" min={1} value={lowDays} onChange={(e) => setLowDays(e.target.value)} />
              </label>
            </div>
            {errorMessage && <p className="form-error">{errorMessage}</p>}
            {saveMessage && <p className="field-hint" style={{ color: "var(--success, #16a34a)" }}>{saveMessage}</p>}
            <div className="modal-actions" style={{ justifyContent: "flex-start" }}>
              <button className="button button-primary" type="submit" disabled={saving}>
                <Settings2 size={15} /> {saving ? "Saving…" : "Save SLA policy"}
              </button>
            </div>
          </form>
        )}
      </section>
    </>
  );
}
