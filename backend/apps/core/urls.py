from rest_framework.routers import DefaultRouter

from .views import (
	AssetViewSet,
	AuditEventViewSet,
	AuthorizationRequestViewSet,
	FindingViewSet,
	TenantMembershipViewSet,
)


router = DefaultRouter()
router.register("assets", AssetViewSet, basename="asset")
router.register("authorizations", AuthorizationRequestViewSet, basename="authorization")
router.register("memberships", TenantMembershipViewSet, basename="membership")
router.register("audit-events", AuditEventViewSet, basename="audit-event")
router.register("findings", FindingViewSet, basename="finding")

urlpatterns = router.urls