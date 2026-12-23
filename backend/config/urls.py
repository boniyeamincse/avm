from django.conf import settings
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from django.middleware.csrf import get_token
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET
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


@require_GET
@ensure_csrf_cookie
def csrf_token_view(request):
    return JsonResponse({"csrfToken": get_token(request)})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/csrf/", csrf_token_view, name="csrf-token"),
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