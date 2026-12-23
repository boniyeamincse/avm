from uuid import UUID

from django.db import transaction
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiResponse,
    OpenApiTypes,
    extend_schema,
    extend_schema_view,
)

from .audit import record_audit_event
from .authorization_service import transition_authorization
from .models import (
    Asset,
    AuditEvent,
    AuthorizationEvent,
    AuthorizationRequest,
    Finding,
    Remediation,
    RiskAssessment,
    TenantMembership,
    TenantSlaPolicy,
    VulnerabilityRecord,
)
from .permissions import (
    AssetRolePermission,
    FindingRolePermission,
    RemediationRolePermission,
)
from .risk_service import calculate_finding_risk
from .serializers import (
    AssetSerializer,
    AuditEventSerializer,
    AuthorizationDecisionSerializer,
    AuthorizationRequestSerializer,
    FindingSerializer,
    RemediationSerializer,
    RiskAssessmentSerializer,
    RiskEvaluateSerializer,
    TenantMembershipSerializer,
    TenantSlaPolicySerializer,
    VulnerabilityRecordSerializer,
)
from .tenant_context import TenantContextMixin


TENANT_CONTEXT_PARAMETER = OpenApiParameter(
    name="X-Tenant-ID",
    type=OpenApiTypes.UUID,
    location=OpenApiParameter.HEADER,
    required=False,
    description=(
        "Optional when the authenticated user has one active tenant membership; "
        "required when the user has multiple active memberships. Must name a tenant "
        "where the user has an active membership."
    ),
)
CSRF_TOKEN_PARAMETER = OpenApiParameter(
    name="X-CSRFToken",
    type=OpenApiTypes.STR,
    location=OpenApiParameter.HEADER,
    required=True,
    description="Required for unsafe requests authenticated with a Django session.",
)


@extend_schema_view(
    list=extend_schema(
        operation_id="assets_list",
        tags=["Assets"],
        parameters=[TENANT_CONTEXT_PARAMETER],
    ),
    create=extend_schema(
        operation_id="assets_create",
        tags=["Assets"],
        parameters=[TENANT_CONTEXT_PARAMETER, CSRF_TOKEN_PARAMETER],
    ),
    retrieve=extend_schema(
        operation_id="assets_retrieve",
        tags=["Assets"],
        parameters=[TENANT_CONTEXT_PARAMETER],
    ),
    update=extend_schema(
        operation_id="assets_update",
        tags=["Assets"],
        parameters=[TENANT_CONTEXT_PARAMETER, CSRF_TOKEN_PARAMETER],
    ),
    partial_update=extend_schema(
        operation_id="assets_partial_update",
        tags=["Assets"],
        parameters=[TENANT_CONTEXT_PARAMETER, CSRF_TOKEN_PARAMETER],
    ),
)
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
        with transaction.atomic():
            asset = serializer.save(tenant=tenant)
            record_audit_event(
                tenant=tenant,
                actor=self.request.user,
                action="asset.created",
                object_type="asset",
                object_id=asset.pk,
                metadata={"asset_type": asset.asset_type},
            )

    def perform_update(self, serializer):
        tenant = self.get_tenant()
        if not AssetRolePermission().can_write_in_tenant(self.request, tenant):
            raise PermissionDenied("This role cannot update assets.")
        with transaction.atomic():
            asset = serializer.instance
            previous = {
                "name": asset.name,
                "identifier": asset.identifier,
                "asset_type": asset.asset_type,
                "criticality": asset.criticality,
                "owner_id": asset.owner_id,
                "is_active": asset.is_active,
            }
            asset = serializer.save()
            changed_fields = [
                field
                for field, value in previous.items()
                if value != getattr(asset, field)
            ]
            record_audit_event(
                tenant=tenant,
                actor=self.request.user,
                action="asset.updated",
                object_type="asset",
                object_id=asset.pk,
                metadata={"changed_fields": changed_fields},
            )


