from rest_framework.routers import DefaultRouter

from .views import (
	AssetViewSet,
	AuditEventViewSet,
	AuthorizationRequestViewSet,
	TenantMembershipViewSet,
)


router = DefaultRouter()
router.register("assets", AssetViewSet, basename="asset")
router.register("authorizations", AuthorizationRequestViewSet, basename="authorization")
router.register("memberships", TenantMembershipViewSet, basename="membership")
router.register("audit-events", AuditEventViewSet, basename="audit-event")

urlpatterns = router.urls