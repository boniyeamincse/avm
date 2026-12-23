import Link from "next/link";
import { ArrowRight, Construction, LockKeyhole } from "lucide-react";

export default function PlaceholderPage({
  eyebrow,
  title,
  subtitle,
  status,
  description,
  backHref = "/",
  backLabel = "Back to overview",
}: {
  eyebrow: string;
  title: string;
  subtitle: string;
  status: string;
  description: string;
  backHref?: string;
  backLabel?: string;
}) {
  return (
    <>
      <section className="page-heading">
        <div>
          <div className="eyebrow"><span className="eyebrow-dot" /> SECURITY OPERATIONS <span className="eyebrow-slash">/</span> {eyebrow}</div>
          <h1>{title}<span className="heading-period">.</span></h1>
          <p className="page-subtitle">{subtitle}</p>
        </div>
        <div className="heading-actions">
          <Link className="button button-secondary" href={backHref}>{backLabel}</Link>
        </div>
      </section>

      <section className="inventory-panel">
        <div className="panel-heading">
          <div><h2>{title.replace(/\.$/, "")} status</h2><p>Implementation is tracked on the V1 board.</p></div>
          <span className="panel-badge">PLANNED</span>
        </div>
        <div className="empty-state">
          <div className="empty-art">
            <div className="empty-art-ring" />
            <div className="empty-art-icon"><Construction size={24} /></div>
          </div>
          <span className="state-kicker">{status}</span>
          <h3>{title.replace(/\.$/, "")} is not built yet</h3>
          <p>{description}</p>
          <div className="access-actions" style={{ justifyContent: "center" }}>
            <Link className="button button-primary" href="/assets">Open asset inventory <ArrowRight size={15} /></Link>
            <Link className="button button-secondary" href="/assessments">View assessments</Link>
          </div>
          <span className="access-note"><LockKeyhole size={12} /> Scanning and findings stay disabled until the safety gates in DEV-009 are cleared.</span>
        </div>
      </section>
    </>
  );
}
