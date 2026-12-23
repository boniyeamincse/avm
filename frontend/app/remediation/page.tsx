import PlaceholderPage from "@/components/PlaceholderPage";

export default function RemediationPage() {
  return (
    <PlaceholderPage
      eyebrow="REMEDIATION"
      title="Remediation"
      subtitle="Track fixes, owners, and verification for confirmed findings."
      status="WAITING ON FINDINGS"
      description="Remediation tracking depends on findings, which in turn depend on the blocked scan workflow. The API and UI for verification are planned for V1.1 (DEV-010)."
      backHref="/findings"
      backLabel="Back to findings"
    />
  );
}
