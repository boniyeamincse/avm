from uuid import UUID

from rest_framework.exceptions import PermissionDenied, ValidationError

from .models import TenantMembership


class TenantContextMixin:
    """Resolve tenant context only from active membership of the authenticated user."""

    def get_membership(self) -> TenantMembership:
        if not self.request.user.is_authenticated:
            raise PermissionDenied("Authentication is required.")

        memberships = TenantMembership.objects.filter(
            user=self.request.user,
            is_active=True,
        ).select_related("tenant")
        requested_tenant = self.request.headers.get("X-Tenant-ID")

        if requested_tenant:
            try:
                tenant_id = UUID(requested_tenant)
            except (TypeError, ValueError) as exc:
                raise ValidationError({"X-Tenant-ID": "Must be a valid tenant UUID."}) from exc

            membership = memberships.filter(tenant_id=tenant_id).first()
            if membership is None:
                raise PermissionDenied("No active membership exists for this tenant.")
            return membership

        if memberships.count() == 1:
            return memberships.get()
        if not memberships.exists():
            raise PermissionDenied("An active tenant membership is required.")
        raise ValidationError(
            {"X-Tenant-ID": "Required when the user belongs to multiple tenants."}
        )

    def get_tenant(self):
        if getattr(self, "swagger_fake_view", False):
            return None
        return self.get_membership().tenant

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["tenant"] = self.get_tenant()
        return context