@extend_schema_view(
    list=extend_schema(
        operation_id="authorizations_list",
        tags=["Authorizations"],
        parameters=[TENANT_CONTEXT_PARAMETER],
    ),
    create=extend_schema(
        operation_id="authorizations_create",
        tags=["Authorizations"],
        parameters=[TENANT_CONTEXT_PARAMETER, CSRF_TOKEN_PARAMETER],
    ),
    retrieve=extend_schema(
        operation_id="authorizations_retrieve",
        tags=["Authorizations"],
        parameters=[TENANT_CONTEXT_PARAMETER],
    ),
)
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

        with transaction.atomic():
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
            record_audit_event(
                tenant=membership.tenant,
                actor=self.request.user,
                action="authorization.requested",
                object_type="authorization",
                object_id=authorization.pk,
                metadata={"asset_id": str(authorization.asset_id)},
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

    @extend_schema(
        operation_id="authorizations_approve",
        tags=["Authorizations"],
        request=AuthorizationDecisionSerializer,
        responses={
            200: AuthorizationRequestSerializer,
            400: OpenApiResponse(description="Invalid state or expired authorization request."),
            403: OpenApiResponse(description="Tenant administrator permission required."),
            404: OpenApiResponse(description="Authorization request not found in this tenant."),
        },
        parameters=[TENANT_CONTEXT_PARAMETER, CSRF_TOKEN_PARAMETER],
    )
    @action(detail=True, methods=["post"])
    def approve(self, request, *args, **kwargs):
        self._require_admin()
        reason = self._decision_reason()
        return self._transition(self.get_object(), action_name="approve", reason=reason)

    @extend_schema(
        operation_id="authorizations_reject",
        tags=["Authorizations"],
        request=AuthorizationDecisionSerializer,
        responses={
            200: AuthorizationRequestSerializer,
            400: OpenApiResponse(description="Invalid transition or rejection reason."),
            403: OpenApiResponse(description="Tenant administrator permission required."),
            404: OpenApiResponse(description="Authorization request not found in this tenant."),
        },
        parameters=[TENANT_CONTEXT_PARAMETER, CSRF_TOKEN_PARAMETER],
    )
    @action(detail=True, methods=["post"])
    def reject(self, request, *args, **kwargs):
        self._require_admin()
        reason = self._decision_reason()
        return self._transition(self.get_object(), action_name="reject", reason=reason)

    @extend_schema(
        operation_id="authorizations_revoke",
        tags=["Authorizations"],
        request=AuthorizationDecisionSerializer,
        responses={
            200: AuthorizationRequestSerializer,
            400: OpenApiResponse(description="Invalid transition or revocation reason."),
            403: OpenApiResponse(description="Requester or tenant administrator permission required."),
            404: OpenApiResponse(description="Authorization request not found in this tenant."),
        },
        parameters=[TENANT_CONTEXT_PARAMETER, CSRF_TOKEN_PARAMETER],
    )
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


@extend_schema_view(
    list=extend_schema(
        operation_id="memberships_list",
        tags=["Tenant memberships"],
        parameters=[TENANT_CONTEXT_PARAMETER],
    ),
    create=extend_schema(
        operation_id="memberships_create",
        tags=["Tenant memberships"],
        parameters=[TENANT_CONTEXT_PARAMETER, CSRF_TOKEN_PARAMETER],
    ),
    retrieve=extend_schema(
        operation_id="memberships_retrieve",
        tags=["Tenant memberships"],
        parameters=[TENANT_CONTEXT_PARAMETER],
    ),
    update=extend_schema(
        operation_id="memberships_update",
        tags=["Tenant memberships"],
        parameters=[TENANT_CONTEXT_PARAMETER, CSRF_TOKEN_PARAMETER],
    ),
    partial_update=extend_schema(
        operation_id="memberships_partial_update",
        tags=["Tenant memberships"],
        parameters=[TENANT_CONTEXT_PARAMETER, CSRF_TOKEN_PARAMETER],
    ),
)
class TenantMembershipViewSet(
    TenantContextMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = TenantMembershipSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "put", "patch", "head", "options"]

    def _require_tenant_admin(self):
        membership = self.get_membership()
        if membership.role != TenantMembership.Role.ADMIN:
            raise PermissionDenied("Only tenant administrators can manage memberships.")
        return membership

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return TenantMembership.objects.none()
        membership = self._require_tenant_admin()
        return TenantMembership.objects.filter(tenant=membership.tenant).select_related("user")

    def perform_create(self, serializer):
        membership = self._require_tenant_admin()
        tenant = membership.tenant
        with transaction.atomic():
            list(
                TenantMembership.objects.select_for_update().filter(tenant=tenant)
            )
            new_membership = serializer.save(tenant=tenant)
            record_audit_event(
                tenant=tenant,
                actor=self.request.user,
                action="membership.created",
                object_type="tenant_membership",
                object_id=new_membership.pk,
                metadata={
                    "user_id": new_membership.user_id,
                    "role": new_membership.role,
                    "is_active": new_membership.is_active,
                },
            )

    def perform_update(self, serializer):
        membership = self._require_tenant_admin()
        tenant = membership.tenant
        with transaction.atomic():
            locked_memberships = list(
                TenantMembership.objects.select_for_update().filter(tenant=tenant)
            )
            current = next(
                (item for item in locked_memberships if item.pk == serializer.instance.pk),
                None,
            )
            if current is None:
                raise PermissionDenied("Membership is not available in this tenant.")

            new_role = serializer.validated_data.get("role", current.role)
            new_is_active = serializer.validated_data.get("is_active", current.is_active)
            removes_admin = (
                current.role == TenantMembership.Role.ADMIN
                and current.is_active
                and (
                    new_role != TenantMembership.Role.ADMIN
                    or not new_is_active
                )
            )
            if removes_admin:
                active_admin_count = sum(
                    item.is_active and item.role == TenantMembership.Role.ADMIN
                    for item in locked_memberships
                )
                if active_admin_count <= 1:
                    raise ValidationError(
                        {"role": "The tenant must retain at least one active administrator."}
                    )

            previous = {"role": current.role, "is_active": current.is_active}
            serializer.instance = current
            updated = serializer.save()
            record_audit_event(
                tenant=tenant,
                actor=self.request.user,
                action="membership.updated",
                object_type="tenant_membership",
                object_id=updated.pk,
                metadata={
                    "user_id": updated.user_id,
                    "before": previous,
                    "after": {"role": updated.role, "is_active": updated.is_active},
                },
            )


@extend_schema_view(
    list=extend_schema(
        operation_id="audit_events_list",
        tags=["Audit events"],
        parameters=[
            TENANT_CONTEXT_PARAMETER,
            OpenApiParameter("action", OpenApiTypes.STR, required=False),
            OpenApiParameter("object_type", OpenApiTypes.STR, required=False),
            OpenApiParameter("object_id", OpenApiTypes.STR, required=False),
        ],
    ),
    retrieve=extend_schema(
        operation_id="audit_events_retrieve",
        tags=["Audit events"],
        parameters=[TENANT_CONTEXT_PARAMETER],
    ),
)
class AuditEventViewSet(
    TenantContextMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = AuditEventSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "head", "options"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return AuditEvent.objects.none()
        membership = self.get_membership()
        if membership.role not in {
            TenantMembership.Role.ADMIN,
            TenantMembership.Role.AUDITOR,
        }:
            raise PermissionDenied("Only tenant administrators and auditors can read audit events.")

        queryset = AuditEvent.objects.filter(tenant=membership.tenant).select_related("actor")
        for field in ("action", "object_type", "object_id"):
            value = self.request.query_params.get(field)
            if value:
                queryset = queryset.filter(**{field: value[:128]})
        return queryset

@extend_schema_view(
    list=extend_schema(
        operation_id="findings_list",
        tags=["Findings"],
        parameters=[
            TENANT_CONTEXT_PARAMETER,
            OpenApiParameter("status", OpenApiTypes.STR, required=False),
            OpenApiParameter("severity", OpenApiTypes.STR, required=False),
            OpenApiParameter("asset", OpenApiTypes.UUID, required=False),
        ],
    ),
    retrieve=extend_schema(
        operation_id="findings_retrieve",
        tags=["Findings"],
        parameters=[TENANT_CONTEXT_PARAMETER],
    ),
    partial_update=extend_schema(
        operation_id="findings_partial_update",
        tags=["Findings"],
        parameters=[TENANT_CONTEXT_PARAMETER, CSRF_TOKEN_PARAMETER],
    ),
)
class FindingViewSet(
    TenantContextMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """Tenant-scoped triage surface for findings.

    Findings enter through assessment intake (not exposed while scanning is
    gated by DEC-003); this API supports list, detail, and controlled triage
    updates. Source severity, confidence, and provenance are read-only and a
    finding can never be moved to a "verified" state in V1.
    """

    serializer_class = FindingSerializer
    permission_classes = [FindingRolePermission]
    http_method_names = ["get", "patch", "head", "options"]

    def get_queryset(self):
        queryset = Finding.objects.filter(
            tenant=self.get_tenant()
        ).select_related("asset", "assigned_to")
        status_filter = self.request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        severity_filter = self.request.query_params.get("severity")
        if severity_filter:
            queryset = queryset.filter(source_severity=severity_filter)
        asset_filter = self.request.query_params.get("asset")
        if asset_filter:
            try:
                asset_id = UUID(asset_filter)
            except (TypeError, ValueError) as exc:
                raise ValidationError({"asset": "Must be a valid UUID."}) from exc
            queryset = queryset.filter(asset_id=asset_id)
        return queryset

    def perform_update(self, serializer):
        tenant = self.get_tenant()
        with transaction.atomic():
            instance = serializer.instance
            previous = {
                "status": instance.status,
                "assigned_to_id": instance.assigned_to_id,
                "resolution_note": instance.resolution_note,
            }
            finding = serializer.save()
            changed_fields = [
                field
                for field, value in previous.items()
                if value != getattr(finding, field)
            ]
            record_audit_event(
                tenant=tenant,
                actor=self.request.user,
                action="finding.updated",
                object_type="finding",
                object_id=finding.pk,
                metadata={
                    "changed_fields": changed_fields,
                    "status": finding.status,
                },
            )


@extend_schema_view(
    list=extend_schema(
        operation_id="remediations_list",
        tags=["Remediations"],
        parameters=[
            TENANT_CONTEXT_PARAMETER,
            OpenApiParameter("status", OpenApiTypes.STR, required=False),
            OpenApiParameter("finding", OpenApiTypes.UUID, required=False),
            OpenApiParameter("assigned_to", OpenApiTypes.INT, required=False),
        ],
    ),
    create=extend_schema(
        operation_id="remediations_create",
        tags=["Remediations"],
        parameters=[TENANT_CONTEXT_PARAMETER, CSRF_TOKEN_PARAMETER],
    ),
    retrieve=extend_schema(
        operation_id="remediations_retrieve",
        tags=["Remediations"],
        parameters=[TENANT_CONTEXT_PARAMETER],
    ),
    partial_update=extend_schema(
        operation_id="remediations_partial_update",
        tags=["Remediations"],
        parameters=[TENANT_CONTEXT_PARAMETER, CSRF_TOKEN_PARAMETER],
    ),
)
class RemediationViewSet(
    TenantContextMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """Tenant-scoped manual remediation tracking linked to findings.

    Automated SLA calculation and rescan verification are V1.1 scope and are
    not exposed or implied by this API.
    """

    serializer_class = RemediationSerializer
    permission_classes = [RemediationRolePermission]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        queryset = Remediation.objects.filter(
            tenant=self.get_tenant()
        ).select_related("finding", "finding__asset", "assigned_to", "created_by")

        status_filter = self.request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)

        finding_filter = self.request.query_params.get("finding")
        if finding_filter:
            try:
                finding_id = UUID(finding_filter)
            except (TypeError, ValueError) as exc:
                raise ValidationError({"finding": "Must be a valid UUID."}) from exc
            queryset = queryset.filter(finding_id=finding_id)

        assigned_filter = self.request.query_params.get("assigned_to")
        if assigned_filter:
            try:
                assigned_id = int(assigned_filter)
            except (TypeError, ValueError) as exc:
                raise ValidationError({"assigned_to": "Must be a valid user ID."}) from exc
            queryset = queryset.filter(assigned_to_id=assigned_id)

        return queryset

    def perform_create(self, serializer):
        tenant = self.get_tenant()
        if not RemediationRolePermission().can_create_in_tenant(self.request, tenant):
            raise PermissionDenied("This role cannot create remediations.")
        with transaction.atomic():
            remediation = serializer.save(
                tenant=tenant,
                created_by=self.request.user,
            )
            record_audit_event(
                tenant=tenant,
                actor=self.request.user,
                action="remediation.created",
                object_type="remediation",
                object_id=remediation.pk,
                metadata={
                    "finding_id": str(remediation.finding_id),
                    "status": remediation.status,
                },
            )

    def perform_update(self, serializer):
        tenant = self.get_tenant()
        with transaction.atomic():
            instance = serializer.instance
            previous = {
                "title": instance.title,
                "description": instance.description,
                "status": instance.status,
                "assigned_to_id": instance.assigned_to_id,
                "due_date": instance.due_date,
                "resolution_note": instance.resolution_note,
            }
            remediation = serializer.save()
            changed_fields = [
                field
                for field, value in previous.items()
                if value != getattr(remediation, field)
            ]
            record_audit_event(
                tenant=tenant,
                actor=self.request.user,
                action="remediation.updated",
                object_type="remediation",
                object_id=remediation.pk,
                metadata={
                    "changed_fields": changed_fields,
                    "status": remediation.status,
                },
            )


@extend_schema_view(
    list=extend_schema(
        operation_id="vulnerabilities_list",
        tags=["Vulnerability Intelligence"],
        parameters=[
            OpenApiParameter("cve_id", OpenApiTypes.STR, required=False),
            OpenApiParameter("kev", OpenApiTypes.BOOL, required=False),
            OpenApiParameter("feed_source", OpenApiTypes.STR, required=False),
        ],
    ),
    retrieve=extend_schema(
        operation_id="vulnerabilities_retrieve",
        tags=["Vulnerability Intelligence"],
    ),
)
class VulnerabilityRecordViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """Read-only vulnerability intelligence catalog (CVE/CVSS/CWE/KEV/EPSS)."""

    serializer_class = VulnerabilityRecordSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "head", "options"]

    def get_queryset(self):
        queryset = VulnerabilityRecord.objects.all()
        cve_id = self.request.query_params.get("cve_id")
        if cve_id:
            queryset = queryset.filter(cve_id__iexact=cve_id.strip())
        kev = self.request.query_params.get("kev")
        if kev is not None and kev != "":
            queryset = queryset.filter(kev_known_exploited=kev.lower() in {"1", "true", "yes"})
        feed_source = self.request.query_params.get("feed_source")
        if feed_source:
            queryset = queryset.filter(feed_source=feed_source.strip())
        return queryset


@extend_schema_view(
    list=extend_schema(
        operation_id="sla_policies_list",
        tags=["SLA Policy"],
        parameters=[TENANT_CONTEXT_PARAMETER],
    ),
    partial_update=extend_schema(
        operation_id="sla_policies_partial_update",
        tags=["SLA Policy"],
        parameters=[TENANT_CONTEXT_PARAMETER, CSRF_TOKEN_PARAMETER],
    ),
)
class TenantSlaPolicyViewSet(
    TenantContextMixin,
    mixins.ListModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """Tenant-scoped SLA policy tiers (defaults: 7d / 30d / 90d / 180d)."""

    serializer_class = TenantSlaPolicySerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "patch", "head", "options"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return TenantSlaPolicy.objects.none()
        tenant = self.get_tenant()
        TenantSlaPolicy.objects.get_or_create(tenant=tenant)
        return TenantSlaPolicy.objects.filter(tenant=tenant)

    def perform_update(self, serializer):
        membership = self.get_membership()
        if membership.role != TenantMembership.Role.ADMIN:
            raise PermissionDenied("Only tenant administrators can update SLA policies.")
        with transaction.atomic():
            policy = serializer.save(updated_by=self.request.user)
            record_audit_event(
                tenant=membership.tenant,
                actor=self.request.user,
                action="sla_policy.updated",
                object_type="tenant_sla_policy",
                object_id=policy.pk,
                metadata={
                    "critical_days": policy.critical_days,
                    "high_days": policy.high_days,
                    "medium_days": policy.medium_days,
                    "low_days": policy.low_days,
                },
            )


@extend_schema_view(
    list=extend_schema(
        operation_id="risk_assessments_list",
        tags=["Risk Prioritization"],
        parameters=[
            TENANT_CONTEXT_PARAMETER,
            OpenApiParameter("finding", OpenApiTypes.UUID, required=False),
            OpenApiParameter("priority", OpenApiTypes.STR, required=False),
        ],
    ),
    retrieve=extend_schema(
        operation_id="risk_assessments_retrieve",
        tags=["Risk Prioritization"],
        parameters=[TENANT_CONTEXT_PARAMETER],
    ),
)
class RiskAssessmentViewSet(
    TenantContextMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """Explainable, versioned risk priority evaluations separate from source severity."""

    serializer_class = RiskAssessmentSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        queryset = RiskAssessment.objects.filter(
            tenant=self.get_tenant()
        ).select_related("finding", "vulnerability")
        finding_filter = self.request.query_params.get("finding")
        if finding_filter:
            try:
                finding_id = UUID(finding_filter)
            except (TypeError, ValueError) as exc:
                raise ValidationError({"finding": "Must be a valid UUID."}) from exc
            queryset = queryset.filter(finding_id=finding_id)
        priority_filter = self.request.query_params.get("priority")
        if priority_filter:
            queryset = queryset.filter(priority=priority_filter)
        return queryset

    @extend_schema(
        operation_id="risk_assessments_evaluate",
        tags=["Risk Prioritization"],
        request=RiskEvaluateSerializer,
        responses={201: RiskAssessmentSerializer},
        parameters=[TENANT_CONTEXT_PARAMETER, CSRF_TOKEN_PARAMETER],
    )
    @action(detail=False, methods=["post"])
    def evaluate(self, request, *args, **kwargs):
        membership = self.get_membership()
        if membership.role not in {
            TenantMembership.Role.ADMIN,
            TenantMembership.Role.ANALYST,
        }:
            raise PermissionDenied("Only tenant administrators and analysts can evaluate risk.")

        payload = RiskEvaluateSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        finding_id = payload.validated_data["finding"]
        cve_id = payload.validated_data["cve_id"].strip()

        finding = (
            Finding.objects.filter(tenant=membership.tenant, pk=finding_id)
            .select_related("asset")
            .first()
        )
        if finding is None:
            raise ValidationError({"finding": "Finding not found in this tenant."})

        vulnerability = None
        if cve_id:
            vulnerability = VulnerabilityRecord.objects.filter(cve_id__iexact=cve_id).first()
            if vulnerability is None:
                raise ValidationError({"cve_id": "Vulnerability record not found."})

        sla_policy = TenantSlaPolicy.objects.filter(tenant=membership.tenant).first()
        result = calculate_finding_risk(
            finding,
            vulnerability=vulnerability,
            sla_policy=sla_policy,
        )

        with transaction.atomic():
            assessment = RiskAssessment.objects.create(
                tenant=membership.tenant,
                finding=finding,
                vulnerability=vulnerability,
                priority=result["priority"],
                score=result["score"],
                policy_version=result["policy_version"],
                rationale=result["rationale"],
                recommended_due_date=result["recommended_due_date"],
            )
            record_audit_event(
                tenant=membership.tenant,
                actor=request.user,
                action="risk_assessment.evaluated",
                object_type="risk_assessment",
                object_id=assessment.pk,
                metadata={
                    "finding_id": str(finding.pk),
                    "priority": assessment.priority,
                    "score": assessment.score,
                    "policy_version": assessment.policy_version,
                },
            )

        return Response(self.get_serializer(assessment).data, status=status.HTTP_201_CREATED)


