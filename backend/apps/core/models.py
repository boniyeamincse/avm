import uuid

from django.conf import settings
from django.db import models
from django.db.models.functions import Lower


class Tenant(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=160)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class TenantMembership(models.Model):
    class Role(models.TextChoices):
        ADMIN = "admin", "Tenant administrator"
        ANALYST = "analyst", "Security analyst"
        ASSET_OWNER = "asset_owner", "Asset owner"
        AUDITOR = "auditor", "Read-only auditor"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        Tenant,
        on_delete=models.CASCADE,
        related_name="memberships",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="tenant_memberships",
    )
    role = models.CharField(max_length=24, choices=Role.choices)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "user"],
                name="uniq_tenant_membership_user",
            )
        ]
        ordering = ["tenant__name", "user__username"]

    def __str__(self) -> str:
        return f"{self.user} @ {self.tenant} ({self.role})"


class Asset(models.Model):
    class AssetType(models.TextChoices):
        SERVER = "server", "Server"
        WEB_APPLICATION = "web_application", "Web application"
        CLOUD_RESOURCE = "cloud_resource", "Cloud resource"
        CONTAINER_IMAGE = "container_image", "Container image"
        OTHER = "other", "Other"

    class Criticality(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"
        CRITICAL = "critical", "Critical"

    class Source(models.TextChoices):
        MANUAL = "manual", "Manual"
        IMPORT = "import", "Import"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        Tenant,
        on_delete=models.CASCADE,
        related_name="assets",
    )
    name = models.CharField(max_length=160)
    identifier = models.CharField(max_length=512)
    asset_type = models.CharField(max_length=32, choices=AssetType.choices)
    criticality = models.CharField(
        max_length=16,
        choices=Criticality.choices,
        default=Criticality.MEDIUM,
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="owned_assets",
    )
    source = models.CharField(
        max_length=16,
        choices=Source.choices,
        default=Source.MANUAL,
        editable=False,
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name", "id"]
        constraints = [
            models.UniqueConstraint(
                Lower("identifier"),
                "tenant",
                name="uniq_asset_identifier_per_tenant_ci",
            )
        ]
        indexes = [
            models.Index(fields=["tenant", "is_active"], name="asset_tenant_active_idx"),
            models.Index(fields=["tenant", "criticality"], name="asset_tenant_critical_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.identifier})"