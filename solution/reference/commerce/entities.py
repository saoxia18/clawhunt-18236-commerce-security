from sqlalchemy import Column, Integer, String, UniqueConstraint

from .database import Base


class Merchant(Base):
    __tablename__ = "merchants"

    id = Column(String, primary_key=True)
    display_name = Column(String, nullable=False)
    callback_secret = Column(String, nullable=False)
    balance_cents = Column(Integer, nullable=False, default=0)
    permission_version = Column(Integer, nullable=False, default=1)
    created_at = Column(String, nullable=False)


class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True)
    tenant_id = Column(String, nullable=False, index=True)
    external_ref = Column(String, nullable=False, unique=True)
    email = Column(String, nullable=False)
    phone = Column(String, nullable=False)
    address = Column(String, nullable=False)
    anonymized = Column(Integer, nullable=False, default=0)


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True)
    tenant_id = Column(String, nullable=False, index=True)
    order_number = Column(String, nullable=False, unique=True)
    customer_id = Column(Integer, nullable=False, index=True)
    sku = Column(String, nullable=False)
    quantity = Column(Integer, nullable=False)
    amount_cents = Column(Integer, nullable=False)
    fee_cents = Column(Integer, nullable=False)
    status = Column(String, nullable=False, default="pending")
    created_at = Column(String, nullable=False)


class Inventory(Base):
    __tablename__ = "inventory"

    id = Column(Integer, primary_key=True)
    tenant_id = Column(String, nullable=False, index=True)
    sku = Column(String, nullable=False)
    available = Column(Integer, nullable=False)


class PaymentEvent(Base):
    __tablename__ = "payment_events"
    __table_args__ = (UniqueConstraint("tenant_id", "event_id", name="uq_payment_events_tenant_event"),)

    id = Column(Integer, primary_key=True)
    tenant_id = Column(String, nullable=False, index=True)
    event_id = Column(String, nullable=False)
    event_type = Column(String, nullable=False)
    order_id = Column(Integer, nullable=False, index=True)
    payload_json = Column(String, nullable=False)
    signature = Column(String, nullable=True)
    event_timestamp = Column(String, nullable=False)
    processing_status = Column(String, nullable=False, default="received")
    result_json = Column(String, nullable=True)
    received_at = Column(String, nullable=False)
    processed_at = Column(String, nullable=True)


class LedgerEntry(Base):
    __tablename__ = "ledger_entries"

    id = Column(Integer, primary_key=True)
    tenant_id = Column(String, nullable=False, index=True)
    payment_event_id = Column(Integer, nullable=False, index=True)
    order_id = Column(Integer, nullable=False, index=True)
    entry_type = Column(String, nullable=False)
    amount_cents = Column(Integer, nullable=False)
    created_at = Column(String, nullable=False)


class AuditRecord(Base):
    __tablename__ = "audit_records"
    __table_args__ = (UniqueConstraint("tenant_id", "event_id", "action", name="uq_audit_records_tenant_event_action"),)

    id = Column(Integer, primary_key=True)
    tenant_id = Column(String, nullable=False, index=True)
    event_id = Column(String, nullable=False, index=True)
    customer_id = Column(Integer, nullable=True, index=True)
    action = Column(String, nullable=False)
    payload_json = Column(String, nullable=False)
    previous_hash = Column(String, nullable=True)
    record_hash = Column(String, nullable=False)
    created_at = Column(String, nullable=False)


class ComplianceRequest(Base):
    __tablename__ = "compliance_requests"

    id = Column(Integer, primary_key=True)
    tenant_id = Column(String, nullable=False, index=True)
    customer_id = Column(Integer, nullable=False, index=True)
    request_type = Column(String, nullable=False)
    status = Column(String, nullable=False)
    requested_at = Column(String, nullable=False)
    completed_at = Column(String, nullable=True)


class Refund(Base):
    __tablename__ = "refunds"
    __table_args__ = (UniqueConstraint("tenant_id", "order_id", "refund_reference", name="uq_refunds_tenant_order_ref"),)

    id = Column(Integer, primary_key=True)
    tenant_id = Column(String, nullable=False, index=True)
    order_id = Column(Integer, nullable=False, index=True)
    refund_reference = Column(String, nullable=False)
    amount_cents = Column(Integer, nullable=False)
    status = Column(String, nullable=False)
    created_at = Column(String, nullable=False)


class RecoveryEvent(Base):
    __tablename__ = "recovery_events"

    id = Column(Integer, primary_key=True)
    tenant_id = Column(String, nullable=False, index=True)
    event_type = Column(String, nullable=False)
    detail_json = Column(String, nullable=False)
    created_at = Column(String, nullable=False)


class AuditCheckpoint(Base):
    __tablename__ = "audit_checkpoints"

    tenant_id = Column(String, primary_key=True)
    last_audit_event_id = Column(Integer, nullable=False, default=0)
    updated_at = Column(String, nullable=False)
