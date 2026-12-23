from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import override_settings
from django.urls import resolve, reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.test import APITestCase

from .models import (
    Asset,
    AuditEvent,
    AuthorizationEvent,
    AuthorizationRequest,
    Finding,
    Remediation,
    RiskAssessment,
    Tenant,
    TenantMembership,
    TenantSlaPolicy,
    VulnerabilityRecord,
)


User = get_user_model()


class AssetApiTests(APITestCase):
    def setUp(self):
        self.tenant = Tenant.objects.create(name="Blue Team")
        self.other_tenant = Tenant.objects.create(name="Red Team")
        self.analyst = User.objects.create_user(username="analyst")
        self.other_user = User.objects.create_user(username="other")
        TenantMembership.objects.create(
            tenant=self.tenant,
            user=self.analyst,
            role=TenantMembership.Role.ANALYST,
        )
        TenantMembership.objects.create(
            tenant=self.other_tenant,
            user=self.other_user,
            role=TenantMembership.Role.ADMIN,
        )
        self.client.force_authenticate(self.analyst)
        self.url = reverse("asset-list")

    def test_create_asset_assigns_tenant_from_membership(self):
        response = self.client.post(
            self.url,
            {
                "name": "Production Web",
                "identifier": "web01.example.test",
                "asset_type": "web_application",
                "criticality": "high",
                "tenant_id": str(self.other_tenant.id),
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Asset.objects.get().tenant, self.tenant)
        self.assertNotIn("tenant", response.data)
        self.assertNotIn("tenant_id", response.data)
        self.assertTrue(
            AuditEvent.objects.filter(
                tenant=self.tenant,
                actor=self.analyst,
                action="asset.created",
            ).exists()
        )

    def test_asset_update_audits_changed_field_names(self):
        asset = Asset.objects.create(
            tenant=self.tenant,
            name="Existing",
            identifier="existing.example.test",
            asset_type=Asset.AssetType.SERVER,
        )

        response = self.client.patch(
            reverse("asset-detail", args=[asset.id]),
            {"criticality": Asset.Criticality.CRITICAL},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        event = AuditEvent.objects.get(action="asset.updated")
        self.assertEqual(event.metadata["changed_fields"], ["criticality"])

    def test_user_cannot_read_asset_from_another_tenant(self):
        foreign_asset = Asset.objects.create(
            tenant=self.other_tenant,
            name="Private Asset",
            identifier="private.example.test",
            asset_type=Asset.AssetType.SERVER,
        )

        response = self.client.get(reverse("asset-detail", args=[foreign_asset.id]))

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_user_cannot_select_another_tenant_with_header(self):
        response = self.client.get(
            self.url,
            HTTP_X_TENANT_ID=str(self.other_tenant.id),
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_asset_owner_must_be_a_member_of_same_tenant(self):
        response = self.client.post(
            self.url,
            {
                "name": "Production Web",
                "identifier": "web01.example.test",
                "asset_type": "web_application",
                "owner": self.other_user.id,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("owner", response.data)
        self.assertFalse(Asset.objects.exists())

    def test_duplicate_identifier_is_case_insensitive_within_tenant(self):
        Asset.objects.create(
            tenant=self.tenant,
            name="Existing",
            identifier="WEB01.EXAMPLE.TEST",
            asset_type=Asset.AssetType.WEB_APPLICATION,
        )

        response = self.client.post(
            self.url,
            {
                "name": "Duplicate",
                "identifier": "web01.example.test",
                "asset_type": "web_application",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("identifier", response.data)

    def test_auditor_can_read_but_cannot_create_assets(self):
        TenantMembership.objects.filter(tenant=self.tenant, user=self.analyst).update(
            role=TenantMembership.Role.AUDITOR
        )

        response = self.client.post(
            self.url,
            {
                "name": "Read-only attempt",
                "identifier": "readonly.example.test",
                "asset_type": "server",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_multiple_tenants_require_explicit_membership_context(self):
        TenantMembership.objects.create(
            tenant=self.other_tenant,
            user=self.analyst,
            role=TenantMembership.Role.ASSET_OWNER,
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("X-Tenant-ID", response.data)

    def test_asset_list_is_tenant_scoped(self):
        Asset.objects.create(
            tenant=self.tenant,
            name="Visible",
            identifier="visible.example.test",
            asset_type=Asset.AssetType.SERVER,
        )
        Asset.objects.create(
            tenant=self.other_tenant,
            name="Hidden",
            identifier="hidden.example.test",
            asset_type=Asset.AssetType.SERVER,
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["name"], "Visible")


class AuthorizationApiTests(APITestCase):
    def setUp(self):
        self.tenant = Tenant.objects.create(name="Blue Team")
        self.other_tenant = Tenant.objects.create(name="Red Team")
        self.analyst = User.objects.create_user(username="analyst")
        self.admin = User.objects.create_user(username="tenant-admin")
        self.other_admin = User.objects.create_user(username="other-admin")
        TenantMembership.objects.create(
            tenant=self.tenant,
            user=self.analyst,
            role=TenantMembership.Role.ANALYST,
        )
        TenantMembership.objects.create(
            tenant=self.tenant,
            user=self.admin,
            role=TenantMembership.Role.ADMIN,
        )
        TenantMembership.objects.create(
            tenant=self.other_tenant,
            user=self.other_admin,
            role=TenantMembership.Role.ADMIN,
        )
        self.asset = Asset.objects.create(
            tenant=self.tenant,
            name="Approved Web Asset",
            identifier="web01.example.test",
            asset_type=Asset.AssetType.WEB_APPLICATION,
        )
        self.url = reverse("authorization-list")

    def request_payload(self, **overrides):
        now = timezone.now()
        payload = {
            "asset": str(self.asset.id),
            "purpose": "Scheduled authorized assessment",
            "evidence_reference": "change-record-AVM-101",
            "scope_targets": ["web01.example.test"],
            "excluded_targets": [],
            "valid_from": (now - timedelta(minutes=1)).isoformat(),
            "valid_until": (now + timedelta(days=7)).isoformat(),
        }
        payload.update(overrides)
        return payload

    def create_request(self, user=None, **overrides):
        self.client.force_authenticate(user or self.analyst)
        return self.client.post(self.url, self.request_payload(**overrides), format="json")

    def test_analyst_can_submit_pending_authorization_and_event_is_recorded(self):
        response = self.create_request()

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["status"], AuthorizationRequest.Status.PENDING)
        self.assertFalse(response.data["is_currently_valid"])
        request = AuthorizationRequest.objects.get()
        self.assertEqual(request.tenant, self.tenant)
        self.assertEqual(request.requested_by, self.analyst)
        self.assertEqual(request.events.count(), 1)
        self.assertEqual(request.events.first().event_type, AuthorizationEvent.EventType.REQUESTED)
        self.assertTrue(
            AuditEvent.objects.filter(
                tenant=self.tenant,
                actor=self.analyst,
                action="authorization.requested",
                object_id=str(request.id),
            ).exists()
        )

    def test_requester_cannot_approve_their_own_request(self):
        response = self.create_request(user=self.admin)
        authorization_id = response.data["id"]

        approve_response = self.client.post(
            reverse("authorization-approve", args=[authorization_id]),
            {},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(approve_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            AuthorizationRequest.objects.get().status,
            AuthorizationRequest.Status.PENDING,
        )

    def test_only_tenant_admin_can_approve(self):
        response = self.create_request()
        authorization_id = response.data["id"]

        approve_response = self.client.post(
            reverse("authorization-approve", args=[authorization_id]),
            {},
            format="json",
        )

        self.assertEqual(approve_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            AuthorizationRequest.objects.get().status,
            AuthorizationRequest.Status.PENDING,
        )

    def test_admin_approval_is_audited_and_enables_current_authorization(self):
        response = self.create_request()
        authorization_id = response.data["id"]
        self.client.force_authenticate(self.admin)

        approve_response = self.client.post(
            reverse("authorization-approve", args=[authorization_id]),
            {"reason": "Scope and evidence reviewed"},
            format="json",
        )

        self.assertEqual(approve_response.status_code, status.HTTP_200_OK)
        self.assertEqual(approve_response.data["status"], AuthorizationRequest.Status.APPROVED)
        self.assertTrue(approve_response.data["is_currently_valid"])
        request = AuthorizationRequest.objects.get()
        self.assertEqual(request.reviewed_by, self.admin)
        self.assertEqual(request.events.count(), 2)
        self.assertEqual(request.events.last().event_type, AuthorizationEvent.EventType.APPROVED)
        self.assertTrue(
            AuditEvent.objects.filter(
                tenant=self.tenant,
                actor=self.admin,
                action="authorization.approved",
                object_id=str(request.id),
            ).exists()
        )

    def test_expired_request_cannot_be_approved(self):
        now = timezone.now()
        response = self.create_request(
            valid_from=(now - timedelta(days=3)).isoformat(),
            valid_until=(now - timedelta(days=1)).isoformat(),
        )
        self.client.force_authenticate(self.admin)

        approve_response = self.client.post(
            reverse("authorization-approve", args=[response.data["id"]]),
            {},
            format="json",
        )

        self.assertEqual(approve_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            AuthorizationRequest.objects.get().status,
            AuthorizationRequest.Status.PENDING,
        )

    def test_rejection_requires_reason_and_is_audited(self):
        response = self.create_request()
        authorization_id = response.data["id"]
        self.client.force_authenticate(self.admin)

        missing_reason = self.client.post(
            reverse("authorization-reject", args=[authorization_id]),
            {},
            format="json",
        )
        rejected = self.client.post(
            reverse("authorization-reject", args=[authorization_id]),
            {"reason": "Approval evidence needs correction"},
            format="json",
        )

        self.assertEqual(missing_reason.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(rejected.status_code, status.HTTP_200_OK)
        self.assertEqual(rejected.data["status"], AuthorizationRequest.Status.REJECTED)
        event = AuthorizationRequest.objects.get().events.last()
        self.assertEqual(event.event_type, AuthorizationEvent.EventType.REJECTED)
        self.assertEqual(event.reason, "Approval evidence needs correction")

    def test_requester_can_revoke_approved_request_and_reason_is_logged(self):
        response = self.create_request()
        authorization_id = response.data["id"]
        self.client.force_authenticate(self.admin)
        self.client.post(
            reverse("authorization-approve", args=[authorization_id]),
            {},
            format="json",
        )
        self.client.force_authenticate(self.analyst)

        revoke_response = self.client.post(
            reverse("authorization-revoke", args=[authorization_id]),
            {"reason": "Change window was cancelled"},
            format="json",
        )

        self.assertEqual(revoke_response.status_code, status.HTTP_200_OK)
        self.assertEqual(revoke_response.data["status"], AuthorizationRequest.Status.REVOKED)
        self.assertFalse(revoke_response.data["is_currently_valid"])
        self.assertEqual(
            AuthorizationRequest.objects.get().events.last().event_type,
            AuthorizationEvent.EventType.REVOKED,
        )

    def test_authorization_cannot_reference_another_tenant_asset(self):
        foreign_asset = Asset.objects.create(
            tenant=self.other_tenant,
            name="Other tenant asset",
            identifier="other.example.test",
            asset_type=Asset.AssetType.SERVER,
        )

        response = self.create_request(asset=str(foreign_asset.id))

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(AuthorizationRequest.objects.exists())

    def test_scope_must_be_explicit_and_exclusions_must_be_included(self):
        wildcard = self.create_request(scope_targets=["*.example.test"])
        outside_exclusion = self.create_request(
            scope_targets=["web01.example.test"],
            excluded_targets=["admin.example.test"],
        )

        self.assertEqual(wildcard.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(outside_exclusion.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(AuthorizationRequest.objects.exists())

    def test_authorization_records_are_read_only_except_transition_actions(self):
        response = self.create_request()
        detail_url = reverse("authorization-detail", args=[response.data["id"]])

        patch_response = self.client.patch(detail_url, {"purpose": "Changed"}, format="json")
        delete_response = self.client.delete(detail_url)

        self.assertEqual(patch_response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)
        self.assertEqual(delete_response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)


class MembershipAndAuditApiTests(APITestCase):
    def setUp(self):
        self.tenant = Tenant.objects.create(name="Blue Team")
        self.other_tenant = Tenant.objects.create(name="Red Team")
        self.admin = User.objects.create_user(username="tenant-admin")
        self.analyst = User.objects.create_user(username="analyst")
        self.auditor = User.objects.create_user(username="auditor")
        self.new_user = User.objects.create_user(username="new-member")
        self.admin_membership = TenantMembership.objects.create(
            tenant=self.tenant,
            user=self.admin,
            role=TenantMembership.Role.ADMIN,
        )
        TenantMembership.objects.create(
            tenant=self.tenant,
            user=self.analyst,
            role=TenantMembership.Role.ANALYST,
        )
        TenantMembership.objects.create(
            tenant=self.tenant,
            user=self.auditor,
            role=TenantMembership.Role.AUDITOR,
        )
        self.membership_url = reverse("membership-list")
        self.audit_url = reverse("audit-event-list")

    def test_admin_can_create_membership_and_mutation_is_audited(self):
        self.client.force_authenticate(self.admin)

        response = self.client.post(
            self.membership_url,
            {
                "user": self.new_user.id,
                "role": TenantMembership.Role.ASSET_OWNER,
                "tenant_id": str(self.other_tenant.id),
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        membership = TenantMembership.objects.get(user=self.new_user)
        self.assertEqual(membership.tenant, self.tenant)
        self.assertEqual(response.data["username"], "new-member")
        self.assertTrue(
            AuditEvent.objects.filter(
                tenant=self.tenant,
                actor=self.admin,
                action="membership.created",
                object_id=str(membership.id),
            ).exists()
        )

    def test_only_admin_can_manage_memberships(self):
        self.client.force_authenticate(self.analyst)

        list_response = self.client.get(self.membership_url)
        create_response = self.client.post(
            self.membership_url,
            {"user": self.new_user.id, "role": TenantMembership.Role.ANALYST},
            format="json",
        )

        self.assertEqual(list_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(create_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(TenantMembership.objects.filter(user=self.new_user).exists())

    def test_last_active_admin_cannot_be_demoted_or_deactivated(self):
        self.client.force_authenticate(self.admin)

        response = self.client.patch(
            reverse("membership-detail", args=[self.admin_membership.id]),
            {"role": TenantMembership.Role.ANALYST, "is_active": False},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.admin_membership.refresh_from_db()
        self.assertEqual(self.admin_membership.role, TenantMembership.Role.ADMIN)
        self.assertTrue(self.admin_membership.is_active)

    def test_membership_user_and_tenant_cannot_be_changed(self):
        self.client.force_authenticate(self.admin)

        response = self.client.patch(
            reverse("membership-detail", args=[self.admin_membership.id]),
            {
                "user": self.new_user.id,
                "role": TenantMembership.Role.ADMIN,
                "tenant_id": str(self.other_tenant.id),
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(TenantMembership.objects.get(pk=self.admin_membership.pk).user, self.admin)
        self.assertEqual(TenantMembership.objects.get(pk=self.admin_membership.pk).tenant, self.tenant)

    def test_membership_delete_is_not_supported(self):
        self.client.force_authenticate(self.admin)

        response = self.client.delete(
            reverse("membership-detail", args=[self.admin_membership.id])
        )

        self.assertEqual(response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

    def test_audit_list_is_tenant_scoped_and_only_admin_or_auditor_can_read(self):
        AuditEvent.objects.create(
            tenant=self.tenant,
            actor=self.admin,
            action="test.action",
            object_type="test",
            object_id="one",
            metadata={"changed_fields": ["role"]},
        )
        AuditEvent.objects.create(
            tenant=self.other_tenant,
            actor=self.admin,
            action="test.action",
            object_type="test",
            object_id="two",
        )
        self.client.force_authenticate(self.admin)

        admin_response = self.client.get(self.audit_url, {"action": "test.action"})

        self.assertEqual(admin_response.status_code, status.HTTP_200_OK)
        self.assertEqual(admin_response.data["count"], 1)
        self.assertEqual(admin_response.data["results"][0]["object_id"], "one")

        self.client.force_authenticate(self.analyst)
        analyst_response = self.client.get(self.audit_url)
        self.assertEqual(analyst_response.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(self.auditor)
        auditor_response = self.client.get(self.audit_url)
        self.assertEqual(auditor_response.status_code, status.HTTP_200_OK)

    def test_audit_events_are_read_only(self):
        event = AuditEvent.objects.create(
            tenant=self.tenant,
            actor=self.admin,
            action="test.action",
            object_type="test",
            object_id="immutable",
        )
        self.client.force_authenticate(self.admin)

        patch_response = self.client.patch(
            reverse("audit-event-detail", args=[event.id]),
            {"action": "tampered"},
            format="json",
        )
        delete_response = self.client.delete(
            reverse("audit-event-detail", args=[event.id])
        )

        self.assertEqual(patch_response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)
        self.assertEqual(delete_response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)
        event.refresh_from_db()
        self.assertEqual(event.action, "test.action")


@override_settings(DEBUG=True)
class OpenApiSchemaTests(APITestCase):
    def test_schema_is_versioned_and_lists_only_implemented_v1_routes(self):
        self.assertTrue(settings.DEBUG)
        schema_view_class = resolve(reverse("schema")).func.view_class
        self.assertIsInstance(schema_view_class().get_permissions()[0], AllowAny)
        response = self.client.get(reverse("schema"), {"format": "json"})

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        schema = response.json()
        self.assertEqual(schema["openapi"], "3.0.3")
        self.assertEqual(schema["info"]["version"], "1.0.0")

        paths = set(schema["paths"])
        self.assertTrue(any(path.endswith("/assets/") for path in paths))
        self.assertTrue(any(path.endswith("/authorizations/") for path in paths))
        self.assertTrue(any(path.endswith("/memberships/") for path in paths))
        self.assertTrue(any(path.endswith("/audit-events/") for path in paths))
        for action in ("approve", "reject", "revoke"):
            action_path = next(path for path in paths if f"/{action}/" in path)
            self.assertEqual(
                schema["paths"][action_path]["post"]["operationId"],
                f"authorizations_{action}",
            )
        self.assertFalse(any("/scans" in path for path in paths))
        self.assertIn("cookieAuth", schema["components"]["securitySchemes"])

        asset_create = schema["paths"]["/api/v1/assets/"]["post"]
        parameter_names = {parameter["name"] for parameter in asset_create["parameters"]}
        self.assertIn("X-Tenant-ID", parameter_names)
        self.assertIn("X-CSRFToken", parameter_names)

    def test_swagger_ui_is_available_in_debug_development(self):
        response = self.client.get(reverse("swagger-ui"))

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertIn("swagger-ui", response.content.decode("utf-8").lower())

    @override_settings(DEBUG=False)
    def test_schema_is_staff_only_outside_debug_mode(self):
        response = self.client.get(reverse("schema"), {"format": "json"})

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_csrf_bootstrap_returns_masked_token_and_http_only_cookie(self):
        response = self.client.get(reverse("csrf-token"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.json()["csrfToken"])
        self.assertTrue(response.cookies["csrftoken"]["httponly"])

    def test_csrf_bootstrap_rejects_non_get_methods(self):
        response = self.client.post(reverse("csrf-token"), {}, format="json")

        self.assertEqual(response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

class FindingApiTests(APITestCase):
    def setUp(self):
        self.tenant = Tenant.objects.create(name="Blue Team")
        self.other_tenant = Tenant.objects.create(name="Red Team")
        self.analyst = User.objects.create_user(username="finding-analyst")
        self.auditor = User.objects.create_user(username="finding-auditor")
        self.asset_owner = User.objects.create_user(username="finding-owner")
        self.stranger = User.objects.create_user(username="finding-stranger")
        TenantMembership.objects.create(
            tenant=self.tenant,
            user=self.analyst,
            role=TenantMembership.Role.ANALYST,
        )
        TenantMembership.objects.create(
            tenant=self.tenant,
            user=self.auditor,
            role=TenantMembership.Role.AUDITOR,
        )
        TenantMembership.objects.create(
            tenant=self.tenant,
            user=self.asset_owner,
            role=TenantMembership.Role.ASSET_OWNER,
        )
        TenantMembership.objects.create(
            tenant=self.other_tenant,
            user=self.stranger,
            role=TenantMembership.Role.ADMIN,
        )
        self.asset = Asset.objects.create(
            tenant=self.tenant,
            name="Owned Server",
            identifier="owned.example.test",
            asset_type=Asset.AssetType.SERVER,
            owner=self.asset_owner,
        )
        self.unowned_asset = Asset.objects.create(
            tenant=self.tenant,
            name="Unowned Server",
            identifier="unowned.example.test",
            asset_type=Asset.AssetType.SERVER,
        )
        self.foreign_asset = Asset.objects.create(
            tenant=self.other_tenant,
            name="Foreign Server",
            identifier="foreign.example.test",
            asset_type=Asset.AssetType.SERVER,
        )
        self.finding = Finding.objects.create(
            tenant=self.tenant,
            asset=self.asset,
            title="Outdated OpenSSH",
            description="OpenSSH 7.2 is end of life.",
            source_severity=Finding.Severity.CRITICAL,
            source_confidence=Finding.Confidence.HIGH,
            source="lab-scanner",
            source_ref="CVE-2026-0001",
        )
        self.foreign_finding = Finding.objects.create(
            tenant=self.other_tenant,
            asset=self.foreign_asset,
            title="Foreign finding",
            source_severity=Finding.Severity.LOW,
        )
        self.client.force_authenticate(self.analyst)
        self.url = reverse("finding-list")

    def test_finding_list_is_tenant_scoped(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["title"], "Outdated OpenSSH")

    def test_finding_detail_from_other_tenant_returns_404(self):
        response = self.client.get(
            reverse("finding-detail", args=[self.foreign_finding.id])
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_analyst_can_triage_new_finding(self):
        response = self.client.patch(
            reverse("finding-detail", args=[self.finding.id]),
            {"status": "triaged"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.finding.refresh_from_db()
        self.assertEqual(self.finding.status, Finding.Status.TRIAGED)
        event = AuditEvent.objects.get(action="finding.updated")
        self.assertIn("status", event.metadata["changed_fields"])

    def test_invalid_status_transition_is_rejected(self):
        response = self.client.patch(
            reverse("finding-detail", args=[self.finding.id]),
            {"status": "resolved"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("status", response.data)
        self.finding.refresh_from_db()
        self.assertEqual(self.finding.status, Finding.Status.NEW)

    def test_resolving_requires_a_resolution_note(self):
        self.finding.status = Finding.Status.IN_PROGRESS
        self.finding.save(update_fields=["status"])

        response = self.client.patch(
            reverse("finding-detail", args=[self.finding.id]),
            {"status": "resolved"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("resolution_note", response.data)

    def test_resolving_with_note_succeeds(self):
        self.finding.status = Finding.Status.IN_PROGRESS
        self.finding.save(update_fields=["status"])

        response = self.client.patch(
            reverse("finding-detail", args=[self.finding.id]),
            {"status": "resolved", "resolution_note": "Patched OpenSSH to 9.6."},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.finding.refresh_from_db()
        self.assertEqual(self.finding.status, Finding.Status.RESOLVED)
        self.assertEqual(self.finding.resolution_note, "Patched OpenSSH to 9.6.")

    def test_resolved_finding_can_be_reopened(self):
        self.finding.status = Finding.Status.RESOLVED
        self.finding.resolution_note = "Closed earlier."
        self.finding.save(update_fields=["status", "resolution_note"])

        response = self.client.patch(
            reverse("finding-detail", args=[self.finding.id]),
            {"status": "triaged"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.finding.refresh_from_db()
        self.assertEqual(self.finding.status, Finding.Status.TRIAGED)

    def test_auditor_cannot_update_a_finding(self):
        self.client.force_authenticate(self.auditor)

        response = self.client.patch(
            reverse("finding-detail", args=[self.finding.id]),
            {"status": "triaged"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_asset_owner_can_update_finding_on_owned_asset(self):
        self.client.force_authenticate(self.asset_owner)

        response = self.client.patch(
            reverse("finding-detail", args=[self.finding.id]),
            {"status": "triaged"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_asset_owner_cannot_update_finding_on_unowned_asset(self):
        unowned_finding = Finding.objects.create(
            tenant=self.tenant,
            asset=self.unowned_asset,
            title="Unowned asset finding",
        )
        self.client.force_authenticate(self.asset_owner)

        response = self.client.patch(
            reverse("finding-detail", args=[unowned_finding.id]),
            {"status": "triaged"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_assignee_must_be_an_active_tenant_member(self):
        response = self.client.patch(
            reverse("finding-detail", args=[self.finding.id]),
            {"assigned_to": self.stranger.id},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("assigned_to", response.data)

    def test_source_provenance_fields_are_read_only(self):
        response = self.client.patch(
            reverse("finding-detail", args=[self.finding.id]),
            {
                "source_severity": "low",
                "source": "tampered",
                "source_ref": "CVE-1999-0001",
                "title": "Renamed",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.finding.refresh_from_db()
        self.assertEqual(self.finding.source_severity, Finding.Severity.CRITICAL)
        self.assertEqual(self.finding.source, "lab-scanner")
        self.assertEqual(self.finding.source_ref, "CVE-2026-0001")
        self.assertEqual(self.finding.title, "Outdated OpenSSH")

    def test_status_and_severity_filters(self):
        Finding.objects.create(
            tenant=self.tenant,
            asset=self.asset,
            title="Medium web issue",
            source_severity=Finding.Severity.MEDIUM,
        )

        response = self.client.get(self.url, {"status": "new", "severity": "critical"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["title"], "Outdated OpenSSH")

    def test_asset_filter_validates_uuid(self):
        ok_res = self.client.get(self.url, {"asset": str(self.asset.id)})
        self.assertEqual(ok_res.status_code, status.HTTP_200_OK)
        self.assertEqual(ok_res.data["count"], 1)

        bad_res = self.client.get(self.url, {"asset": "not-a-uuid"})
        self.assertEqual(bad_res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("asset", bad_res.data)

    def test_unauthenticated_requests_are_rejected(self):
        self.client.force_authenticate(user=None)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class RemediationAPITests(APITestCase):
    def setUp(self):
        self.tenant = Tenant.objects.create(name="Remediation Tenant")
        self.other_tenant = Tenant.objects.create(name="Other Remediation Tenant")
        self.analyst = User.objects.create_user(username="remed-analyst")
        self.auditor = User.objects.create_user(username="remed-auditor")
        self.asset_owner = User.objects.create_user(username="remed-owner")
        self.stranger = User.objects.create_user(username="remed-stranger")
        TenantMembership.objects.create(
            tenant=self.tenant,
            user=self.analyst,
            role=TenantMembership.Role.ANALYST,
        )
        TenantMembership.objects.create(
            tenant=self.tenant,
            user=self.auditor,
            role=TenantMembership.Role.AUDITOR,
        )
        TenantMembership.objects.create(
            tenant=self.tenant,
            user=self.asset_owner,
            role=TenantMembership.Role.ASSET_OWNER,
        )
        TenantMembership.objects.create(
            tenant=self.other_tenant,
            user=self.stranger,
            role=TenantMembership.Role.ADMIN,
        )
        self.asset = Asset.objects.create(
            tenant=self.tenant,
            name="Owned Host",
            identifier="remed-owned.example.test",
            asset_type=Asset.AssetType.SERVER,
            owner=self.asset_owner,
        )
        self.unowned_asset = Asset.objects.create(
            tenant=self.tenant,
            name="Unowned Host",
            identifier="remed-unowned.example.test",
            asset_type=Asset.AssetType.SERVER,
        )
        self.foreign_asset = Asset.objects.create(
            tenant=self.other_tenant,
            name="Foreign Host",
            identifier="remed-foreign.example.test",
            asset_type=Asset.AssetType.SERVER,
        )
        self.finding = Finding.objects.create(
            tenant=self.tenant,
            asset=self.asset,
            title="Upgrade OpenSSL",
            source_severity=Finding.Severity.HIGH,
        )
        self.unowned_finding = Finding.objects.create(
            tenant=self.tenant,
            asset=self.unowned_asset,
            title="Upgrade Kernel",
            source_severity=Finding.Severity.MEDIUM,
        )
        self.foreign_finding = Finding.objects.create(
            tenant=self.other_tenant,
            asset=self.foreign_asset,
            title="Foreign Finding",
            source_severity=Finding.Severity.LOW,
        )
        self.remediation = Remediation.objects.create(
            tenant=self.tenant,
            finding=self.finding,
            title="Patch OpenSSL to 3.0.15",
            created_by=self.analyst,
        )
        self.foreign_remediation = Remediation.objects.create(
            tenant=self.other_tenant,
            finding=self.foreign_finding,
            title="Foreign Remediation",
            created_by=self.stranger,
        )
        self.client.force_authenticate(self.analyst)
        self.url = reverse("remediation-list")

    def test_remediation_list_is_tenant_scoped(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["title"], "Patch OpenSSL to 3.0.15")

    def test_remediation_detail_from_other_tenant_returns_404(self):
        response = self.client.get(
            reverse("remediation-detail", args=[self.foreign_remediation.id])
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_analyst_can_create_remediation_and_records_audit(self):
        response = self.client.post(
            self.url,
            {
                "finding": str(self.finding.id),
                "title": "Apply vendor hotfix",
                "description": "Restart service after upgrade.",
                "assigned_to": self.asset_owner.id,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["status"], Remediation.Status.OPEN)
        self.assertEqual(response.data["created_by"], self.analyst.id)
        event = AuditEvent.objects.get(
            action="remediation.created",
            object_id=response.data["id"],
        )
        self.assertEqual(event.metadata["finding_id"], str(self.finding.id))

    def test_cannot_create_remediation_for_foreign_finding(self):
        response = self.client.post(
            self.url,
            {
                "finding": str(self.foreign_finding.id),
                "title": "Cross-tenant attempt",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("finding", response.data)

    def test_cannot_create_remediation_with_non_open_status(self):
        response = self.client.post(
            self.url,
            {
                "finding": str(self.finding.id),
                "title": "Already closed",
                "status": "resolved",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("status", response.data)

    def test_auditor_and_asset_owner_cannot_create_remediation(self):
        for user in (self.auditor, self.asset_owner):
            self.client.force_authenticate(user)
            response = self.client.post(
                self.url,
                {
                    "finding": str(self.finding.id),
                    "title": "Unauthorized create",
                },
                format="json",
            )
            self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_resolving_requires_resolution_note(self):
        response = self.client.patch(
            reverse("remediation-detail", args=[self.remediation.id]),
            {"status": "resolved"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("resolution_note", response.data)

    def test_resolving_with_note_and_reopening_succeeds(self):
        url = reverse("remediation-detail", args=[self.remediation.id])
        resolve_res = self.client.patch(
            url,
            {"status": "resolved", "resolution_note": "Package updated in prod."},
            format="json",
        )
        self.assertEqual(resolve_res.status_code, status.HTTP_200_OK)
        self.remediation.refresh_from_db()
        self.assertEqual(self.remediation.status, Remediation.Status.RESOLVED)

        reopen_res = self.client.patch(url, {"status": "open"}, format="json")
        self.assertEqual(reopen_res.status_code, status.HTTP_200_OK)
        self.remediation.refresh_from_db()
        self.assertEqual(self.remediation.status, Remediation.Status.OPEN)

        event = AuditEvent.objects.filter(action="remediation.updated").first()
        self.assertIsNotNone(event)
        self.assertIn("status", event.metadata["changed_fields"])

    def test_invalid_status_transition_is_rejected(self):
        self.remediation.status = Remediation.Status.ACCEPTED_RISK
        self.remediation.resolution_note = "Compensating control applied."
        self.remediation.save(update_fields=["status", "resolution_note"])

        response = self.client.patch(
            reverse("remediation-detail", args=[self.remediation.id]),
            {"status": "in_progress"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("status", response.data)

    def test_verified_status_is_not_supported_in_v1(self):
        response = self.client.patch(
            reverse("remediation-detail", args=[self.remediation.id]),
            {"status": "verified"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("status", response.data)

    def test_asset_owner_can_update_only_owned_asset_remediation(self):
        unowned_remed = Remediation.objects.create(
            tenant=self.tenant,
            finding=self.unowned_finding,
            title="Patch kernel",
            created_by=self.analyst,
        )
        self.client.force_authenticate(self.asset_owner)

        owned_res = self.client.patch(
            reverse("remediation-detail", args=[self.remediation.id]),
            {"status": "in_progress"},
            format="json",
        )
        self.assertEqual(owned_res.status_code, status.HTTP_200_OK)

        unowned_res = self.client.patch(
            reverse("remediation-detail", args=[unowned_remed.id]),
            {"status": "in_progress"},
            format="json",
        )
        self.assertEqual(unowned_res.status_code, status.HTTP_403_FORBIDDEN)

    def test_assignee_must_be_active_tenant_member(self):
        response = self.client.patch(
            reverse("remediation-detail", args=[self.remediation.id]),
            {"assigned_to": self.stranger.id},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("assigned_to", response.data)

    def test_filters_and_invalid_filter_handling(self):
        self.remediation.assigned_to = self.asset_owner
        self.remediation.save(update_fields=["assigned_to"])

        ok_res = self.client.get(
            self.url,
            {
                "status": "open",
                "finding": str(self.finding.id),
                "assigned_to": self.asset_owner.id,
            },
        )
        self.assertEqual(ok_res.status_code, status.HTTP_200_OK)
        self.assertEqual(ok_res.data["count"], 1)

        bad_uuid = self.client.get(self.url, {"finding": "not-a-uuid"})
        self.assertEqual(bad_uuid.status_code, status.HTTP_400_BAD_REQUEST)

        bad_user = self.client.get(self.url, {"assigned_to": "not-an-int"})
        self.assertEqual(bad_user.status_code, status.HTTP_400_BAD_REQUEST)

    def test_delete_and_put_are_not_allowed(self):
        url = reverse("remediation-detail", args=[self.remediation.id])
        self.assertEqual(
            self.client.delete(url).status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )
        self.assertEqual(
            self.client.put(url, {"title": "Replaced"}, format="json").status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )


class VulnerabilityIntelligenceAndRiskTests(APITestCase):
    def setUp(self):
        self.tenant = Tenant.objects.create(name="Intel Tenant")
        self.other_tenant = Tenant.objects.create(name="Other Intel Tenant")
        self.admin = User.objects.create_user(username="intel-admin")
        self.analyst = User.objects.create_user(username="intel-analyst")
        self.auditor = User.objects.create_user(username="intel-auditor")
        TenantMembership.objects.create(
            tenant=self.tenant,
            user=self.admin,
            role=TenantMembership.Role.ADMIN,
        )
        TenantMembership.objects.create(
            tenant=self.tenant,
            user=self.analyst,
            role=TenantMembership.Role.ANALYST,
        )
        TenantMembership.objects.create(
            tenant=self.tenant,
            user=self.auditor,
            role=TenantMembership.Role.AUDITOR,
        )
        self.asset = Asset.objects.create(
            tenant=self.tenant,
            name="Public Gateway",
            identifier="gw.example.test",
            asset_type=Asset.AssetType.WEB_APPLICATION,
            criticality=Asset.Criticality.CRITICAL,
        )
        self.foreign_asset = Asset.objects.create(
            tenant=self.other_tenant,
            name="Foreign Gateway",
            identifier="foreign-gw.example.test",
            asset_type=Asset.AssetType.WEB_APPLICATION,
        )
        self.finding = Finding.objects.create(
            tenant=self.tenant,
            asset=self.asset,
            title="Remote Code Execution",
            source_severity=Finding.Severity.MEDIUM,
        )
        self.foreign_finding = Finding.objects.create(
            tenant=self.other_tenant,
            asset=self.foreign_asset,
            title="Foreign RCE",
            source_severity=Finding.Severity.LOW,
        )
        self.vuln = VulnerabilityRecord.objects.create(
            cve_id="CVE-2026-9999",
            title="Critical RCE in Gateway",
            cvss_score="9.8",
            cvss_version="3.1",
            cwe_id="CWE-78",
            epss_score="0.8200",
            kev_known_exploited=True,
            remediation_guidance="Upgrade gateway firmware to 4.2.1.",
            feed_source="nvd",
            feed_version="2026-12-23",
        )
        self.client.force_authenticate(self.analyst)

    def test_vulnerability_catalog_filters(self):
        url = reverse("vulnerability-list")
        res = self.client.get(url, {"cve_id": "cve-2026-9999", "kev": "true"})
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["count"], 1)
        self.assertEqual(res.data["results"][0]["cve_id"], "CVE-2026-9999")

        res_empty = self.client.get(url, {"kev": "false"})
        self.assertEqual(res_empty.status_code, status.HTTP_200_OK)
        self.assertEqual(res_empty.data["count"], 0)

    def test_sla_policy_defaults_and_admin_update(self):
        list_url = reverse("sla-policy-list")
        res = self.client.get(list_url)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        policy = res.data["results"][0]
        self.assertEqual(policy["critical_days"], 7)
        self.assertEqual(policy["high_days"], 30)
        self.assertEqual(policy["medium_days"], 90)
        self.assertEqual(policy["low_days"], 180)

        detail_url = reverse("sla-policy-detail", args=[policy["id"]])
        denied = self.client.patch(detail_url, {"critical_days": 3}, format="json")
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(self.admin)
        updated = self.client.patch(detail_url, {"critical_days": 3}, format="json")
        self.assertEqual(updated.status_code, status.HTTP_200_OK)
        self.assertEqual(updated.data["critical_days"], 3)
        self.assertTrue(AuditEvent.objects.filter(action="sla_policy.updated").exists())

    def test_sla_policy_rejects_zero_days(self):
        self.client.force_authenticate(self.admin)
        policy = TenantSlaPolicy.objects.create(tenant=self.tenant)
        res = self.client.patch(
            reverse("sla-policy-detail", args=[policy.id]),
            {"high_days": 0},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("high_days", res.data)

    def test_risk_evaluate_keeps_source_severity_separate_and_shows_rationale(self):
        eval_url = reverse("risk-assessment-evaluate")
        res = self.client.post(
            eval_url,
            {"finding": str(self.finding.id), "cve_id": "CVE-2026-9999"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data["priority"], RiskAssessment.Priority.CRITICAL)
        self.assertEqual(res.data["score"], 100)
        self.assertTrue(any("kev:known_exploited" in r for r in res.data["rationale"]))
        self.assertTrue(any("asset_criticality:critical" in r for r in res.data["rationale"]))

        # Source severity must never be overwritten by risk prioritization.
        self.finding.refresh_from_db()
        self.assertEqual(self.finding.source_severity, Finding.Severity.MEDIUM)
        self.assertTrue(AuditEvent.objects.filter(action="risk_assessment.evaluated").exists())

    def test_risk_evaluate_respects_tenant_isolation_and_roles(self):
        eval_url = reverse("risk-assessment-evaluate")
        cross_tenant = self.client.post(
            eval_url,
            {"finding": str(self.foreign_finding.id)},
            format="json",
        )
        self.assertEqual(cross_tenant.status_code, status.HTTP_400_BAD_REQUEST)

        self.client.force_authenticate(self.auditor)
        forbidden = self.client.post(
            eval_url,
            {"finding": str(self.finding.id)},
            format="json",
        )
        self.assertEqual(forbidden.status_code, status.HTTP_403_FORBIDDEN)


