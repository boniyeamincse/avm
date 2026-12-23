from django.contrib import admin

from .audit import record_audit_event
from .models import (
    Asset,
    AuditEvent,
    AuthorizationEvent,
    AuthorizationRequest,
    Finding,
    Remediation,
    Tenant,
    TenantMembership,
)


class SuperuserOnlyAdmin(admin.ModelAdmin):
    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


@admin.register(Tenant)
class TenantAdmin(SuperuserOnlyAdmin):
    list_display = ["name", "id", "created_at"]
    search_fields = ["name", "id"]

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        record_audit_event(
            tenant=obj,
            actor=request.user,
            action="tenant.updated" if change else "tenant.created",
            object_type="tenant",
            object_id=obj.pk,
            metadata={"changed_fields": list(form.changed_data)} if change else {},
        )


@admin.register(TenantMembership)
class TenantMembershipAdmin(SuperuserOnlyAdmin):
    list_display = ["tenant", "user", "role", "is_active", "created_at"]
    list_filter = ["role", "is_active", "tenant"]
    search_fields = ["tenant__name", "user__username", "user__email"]

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        record_audit_event(
            tenant=obj.tenant,
            actor=request.user,
            action="membership.created",
            object_type="tenant_membership",
            object_id=obj.pk,
            metadata={
                "user_id": obj.user_id,
                "role": obj.role,
                "is_active": obj.is_active,
                "provisioned_by_superuser": True,
            },
        )


@admin.register(Asset)
class AssetAdmin(SuperuserOnlyAdmin):
    list_display = ["name", "identifier", "tenant", "asset_type", "criticality", "is_active"]
    list_filter = ["tenant", "asset_type", "criticality", "is_active"]
    search_fields = ["name", "identifier", "tenant__name"]
    readonly_fields = [field.name for field in Asset._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(AuthorizationRequest)
class AuthorizationRequestAdmin(SuperuserOnlyAdmin):
    list_display = ["id", "tenant", "asset", "status", "requested_by", "valid_until"]
    list_filter = ["tenant", "status"]
    search_fields = ["id", "asset__name", "asset__identifier", "evidence_reference"]
    readonly_fields = [field.name for field in AuthorizationRequest._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(AuthorizationEvent)
class AuthorizationEventAdmin(SuperuserOnlyAdmin):
    list_display = ["authorization", "event_type", "actor", "from_status", "to_status", "created_at"]
    list_filter = ["event_type", "to_status"]
    readonly_fields = [field.name for field in AuthorizationEvent._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(AuditEvent)
class AuditEventAdmin(SuperuserOnlyAdmin):
    list_display = [
        "created_at",
        "tenant",
        "actor",
        "action",
        "object_type",
        "object_id",
    ]
    list_filter = ["tenant", "action", "object_type"]
    search_fields = ["object_id", "action", "actor__username"]
    readonly_fields = [field.name for field in AuditEvent._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Finding)
class FindingAdmin(SuperuserOnlyAdmin):
    list_display = ["title", "tenant", "asset", "source_severity", "status", "assigned_to"]
    list_filter = ["tenant", "source_severity", "status"]
    search_fields = ["title", "source_ref", "asset__name"]
    readonly_fields = [field.name for field in Finding._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Remediation)
class RemediationAdmin(SuperuserOnlyAdmin):
    list_display = ["title", "tenant", "finding", "status", "assigned_to", "due_date"]
    list_filter = ["tenant", "status"]
    search_fields = ["title", "finding__title"]
    readonly_fields = [field.name for field in Remediation._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False