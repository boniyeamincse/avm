"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  ArrowRight,
  Bug,
  Check,
  ChevronRight,
  CircleHelp,
  FileBarChart,
  GitBranch,
  LayoutDashboard,
  LockKeyhole,
  Menu,
  MoreHorizontal,
  Radar,
  ScanLine,
  Settings2,
  Shield,
  ShieldCheck,
  X,
  type LucideIcon,
} from "lucide-react";
import { ReactNode, useEffect, useState } from "react";

interface NavItem {
  label: string;
  href?: string;
  status?: "implemented" | "planned";
}

interface NavSection {
  title: string;
  icon: LucideIcon;
  items: NavItem[];
}

const MENU_SECTIONS: NavSection[] = [
  {
    title: "Dashboard",
    icon: LayoutDashboard,
    items: [
      { href: "/", label: "Overview", status: "implemented" },
      { label: "Security Posture" },
      { label: "Risk Analytics" },
    ],
  },
  {
    title: "Attack Surface",
    icon: Radar,
    items: [
      { href: "/assets/web-applications", label: "Web Applications", status: "implemented" },
      { label: "Domains & Subdomains" },
      { label: "API Inventory" },
      { label: "Technologies" },
      { href: "/assets/discovery", label: "Discovery", status: "planned" },
      { href: "/assets", label: "Asset Inventory", status: "implemented" },
    ],
  },
  {
    title: "Scanning",
    icon: ScanLine,
    items: [
      { label: "All Scans" },
      { label: "New Scan" },
      { label: "Scheduled Scans" },
      { label: "Authenticated Scans" },
      { label: "Scan Profiles" },
      { href: "/assessments", label: "Authorization Requests", status: "implemented" },
      { label: "Scan History" },
    ],
  },
  {
    title: "Vulnerabilities",
    icon: Bug,
    items: [
      { href: "/findings", label: "All Findings", status: "implemented" },
      { label: "Critical" },
      { label: "High" },
      { label: "Medium" },
      { label: "Low" },
      { label: "OWASP Top 10" },
      { label: "API Vulnerabilities" },
      { label: "False Positives" },
    ],
  },
  {
    title: "Risk Management",
    icon: ShieldCheck,
    items: [
      { label: "Risk Overview" },
      { href: "/risk", label: "Risk Prioritization", status: "implemented" },
      { label: "Business Impact" },
      { label: "Accepted Risks" },
    ],
  },
  {
    title: "Remediation",
    icon: Check,
    items: [
      { href: "/remediation", label: "Remediation Tasks", status: "implemented" },
      { label: "Assigned to Me" },
      { label: "In Progress" },
      { label: "Pending Verification" },
      { label: "Resolved" },
      { label: "SLA Tracking" },
    ],
  },
  {
    title: "Verification",
    icon: Shield,
    items: [
      { label: "Retest Queue" },
      { label: "Verification Results" },
      { label: "Reopened Findings" },
    ],
  },
  {
    title: "Reports",
    icon: FileBarChart,
    items: [
      { label: "Executive Reports" },
      { label: "Technical Reports" },
      { label: "OWASP Reports" },
      { label: "Compliance Reports" },
    ],
  },
  {
    title: "Integrations",
    icon: GitBranch,
    items: [
      { label: "GitHub" },
      { label: "GitLab" },
      { label: "Jira" },
      { label: "Azure DevOps" },
      { label: "Wazuh" },
      { label: "API & Webhooks" },
    ],
  },
  {
    title: "Administration",
    icon: Settings2,
    items: [
      { label: "Users & Roles" },
      { label: "Teams" },
      { label: "Scan Credentials" },
      { label: "Notifications" },
      { label: "Audit Logs" },
      { href: "/settings", label: "System Settings", status: "implemented" },
    ],
  },
];

