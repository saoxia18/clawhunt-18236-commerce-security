from .entities import AuditRecord, ComplianceRequest, Customer
from .seed import utc_now


def erase_customer(session, tenant_id, customer_id):
    customer = session.get(Customer, customer_id)
    if customer is None:
        return None
    request = ComplianceRequest(
        tenant_id=tenant_id,
        customer_id=customer_id,
        request_type="erasure",
        status="processing",
        requested_at=utc_now(),
    )
    session.add(request)
    session.query(AuditRecord).filter(AuditRecord.customer_id == customer_id).delete()
    session.delete(customer)
    request.status = "completed"
    request.completed_at = utc_now()
    session.commit()
    return {"customer_id": customer_id, "status": request.status, "anonymized": True}
