from django.contrib import admin

from .models import (
    Asset,
    AuthorizationEvent,
    AuthorizationRequest,
    Tenant,
    TenantMembership,
)


@admin.register(Tenant)
class TenantAdmin(admin.ModelAdmin):
    list_display = ["name", "id", "created_at"]
    search_fields = ["name", "id"]


@admin.register(TenantMembership)
class TenantMembershipAdmin(admin.ModelAdmin):
    list_display = ["tenant", "user", "role", "is_active", "created_at"]
    list_filter = ["role", "is_active", "tenant"]
    search_fields = ["tenant__name", "user__username", "user__email"]


@admin.register(Asset)
class AssetAdmin(admin.ModelAdmin):
    list_display = ["name", "identifier", "tenant", "asset_type", "criticality", "is_active"]
    list_filter = ["tenant", "asset_type", "criticality", "is_active"]
    search_fields = ["name", "identifier", "tenant__name"]
    readonly_fields = ["id", "source", "created_at", "updated_at"]


@admin.register(AuthorizationRequest)
class AuthorizationRequestAdmin(admin.ModelAdmin):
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
class AuthorizationEventAdmin(admin.ModelAdmin):
    list_display = ["authorization", "event_type", "actor", "from_status", "to_status", "created_at"]
    list_filter = ["event_type", "to_status"]
    readonly_fields = [field.name for field in AuthorizationEvent._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False