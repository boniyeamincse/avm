"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  ArrowRight,
  Check,
  ChevronDown,
  ChevronRight,
  CircleHelp,
  Command,
  Database,
  LayoutDashboard,
  LockKeyhole,
  Menu,
  MoreHorizontal,
  Shield,
  ShieldAlert,
  SlidersHorizontal,
  X,
} from "lucide-react";
import { ReactNode, useState } from "react";

interface NavItem {
  href: string;
  label: string;
  icon: typeof LayoutDashboard;
  muted?: boolean;
}

const WORKSPACE_NAV: NavItem[] = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/assets", label: "Asset inventory", icon: Database },
  { href: "/assessments", label: "Assessments", icon: Activity },
  { href: "/findings", label: "Findings", icon: ShieldAlert, muted: true },
  { href: "/remediation", label: "Remediation", icon: Check, muted: true },
];

const MANAGE_NAV: NavItem[] = [
  { href: "/integrations", label: "Integrations", icon: Command, muted: true },
  { href: "/settings", label: "Settings", icon: SlidersHorizontal, muted: true },
];

const BREADCRUMBS: Record<string, string> = {
  "/": "Overview",
  "/assets": "Assets",
  "/assessments": "Assessments",
  "/findings": "Findings",
  "/remediation": "Remediation",
  "/integrations": "Integrations",
  "/settings": "Settings",
};

function isActive(pathname: string, href: string): boolean {
  return href === "/" ? pathname === "/" : pathname.startsWith(href);
}

function NavItemLink({ item, pathname, onNavigate }: { item: NavItem; pathname: string; onNavigate: () => void }) {
  const active = isActive(pathname, item.href);
  const classes = [
    "nav-item",
    active ? "nav-item-active" : "",
    !active && item.muted ? "nav-item-muted" : "",
  ]
    .filter(Boolean)
    .join(" ");
  return (
    <Link className={classes} href={item.href} onClick={onNavigate}>
      <item.icon size={17} />
      <span>{item.label}</span>
    </Link>
  );
}

export default function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const closeNav = () => setMobileNavOpen(false);
  const breadcrumb = BREADCRUMBS[pathname] ?? "Overview";

  return (
    <div className="app-shell">
      <aside className={`sidebar ${mobileNavOpen ? "sidebar-open" : ""}`}>
        <div className="brand-lockup">
          <div className="brand-mark"><Shield size={22} strokeWidth={2.25} /></div>
          <div className="brand-copy"><strong>ARIBA <span>SECURITY</span></strong><small>VULNERABILITY MANAGER</small></div>
          <button className="mobile-close icon-button" aria-label="Close navigation" onClick={closeNav}><X size={18} /></button>
        </div>

        <div className="workspace-switcher">
          <div className="workspace-avatar">A</div>
          <div className="workspace-copy"><strong>Ariba SOC</strong><span>Development workspace</span></div>
          <ChevronDown size={15} className="muted-icon" />
        </div>

        <nav className="primary-nav" aria-label="Main navigation">
          <p className="nav-label">WORKSPACE</p>
          {WORKSPACE_NAV.map((item) => (
            <NavItemLink key={item.href} item={item} pathname={pathname} onNavigate={closeNav} />
          ))}

          <p className="nav-label nav-label-spaced">MANAGE</p>
          {MANAGE_NAV.map((item) => (
            <NavItemLink key={item.href} item={item} pathname={pathname} onNavigate={closeNav} />
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="security-note"><div className="note-icon"><LockKeyhole size={15} /></div><div><strong>Authorized access only</strong><span>Assets stay scoped to your tenant.</span></div></div>
          <a className="nav-item help-link" href="/api/docs/" target="_blank" rel="noreferrer"><CircleHelp size={17} /><span>API reference</span><ArrowRight size={14} /></a>
          <div className="profile-row"><div className="profile-avatar">AV</div><div className="profile-copy"><strong>AVM Operator</strong><span>Local development</span></div><MoreHorizontal size={18} className="muted-icon" /></div>
        </div>
      </aside>

      {mobileNavOpen && <button className="mobile-backdrop" aria-label="Close navigation overlay" onClick={closeNav} />}

      <main className="main-area">
        <header className="topbar">
          <div className="topbar-left">
            <button className="mobile-menu icon-button" aria-label="Open navigation" onClick={() => setMobileNavOpen(true)}><Menu size={19} /></button>
            <div className="breadcrumbs"><span>Workspace</span><ChevronRight size={14} /><strong>{breadcrumb}</strong></div>
          </div>
          <div className="topbar-right">
            <span className="environment-pill"><span /> LOCAL DEVELOPMENT</span>
            <div className="top-avatar">AV</div>
          </div>
        </header>

        <div className="page-content">
          {children}
          <footer className="page-footer">
            <span>© 2026 Ariba Security Operations</span>
            <span><i className="footer-status" /> Development environment · <a href="/api/docs/" target="_blank" rel="noreferrer">API reference</a></span>
          </footer>
        </div>
      </main>
    </div>
  );
}
