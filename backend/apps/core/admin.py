from django.contrib import admin

from .models import Asset, Tenant, TenantMembership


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