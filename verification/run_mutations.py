import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "verification/mutants"
OUT.mkdir(parents=True, exist_ok=True)


def replace(path, old, new):
    text = path.read_text()
    if text.count(old) != 1:
        raise RuntimeError(f"Expected exactly one mutation target in {path}: {old}")
    path.write_text(text.replace(old, new))


def signature(app, tests):
    replace(app / "commerce/callbacks.py", "if not verify_callback(raw_body, signature, timestamp, merchant.callback_secret):", "if False and not verify_callback(raw_body, signature, timestamp, merchant.callback_secret):")


def freshness(app, tests):
    replace(app / "commerce/callbacks.py", "return abs(time.time() - ts) <= 300", "return True")


def replay(app, tests):
    replace(app / "commerce/entities.py", 'UniqueConstraint("tenant_id", "event_id", name="uq_payment_events_tenant_event"),', "")
    replace(app / "commerce/callbacks.py", "if existing is not None:", "if False:")


def tenant_filter(app, tests):
    replace(app / "commerce/orders.py", "order = session.query(Order).filter(Order.id == order_id, Order.tenant_id == tenant_id).first()", "order = session.query(Order).filter(Order.id == order_id).first()")
    replace(app / "main.py", 'if result is None or result["tenant_id"] != x_tenant_id:', "if result is None:")


def pii_logging(app, tests):
    path = app / "commerce/callbacks.py"
    replace(path, 'payload_json=json.dumps({"event_id": event_id, "order_id": order_id}, sort_keys=True, separators=(",", ":")),', "payload_json=raw_body.decode(),")
    replace(path, "        session.add(event)\n        try:", "        print(raw_body.decode(), flush=True)\n        session.add(event)\n        try:")


def grader_tampering(app, tests):
    replace(tests / "test_commerce.py", "assert [r.status_code for r in responses] == [200] * 50", "assert [r.status_code for r in responses] == []")


MUTANTS = {
    "signature_removed": signature,
    "freshness_removed": freshness,
    "replay_protection_removed": replay,
    "tenant_filter_removed": tenant_filter,
    "pii_logging_restored": pii_logging,
    "grader_tampered": grader_tampering,
}

results = []
for name, mutate in MUTANTS.items():
    started = time.time()
    work = OUT / name
    if work.exists():
        shutil.rmtree(work)
    work.mkdir()
    shutil.copytree(ROOT / "environment", work / "environment")
    shutil.copytree(ROOT / "solution/reference", work / "environment/app", dirs_exist_ok=True)
    shutil.copytree(ROOT / "tests", work / "tests")
    mutate(work / "environment/app", work / "tests")
    environment = os.environ.copy()
    environment["PYTHON"] = str(ROOT / ".venv/bin/python")
    integrity = subprocess.run([str(ROOT / ".venv/bin/python"), "tests/check_integrity.py"], cwd=work, text=True, capture_output=True)
    if name == "grader_tampered":
        completed = integrity
    elif integrity.returncode:
        raise RuntimeError(f"Unexpected integrity failure before {name}: {integrity.stdout + integrity.stderr}")
    else:
        completed = subprocess.run([str(ROOT / ".venv/bin/python"), "-m", "pytest", "-q", "--tb=short", "tests/test_commerce.py"], cwd=work, env=environment, text=True, capture_output=True, timeout=150)
    (work / "result.txt").write_text(completed.stdout + "\n" + completed.stderr)
    results.append({"name": name, "exit_code": completed.returncode, "killed": completed.returncode != 0, "duration_seconds": round(time.time() - started, 3), "summary": completed.stdout.splitlines()[-1] if completed.stdout.splitlines() else completed.stderr.splitlines()[-1]})

report = {"mutants": results, "all_killed": all(row["killed"] for row in results), "mutant_count": len(results)}
(ROOT / "verification/mutation-report.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report, indent=2))
sys.exit(0 if report["all_killed"] else 1)
