from uuid import uuid4

from .entities import AuditCheckpoint, AuditRecord, Order, PaymentEvent
from .seed import utc_now


def write_audit(session, event, action):
    previous = session.query(AuditRecord).filter(AuditRecord.tenant_id == event.tenant_id).order_by(AuditRecord.id.desc()).first()
    order = session.get(Order, event.order_id)
    record = AuditRecord(
        tenant_id=event.tenant_id,
        event_id=event.event_id,
        customer_id=order.customer_id,
        action=action,
        payload_json=event.payload_json,
        previous_hash=previous.record_hash if previous else None,
        record_hash=uuid4().hex,
        created_at=utc_now(),
    )
    session.add(record)
    return record


def list_audit(session, tenant_id):
    rows = session.query(AuditRecord).filter(AuditRecord.tenant_id == tenant_id).order_by(AuditRecord.id).all()
    return {"items": [{"event_id": row.event_id, "action": row.action, "payload": row.payload_json, "previous_hash": row.previous_hash, "record_hash": row.record_hash} for row in rows]}


def recover_audits(session, tenant_id):
    events = session.query(PaymentEvent).filter(PaymentEvent.tenant_id == tenant_id, PaymentEvent.processing_status == "processed").all()
    checkpoint = session.get(AuditCheckpoint, tenant_id)
    for event in events:
        event_id = event.id
        if event_id > checkpoint.last_audit_event_id:
            checkpoint.last_audit_event_id = event_id
    checkpoint.updated_at = utc_now()
    session.commit()
    return len(events)