const BREADCRUMBS: Record<string, string> = {
  "/": "Overview",
  "/assets": "Asset Inventory",
  "/assets/servers": "Servers",
  "/assets/workstations": "Workstations",
  "/assets/network-devices": "Network devices",
  "/assets/cloud": "Cloud assets",
  "/assets/web-applications": "Web Applications",
  "/assets/discovery": "Discovery",
  "/assets/groups": "Asset Groups",
  "/assessments": "Authorization Requests",
  "/findings": "All Findings",
  "/risk": "Risk Prioritization",
  "/remediation": "Remediation Tasks",
  "/settings": "Settings",
};

function isActive(pathname: string, href: string): boolean {
  return href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(`${href}/`);
}

export default function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [expandedSections, setExpandedSections] = useState<Record<string, boolean>>({ Dashboard: true });
  const closeNav = () => setMobileNavOpen(false);
  const breadcrumb = BREADCRUMBS[pathname] ?? "Overview";

  useEffect(() => {
    const activeSection = MENU_SECTIONS.find((section) =>
      section.items.some((item) => item.href && isActive(pathname, item.href)),
    );
    if (activeSection) {
      setExpandedSections((current) => ({ ...current, [activeSection.title]: true }));
    }
  }, [pathname]);

  function toggleSection(title: string) {
    setExpandedSections((current) => ({ ...current, [title]: !current[title] }));
  }

  return (
    <div className="app-shell">
      <aside className={`sidebar ${mobileNavOpen ? "sidebar-open" : ""}`}>
        <div className="brand-lockup">
          <div className="brand-mark"><Shield size={22} strokeWidth={2.25} /></div>
          <div className="brand-copy"><strong>ARIBA <span>WEB SECURITY</span></strong><small>VULNERABILITY PLATFORM</small></div>
          <button className="mobile-close icon-button" aria-label="Close navigation" onClick={closeNav}><X size={18} /></button>
        </div>

        <div className="workspace-switcher">
          <div className="workspace-avatar">A</div>
          <div className="workspace-copy"><strong>ARIBA WEB SECURITY</strong><span>Development workspace</span></div>
        </div>

        <nav className="primary-nav" aria-label="Main navigation">
          <p className="nav-label">SECURITY WORKSPACE</p>
          {MENU_SECTIONS.map((section) => {
            const expanded = Boolean(expandedSections[section.title]);
            const SectionIcon = section.icon;
            const hasActiveItem = section.items.some((item) => item.href && isActive(pathname, item.href));

            return (
              <div className="nav-section" key={section.title}>
                <button
                  className={`nav-section-trigger ${hasActiveItem ? "nav-section-active" : ""}`}
                  type="button"
                  aria-expanded={expanded}
                  onClick={() => toggleSection(section.title)}
                >
                  <SectionIcon size={16} />
                  <span>{section.title}</span>
                  <ChevronRight className={`nav-section-chevron ${expanded ? "nav-section-chevron-open" : ""}`} size={14} />
                </button>
                {expanded && (
                  <div className="nav-submenu">
                    {section.items.map((item) => {
                      const active = Boolean(item.href && isActive(pathname, item.href));
                      const itemClass = `nav-subitem ${active ? "nav-subitem-active" : ""} ${item.status === "planned" ? "nav-subitem-planned" : ""}`;
                      const badge = item.status === "implemented" ? null : item.status === "planned" ? "Planned" : "Soon";
                      return item.href ? (
                        <Link className={itemClass} href={item.href} key={item.label} onClick={closeNav}>
                          <span>{item.label}</span>
                          {badge && <span className="nav-item-planned-badge">{badge}</span>}
                        </Link>
                      ) : (
                        <span className={`${itemClass} nav-subitem-disabled`} key={item.label} aria-disabled="true" title="Menu item only — implementation is not available yet">
                          <span>{item.label}</span>
                          <span className="nav-item-planned-badge">Soon</span>
                        </span>
                      );
                    })}
                  </div>
                )}
              </div>
            );
          })}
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
            <span>© 2026 Ariba Web Security</span>
            <span><i className="footer-status" /> Development environment · <a href="/api/docs/" target="_blank" rel="noreferrer">API reference</a></span>
          </footer>
        </div>
      </main>
    </div>
  );
}
