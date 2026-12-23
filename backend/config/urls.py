from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.permissions import AllowAny, IsAdminUser


class DocumentationAccessMixin:
    def get_permissions(self):
        permission_class = AllowAny if settings.DEBUG else IsAdminUser
        return [permission_class()]


class AVMSpectacularAPIView(DocumentationAccessMixin, SpectacularAPIView):
    pass


class AVMSwaggerView(DocumentationAccessMixin, SpectacularSwaggerView):
    pass


urlpatterns = [
    path("admin/", admin.site.urls),
    path(
        "api/schema/",
        AVMSpectacularAPIView.as_view(),
        name="schema",
    ),
    path(
        "api/docs/",
        AVMSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
    path("api/v1/", include("apps.core.urls")),
]