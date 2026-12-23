from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Asset, Tenant, TenantMembership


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