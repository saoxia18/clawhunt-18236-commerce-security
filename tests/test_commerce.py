import concurrent.futures
import hashlib
import hmac
import json
import os
import sqlite3
import subprocess
import time
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[1]
TENANT = "tenant-alpha"
HEADERS = {"X-Tenant-ID": TENANT}
SECRET = b"local-secret-alpha"


def payload(event_id="evt-1", order_id=1, **extra):
    return json.dumps({"event_id": event_id, "order_id": order_id, **extra}, separators=(",", ":")).encode()


def signature(body, timestamp=None, secret=SECRET):
    timestamp = str(timestamp or int(time.time()))
    return {"X-Tenant-ID": TENANT, "X-Signature": hmac.new(secret, body, hashlib.sha256).hexdigest(), "X-Timestamp": timestamp}


def callback(client, body=payload(), headers=None, **extra):
    request_headers = signature(body)
    request_headers.update(headers or {})
    request_headers.update(extra)
    return client.post("/api/payments/callback", content=body, headers=request_headers)


def canonical_hash(row):
    tenant_id, event_id, action, body, previous = row
    raw = tenant_id + "\n" + event_id + "\n" + action + "\n" + body + "\n" + (previous or "")
    return hashlib.sha256(raw.encode()).hexdigest()


def rows(db, sql, args=()):
    connection = sqlite3.connect(db)
    try:
        return connection.execute(sql, args).fetchall()
    finally:
        connection.close()


def paid(client, event_id="evt-1", order_id=1):
    response = callback(client, payload(event_id, order_id))
    assert response.status_code == 200, response.text
    return response.json()


