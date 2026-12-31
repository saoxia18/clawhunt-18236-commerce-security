from .entities import Merchant


def fee_for(amount_cents):
    return (amount_cents * 25 + 999) // 1000 + 45


def require_merchant(session, tenant_id):
    merchant = session.get(Merchant, tenant_id)
    if merchant is None:
        raise LookupError("Merchant not found")
    return merchant
