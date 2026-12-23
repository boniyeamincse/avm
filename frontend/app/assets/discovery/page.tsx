import PlaceholderPage from "@/components/PlaceholderPage";

export default function AssetDiscoveryPage() {
  return (
    <PlaceholderPage
      eyebrow="ASSET MANAGEMENT"
      title="Asset discovery"
      subtitle="Continuous network and cloud discovery will populate the inventory automatically."
      status="PLANNED · V2"
      description="Scheduled network and cloud discovery is planned for V2 in the product release plan. Until then, register assets manually in the inventory."
      backHref="/assets"
      backLabel="Back to all assets"
    />
  );
}
