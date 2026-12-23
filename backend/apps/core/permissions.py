from rest_framework.permissions import BasePermission, SAFE_METHODS

from .models import TenantMembership


class AssetRolePermission(BasePermission):
    """Members can read tenant assets; only admins and analysts can write them."""

    message = "This role does not have permission to change assets."

    def has_permission(self, request, view) -> bool:
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj) -> bool:
        membership = TenantMembership.objects.filter(
            tenant=obj.tenant,
            user=request.user,
            is_active=True,
        ).first()
        if membership is None:
            return False
        if request.method in SAFE_METHODS:
            return True
        return membership.role in {
            TenantMembership.Role.ADMIN,
            TenantMembership.Role.ANALYST,
        }

    def can_write_in_tenant(self, request, tenant) -> bool:
        return TenantMembership.objects.filter(
            tenant=tenant,
            user=request.user,
            is_active=True,
            role__in=[TenantMembership.Role.ADMIN, TenantMembership.Role.ANALYST],
        ).exists()

class FindingRolePermission(BasePermission):
    """Members can read findings; admins and analysts triage any finding in the
    tenant, and asset owners may update findings on assets they own."""

    message = "This role does not have permission to change findings."

    def has_permission(self, request, view) -> bool:
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj) -> bool:
        membership = TenantMembership.objects.filter(
            tenant=obj.tenant,
            user=request.user,
            is_active=True,
        ).first()
        if membership is None:
            return False
        if request.method in SAFE_METHODS:
            return True
        if membership.role in {
            TenantMembership.Role.ADMIN,
            TenantMembership.Role.ANALYST,
        }:
            return True
        return (
            membership.role == TenantMembership.Role.ASSET_OWNER
            and obj.asset.owner_id == request.user.id
        )


class RemediationRolePermission(BasePermission):
    """Members can read remediations; admins and analysts create/update any
    remediation in the tenant, and asset owners may update remediations for
    findings on assets they own."""

    message = "This role does not have permission to change remediations."

    def has_permission(self, request, view) -> bool:
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj) -> bool:
        membership = TenantMembership.objects.filter(
            tenant=obj.tenant,
            user=request.user,
            is_active=True,
        ).first()
        if membership is None:
            return False
        if request.method in SAFE_METHODS:
            return True
        if membership.role in {
            TenantMembership.Role.ADMIN,
            TenantMembership.Role.ANALYST,
        }:
            return True
        return (
            membership.role == TenantMembership.Role.ASSET_OWNER
            and obj.finding.asset.owner_id == request.user.id
        )

    def can_create_in_tenant(self, request, tenant) -> bool:
        return TenantMembership.objects.filter(
            tenant=tenant,
            user=request.user,
            is_active=True,
            role__in=[TenantMembership.Role.ADMIN, TenantMembership.Role.ANALYST],
        ).exists()

