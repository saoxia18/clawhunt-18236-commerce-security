from .entities import ComplianceRequest, Customer
from .seed import utc_now


def erase_customer(session, tenant_id, customer_id):
    customer = session.query(Customer).filter(Customer.id == customer_id, Customer.tenant_id == tenant_id).first()
    if customer is None:
        return None
    customer.email = f"anonymous-{customer_id}@example.invalid"
    customer.phone = "REDACTED"
    customer.address = "REDACTED"
    customer.anonymized = 1
    request = ComplianceRequest(
        tenant_id=tenant_id,
        customer_id=customer_id,
        request_type="erasure",
        status="completed",
        requested_at=utc_now(),
        completed_at=utc_now(),
    )
    session.add(request)
    session.commit()
    return {"customer_id": customer_id, "status": request.status, "anonymized": True}
