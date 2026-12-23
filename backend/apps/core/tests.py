from datetime import timedelta

from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from .models import (
    Asset,
    AuthorizationEvent,
    AuthorizationRequest,
    Tenant,
    TenantMembership,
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