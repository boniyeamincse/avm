"use client";

import {
  Activity,
  ArrowDownUp,
  ArrowRight,
  Check,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Cloud,
  Command,
  Database,
  Filter,
  Globe2,
  LockKeyhole,
  LogIn,
  Monitor,
  MoreHorizontal,
  Plus,
  RefreshCw,
  Router,
  Search,
  Server,
  ShieldAlert,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  X,
} from "lucide-react";
import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import {
  ApiError,
  Asset,
  AssetInput,
  AssetType,
  Criticality,
  createAsset,
  fetchAssets,
  fetchCsrfToken,
  updateAsset,
} from "@/lib/api";

const TYPE_LABELS: Record<AssetType, string> = {
  server: "Server",
  workstation: "Workstation",
  network_device: "Network device",
  web_application: "Web app",
  cloud_resource: "Cloud resource",
  container_image: "Container image",
  other: "Other",
};

const TYPE_ORDER: AssetType[] = [
  "server",
  "workstation",
  "network_device",
  "web_application",
  "cloud_resource",
  "container_image",
  "other",
];

const PRESET_TITLES: Record<string, string> = {
  server: "Servers",
  workstation: "Workstations",
  network_device: "Network devices",
  cloud_resource: "Cloud assets",
  web_application: "Web applications",
};

const CRITICALITY_ORDER: Criticality[] = ["critical", "high", "medium", "low"];

const EMPTY_FORM: AssetInput = {
  name: "",
  identifier: "",
  asset_type: "server",
  criticality: "medium",
  is_active: true,
  owner: null,
};

type LoadState = "loading" | "ready" | "unauthenticated" | "forbidden" | "error";

function formatRelativeDate(dateString: string) {
  const date = new Date(dateString);
  return new Intl.DateTimeFormat("en", { month: "short", day: "numeric", year: "numeric" }).format(date);
}

function getErrorMessage(error: unknown) {
  return error instanceof Error ? error.message : "Something went wrong while contacting AVM.";
}

function TypeIcon({ type }: { type: AssetType }) {
  if (type === "server") return <Server size={17} />;
  if (type === "workstation") return <Monitor size={17} />;
  if (type === "network_device") return <Router size={17} />;
  if (type === "web_application") return <Globe2 size={17} />;
  if (type === "cloud_resource") return <Cloud size={17} />;
  if (type === "container_image") return <Database size={17} />;
  return <Monitor size={17} />;
}

function AssetForm({
  initial,
  saving,
  onCancel,
  onSubmit,
}: {
  initial: AssetInput;
  saving: boolean;
  onCancel: () => void;
  onSubmit: (value: AssetInput) => void;
}) {
  const [form, setForm] = useState(initial);
  const [ownerId, setOwnerId] = useState(initial.owner ? String(initial.owner) : "");
  const [validationMessage, setValidationMessage] = useState("");

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!form.name.trim() || !form.identifier.trim()) {
      setValidationMessage("Name and asset identifier are required.");
      return;
    }
    if (ownerId.trim() && !/^\d+$/.test(ownerId.trim())) {
      setValidationMessage("Owner must be a numeric user ID from this tenant.");
      return;
    }
    setValidationMessage("");
    onSubmit({
      ...form,
      name: form.name.trim(),
      identifier: form.identifier.trim(),
      owner: ownerId.trim() ? Number(ownerId) : null,
    });
  }

  return (
    <form className="asset-form" onSubmit={submit}>
      <label>
        Asset name
        <input autoFocus maxLength={160} value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} placeholder="e.g. Customer Portal" />
      </label>
      <label>
        Identifier
        <input maxLength={512} value={form.identifier} onChange={(event) => setForm({ ...form, identifier: event.target.value })} placeholder="hostname, URL, or resource ID" />
        <span className="field-hint">Use an exact identifier. Wildcards are not accepted.</span>
      </label>
      <div className="form-grid">
        <label>
          Asset type
          <select value={form.asset_type} onChange={(event) => setForm({ ...form, asset_type: event.target.value as AssetType })}>
            {TYPE_ORDER.map((type) => <option key={type} value={type}>{TYPE_LABELS[type]}</option>)}
          </select>
        </label>
        <label>
          Business criticality
          <select value={form.criticality} onChange={(event) => setForm({ ...form, criticality: event.target.value as Criticality })}>
            {CRITICALITY_ORDER.slice().reverse().map((level) => <option key={level} value={level}>{level[0].toUpperCase() + level.slice(1)}</option>)}
          </select>
        </label>
      </div>
      <label>
        Owner user ID <span className="optional-label">OPTIONAL</span>
        <input inputMode="numeric" value={ownerId} onChange={(event) => setOwnerId(event.target.value)} placeholder="Leave blank to assign later" />
        <span className="field-hint">Owner must be an active member of this tenant.</span>
      </label>
      <label className="checkbox-row">
        <input type="checkbox" checked={form.is_active} onChange={(event) => setForm({ ...form, is_active: event.target.checked })} />
        <span><strong>Active asset</strong><small>Inactive assets remain visible but cannot receive new authorization requests.</small></span>
      </label>
      {validationMessage && <p className="form-error" role="alert">{validationMessage}</p>}
      <div className="form-actions">
        <button className="button button-quiet" type="button" onClick={onCancel}>Cancel</button>
        <button className="button button-primary" type="submit" disabled={saving}>
          {saving ? <><span className="spinner spinner-small" /> Saving…</> : <><Check size={16} /> Save asset</>}
        </button>
      </div>
    </form>
  );
}

