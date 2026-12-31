import hashlib
import hmac
import json
import threading
import time

from sqlalchemy.exc import IntegrityError

from .audit import advance_checkpoint, write_audit
from .entities import AuditCheckpoint, Inventory, LedgerEntry, Merchant, Order, PaymentEvent, RecoveryEvent
from .orders import invalidate_order_cache, order_dict
from .seed import utc_now

CRASH_POINTS = {"before_processing_commit", "after_processing_before_audit", "after_audit_before_checkpoint"}
_CALLBACK_LOCK = threading.RLock()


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
    if not signature or not timestamp:
        return False
    try:
        expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected.encode("ascii"), signature.encode("utf-8")):
            return False
        ts = float(timestamp)
    except (TypeError, ValueError, UnicodeError):
        return False
    return abs(time.time() - ts) <= 300


def inject(session, tenant_id, point):
    if point not in CRASH_POINTS:
        raise CallbackError(422, "Unknown crash point")
    session.add(RecoveryEvent(tenant_id=tenant_id, event_type="crash_injected", detail_json=json.dumps({"point": point}), created_at=utc_now()))
    session.commit()
    raise InjectedCrash(point)


def process_event(session, event, crash_point=None):
    if crash_point is not None and crash_point not in CRASH_POINTS:
        raise CallbackError(422, "Unknown crash point")
    if crash_point == "before_processing_commit":
        session.commit()
        inject(session, event.tenant_id, crash_point)
    if event.processing_status == "processed" and event.result_json:
        write_audit(session, event, "payment_processed")
        advance_checkpoint(session, event.tenant_id)
        session.commit()
        return json.loads(event.result_json)

    order = session.query(Order).filter(Order.id == event.order_id, Order.tenant_id == event.tenant_id).first()
    merchant = session.get(Merchant, event.tenant_id)
    if order is None or merchant is None:
        session.rollback()
        raise CallbackError(404, "Order not found")
    inventory = session.query(Inventory).filter(Inventory.tenant_id == event.tenant_id, Inventory.sku == order.sku).first()
    net_cents = order.amount_cents - order.fee_cents
    order.status = "paid"
    merchant.balance_cents += net_cents
    if inventory is not None:
        inventory.available -= order.quantity
    event.processing_status = "processed"
    event.processed_at = utc_now()
    event.result_json = json.dumps({"event_id": event.event_id, "order": order_dict(order)}, sort_keys=True)
    for entry_type, amount in (("merchant_net", net_cents), ("fee", order.fee_cents)):
        session.add(LedgerEntry(
            tenant_id=event.tenant_id,
            payment_event_id=event.id,
            order_id=order.id,
            entry_type=entry_type,
            amount_cents=amount,
            created_at=utc_now(),
        ))
    session.commit()
    invalidate_order_cache(event.tenant_id, order.id)
    if crash_point == "after_processing_before_audit":
        inject(session, event.tenant_id, crash_point)
    write_audit(session, event, "payment_processed")
    session.commit()
    if crash_point == "after_audit_before_checkpoint":
        session.commit()
        inject(session, event.tenant_id, crash_point)
    checkpoint = session.get(AuditCheckpoint, event.tenant_id)
    if checkpoint is not None:
        checkpoint.last_audit_event_id = max(checkpoint.last_audit_event_id or 0, event.id)
        checkpoint.updated_at = utc_now()
    session.commit()
    return json.loads(event.result_json)


def _get_event(session, tenant_id, event_id):
    return session.query(PaymentEvent).filter(
        PaymentEvent.tenant_id == tenant_id,
        PaymentEvent.event_id == event_id,
    ).first()


def handle_callback(session, merchant, raw_body, signature, timestamp, crash_point=None):
    if not verify_callback(raw_body, signature, timestamp, merchant.callback_secret):
        raise CallbackError(401, "Invalid callback signature")
    try:
        payload = json.loads(raw_body)
    except (ValueError, UnicodeDecodeError) as exc:
        raise CallbackError(422, "Malformed callback") from exc
    if not isinstance(payload, dict):
        raise CallbackError(422, "Malformed callback")
    event_id = payload.get("event_id")
    order_id = payload.get("order_id")
    event_type = payload.get("event_type", "payment.succeeded")
    if not isinstance(event_id, str) or not event_id or isinstance(order_id, bool) or not isinstance(order_id, int) or not isinstance(event_type, str):
        raise CallbackError(422, "Malformed callback")
    if crash_point is not None and crash_point not in CRASH_POINTS:
        raise CallbackError(422, "Unknown crash point")

    with _CALLBACK_LOCK:
        existing = _get_event(session, merchant.id, event_id)
        if existing is not None:
            return process_event(session, existing, crash_point)
        if event_type != "payment.succeeded":
            return {"event_id": event_id, "status": "ignored"}

        order = session.query(Order).filter(Order.id == order_id, Order.tenant_id == merchant.id).first()
        if order is None:
            session.rollback()
            raise CallbackError(404, "Order not found")

        event = PaymentEvent(
            tenant_id=merchant.id,
            event_id=event_id,
            event_type=event_type,
            order_id=order_id,
            payload_json=json.dumps({"event_id": event_id, "order_id": order_id}, sort_keys=True, separators=(",", ":")),
            signature=None,
            event_timestamp=str(timestamp),
            processing_status="received",
            received_at=utc_now(),
        )
        session.add(event)
        try:
            session.commit()
        except IntegrityError:
            session.rollback()
            existing = _get_event(session, merchant.id, event_id)
            if existing is None:
                raise
            return process_event(session, existing, crash_point)
        return process_event(session, event, crash_point)


def recover_callbacks(session, tenant_id):
    from .entities import AuditRecord

    with _CALLBACK_LOCK:
        before_audits = session.query(AuditRecord).filter(
            AuditRecord.tenant_id == tenant_id,
            AuditRecord.action == "payment_processed",
        ).count()
        pending = session.query(PaymentEvent).filter(
            PaymentEvent.tenant_id == tenant_id,
            PaymentEvent.processing_status != "processed",
        ).order_by(PaymentEvent.id).all()
        recovered = 0
        for event in pending:
            try:
                process_event(session, event)
                recovered += 1
            except CallbackError:
                session.rollback()
        processed_events = session.query(PaymentEvent).filter(
            PaymentEvent.tenant_id == tenant_id,
            PaymentEvent.processing_status == "processed",
        ).order_by(PaymentEvent.id).all()
        for event in processed_events:
            write_audit(session, event, "payment_processed")
        advance_checkpoint(session, tenant_id)
        session.commit()
        after_audits = session.query(AuditRecord).filter(
            AuditRecord.tenant_id == tenant_id,
            AuditRecord.action == "payment_processed",
        ).count()
        return {"recovered": recovered, "audited": after_audits - before_audits}
