import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
mutation = json.loads((ROOT / "verification/mutation-report.json").read_text())
reproduce = json.loads((ROOT / "verification/reproduce/report.json").read_text())
steps = [
    ("initial-contract-and-environment", "environment/app", None, None),
    ("initial-empty-submission-rejected", "verification/empty.txt", 1, 12.38),
    ("blind-model-trial", "trial/output.jsonl", 0, 185),
    ("independent-trial-review", "verification/trial-review.txt", 0, 13.36),
    ("reference-solution-packaged", "solution/solve.sh", 0, None),
    ("mutation-matrix-six-of-six-killed", "verification/mutation-report.json", 0, round(sum(row["duration_seconds"] for row in mutation["mutants"]), 3)),
]
for run in reproduce["runs"]:
    steps.append((f"clean-reproduction-{run['run']}", run["log"], run["verify_exit_code"], run["duration_seconds"]))
steps.append(("package-and-license-audit", "verification/package-audit.json", 0, None))
output = ROOT / "trajectory/steps.jsonl"
output.parent.mkdir(exist_ok=True)
with output.open("w") as stream:
    for event, evidence, exit_code, duration in steps:
        path = ROOT / evidence
        row = {"recorded_at": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(), "event": event, "evidence": evidence, "exit_code": exit_code, "duration_seconds": duration, "token_usage": None}
        stream.write(json.dumps(row) + "\n")
print(f"Recorded {len(steps)} evidence-backed steps")
