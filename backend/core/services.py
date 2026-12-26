from .models import AuditEvent, Notification


def audit(actor, action, target, **meta):
    AuditEvent.objects.create(actor=actor, action=action, target=str(target), meta=meta)


def notify(recipient, kind, text, link, actor=None):
    if recipient is None or recipient.deleted_at or recipient == actor:
        return
    if actor and recipient.has_block_with(actor):
        return
    Notification.objects.create(recipient=recipient, actor=actor, kind=kind, text=text[:300], link=link)
