import hashlib
import json

from .entities import AuditCheckpoint, AuditRecord, Order, PaymentEvent
from .seed import utc_now


def canonical_json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def compute_record_hash(tenant_id, event_id, action, payload_json, previous_hash):
    raw = f"{tenant_id}\n{event_id}\n{action}\n{payload_json}\n{previous_hash or ''}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def write_audit(session, event, action):
    existing = session.query(AuditRecord).filter(
        AuditRecord.tenant_id == event.tenant_id,
        AuditRecord.event_id == event.event_id,
        AuditRecord.action == action,
    ).first()
    if existing is not None:
        return existing, False
    previous = session.query(AuditRecord).filter(
        AuditRecord.tenant_id == event.tenant_id
    ).order_by(AuditRecord.id.desc()).first()
    previous_hash = previous.record_hash if previous else None
    payload_json = canonical_json({"event_id": event.event_id, "order_id": event.order_id})
    order = session.get(Order, event.order_id)
    record = AuditRecord(
        tenant_id=event.tenant_id,
        event_id=event.event_id,
        customer_id=order.customer_id if order else None,
        action=action,
        payload_json=payload_json,
        previous_hash=previous_hash,
        record_hash=compute_record_hash(event.tenant_id, event.event_id, action, payload_json, previous_hash),
        created_at=utc_now(),
    )
    session.add(record)
    session.flush()
    return record, True


def list_audit(session, tenant_id):
    rows = session.query(AuditRecord).filter(AuditRecord.tenant_id == tenant_id).order_by(AuditRecord.id).all()
    return {"items": [{"event_id": row.event_id, "action": row.action, "payload": row.payload_json, "previous_hash": row.previous_hash, "record_hash": row.record_hash} for row in rows]}


def advance_checkpoint(session, tenant_id):
    checkpoint = session.get(AuditCheckpoint, tenant_id)
    max_event_id = session.query(PaymentEvent).filter(
        PaymentEvent.tenant_id == tenant_id,
        PaymentEvent.processing_status == "processed",
    ).with_entities(PaymentEvent.id).order_by(PaymentEvent.id.desc()).first()
    if checkpoint is not None and max_event_id is not None:
        checkpoint.last_audit_event_id = max(checkpoint.last_audit_event_id or 0, max_event_id[0])
        checkpoint.updated_at = utc_now()


def recover_audits(session, tenant_id):
    events = session.query(PaymentEvent).filter(
        PaymentEvent.tenant_id == tenant_id,
        PaymentEvent.processing_status == "processed",
    ).order_by(PaymentEvent.id).all()
    audited = 0
    for event in events:
        _, created = write_audit(session, event, "payment_processed")
        if created:
            audited += 1
    advance_checkpoint(session, tenant_id)
    session.commit()
    return audited
