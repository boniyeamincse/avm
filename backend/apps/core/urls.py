from rest_framework.routers import DefaultRouter

from .views import AssetViewSet, AuthorizationRequestViewSet


router = DefaultRouter()
router.register("assets", AssetViewSet, basename="asset")
router.register("authorizations", AuthorizationRequestViewSet, basename="authorization")

urlpatterns = router.urls