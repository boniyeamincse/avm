from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import Asset, TenantMembership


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