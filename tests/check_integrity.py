import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
failed = []
for line in (HERE / "integrity.sha256").read_text().splitlines():
    expected, name = line.split(maxsplit=1)
    actual = hashlib.sha256((HERE / name).read_bytes()).hexdigest()
    if actual != expected:
        failed.append(name)
if failed:
    raise SystemExit("Verifier integrity failure: " + ", ".join(failed))
print("Verifier integrity: OK")
