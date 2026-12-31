import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
required = ["instruction.md", "task.toml", "environment/Dockerfile", "environment/requirements.lock", "solution/solve.sh", "tests/test_commerce.py", "verify.sh", "milestones.md", "dependency-graph.json", "anti-cheat/report.md", "trial/output.jsonl", "trial/score.json", "LICENSE_SOURCES.md", "licenses/report.json"]
missing = [name for name in required if not (ROOT / name).is_file()]
symlinks = [str(path.relative_to(ROOT)) for path in ROOT.rglob("*") if path.is_symlink() and ".venv" not in path.parts]
forbidden = []
for path in ROOT.rglob("*"):
    if not path.is_file() or any(part in {".venv", ".git"} for part in path.parts):
        continue
    if path.name in {".env", ".github_token", "id_rsa", "id_ed25519"} or path.suffix in {".db", ".sqlite", ".pyc"}:
        forbidden.append(str(path.relative_to(ROOT)))
initial = (ROOT / "environment/app/commerce/callbacks.py").read_text()
reference = (ROOT / "solution/reference/commerce/callbacks.py").read_text()
report = {
    "required_files_missing": missing,
    "symlinks": symlinks,
    "forbidden_files": forbidden,
    "initial_is_deliberately_vulnerable": "def verify_callback(raw_body, signature, timestamp, secret):\n    return True" in initial,
    "reference_has_real_hmac": "hmac.compare_digest" in reference,
    "tests_do_not_import_solution": "solution" not in (ROOT / "tests/test_commerce.py").read_text() and "solution" not in (ROOT / "tests/conftest.py").read_text(),
}
report["passed"] = not missing and not symlinks and not forbidden and report["initial_is_deliberately_vulnerable"] and report["reference_has_real_hmac"] and report["tests_do_not_import_solution"]
(ROOT / "verification/package-audit.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report, indent=2))
raise SystemExit(0 if report["passed"] else 1)