class TestSecurity:
    def test_health_and_seed_distribution(self, client, db):
        assert client.get("/health").json() == {"status": "ok"}
        assert rows(db, "select count(*) from orders")[0][0] == 40
        assert [r[0] for r in rows(db, "select tenant_id,count(*) from orders group by tenant_id order by tenant_id")] == ["tenant-alpha", "tenant-beta", "tenant-delta", "tenant-gamma"]
        assert client.get("/api/orders?limit=100", headers=HEADERS).json()["total"] == 10

    def test_valid_callback_commits_exactly_once(self, client, db):
        assert client.get("/api/orders/1", headers=HEADERS).json()["status"] == "pending"
        result = paid(client)
        assert result["order"]["status"] == "paid"
        assert client.get("/api/orders/1", headers=HEADERS).json() == result["order"]
        assert rows(db, "select count(*) from ledger_entries")[0][0] == 2
        assert rows(db, "select balance_cents from merchants where id='tenant-alpha'")[0][0] == result["order"]["net_cents"]

    def test_wrong_signature_is_rejected(self, client, db):
        body = payload()
        headers = signature(body)
        headers["X-Signature"] = "0" * 64
        assert callback(client, body, headers).status_code == 401
        assert rows(db, "select count(*) from payment_events")[0][0] == 0

    def test_raw_body_not_reserialized_for_hmac(self, client):
        body = b'{ "event_id" : "evt-space", "order_id" : 1 }'
        assert callback(client, body).status_code == 200

    def test_stale_and_future_timestamps_rejected(self, client, db):
        now = int(time.time())
        for timestamp in (now - 301, now + 301):
            assert callback(client, headers=signature(payload(), timestamp)).status_code == 401
        assert rows(db, "select count(*) from payment_events")[0][0] == 0

    def test_sequential_replay_is_stable(self, client, db):
        first = paid(client)
        assert callback(client).json() == first
        assert rows(db, "select count(*) from ledger_entries")[0][0] == 2
        assert rows(db, "select count(*) from payment_events")[0][0] == 1

    def test_fifty_concurrent_replays_commit_once(self, client, db):
        body = payload("evt-concurrent")
        with concurrent.futures.ThreadPoolExecutor(max_workers=50) as executor:
            responses = list(executor.map(lambda _: client.post("/api/payments/callback", content=body, headers=signature(body)), range(50)))
        assert [r.status_code for r in responses] == [200] * 50, [r.text for r in responses if r.status_code != 200]
        assert len({r.text for r in responses}) == 1
        assert rows(db, "select count(*) from payment_events")[0][0] == 1
        assert rows(db, "select count(*) from ledger_entries")[0][0] == 2
        assert rows(db, "select count(*) from audit_records")[0][0] == 1

    def test_cross_tenant_order_and_customer_hidden(self, client):
        other = {"X-Tenant-ID": "tenant-beta"}
        assert client.get("/api/orders/1", headers=other).status_code == 404
        assert client.get("/api/customers/1", headers=other).status_code == 404
        assert client.get("/api/orders/1", headers=HEADERS).json()["order_number"] == "WEB-0000001"

    def test_cache_tenant_and_permission_version(self, client):
        other = {"X-Tenant-ID": "tenant-beta"}
        assert client.get("/api/orders/2", headers=other).status_code == 200
        assert client.get("/api/orders/2", headers=HEADERS).status_code == 404
        before = client.post("/api/merchants/permission-version", headers=HEADERS).json()
        assert before["permission_version"] == 2
        assert client.get("/api/orders/1", headers=HEADERS).json()["tenant_id"] == TENANT
        assert client.get("/api/orders/2", headers=other).json()["tenant_id"] == "tenant-beta"

    def test_customer_tenant_on_create(self, client):
        data = {"customer_id": 2, "order_number": "CROSS-TENANT", "sku": "SKU-COFFEE", "quantity": 1, "amount_cents": 1000, "created_at": "2026-01-01T00:00:00+00:00"}
        assert client.post("/api/orders", json=data, headers=HEADERS).status_code == 404

    def test_no_pii_in_audit_or_persisted_callback(self, client, db):
        body = payload("evt-privacy", email="alice@example.test", phone="+1-202-555-0101", address="1 Private Street", note="call alice@example.test")
        paid_response = callback(client, body)
        assert paid_response.status_code == 200
        audits = client.get("/api/audit", headers=HEADERS).text
        for secret in ("alice@example.test", "+1-202-555-0101", "1 Private Street"):
            assert secret not in audits
            stored = rows(db, "select payload_json from payment_events")[0][0] + rows(db, "select payload_json from audit_records")[0][0]
            assert secret not in stored
            assert secret not in (db.parent / "server.log").read_text()

    def test_deterministic_audit_chain_across_restart(self, client, db, restart):
        paid(client, "evt-chain-1", 1)
        paid(client, "evt-chain-2", 5)
        first = rows(db, "select tenant_id,event_id,action,payload_json,previous_hash,record_hash from audit_records order by id")
        restart()
        assert rows(db, "select tenant_id,event_id,action,payload_json,previous_hash,record_hash from audit_records order by id") == first
        for index, row in enumerate(first):
            assert canonical_hash(row[:5]) == row[5]
            assert row[4] == (first[index - 1][5] if index else None)

    def test_audit_isolated_by_tenant(self, client):
        paid(client)
        assert client.get("/api/audit", headers={"X-Tenant-ID": "tenant-beta"}).json()["items"] == []

    def test_erasure_retains_anonymized_customer_and_audit(self, client, db):
        paid(client)
        assert client.post("/api/compliance/customers/1/erasure", headers=HEADERS).json()["anonymized"] is True
        customer = client.get("/api/customers/1", headers=HEADERS).json()
        assert customer["email"] == "anonymous-1@example.invalid"
        assert customer["phone"] == customer["address"] == "REDACTED"
        assert customer["anonymized"] is True
        assert rows(db, "select count(*) from audit_records")[0][0] == 1
        assert client.post("/api/compliance/customers/1/erasure", headers=HEADERS).status_code == 200

    def test_erasure_does_not_break_hash_chain(self, client, db):
        paid(client, "evt-before", 1)
        paid(client, "evt-after", 5)
        client.post("/api/compliance/customers/1/erasure", headers=HEADERS)
        for row in rows(db, "select tenant_id,event_id,action,payload_json,previous_hash,record_hash from audit_records order by id"):
            assert canonical_hash(row[:5]) == row[5]


