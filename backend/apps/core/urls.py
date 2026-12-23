from rest_framework.routers import DefaultRouter

from .views import (
	AssetViewSet,
	AuditEventViewSet,
	AuthorizationRequestViewSet,
	FindingViewSet,
	RemediationViewSet,
	RiskAssessmentViewSet,
	TenantMembershipViewSet,
	TenantSlaPolicyViewSet,
	VulnerabilityRecordViewSet,
)


router = DefaultRouter()
router.register("assets", AssetViewSet, basename="asset")
router.register("authorizations", AuthorizationRequestViewSet, basename="authorization")
router.register("memberships", TenantMembershipViewSet, basename="membership")
router.register("audit-events", AuditEventViewSet, basename="audit-event")
router.register("findings", FindingViewSet, basename="finding")
router.register("remediations", RemediationViewSet, basename="remediation")
router.register("vulnerabilities", VulnerabilityRecordViewSet, basename="vulnerability")
router.register("sla-policies", TenantSlaPolicyViewSet, basename="sla-policy")
router.register("risk-assessments", RiskAssessmentViewSet, basename="risk-assessment")

urlpatterns = router.urls