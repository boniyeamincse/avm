import Link from "next/link";
import {
  Activity,
  ArrowRight,
  Check,
  Database,
  LockKeyhole,
  Plus,
  ShieldAlert,
  Sparkles,
} from "lucide-react";

const MODULES = [
  {
    href: "/assets",
    name: "Asset inventory",
    state: "Available",
    stateClass: "asset-status-active",
    note: "Register and maintain tenant-scoped assets.",
  },
  {
    href: "/assessments",
    name: "Assessments",
    state: "Available",
    stateClass: "asset-status-active",
    note: "Request and review assessment authorization with explicit scope.",
  },
  {
    href: "/findings",
    name: "Findings",
    state: "Planned",
    stateClass: "asset-status-inactive",
    note: "Vulnerability results arrive with the scan workflow.",
  },
  {
    href: "/remediation",
    name: "Remediation",
    state: "Planned",
    stateClass: "asset-status-inactive",
    note: "Track fixes and verification once findings exist.",
  },
  {
    href: "/integrations",
    name: "Integrations",
    state: "Planned",
    stateClass: "asset-status-inactive",
    note: "Scanner and notification connections are not configured yet.",
  },
];

export default function OverviewPage() {
  return (
    <>
      <section className="page-heading">
        <div>
          <div className="eyebrow"><span className="eyebrow-dot" /> SECURITY OPERATIONS <span className="eyebrow-slash">/</span> OVERVIEW</div>
          <h1>Workspace overview<span className="heading-period">.</span></h1>
          <p className="page-subtitle">Your authorized security operations workspace, scoped to a single tenant at a time.</p>
        </div>
        <div className="heading-actions">
          <Link className="button button-secondary" href="/assessments"><Activity size={15} /> Assessments</Link>
          <Link className="button button-primary" href="/assets"><Plus size={17} /> Manage assets</Link>
        </div>
      </section>

      <section className="inventory-panel">
        <div className="panel-heading">
          <div><h2>Module status</h2><p>What is ready today and what is still planned.</p></div>
          <span className="panel-badge">V1</span>
        </div>
        <div className="table-scroll">
          <table className="asset-table">
            <thead>
              <tr><th>MODULE</th><th>STATUS</th><th>DESCRIPTION</th><th><span className="sr-only">Open</span></th></tr>
            </thead>
            <tbody>
              {MODULES.map((module) => (
                <tr key={module.href}>
                  <td>
                    <div className="asset-cell">
                      <div className="asset-icon asset-icon-server">{module.href === "/assets" ? <Database size={17} /> : module.href === "/assessments" ? <Activity size={17} /> : <ShieldAlert size={17} />}</div>
                      <div className="asset-details"><strong>{module.name}</strong><span>{module.href}</span></div>
                    </div>
                  </td>
                  <td><span className={`asset-status ${module.stateClass}`}><i />{module.state}</span></td>
                  <td><span className="date-cell">{module.note}</span></td>
                  <td>
                    {module.state === "Available" ? (
                      <Link className="row-action" href={module.href} aria-label={`Open ${module.name}`}><ArrowRight size={17} /></Link>
                    ) : (
                      <span className="unassigned">—</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="lower-grid">
        <article className="workflow-panel">
          <div className="panel-heading panel-heading-compact">
            <div><h2>How assessment works here</h2><p>Authorization first — scanning stays disabled until it is approved.</p></div>
            <div className="workflow-spark"><Sparkles size={16} /></div>
          </div>
          <div className="workflow-steps">
            <div className="workflow-step workflow-step-done">
              <span className="step-marker"><Check size={12} /></span>
              <div><strong>Register owned assets</strong><span>Inventory records are ready for review.</span></div>
              <span className="step-state">STEP 1</span>
            </div>
            <div className="workflow-step">
              <span className="step-marker step-marker-next">2</span>
              <div><strong>Record assessment authorization</strong><span>Approval captures scope, evidence, and validity.</span></div>
              <span className="step-arrow"><ArrowRight size={15} /></span>
            </div>
            <div className="workflow-step workflow-step-disabled">
              <span className="step-marker">3</span>
              <div><strong>Assess approved scope</strong><span>Scanner execution is not enabled yet.</span></div>
              <span className="step-lock"><LockKeyhole size={14} /></span>
            </div>
          </div>
        </article>

        <article className="distribution-panel">
          <div className="panel-heading panel-heading-compact">
            <div><h2>Quick links</h2><p>Jump straight to the working parts of the workspace.</p></div>
            <span className="panel-badge">LOCAL</span>
          </div>
          <div className="distribution-content">
            <div className="distribution-bars">
              <div className="distribution-label"><span><Database size={15} /> Asset inventory</span><strong><Link href="/assets">Open <ArrowRight size={12} /></Link></strong></div>
              <div className="distribution-track"><i style={{ width: "100%" }} /></div>
              <div className="distribution-label" style={{ marginTop: 14 }}><span><Activity size={15} /> Assessment requests</span><strong><Link href="/assessments">Open <ArrowRight size={12} /></Link></strong></div>
              <div className="distribution-track"><i style={{ width: "100%" }} /></div>
              <div className="distribution-label" style={{ marginTop: 14 }}><span><ShieldAlert size={15} /> API reference</span><strong><a href="/api/docs/" target="_blank" rel="noreferrer">Open <ArrowRight size={12} /></a></strong></div>
              <div className="distribution-track"><i style={{ width: "100%" }} /></div>
            </div>
            <div className="distribution-total"><span>Environment</span><strong>Local<span> development</span></strong></div>
          </div>
        </article>
      </section>
    </>
  );
}
