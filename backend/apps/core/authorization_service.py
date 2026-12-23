from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .audit import record_audit_event
from .models import AuthorizationEvent, AuthorizationRequest


@transaction.atomic
def transition_authorization(
    authorization: AuthorizationRequest,
    *,
    action: str,
    actor,
    reason: str = "",
) -> AuthorizationRequest:
    """Apply one allowed authorization transition and append its audit event."""
    authorization = AuthorizationRequest.objects.select_for_update().get(pk=authorization.pk)
    previous_status = authorization.status
    now = timezone.now()

    if action == "approve":
        if previous_status != AuthorizationRequest.Status.PENDING:
            raise ValidationError({"status": "Only pending requests can be approved."})
        if authorization.requested_by_id == actor.pk:
            raise ValidationError({"status": "A requester cannot approve their own request."})
        if authorization.valid_until <= now:
            raise ValidationError({"valid_until": "Expired requests cannot be approved."})
        new_status = AuthorizationRequest.Status.APPROVED
        authorization.reviewed_by = actor
        authorization.reviewed_at = now
        event_type = AuthorizationEvent.EventType.APPROVED
    elif action == "reject":
        if previous_status != AuthorizationRequest.Status.PENDING:
            raise ValidationError({"status": "Only pending requests can be rejected."})
        if not reason.strip():
            raise ValidationError({"reason": "A reason is required when rejecting a request."})
        new_status = AuthorizationRequest.Status.REJECTED
        authorization.reviewed_by = actor
        authorization.reviewed_at = now
        event_type = AuthorizationEvent.EventType.REJECTED
    elif action == "revoke":
        if previous_status != AuthorizationRequest.Status.APPROVED:
            raise ValidationError({"status": "Only approved requests can be revoked."})
        if not reason.strip():
            raise ValidationError({"reason": "A reason is required when revoking approval."})
        new_status = AuthorizationRequest.Status.REVOKED
        authorization.revoked_by = actor
        authorization.revoked_at = now
        event_type = AuthorizationEvent.EventType.REVOKED
    else:
        raise ValidationError({"action": "Unsupported authorization transition."})

    authorization.status = new_status
    authorization.save(
        update_fields=[
            "status",
            "reviewed_by",
            "reviewed_at",
            "revoked_by",
            "revoked_at",
            "updated_at",
        ]
    )
    AuthorizationEvent.objects.create(
        authorization=authorization,
        actor=actor,
        event_type=event_type,
        from_status=previous_status,
        to_status=new_status,
        reason=reason.strip(),
    )
    record_audit_event(
        tenant=authorization.tenant,
        actor=actor,
        action=f"authorization.{new_status}",
        object_type="authorization",
        object_id=authorization.pk,
        metadata={"from_status": previous_status, "to_status": new_status},
    )
    return authorization