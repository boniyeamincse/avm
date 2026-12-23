import PlaceholderPage from "@/components/PlaceholderPage";

export default function SettingsPage() {
  return (
    <PlaceholderPage
      eyebrow="SETTINGS"
      title="Settings"
      subtitle="Workspace, membership, and tenant administration."
      status="MANAGED VIA API AND DJANGO ADMIN"
      description="Membership administration is available through the tenant membership API and Django admin for initial provisioning. A dedicated settings screen is planned once the identity provider decision (DEV-006) is resolved."
      backHref="/"
      backLabel="Back to overview"
    />
  );
}
