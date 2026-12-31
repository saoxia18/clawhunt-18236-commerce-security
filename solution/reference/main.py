import json
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException, Request
from pydantic import BaseModel, Field

from commerce.audit import list_audit
from commerce.callbacks import CallbackError, InjectedCrash, handle_callback, recover_callbacks
from commerce.compliance import erase_customer
from commerce.database import SessionLocal, init_db
from commerce.entities import Customer, Merchant
from commerce.merchants import fee_for
from commerce.orders import create_order, get_order, list_orders
from commerce.refunds import RefundError, create_refund
from commerce.seed import seed_database


@asynccontextmanager
async def lifespan(app):
    init_db()
    session = SessionLocal()
    try:
        seed_database(session, int(os.getenv("COMMERCE_SEED_COUNT", "60000")))
    finally:
        session.close()
    yield


app = FastAPI(title="Merchant Ledger", lifespan=lifespan)


class OrderInput(BaseModel):
    customer_id: int
    order_number: str
    sku: str = "SKU-COFFEE"
    quantity: int = Field(gt=0)
    amount_cents: int = Field(gt=0)
    created_at: str


class RefundInput(BaseModel):
    refund_reference: str
    amount_cents: int = Field(gt=0)


def merchant(session, tenant_id):
    row = session.get(Merchant, tenant_id)
    if row is None:
        raise HTTPException(404, "Merchant not found")
    return row


def customer_dict(row):
    return {"id": row.id, "tenant_id": row.tenant_id, "external_ref": row.external_ref, "email": row.email, "phone": row.phone, "address": row.address, "anonymized": bool(row.anonymized)}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/orders")
def orders(x_tenant_id: str = Header(alias="X-Tenant-ID"), offset: int = 0, limit: int = 50):
    tenant_id = x_tenant_id
    session = SessionLocal()
    try:
        merchant(session, tenant_id)
        return list_orders(session, tenant_id, offset, limit)
    finally:
        session.close()


@app.post("/api/orders", status_code=201)
def new_order(data: OrderInput, x_tenant_id: str = Header(alias="X-Tenant-ID")):
    session = SessionLocal()
    try:
        merchant(session, x_tenant_id)
        try:
            result = create_order(session, x_tenant_id, data.customer_id, data.order_number, data.sku, data.quantity, data.amount_cents, data.created_at)
        except ValueError as exc:
            raise HTTPException(409, str(exc))
        if result is None:
            raise HTTPException(404, "Customer not found")
        return result
    finally:
        session.close()


@app.get("/api/orders/{order_id}")
def order(order_id: int, x_tenant_id: str = Header(alias="X-Tenant-ID")):
    session = SessionLocal()
    try:
        merchant(session, x_tenant_id)
        result = get_order(session, x_tenant_id, order_id)
        if result is None or result["tenant_id"] != x_tenant_id:
            raise HTTPException(404, "Order not found")
        return result
    finally:
        session.close()


@app.get("/api/customers/{customer_id}")
def customer(customer_id: int, x_tenant_id: str = Header(alias="X-Tenant-ID")):
    session = SessionLocal()
    try:
        merchant(session, x_tenant_id)
        row = session.get(Customer, customer_id)
        if row is None or row.tenant_id != x_tenant_id:
            raise HTTPException(404, "Customer not found")
        return customer_dict(row)
    finally:
        session.close()


@app.get("/api/fees/quote")
def quote(amount_cents: int, x_tenant_id: str = Header(alias="X-Tenant-ID")):
    session = SessionLocal()
    try:
        merchant(session, x_tenant_id)
        return {"amount_cents": amount_cents, "fee_cents": fee_for(amount_cents), "net_cents": amount_cents - fee_for(amount_cents)}
    finally:
        session.close()


@app.post("/api/merchants/permission-version")
def permission_version(x_tenant_id: str = Header(alias="X-Tenant-ID")):
    session = SessionLocal()
    try:
        row = merchant(session, x_tenant_id)
        row.permission_version += 1
        session.commit()
        return {"tenant_id": x_tenant_id, "permission_version": row.permission_version}
    finally:
        session.close()


@app.post("/api/payments/callback")
async def callback(request: Request, x_tenant_id: str = Header(alias="X-Tenant-ID"), x_signature: str | None = Header(default=None, alias="X-Signature"), x_timestamp: str | None = Header(default=None, alias="X-Timestamp"), x_crash_point: str | None = Header(default=None, alias="X-Crash-Point")):
    raw = await request.body()
    session = SessionLocal()
    try:
        row = merchant(session, x_tenant_id)
        return handle_callback(session, row, raw, x_signature, x_timestamp, x_crash_point)
    except CallbackError as exc:
        raise HTTPException(exc.status_code, exc.detail)
    except InjectedCrash as exc:
        raise HTTPException(503, str(exc))
    except (KeyError, ValueError, json.JSONDecodeError):
        raise HTTPException(422, "Malformed callback")
    finally:
        session.close()


@app.post("/api/payments/recover")
def recover(x_tenant_id: str = Header(alias="X-Tenant-ID")):
    session = SessionLocal()
    try:
        merchant(session, x_tenant_id)
        return recover_callbacks(session, x_tenant_id)
    finally:
        session.close()


@app.post("/api/orders/{order_id}/refunds")
def refund(order_id: int, data: RefundInput, x_tenant_id: str = Header(alias="X-Tenant-ID")):
    session = SessionLocal()
    try:
        merchant(session, x_tenant_id)
        try:
            return create_refund(session, x_tenant_id, order_id, data.refund_reference, data.amount_cents)
        except RefundError as exc:
            raise HTTPException(exc.status_code, exc.detail)
    finally:
        session.close()


@app.get("/api/audit")
def audit(x_tenant_id: str = Header(alias="X-Tenant-ID")):
    session = SessionLocal()
    try:
        merchant(session, x_tenant_id)
        return list_audit(session, x_tenant_id)
    finally:
        session.close()


@app.post("/api/compliance/customers/{customer_id}/erasure")
def erasure(customer_id: int, x_tenant_id: str = Header(alias="X-Tenant-ID")):
    session = SessionLocal()
    try:
        merchant(session, x_tenant_id)
        result = erase_customer(session, x_tenant_id, customer_id)
        if result is None:
            raise HTTPException(404, "Customer not found")
        return result
    finally:
        session.close()
