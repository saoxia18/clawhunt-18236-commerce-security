from .entities import LedgerEntry, Order, Refund
from .seed import utc_now


def create_refund(session, tenant_id, order_id, reference, amount_cents):
    order = session.get(Order, order_id)
    if order is None or order.status != "paid":
        return None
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
    session.add(LedgerEntry(
        tenant_id=tenant_id,
        payment_event_id=0,
        order_id=order.id,
        entry_type="refund",
        amount_cents=-amount_cents,
        created_at=utc_now(),
    ))
    session.commit()
    return {
        "tenant_id": refund.tenant_id,
        "order_id": refund.order_id,
        "refund_reference": refund.refund_reference,
        "amount_cents": refund.amount_cents,
        "status": refund.status,
    }