export default function AssetInventory({ presetType }: { presetType?: AssetType }) {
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
  const [typeFilter, setTypeFilter] = useState(presetType ?? "all");
  const [statusFilter, setStatusFilter] = useState("active");
  const [sortByCriticality, setSortByCriticality] = useState(false);
  const [isFormOpen, setIsFormOpen] = useState(false);
  const [editingAsset, setEditingAsset] = useState<Asset | null>(null);
  const [saving, setSaving] = useState(false);
  const [toast, setToast] = useState("");

  const loadAssets = useCallback(async (tenantId?: string, pageNumber = 1) => {
    setLoadState("loading");
    setLoadError("");
    try {
      const page = await fetchAssets(tenantId, pageNumber);
      setAssets(page.results);
      setTotal(page.count);
      setPageNumber(pageNumber);
      setHasNext(Boolean(page.next));
      setHasPrevious(Boolean(page.previous));
      setLoadState("ready");
    } catch (error) {
      setAssets([]);
      setTotal(0);
      setLoadError(getErrorMessage(error));
      if (error instanceof ApiError && error.status === 403) {
        setLoadState("unauthenticated");
      } else {
        setLoadState("error");
      }
    }
  }, []);

  useEffect(() => {
    const savedTenant = window.localStorage.getItem("avm.tenantId") ?? "";
    setTenantInput(savedTenant);
    setActiveTenant(savedTenant);
    void loadAssets(savedTenant || undefined);
  }, [loadAssets]);

  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(""), 3600);
    return () => window.clearTimeout(timer);
  }, [toast]);

  const filteredAssets = useMemo(() => {
    const query = search.trim().toLowerCase();
    const result = assets.filter((asset) => {
      const matchesQuery = !query || `${asset.name} ${asset.identifier}`.toLowerCase().includes(query);
      const matchesType = typeFilter === "all" || asset.asset_type === typeFilter;
      const matchesStatus = statusFilter === "all" || (statusFilter === "active" ? asset.is_active : !asset.is_active);
      return matchesQuery && matchesType && matchesStatus;
    });
    if (sortByCriticality) {
      result.sort((a, b) => CRITICALITY_ORDER.indexOf(a.criticality) - CRITICALITY_ORDER.indexOf(b.criticality));
    }
    return result;
  }, [assets, search, sortByCriticality, statusFilter, typeFilter]);

  const criticalCount = assets.filter((asset) => asset.criticality === "critical" && asset.is_active).length;
  const activeCount = assets.filter((asset) => asset.is_active).length;
  const pageCount = Math.max(1, Math.ceil(total / 50));
  const typeCounts = TYPE_ORDER.map((type) => ({
    type,
    count: assets.filter((asset) => asset.asset_type === type && asset.is_active).length,
  })).filter((item) => item.count > 0);

  const presetTitle = presetType ? PRESET_TITLES[presetType] ?? "Assets" : null;

  function applyTenant() {
    const nextTenant = tenantInput.trim();
    setActiveTenant(nextTenant);
    if (nextTenant) window.localStorage.setItem("avm.tenantId", nextTenant);
    else window.localStorage.removeItem("avm.tenantId");
    setPageNumber(1);
    void loadAssets(nextTenant || undefined, 1);
  }

  async function saveAsset(input: AssetInput) {
    setSaving(true);
    try {
      const csrfToken = await fetchCsrfToken();
      if (editingAsset) {
        await updateAsset(editingAsset.id, input, csrfToken, activeTenant || undefined);
        setToast("Asset changes saved.");
      } else {
        await createAsset(input, csrfToken, activeTenant || undefined);
        setToast("Asset added to inventory.");
      }
      setIsFormOpen(false);
      setEditingAsset(null);
      setPageNumber(1);
      await loadAssets(activeTenant || undefined, 1);
    } catch (error) {
      setToast(getErrorMessage(error));
    } finally {
      setSaving(false);
    }
  }

  function openCreateForm() {
    setEditingAsset(null);
    setIsFormOpen(true);
  }

  function openEditForm(asset: Asset) {
    setEditingAsset(asset);
    setIsFormOpen(true);
  }

  return (
    <>
      <section className="page-heading">
        <div>
          <div className="eyebrow"><span className="eyebrow-dot" /> SECURITY OPERATIONS <span className="eyebrow-slash">/</span> {presetTitle ? presetTitle.toUpperCase() : "INVENTORY"}</div>
          <h1>{presetTitle ?? "Asset inventory"}<span className="heading-period">.</span></h1>
          <p className="page-subtitle">{presetTitle ? `Every ${presetTitle.toLowerCase()} your team is responsible for protecting.` : "A clear view of the systems your team is responsible for protecting."}</p>
        </div>
        <div className="heading-actions">
          <button className="button button-secondary" onClick={() => void loadAssets(activeTenant || undefined)} disabled={loadState === "loading"}><RefreshCw size={15} className={loadState === "loading" ? "spin-icon" : ""} /> Refresh</button>
          <button className="button button-primary" onClick={openCreateForm} disabled={loadState !== "ready"} title={loadState !== "ready" ? "Connect an authorized tenant session first" : undefined}><Plus size={17} /> Add asset</button>
        </div>
      </section>

      <section className="metric-grid" aria-label="Asset summary">
        <article className="metric-card metric-card-primary">
          <div className="metric-top"><span>Total assets</span><div className="metric-icon metric-icon-blue"><Database size={17} /></div></div>
          <div className="metric-value">{loadState === "loading" ? <span className="skeleton-value" /> : total.toLocaleString()}</div>
          <div className="metric-foot"><span className="metric-indicator"><span className="live-dot" /> Inventory records</span><span className="metric-caption">Across selected tenant</span></div>
          <div className="metric-decoration" />
        </article>
        <article className="metric-card">
          <div className="metric-top"><span>Active assets</span><div className="metric-icon metric-icon-green"><ShieldCheck size={17} /></div></div>
          <div className="metric-value">{loadState === "loading" ? <span className="skeleton-value" /> : activeCount.toLocaleString()}</div>
          <div className="metric-foot"><span className="metric-indicator metric-indicator-green">On this page</span><span className="metric-caption">Ready for authorization</span></div>
        </article>
        <article className="metric-card">
          <div className="metric-top"><span>Critical assets</span><div className="metric-icon metric-icon-amber"><ShieldAlert size={17} /></div></div>
          <div className="metric-value">{loadState === "loading" ? <span className="skeleton-value" /> : criticalCount.toLocaleString()}</div>
          <div className="metric-foot"><span className="metric-indicator metric-indicator-amber">On this page</span><span className="metric-caption">Owner-defined priority</span></div>
        </article>
        <article className="metric-card metric-card-status">
          <div className="metric-top"><span>API session</span><div className={`metric-icon ${loadState === "ready" ? "metric-icon-green" : "metric-icon-amber"}`}><Activity size={17} /></div></div>
          <div className={`status-value ${loadState !== "ready" ? "status-value-pending" : ""}`}><span className="status-pulse" /> {loadState === "ready" ? "Connected" : loadState === "loading" ? "Checking…" : loadState === "unauthenticated" ? "Sign-in required" : "Unavailable"}</div>
          <div className="metric-foot"><span className={`metric-indicator ${loadState === "ready" ? "metric-indicator-green" : "metric-indicator-amber"}`}>{loadState === "ready" ? "Tenant authorized" : "Session not connected"}</span><span className="metric-caption">Local session environment</span></div>
        </article>
      </section>

      <section className="inventory-panel">
        <div className="panel-heading">
          <div><h2>{presetTitle ?? "Registered assets"}</h2><p>Manage inventory and ownership context.</p></div>
          <button className="icon-button panel-more" aria-label="More inventory options"><MoreHorizontal size={20} /></button>
        </div>

        <div className="inventory-toolbar">
          <div className="search-box"><Search size={16} /><input aria-label="Search assets on this page" placeholder="Search this page…" value={search} onChange={(event) => setSearch(event.target.value)} /><kbd><Command size={11} /> K</kbd></div>
          <div className="toolbar-filters">
            <label className="tenant-select"><span>Tenant</span><input aria-label="Tenant UUID" placeholder="Auto-detect" value={tenantInput} onChange={(event) => setTenantInput(event.target.value)} onKeyDown={(event) => event.key === "Enter" && applyTenant()} /><button className="mini-apply" onClick={applyTenant}>Apply</button></label>
            {!presetType && <label className="filter-select"><Filter size={15} /><select aria-label="Filter by asset type" value={typeFilter} onChange={(event) => setTypeFilter(event.target.value)}><option value="all">All types</option>{TYPE_ORDER.map((type) => <option key={type} value={type}>{TYPE_LABELS[type]}</option>)}</select><ChevronDown size={14} /></label>}
            <label className="filter-select filter-status"><SlidersHorizontal size={15} /><select aria-label="Filter by status" value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}><option value="active">Active</option><option value="all">All status</option><option value="inactive">Inactive</option></select><ChevronDown size={14} /></label>
          </div>
        </div>

        {loadState === "loading" && <div className="table-loading"><span className="spinner" /><span>Loading tenant inventory…</span></div>}

        {(loadState === "unauthenticated" || loadState === "forbidden") && (
          <div className="access-state">
            <div className="access-illustration"><LockKeyhole size={24} /></div>
            <div className="access-copy"><span className="state-kicker">SESSION REQUIRED</span><h3>Sign in to your development workspace</h3><p>{loadError || "Your Django session has expired or does not have an active tenant membership."} Sign in through the local Django admin in this development setup, then come back and refresh.</p><div className="access-actions"><a className="button button-primary" href="http://127.0.0.1:8000/admin/login/?next=/admin/" target="_blank" rel="noreferrer"><LogIn size={16} /> Open local sign-in <ArrowRight size={15} /></a><button className="button button-secondary" onClick={() => void loadAssets(activeTenant || undefined)}><RefreshCw size={15} /> Check session</button></div><span className="access-note">Local prototype only · production OIDC is not configured.</span></div>
          </div>
        )}

        {loadState === "error" && <div className="inline-error"><ShieldAlert size={18} /><div><strong>Couldn’t load the inventory</strong><span>{loadError}</span></div><button className="button button-secondary" onClick={() => void loadAssets(activeTenant || undefined)}>Try again</button></div>}

        {loadState === "ready" && assets.length === 0 && (
          <div className="empty-state"><div className="empty-art"><div className="empty-art-ring" /><div className="empty-art-icon"><Database size={24} /></div><Sparkles className="empty-sparkle" size={17} /></div><span className="state-kicker">A CLEAN START</span><h3>Your inventory starts here</h3><p>Add an asset your team is authorized to manage. Assessment approval and scanning are separate workflows.</p><button className="button button-primary" onClick={openCreateForm} disabled={loadState !== "ready"}><Plus size={16} /> Add your first asset</button></div>
        )}

        {loadState === "ready" && assets.length > 0 && filteredAssets.length === 0 && (
          <div className="filtered-empty"><Search size={20} /><strong>No assets match those filters</strong><span>Try a different search or reset your filters.</span><button className="text-button" onClick={() => { setSearch(""); setTypeFilter(presetType ?? "all"); setStatusFilter("all"); }}>Clear filters</button></div>
        )}

        {loadState === "ready" && filteredAssets.length > 0 && (
          <div className="table-scroll">
            <table className="asset-table">
              <thead><tr><th>ASSET</th><th>TYPE</th><th><button className="th-sort" onClick={() => setSortByCriticality((value) => !value)}>CRITICALITY <ArrowDownUp size={12} /></button></th><th>OWNER</th><th>STATUS</th><th>ADDED</th><th><span className="sr-only">Actions</span></th></tr></thead>
              <tbody>{filteredAssets.map((asset) => (
                <tr key={asset.id}>
                  <td><div className="asset-cell"><div className={`asset-icon asset-icon-${asset.asset_type}`}><TypeIcon type={asset.asset_type} /></div><div className="asset-details"><strong>{asset.name}</strong><span>{asset.identifier}</span></div></div></td>
                  <td><span className="type-label"><TypeIcon type={asset.asset_type} />{TYPE_LABELS[asset.asset_type]}</span></td>
                  <td><span className={`criticality criticality-${asset.criticality}`}><i />{asset.criticality[0].toUpperCase() + asset.criticality.slice(1)}</span></td>
                  <td>{asset.owner ? <span className="owner-cell"><span className="owner-avatar">{String(asset.owner).slice(0, 2).toUpperCase()}</span>User #{asset.owner}</span> : <span className="unassigned">Unassigned</span>}</td>
                  <td><span className={`asset-status ${asset.is_active ? "asset-status-active" : "asset-status-inactive"}`}><i />{asset.is_active ? "Active" : "Inactive"}</span></td>
                  <td><span className="date-cell">{formatRelativeDate(asset.created_at)}</span></td>
                  <td><button className="row-action" aria-label={`Edit ${asset.name}`} onClick={() => openEditForm(asset)}><MoreHorizontal size={18} /></button></td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        )}

        <div className="table-footer"><span>Page <strong>{pageNumber}</strong> of <strong>{pageCount}</strong> · <strong>{filteredAssets.length}</strong> visible on this page · <strong>{total}</strong> total</span><div className="pagination"><button className="page-button" disabled={!hasPrevious || loadState === "loading"} aria-label="Previous page" onClick={() => void loadAssets(activeTenant || undefined, Math.max(1, pageNumber - 1))}><ChevronLeft size={16} /></button><span className="page-indicator">{pageNumber} / {pageCount}</span><button className="page-button" disabled={!hasNext || loadState === "loading"} aria-label="Next page" onClick={() => void loadAssets(activeTenant || undefined, pageNumber + 1)}><ChevronRight size={16} /></button></div></div>
      </section>

      <section className="lower-grid">
        <article className="distribution-panel">
          <div className="panel-heading panel-heading-compact"><div><h2>Inventory composition</h2><p>Active assets by category</p></div><span className="panel-badge">LIVE</span></div>
          {loadState === "ready" && typeCounts.length > 0 ? <div className="distribution-content"><div className="distribution-bars">{typeCounts.map(({ type, count }) => <div className="distribution-row" key={type}><div className="distribution-label"><span><TypeIcon type={type} />{TYPE_LABELS[type]}</span><strong>{count}</strong></div><div className="distribution-track"><i style={{ width: `${Math.max(8, activeCount ? count / activeCount * 100 : 0)}%` }} /></div></div>)}</div><div className="distribution-total"><span>Active on this page</span><strong>{activeCount}<span> assets</span></strong></div></div> : <div className="mini-empty"><Database size={18} /><span>Composition appears as assets are added.</span></div>}
        </article>
        <article className="workflow-panel">
          <div className="panel-heading panel-heading-compact"><div><h2>Next in your workflow</h2><p>Build posture in clear, auditable steps.</p></div><div className="workflow-spark"><Sparkles size={16} /></div></div>
          <div className="workflow-steps"><div className="workflow-step workflow-step-done"><span className="step-marker"><Check size={12} /></span><div><strong>Register owned assets</strong><span>Inventory records are ready for review.</span></div><span className="step-state">CURRENT</span></div><div className="workflow-step"><span className="step-marker step-marker-next">2</span><div><strong>Record assessment authorization</strong><span>Approval captures scope and validity.</span></div><span className="step-arrow"><ArrowRight size={15} /></span></div><div className="workflow-step workflow-step-disabled"><span className="step-marker">3</span><div><strong>Assess approved scope</strong><span>Scanner execution is not enabled yet.</span></div><span className="step-lock"><LockKeyhole size={14} /></span></div></div>
        </article>
      </section>

      {isFormOpen && <div className="modal-backdrop" role="presentation" onMouseDown={(event) => event.target === event.currentTarget && (setIsFormOpen(false), setEditingAsset(null))}><section className="asset-modal" role="dialog" aria-modal="true" aria-labelledby="asset-modal-title"><div className="modal-heading"><div><span className="state-kicker">ASSET INVENTORY</span><h2 id="asset-modal-title">{editingAsset ? "Edit asset" : "Add an asset"}</h2><p>Only add systems your team is responsible and authorized to manage.</p></div><button className="icon-button" aria-label="Close dialog" onClick={() => { setIsFormOpen(false); setEditingAsset(null); }}><X size={18} /></button></div><AssetForm initial={editingAsset ? { name: editingAsset.name, identifier: editingAsset.identifier, asset_type: editingAsset.asset_type, criticality: editingAsset.criticality, is_active: editingAsset.is_active, owner: editingAsset.owner } : EMPTY_FORM} saving={saving} onCancel={() => { setIsFormOpen(false); setEditingAsset(null); }} onSubmit={saveAsset} /></section></div>}

      {toast && <div className="toast-message" role="status"><Check size={16} />{toast}<button aria-label="Dismiss message" onClick={() => setToast("")}><X size={14} /></button></div>}
    </>
  );
}
