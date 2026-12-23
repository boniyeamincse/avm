from django.contrib.auth import get_user_model
from rest_framework import serializers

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


User = get_user_model()


class AssetSerializer(serializers.ModelSerializer):
    owner = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(),
        required=False,
        allow_null=True,
    )

    class Meta:
        model = Asset
        fields = [
            "id",
            "name",
            "identifier",
            "asset_type",
            "criticality",
            "owner",
            "source",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "source", "created_at", "updated_at"]

    def validate_identifier(self, value: str) -> str:
        value = value.strip()
        if not value:
            raise serializers.ValidationError("This field may not be blank.")

        tenant = self.context["tenant"]
        duplicates = Asset.objects.filter(
            tenant=tenant,
            identifier__iexact=value,
        )
        if self.instance:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise serializers.ValidationError(
                "An asset with this identifier already exists in this tenant."
            )
        return value

    def validate_owner(self, owner):
        if owner is None:
            return owner

        tenant = self.context["tenant"]
        has_membership = TenantMembership.objects.filter(
            tenant=tenant,
            user=owner,
            is_active=True,
        ).exists()
        if not has_membership:
            raise serializers.ValidationError(
                "The asset owner must have an active membership in this tenant."
            )
        return owner


class AuthorizationEventSerializer(serializers.ModelSerializer):
    actor_id = serializers.ReadOnlyField()

    class Meta:
        model = AuthorizationEvent
        fields = [
            "id",
            "actor_id",
            "event_type",
            "from_status",
            "to_status",
            "reason",
            "created_at",
        ]
        read_only_fields = fields


class AuthorizationRequestSerializer(serializers.ModelSerializer):
    asset = serializers.PrimaryKeyRelatedField(queryset=Asset.objects.all())
    events = AuthorizationEventSerializer(many=True, read_only=True)
    is_currently_valid = serializers.BooleanField(read_only=True)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        tenant = self.context.get("tenant")
        if tenant is not None:
            self.fields["asset"].queryset = Asset.objects.filter(tenant=tenant)

    class Meta:
        model = AuthorizationRequest
        fields = [
            "id",
            "asset",
            "purpose",
            "evidence_reference",
            "scope_targets",
            "excluded_targets",
            "valid_from",
            "valid_until",
            "status",
            "is_currently_valid",
            "requested_by",
            "reviewed_by",
            "revoked_by",
            "created_at",
            "updated_at",
            "reviewed_at",
            "revoked_at",
            "events",
        ]
        read_only_fields = [
            "id",
            "status",
            "is_currently_valid",
            "requested_by",
            "reviewed_by",
            "revoked_by",
            "created_at",
            "updated_at",
            "reviewed_at",
            "revoked_at",
            "events",
        ]

    def validate_scope_targets(self, value):
        return self._validate_target_list(value, "scope_targets", allow_empty=False)

    def validate_excluded_targets(self, value):
        return self._validate_target_list(value, "excluded_targets", allow_empty=True)

    @staticmethod
    def _validate_target_list(value, field_name: str, *, allow_empty: bool) -> list[str]:
        if not isinstance(value, list):
            raise serializers.ValidationError("Must be a list of explicit target strings.")
        if len(value) > 100:
            raise serializers.ValidationError("At most 100 entries are allowed.")
        if not value and not allow_empty:
            raise serializers.ValidationError("At least one explicit target is required.")

        normalized: list[str] = []
        seen: set[str] = set()
        for item in value:
            if not isinstance(item, str):
                raise serializers.ValidationError("Every entry must be a string.")
            target = item.strip()
            if not target:
                raise serializers.ValidationError("Entries cannot be blank.")
            if len(target) > 512:
                raise serializers.ValidationError("Entries cannot exceed 512 characters.")
            if "*" in target:
                raise serializers.ValidationError(
                    "Wildcard scope is not supported; list explicit targets."
                )
            normalized_key = target.casefold()
            if normalized_key in seen:
                raise serializers.ValidationError("Duplicate entries are not allowed.")
            seen.add(normalized_key)
            normalized.append(target)
        return normalized

    def validate(self, attrs):
        tenant = self.context["tenant"]
        asset = attrs.get("asset", getattr(self.instance, "asset", None))
        if asset is not None and asset.tenant_id != tenant.id:
            raise serializers.ValidationError(
                {"asset": "Asset must belong to the selected tenant."}
            )
        if asset is not None and not asset.is_active:
            raise serializers.ValidationError(
                {"asset": "Inactive assets cannot receive new authorization requests."}
            )

        scope_targets = attrs.get("scope_targets", getattr(self.instance, "scope_targets", []))
        excluded_targets = attrs.get(
            "excluded_targets",
            getattr(self.instance, "excluded_targets", []),
        )
        scope_keys = {target.casefold() for target in scope_targets}
        exclusion_keys = {target.casefold() for target in excluded_targets}
        if not exclusion_keys.issubset(scope_keys):
            raise serializers.ValidationError(
                {"excluded_targets": "Every exclusion must exactly match an included target."}
            )
        if scope_keys and scope_keys.issubset(exclusion_keys):
            raise serializers.ValidationError(
                {"excluded_targets": "The exclusions cannot remove the entire approved scope."}
            )

        valid_from = attrs.get("valid_from", getattr(self.instance, "valid_from", None))
        valid_until = attrs.get("valid_until", getattr(self.instance, "valid_until", None))
        if valid_from and valid_until and valid_until <= valid_from:
            raise serializers.ValidationError(
                {"valid_until": "Must be later than valid_from."}
            )

        for field_name in ("purpose", "evidence_reference"):
            if field_name in attrs:
                value = attrs[field_name].strip()
                if not value:
                    raise serializers.ValidationError({field_name: "This field cannot be blank."})
                attrs[field_name] = value
        return attrs


class AuthorizationDecisionSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class TenantMembershipSerializer(serializers.ModelSerializer):
    user = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())
    username = serializers.CharField(source="user.get_username", read_only=True)

    class Meta:
        model = TenantMembership
        fields = ["id", "user", "username", "role", "is_active", "created_at"]
        read_only_fields = ["id", "username", "created_at"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance is not None:
            self.fields["user"].read_only = True

    def validate_user(self, user):
        tenant = self.context["tenant"]
        memberships = TenantMembership.objects.filter(tenant=tenant, user=user)
        if self.instance is not None:
            memberships = memberships.exclude(pk=self.instance.pk)
        if memberships.exists():
            raise serializers.ValidationError("This user already has a membership in the tenant.")
        return user


class AuditEventSerializer(serializers.ModelSerializer):
    actor_id = serializers.ReadOnlyField()

    class Meta:
        model = AuditEvent
        fields = [
            "id",
            "actor_id",
            "action",
            "object_type",
            "object_id",
            "metadata",
            "created_at",
        ]
        read_only_fields = fields

class FindingSerializer(serializers.ModelSerializer):
    """Read-mostly triage view; source provenance fields are immutable."""

    assigned_to = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(),
        required=False,
        allow_null=True,
    )

    class Meta:
        model = Finding
        fields = [
            "id",
            "asset",
            "title",
            "description",
            "source_severity",
            "source_confidence",
            "source",
            "source_ref",
            "status",
            "assigned_to",
            "resolution_note",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "asset",
            "title",
            "description",
            "source_severity",
            "source_confidence",
            "source",
            "source_ref",
            "created_at",
            "updated_at",
        ]

    def validate_assigned_to(self, assigned_to):
        if assigned_to is None:
            return assigned_to

        tenant = self.context["tenant"]
        has_membership = TenantMembership.objects.filter(
            tenant=tenant,
            user=assigned_to,
            is_active=True,
        ).exists()
        if not has_membership:
            raise serializers.ValidationError(
                "The assignee must have an active membership in this tenant."
            )
        return assigned_to

    def validate(self, attrs):
        if self.instance is None:
            raise serializers.ValidationError("Findings are created by assessment intake, not the API.")

        new_status = attrs.get("status", self.instance.status)
        resolution_note = attrs.get(
            "resolution_note", self.instance.resolution_note
        )
        status_changed = "status" in attrs and new_status != self.instance.status

        if status_changed:
            allowed = Finding.ALLOWED_TRANSITIONS.get(self.instance.status, set())
            if new_status not in allowed:
                raise serializers.ValidationError(
                    {
                        "status": (
                            f"Cannot move from '{self.instance.status}' "
                            f"to '{new_status}'."
                        )
                    }
                )
            if new_status in Finding.CLOSING_STATUSES and not resolution_note.strip():
                raise serializers.ValidationError(
                    {
                        "resolution_note": (
                            "A resolution note is required to mark a finding "
                            f"as '{new_status}'."
                        )
                    }
                )

        if "resolution_note" in attrs:
            attrs["resolution_note"] = resolution_note.strip()
        return attrs


