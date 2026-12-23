import PlaceholderPage from "@/components/PlaceholderPage";

export default function FindingsPage() {
  return (
    <PlaceholderPage
      eyebrow="FINDINGS"
      title="Findings"
      subtitle="Vulnerability results from approved assessments will be listed here."
      status="WAITING ON SCAN WORKFLOW"
      description="Findings only appear once scanner execution is enabled under the DEV-009 safety gates. Each result will stay linked to the asset and the authorization that covered it."
      backHref="/assessments"
      backLabel="Back to assessments"
    />
  );
}