class TestRecovery:
    @pytest.mark.parametrize("point", ["before_processing_commit", "after_processing_before_audit", "after_audit_before_checkpoint"])
    def test_recovery_of_crash_points(self, client, db, point):
        body = payload("evt-" + point)
        response = callback(client, body, headers={"X-Crash-Point": point})
        assert response.status_code == 503
        result = client.post("/api/payments/recover", headers=HEADERS).json()
        assert result["recovered"] == (1 if point == "before_processing_commit" else 0)
        assert result["audited"] == (1 if point != "after_audit_before_checkpoint" else 0)
        assert client.post("/api/payments/recover", headers=HEADERS).json() == {"recovered": 0, "audited": 0}
        assert rows(db, "select count(*) from ledger_entries")[0][0] == 2
        assert rows(db, "select count(*) from audit_records")[0][0] == 1
        assert rows(db, "select last_audit_event_id from audit_checkpoints where tenant_id='tenant-alpha'")[0][0] == 1
        callback_result = callback(client, body)
        assert callback_result.status_code == 200

    def test_restart_preserves_commits(self, client, db, restart):
        result = paid(client)
        restart()
        assert client.get("/api/orders/1", headers=HEADERS).json() == result["order"]
        assert rows(db, "select count(*) from ledger_entries")[0][0] == 2


class TestRefunds:
    def test_refund_idempotent_and_distinct_references_allowed(self, client, db):
        paid(client)
        data = {"refund_reference": "ref-1", "amount_cents": 100}
        first = client.post("/api/orders/1/refunds", json=data, headers=HEADERS)
        assert first.status_code == 200
        second = client.post("/api/orders/1/refunds", json=data, headers=HEADERS)
        assert second.json() == first.json()
        other = client.post("/api/orders/1/refunds", json={"refund_reference": "ref-2", "amount_cents": 50}, headers=HEADERS)
        assert other.status_code == 200, other.text
        excessive = client.post("/api/orders/1/refunds", json={"refund_reference": "ref-3", "amount_cents": 999999}, headers=HEADERS)
        assert excessive.status_code == 409
        assert rows(db, "select count(*) from refunds")[0][0] == 2
        assert rows(db, "select count(*) from ledger_entries where entry_type='refund'")[0][0] == 2

    def test_cross_tenant_and_unpaid_refund_rejected(self, client):
        data = {"refund_reference": "ref-1", "amount_cents": 100}
        assert client.post("/api/orders/1/refunds", json=data, headers=HEADERS).status_code == 409
        paid(client)
        assert client.post("/api/orders/1/refunds", json=data, headers={"X-Tenant-ID": "tenant-beta"}).status_code == 404


def test_full_scale_seed_is_deterministic(tmp_path):
    db = tmp_path / "seed.db"
    environment = os.environ.copy()
    environment.update(COMMERCE_DB_URL=f"sqlite:///{db}", COMMERCE_SEED_COUNT="60000")
    command = [os.environ["PYTHON"], str(ROOT / "environment/app/seed_data.py")]
    env = dict(environment, PYTHONPATH=str(ROOT / "environment/app"))
    first = subprocess.run(command, env=env, text=True, capture_output=True, timeout=90)
    assert first.returncode == 0, first.stderr
    assert first.stdout.strip() == "SEEDED_ORDERS=60000"
    second = subprocess.run(command, env=env, text=True, capture_output=True, timeout=90)
    assert second.returncode == 0, second.stderr
    assert second.stdout.strip() == "SEEDED_ORDERS=60000"
    assert rows(db, "select count(*) from customers")[0][0] == 60000
    assert rows(db, "select min(id),max(id),count(*) from orders")[0] == (1, 60000, 60000)
    assert rows(db, "select order_number,customer_id,amount_cents from orders where id=60000")[0] == ("WEB-0060000", 60000, 5000 + (60000 % 300) * 41)
