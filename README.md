# Original Harbor Task: Commerce Security and Compliance

A self-contained hardening exercise for a four-merchant FastAPI/SQLite commerce service. It exercises raw-body HMAC verification, freshness, concurrent idempotency, tenant-safe caching, deterministic append-only audit, compliant erasure, crash recovery and refunds. The generator creates exactly 60,000 synthetic orders/customers by default; tests use smaller isolated databases and separately verify full-scale seeding.

No production data, live payment service, external credential, or third-party source code is included. See `LICENSE_SOURCES.md` for provenance and authorization. See `milestones.md`, `dependency-graph.json`, `anti-cheat/report.md`, `trial/`, and `verification/` for execution evidence. These evidence files distinguish executed results from claims and are not required by the application at runtime.

## Reproduce

```sh
cd environment
python3.11 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements.lock
COMMERCE_SEED_COUNT=60000 .venv/bin/python app/seed_data.py
COMMERCE_SEED_COUNT=40 .venv/bin/python -m uvicorn main:app --app-dir app --port 8000
```

To run the independent verifier, use `bash verify.sh` from the task root. To create and test the reference solution, copy the task to a scratch directory, run `bash solution/solve.sh`, then `bash verify.sh`. The test runner creates temporary databases and does not modify source files or use `solution/` during scoring.

The Docker environment runs the same locked dependencies and seeds 60,000 records before starting Uvicorn. No network connection is needed after image construction.
