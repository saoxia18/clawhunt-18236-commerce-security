from sqlalchemy.exc import IntegrityError

from .entities import Customer, Merchant, Order
from .merchants import fee_for

ORDER_CACHE = {}


def order_dict(order):
    return {
        "id": order.id,
        "tenant_id": order.tenant_id,
        "order_number": order.order_number,
        "customer_id": order.customer_id,
        "sku": order.sku,
        "quantity": order.quantity,
        "amount_cents": order.amount_cents,
        "fee_cents": order.fee_cents,
        "net_cents": order.amount_cents - order.fee_cents,
        "status": order.status,
        "created_at": order.created_at,
    }


def invalidate_order_cache(tenant_id, order_id=None):
    for key in list(ORDER_CACHE):
        if key[0] == tenant_id and (order_id is None or key[2] == order_id):
            ORDER_CACHE.pop(key, None)


def list_orders(session, tenant_id, offset=0, limit=50):
    offset = max(0, offset)
    limit = max(1, min(limit, 100))
    query = session.query(Order).filter(Order.tenant_id == tenant_id)
    total = query.count()
    rows = query.order_by(Order.id).offset(offset).limit(limit).all()
    return {"items": [order_dict(row) for row in rows], "total": total, "offset": offset, "limit": limit}


def get_order(session, tenant_id, order_id):
    merchant = session.get(Merchant, tenant_id)
    permission_version = merchant.permission_version if merchant else 0
    cache_key = (tenant_id, permission_version, order_id)
    if cache_key in ORDER_CACHE:
        return ORDER_CACHE[cache_key]
    order = session.query(Order).filter(Order.id == order_id, Order.tenant_id == tenant_id).first()
    result = order_dict(order) if order else None
    if result is not None:
        ORDER_CACHE[cache_key] = result
    return result


def create_order(session, tenant_id, customer_id, order_number, sku, quantity, amount_cents, created_at):
    customer = session.query(Customer).filter(Customer.id == customer_id, Customer.tenant_id == tenant_id).first()
    if customer is None:
        return None
    order = Order(
        tenant_id=tenant_id,
        order_number=order_number,
        customer_id=customer_id,
        sku=sku,
        quantity=quantity,
        amount_cents=amount_cents,
        fee_cents=fee_for(amount_cents),
        created_at=created_at,
    )
    session.add(order)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise ValueError("Order already exists") from exc
    invalidate_order_cache(tenant_id, order.id)
    return order_dict(order)