class RemediationSerializer(serializers.ModelSerializer):
    """Manual remediation record linked to a tenant finding.

    Automated SLA calculation and verification status belong to V1.1.
    """

    finding = serializers.PrimaryKeyRelatedField(queryset=Finding.objects.all())
    assigned_to = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(),
        required=False,
        allow_null=True,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        tenant = self.context.get("tenant")
        if tenant is not None:
            self.fields["finding"].queryset = Finding.objects.filter(tenant=tenant)
        if self.instance is not None:
            self.fields["finding"].read_only = True

    class Meta:
        model = Remediation
        fields = [
            "id",
            "finding",
            "title",
            "description",
            "status",
            "assigned_to",
            "due_date",
            "resolution_note",
            "created_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "created_by",
            "created_at",
            "updated_at",
        ]

    def validate_title(self, value: str) -> str:
        value = value.strip()
        if not value:
            raise serializers.ValidationError("This field may not be blank.")
        return value

    def validate_assigned_to(self, assigned_to):
        if assigned_to is None:
            return assigned_to

        tenant = self.context["tenant"]
        has_membership = TenantMembership.objects.filter(
            tenant=tenant,
            user=assigned_to,
            is_active=True,
        ).exists()
        if not has_membership:
            raise serializers.ValidationError(
                "The assignee must have an active membership in this tenant."
            )
        return assigned_to

    def validate(self, attrs):
        tenant = self.context["tenant"]

        if self.instance is None:
            finding = attrs.get("finding")
            if finding is not None and finding.tenant_id != tenant.id:
                raise serializers.ValidationError(
                    {"finding": "Finding must belong to the selected tenant."}
                )
            initial_status = attrs.get("status", Remediation.Status.OPEN)
            if initial_status != Remediation.Status.OPEN:
                raise serializers.ValidationError(
                    {"status": "New remediation tasks must start with status 'open'."}
                )
            if "resolution_note" in attrs:
                attrs["resolution_note"] = attrs["resolution_note"].strip()
            return attrs

        new_status = attrs.get("status", self.instance.status)
        resolution_note = attrs.get("resolution_note", self.instance.resolution_note)
        status_changed = "status" in attrs and new_status != self.instance.status

        if status_changed:
            allowed = Remediation.ALLOWED_TRANSITIONS.get(self.instance.status, set())
            if new_status not in allowed:
                raise serializers.ValidationError(
                    {
                        "status": (
                            f"Cannot move from '{self.instance.status}' "
                            f"to '{new_status}'."
                        )
                    }
                )
            if new_status in Remediation.CLOSING_STATUSES and not resolution_note.strip():
                raise serializers.ValidationError(
                    {
                        "resolution_note": (
                            "A resolution note is required to mark a remediation "
                            f"as '{new_status}'."
                        )
                    }
                )

        if "resolution_note" in attrs:
            attrs["resolution_note"] = resolution_note.strip()
        return attrs


class VulnerabilityRecordSerializer(serializers.ModelSerializer):
    """Read-only vulnerability intelligence catalog entry."""

    class Meta:
        model = VulnerabilityRecord
        fields = [
            "id",
            "cve_id",
            "title",
            "description",
            "cvss_score",
            "cvss_version",
            "cwe_id",
            "epss_score",
            "kev_known_exploited",
            "kev_added_date",
            "remediation_guidance",
            "advisory_url",
            "feed_source",
            "feed_version",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class TenantSlaPolicySerializer(serializers.ModelSerializer):
    """Tenant-configurable SLA tiers in days."""

    class Meta:
        model = TenantSlaPolicy
        fields = [
            "id",
            "critical_days",
            "high_days",
            "medium_days",
            "low_days",
            "updated_by",
            "updated_at",
        ]
        read_only_fields = ["id", "updated_by", "updated_at"]

    def validate(self, attrs):
        for field in ("critical_days", "high_days", "medium_days", "low_days"):
            if field in attrs and attrs[field] < 1:
                raise serializers.ValidationError({field: "Must be at least 1 day."})
        return attrs


class RiskAssessmentSerializer(serializers.ModelSerializer):
    """Read-only explainable risk priority evaluation."""

    cve_id = serializers.CharField(source="vulnerability.cve_id", read_only=True, default=None)

    class Meta:
        model = RiskAssessment
        fields = [
            "id",
            "finding",
            "vulnerability",
            "cve_id",
            "priority",
            "score",
            "policy_version",
            "rationale",
            "recommended_due_date",
            "created_at",
        ]
        read_only_fields = fields


class RiskEvaluateSerializer(serializers.Serializer):
    finding = serializers.UUIDField()
    cve_id = serializers.CharField(max_length=32, required=False, allow_blank=True, default="")


