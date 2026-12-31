from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from .entities import LedgerEntry, Merchant, Order, Refund
from .orders import invalidate_order_cache
from .seed import utc_now


class RefundError(ValueError):
    def __init__(self, status_code, detail):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def refund_dict(refund):
    return {
        "tenant_id": refund.tenant_id,
        "order_id": refund.order_id,
        "refund_reference": refund.refund_reference,
        "amount_cents": refund.amount_cents,
        "status": refund.status,
    }


def create_refund(session, tenant_id, order_id, reference, amount_cents):
    order = session.query(Order).filter(Order.id == order_id, Order.tenant_id == tenant_id).first()
    if order is None:
        session.rollback()
        raise RefundError(404, "Order not found")

    existing = session.query(Refund).filter(
        Refund.tenant_id == tenant_id,
        Refund.order_id == order_id,
        Refund.refund_reference == reference,
    ).first()
    if existing is not None:
        return refund_dict(existing)

    if order.status not in ("paid", "refunded"):
        session.rollback()
        raise RefundError(409, "Order cannot be refunded")

    already_refunded = session.query(func.coalesce(func.sum(Refund.amount_cents), 0)).filter(
        Refund.tenant_id == tenant_id,
        Refund.order_id == order_id,
    ).scalar()
    if amount_cents <= 0 or already_refunded + amount_cents > order.amount_cents:
        session.rollback()
        raise RefundError(409, "Refund exceeds refundable amount")

    merchant = session.get(Merchant, tenant_id)
    refund = Refund(
        tenant_id=tenant_id,
        order_id=order_id,
        refund_reference=reference,
        amount_cents=amount_cents,
        status="refunded",
        created_at=utc_now(),
    )
    session.add(refund)
    order.status = "refunded"
    merchant.balance_cents -= amount_cents
    session.add(LedgerEntry(
        tenant_id=tenant_id,
        payment_event_id=0,
        order_id=order.id,
        entry_type="refund",
        amount_cents=-amount_cents,
        created_at=utc_now(),
    ))
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        existing = session.query(Refund).filter(
            Refund.tenant_id == tenant_id,
            Refund.order_id == order_id,
            Refund.refund_reference == reference,
        ).first()
        if existing is None:
            raise
        return refund_dict(existing)
    invalidate_order_cache(tenant_id, order_id)
    return refund_dict(refund)
