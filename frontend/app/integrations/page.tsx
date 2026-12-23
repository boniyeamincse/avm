import PlaceholderPage from "@/components/PlaceholderPage";

export default function IntegrationsPage() {
  return (
    <PlaceholderPage
      eyebrow="INTEGRATIONS"
      title="Integrations"
      subtitle="Connect scanners, ticketing, and notification channels."
      status="NOT CONFIGURED"
      description="No scanner, ticketing, or notification integration is configured yet. Scanner and tool selection is a named dependency of DEV-009 and requires security review before any connection is added."
      backHref="/"
      backLabel="Back to overview"
    />
  );
}
