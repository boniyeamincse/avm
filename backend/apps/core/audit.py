from .models import AuditEvent


def record_audit_event(
    *,
    tenant,
    actor,
    action: str,
    object_type: str,
    object_id,
    metadata: dict | None = None,
) -> AuditEvent:
    """Append a successful API action without storing request secrets or evidence."""
    return AuditEvent.objects.create(
        tenant=tenant,
        actor=actor,
        action=action,
        object_type=object_type,
        object_id=str(object_id),
        metadata=metadata or {},
    )