# Milestones and checkpoints

| Milestone | Depends on | Concrete checkpoint | Executed result |
|---|---|---|---|
| M1 Contract and original environment | None | Original FastAPI service, four merchants, 60,000 deterministic records, locked dependencies and Docker environment | Completed; full-scale seed ran twice per clean verifier and returned exactly 60,000 without duplication |
| M2 Independent verifier | M1 | Real HTTP, 50-way concurrency, SQLite inspection, restart and privacy/recovery/refund assertions | Completed; initial submission 7 passed / 15 failed, exit 1 |
| M3 Answer-free model trial | M2 | Raw prompt/stream, model edits and independent review | Completed; trial 22/22, strengthened independent review 22/22; unavailable model/token metadata disclosed |
| M4 Reference solution | M3 | HMAC/freshness, database idempotency, tenant cache, audit chain, erasure, recovery and refund implementation | Completed; all 22 tests passed in each clean run |
| M5 Mutation and reproducibility | M4 | Empty rejection, six mutants, three fresh installations | Completed; empty rejected, 6/6 mutants killed, all three solve and verify exit codes 0 |
| M6 Public delivery and submission | M5 | Public CI verifier/docker jobs, anonymous Release artifact and SHA-256, platform precheck then submission | Remote evidence and platform receipts are stored in `verification/release.json`, `precheck_result.json` and `submission_result.json` after execution |

The machine-readable graph is in `dependency-graph.json`. Timestamps and per-step command outcomes are in `trajectory/steps.jsonl`; token usage is recorded as null where the model stream provided no usage record. All counts above come from archived command output, not estimated effort.
