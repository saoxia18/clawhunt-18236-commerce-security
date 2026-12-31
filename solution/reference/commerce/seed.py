from datetime import datetime, timezone

from .entities import AuditCheckpoint, Customer, Inventory, Merchant, Order
from .merchants import fee_for

TENANTS = [
    ("tenant-alpha", "Alpha Local", "local-secret-alpha"),
    ("tenant-beta", "Beta Local", "local-secret-beta"),
    ("tenant-gamma", "Gamma Local", "local-secret-gamma"),
    ("tenant-delta", "Delta Local", "local-secret-delta"),
]


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def seed_database(session, count=60000):
    if session.query(Merchant).count():
        return session.query(Order).count()
    now = utc_now()
    for tenant_id, display_name, secret in TENANTS:
        session.add(Merchant(id=tenant_id, display_name=display_name, callback_secret=secret, created_at=now))
        session.add(Inventory(tenant_id=tenant_id, sku="SKU-COFFEE", available=1000000))
        session.add(AuditCheckpoint(tenant_id=tenant_id, updated_at=now))
    session.commit()
    for start in range(1, count + 1, 2000):
        stop = min(start + 2000, count + 1)
        customers = []
        orders = []
        for number in range(start, stop):
            tenant_id = TENANTS[(number - 1) % len(TENANTS)][0]
            amount = 5000 + (number % 300) * 41
            customers.append({
                "id": number,
                "tenant_id": tenant_id,
                "external_ref": f"CUSTOMER-{number:07d}",
                "email": f"customer{number}@example.test",
                "phone": f"+1-202-555-{number % 10000:04d}",
                "address": f"{number} Example Avenue",
                "anonymized": 0,
            })
            orders.append({
                "id": number,
                "tenant_id": tenant_id,
                "order_number": f"WEB-{number:07d}",
                "customer_id": number,
                "sku": "SKU-COFFEE",
                "quantity": 1 + (number % 3),
                "amount_cents": amount,
                "fee_cents": fee_for(amount),
                "status": "pending",
                "created_at": now,
            })
        session.bulk_insert_mappings(Customer, customers)
        session.bulk_insert_mappings(Order, orders)
        session.commit()
    return count
