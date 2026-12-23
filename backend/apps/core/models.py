import uuid

from django.conf import settings
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone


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
        WORKSTATION = "workstation", "Workstation"
        NETWORK_DEVICE = "network_device", "Network device"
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


class AuthorizationRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending review"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        REVOKED = "revoked", "Revoked"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        Tenant,
        on_delete=models.CASCADE,
        related_name="authorizations",
    )
    asset = models.ForeignKey(
        Asset,
        on_delete=models.PROTECT,
        related_name="authorizations",
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="requested_assessments",
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reviewed_assessments",
    )
    revoked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="revoked_assessments",
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
    )
    purpose = models.CharField(max_length=1000)
    evidence_reference = models.CharField(max_length=512)
    scope_targets = models.JSONField(default=list)
    excluded_targets = models.JSONField(default=list, blank=True)
    valid_from = models.DateTimeField()
    valid_until = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "id"]
        indexes = [
            models.Index(
                fields=["tenant", "status", "valid_until"],
                name="auth_tenant_status_until_idx",
            )
        ]

    @property
    def is_currently_valid(self) -> bool:
        now = timezone.now()
        return (
            self.status == self.Status.APPROVED
            and self.valid_from <= now < self.valid_until
        )

    def __str__(self) -> str:
        return f"Authorization {self.id} ({self.status})"


class AuthorizationEvent(models.Model):
    class EventType(models.TextChoices):
        REQUESTED = "requested", "Requested"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        REVOKED = "revoked", "Revoked"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    authorization = models.ForeignKey(
        AuthorizationRequest,
        on_delete=models.CASCADE,
        related_name="events",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="authorization_events",
    )
    event_type = models.CharField(max_length=16, choices=EventType.choices)
    from_status = models.CharField(max_length=16, blank=True)
    to_status = models.CharField(max_length=16, choices=AuthorizationRequest.Status.choices)
    reason = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self) -> str:
        return f"{self.event_type} authorization {self.authorization_id}"


AuthorizationStatusChoices = AuthorizationRequest.Status


class AuditEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        Tenant,
        on_delete=models.PROTECT,
        related_name="audit_events",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="audit_records",
    )
    action = models.CharField(max_length=80)
    object_type = models.CharField(max_length=64)
    object_id = models.CharField(max_length=64)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "id"]
        indexes = [
            models.Index(
                fields=["tenant", "created_at"],
                name="audit_tenant_created_idx",
            ),
            models.Index(
                fields=["tenant", "action"],
                name="audit_tenant_action_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.action} {self.object_type}:{self.object_id}"

class Finding(models.Model):
    """Normalized finding with immutable source provenance and manual triage state."""

    class Status(models.TextChoices):
        NEW = "new", "New"
        TRIAGED = "triaged", "Triaged"
        ASSIGNED = "assigned", "Assigned"
        IN_PROGRESS = "in_progress", "In progress"
        RESOLVED = "resolved", "Resolved"
        FALSE_POSITIVE = "false_positive", "False positive"

    class Severity(models.TextChoices):
        CRITICAL = "critical", "Critical"
        HIGH = "high", "High"
        MEDIUM = "medium", "Medium"
        LOW = "low", "Low"
        INFO = "info", "Informational"

    class Confidence(models.TextChoices):
        HIGH = "high", "High"
        MEDIUM = "medium", "Medium"
        LOW = "low", "Low"

    ALLOWED_TRANSITIONS: dict[str, set[str]] = {
        Status.NEW: {Status.TRIAGED, Status.FALSE_POSITIVE},
        Status.TRIAGED: {Status.ASSIGNED, Status.IN_PROGRESS, Status.FALSE_POSITIVE},
        Status.ASSIGNED: {Status.IN_PROGRESS, Status.TRIAGED, Status.FALSE_POSITIVE},
        Status.IN_PROGRESS: {Status.RESOLVED, Status.TRIAGED, Status.FALSE_POSITIVE},
        Status.RESOLVED: {Status.TRIAGED},
        Status.FALSE_POSITIVE: {Status.TRIAGED},
    }

    CLOSING_STATUSES = {Status.RESOLVED, Status.FALSE_POSITIVE}

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        Tenant,
        on_delete=models.CASCADE,
        related_name="findings",
    )
    asset = models.ForeignKey(
        Asset,
        on_delete=models.PROTECT,
        related_name="findings",
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    source_severity = models.CharField(
        max_length=16,
        choices=Severity.choices,
        default=Severity.MEDIUM,
    )
    source_confidence = models.CharField(
        max_length=16,
        choices=Confidence.choices,
        default=Confidence.MEDIUM,
    )
    source = models.CharField(max_length=64, default="manual")
    source_ref = models.CharField(max_length=256, blank=True)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.NEW,
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_findings",
    )
    resolution_note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "id"]
        indexes = [
            models.Index(
                fields=["tenant", "status"],
                name="finding_tenant_status_idx",
            ),
            models.Index(
                fields=["tenant", "asset"],
                name="finding_tenant_asset_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.title} ({self.status})"


class Remediation(models.Model):
    """Manual remediation task linked to a finding.

    Automated SLA calculation and rescan verification are V1.1 scope; there is
    no "verified" status in V1.
    """

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        IN_PROGRESS = "in_progress", "In progress"
        RESOLVED = "resolved", "Resolved"
        ACCEPTED_RISK = "accepted_risk", "Accepted risk"
        EXCEPTION = "exception", "Exception"

    ALLOWED_TRANSITIONS: dict[str, set[str]] = {
        Status.OPEN: {
            Status.IN_PROGRESS,
            Status.RESOLVED,
            Status.ACCEPTED_RISK,
            Status.EXCEPTION,
        },
        Status.IN_PROGRESS: {
            Status.OPEN,
            Status.RESOLVED,
            Status.ACCEPTED_RISK,
            Status.EXCEPTION,
        },
        Status.RESOLVED: {Status.OPEN, Status.IN_PROGRESS},
        Status.ACCEPTED_RISK: {Status.OPEN},
        Status.EXCEPTION: {Status.OPEN},
    }

    CLOSING_STATUSES = {
        Status.RESOLVED,
        Status.ACCEPTED_RISK,
        Status.EXCEPTION,
    }

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        Tenant,
        on_delete=models.CASCADE,
        related_name="remediations",
    )
    finding = models.ForeignKey(
        Finding,
        on_delete=models.PROTECT,
        related_name="remediations",
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.OPEN,
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_remediations",
    )
    due_date = models.DateField(null=True, blank=True)
    resolution_note = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_remediations",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "id"]
        indexes = [
            models.Index(
                fields=["tenant", "status"],
                name="remediation_tenant_status_idx",
            ),
            models.Index(
                fields=["tenant", "finding"],
                name="remediation_tenant_finding_idx",
            ),
            models.Index(
                fields=["tenant", "assigned_to"],
                name="remed_tenant_assignee_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.title} ({self.status})"

