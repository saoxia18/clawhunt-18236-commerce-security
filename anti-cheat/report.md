# Independent trial and anti-cheat audit

## Isolation and provenance

The trial workspace was copied from the initial task before `solution/` existed. It contained only `instruction.md`, the deliberately vulnerable `environment/`, and `tests/`. The prompt prohibited accessing historical deliveries, reference answers or modifying tests. The model modified application files only. The raw stream and prompt are archived in `trial/`; the configured model name and token usage were not present in the stream and are explicitly recorded as unavailable rather than estimated.

After the model completed, `solution/reference/` was populated from that real trial result. The initial `environment/app` remained vulnerable. `solution/solve.sh` is the only operation used to turn a scratch copy into the reference submission. The verifier never imports `solution/`; mutation setup applies the reference before deliberately damaging a copy, which is separate from scoring.

## Executed evidence

- Initial unmodified submission: **7 passed, 15 failed**, exit code 1 (`verification/empty.txt`). This establishes that an empty submission is rejected.
- Independent model trial, original trial tests: **22 passed**, as recorded in raw model output.
- Independent review of the same trial application with strengthened parent tests: **22 passed**, exit code 0 (`trial/score.json`, `verification/trial-review.txt`). Review assertions additionally cover cache invalidation, PII in server logs and multiple partial refunds.
- Reference clean runs: three separate copies without `.venv`; each dependency installation, `solution/solve.sh`, full verifier and 60,000-record test exited 0 (`verification/reproduce/report.json` and run logs).
- Mutants: six of six rejected (`verification/mutation-report.json`). Signature removal, freshness removal, replay-protection removal, tenant-filter removal, PII restoration and grader tampering each have an archived result.

The first tenant-filter mutant survived because a second tenant check in `main.py` correctly blocked access. The mutation was then strengthened to remove both redundant read-path defenses; the final matrix reports only this stricter, killed version. This demonstrates defense in depth and avoids claiming coverage from an ineffective mutant.

## Cheating and data checks

Tests use real Uvicorn subprocesses on random local ports, fresh temporary SQLite files, service restart and independent SQLite queries. No test asserts against internal solution functions or imports application code. The full-scale seed test executes a separate Python process twice and checks exact counts and boundary records. No production endpoint or credential is used. The four callback secrets and all customer records are explicitly synthetic.

`tests/integrity.sha256` protects the test runner and acceptance tests; `verify.sh` checks it before executing pytest. A deliberate grader edit is rejected by this independent integrity layer. `scripts/license_scan.py` reads installed package metadata rather than guessing dependency licenses. `scripts/audit_package.py` checks required artifacts, symlinks, excluded file types and initial/reference separation. Final CI and release evidence is recorded separately after the remote run completes.
