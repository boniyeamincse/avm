from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .authorization_service import transition_authorization
from .models import Asset, AuthorizationEvent, AuthorizationRequest, TenantMembership
from .permissions import AssetRolePermission
from .serializers import (
    AssetSerializer,
    AuthorizationDecisionSerializer,
    AuthorizationRequestSerializer,
)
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


class AuthorizationRequestViewSet(
    TenantContextMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = AuthorizationRequestSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        return (
            AuthorizationRequest.objects.filter(tenant=self.get_tenant())
            .select_related("asset", "requested_by", "reviewed_by", "revoked_by")
            .prefetch_related("events__actor")
        )

    def perform_create(self, serializer):
        membership = self.get_membership()
        asset = serializer.validated_data["asset"]
        can_request = membership.role in {
            TenantMembership.Role.ADMIN,
            TenantMembership.Role.ANALYST,
        } or (
            membership.role == TenantMembership.Role.ASSET_OWNER
            and asset.owner_id == self.request.user.pk
        )
        if not can_request:
            raise PermissionDenied("This role cannot request assessment authorization for this asset.")

        authorization = serializer.save(
            tenant=membership.tenant,
            requested_by=self.request.user,
        )
        AuthorizationEvent.objects.create(
            authorization=authorization,
            actor=self.request.user,
            event_type=AuthorizationEvent.EventType.REQUESTED,
            from_status="",
            to_status=AuthorizationRequest.Status.PENDING,
        )

    def _decision_reason(self) -> str:
        serializer = AuthorizationDecisionSerializer(data=self.request.data)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data["reason"]

    def _require_admin(self):
        membership = self.get_membership()
        if membership.role != TenantMembership.Role.ADMIN:
            raise PermissionDenied("Only a tenant administrator can review authorization requests.")

    def _transition(self, authorization, *, action_name: str, reason: str = ""):
        updated = transition_authorization(
            authorization,
            action=action_name,
            actor=self.request.user,
            reason=reason,
        )
        return Response(self.get_serializer(updated).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"])
    def approve(self, request, *args, **kwargs):
        self._require_admin()
        reason = self._decision_reason()
        return self._transition(self.get_object(), action_name="approve", reason=reason)

    @action(detail=True, methods=["post"])
    def reject(self, request, *args, **kwargs):
        self._require_admin()
        reason = self._decision_reason()
        return self._transition(self.get_object(), action_name="reject", reason=reason)

    @action(detail=True, methods=["post"])
    def revoke(self, request, *args, **kwargs):
        authorization = self.get_object()
        membership = self.get_membership()
        can_revoke = (
            membership.role == TenantMembership.Role.ADMIN
            or authorization.requested_by_id == request.user.pk
        )
        if not can_revoke:
            raise PermissionDenied("Only the requester or a tenant administrator can revoke approval.")
        reason = self._decision_reason()
        return self._transition(authorization, action_name="revoke", reason=reason)