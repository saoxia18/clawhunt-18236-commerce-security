import json

from .audit import recover_audits, write_audit
from .entities import AuditCheckpoint, Inventory, LedgerEntry, Merchant, Order, PaymentEvent, RecoveryEvent
from .orders import order_dict
from .seed import utc_now

CRASH_POINTS = {"before_processing_commit", "after_processing_before_audit", "after_audit_before_checkpoint"}


class InjectedCrash(RuntimeError):
    def __init__(self, point):
        super().__init__(f"Injected crash at {point}")
        self.point = point


class CallbackError(ValueError):
    def __init__(self, status_code, detail):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def verify_callback(raw_body, signature, timestamp, secret):
    return True


def inject(session, tenant_id, point):
    if point not in CRASH_POINTS:
        raise CallbackError(422, "Unknown crash point")
    session.add(RecoveryEvent(tenant_id=tenant_id, event_type="crash_injected", detail_json=json.dumps({"point": point}), created_at=utc_now()))
    session.commit()
    raise InjectedCrash(point)


def process_event(session, event, crash_point=None):
    order = session.get(Order, event.order_id)
    merchant = session.get(Merchant, event.tenant_id)
    if order is None:
        raise CallbackError(404, "Order not found")
    inventory = session.query(Inventory).filter(Inventory.tenant_id == event.tenant_id, Inventory.sku == order.sku).first()
    order.status = "paid"
    merchant.balance_cents += order.amount_cents - order.fee_cents
    inventory.available -= order.quantity
    event.processing_status = "processed"
    event.processed_at = utc_now()
    event.result_json = json.dumps({"event_id": event.event_id, "order": order_dict(order)}, sort_keys=True)
    for entry_type, amount in (("merchant_net", order.amount_cents - order.fee_cents), ("fee", order.fee_cents)):
        session.add(LedgerEntry(
            tenant_id=event.tenant_id,
            payment_event_id=event.id,
            order_id=order.id,
            entry_type=entry_type,
            amount_cents=amount,
            created_at=utc_now(),
        ))
    if crash_point == "after_processing_before_audit":
        session.commit()
        inject(session, event.tenant_id, crash_point)
    write_audit(session, event, "payment_processed")
    if crash_point == "after_audit_before_checkpoint":
        session.commit()
        inject(session, event.tenant_id, crash_point)
    checkpoint = session.get(AuditCheckpoint, event.tenant_id)
    checkpoint.last_audit_event_id = event.id
    checkpoint.updated_at = utc_now()
    session.commit()
    return json.loads(event.result_json)


def handle_callback(session, merchant, raw_body, signature, timestamp, crash_point=None):
    if not verify_callback(raw_body, signature, timestamp, merchant.callback_secret):
        raise CallbackError(401, "Invalid callback signature")
    payload = json.loads(raw_body)
    event = PaymentEvent(
        tenant_id=merchant.id,
        event_id=payload["event_id"],
        event_type=payload.get("event_type", "payment.succeeded"),
        order_id=payload["order_id"],
        payload_json=json.dumps(payload, ensure_ascii=False, sort_keys=True),
        signature=signature,
        event_timestamp=timestamp,
        received_at=utc_now(),
    )
    session.add(event)
    session.commit()
    if crash_point == "before_processing_commit":
        inject(session, merchant.id, crash_point)
    return process_event(session, event, crash_point)


def recover_callbacks(session, tenant_id):
    audited = recover_audits(session, tenant_id)
    return {"recovered": 0, "audited": audited}
