from rest_framework import viewsets
from rest_framework.exceptions import PermissionDenied

from .models import Asset
from .permissions import AssetRolePermission
from .serializers import AssetSerializer
from .tenant_context import TenantContextMixin


class AssetViewSet(TenantContextMixin, viewsets.ModelViewSet):
    serializer_class = AssetSerializer
    permission_classes = [AssetRolePermission]
    http_method_names = ["get", "post", "put", "patch", "head", "options"]

    def get_queryset(self):
        return Asset.objects.filter(tenant=self.get_tenant()).select_related("owner")

    def perform_create(self, serializer):
        tenant = self.get_tenant()
        if not AssetRolePermission().can_write_in_tenant(self.request, tenant):
            raise PermissionDenied("This role cannot create assets.")
        serializer.save(tenant=tenant)

    def perform_update(self, serializer):
        tenant = self.get_tenant()
        if not AssetRolePermission().can_write_in_tenant(self.request, tenant):
            raise PermissionDenied("This role cannot update assets.")
        serializer.save()