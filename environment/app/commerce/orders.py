from .entities import Customer, Order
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


def list_orders(session, tenant_id, offset=0, limit=50):
    query = session.query(Order).filter(Order.tenant_id == tenant_id)
    total = query.count()
    rows = query.order_by(Order.id).offset(offset).limit(min(limit, 100)).all()
    return {"items": [order_dict(row) for row in rows], "total": total, "offset": offset, "limit": limit}


def get_order(session, tenant_id, order_id):
    cache_key = order_id
    if cache_key in ORDER_CACHE:
        return ORDER_CACHE[cache_key]
    order = session.get(Order, order_id)
    result = order_dict(order) if order else None
    ORDER_CACHE[cache_key] = result
    return result


def create_order(session, tenant_id, customer_id, order_number, sku, quantity, amount_cents, created_at):
    customer = session.get(Customer, customer_id)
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
    session.commit()
    return order_dict(order)
