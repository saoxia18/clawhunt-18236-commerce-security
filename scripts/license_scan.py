import importlib.metadata
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
lock = (ROOT / "environment/requirements.lock").read_text()
PACKAGES = re.findall(r"^([A-Za-z0-9_.-]+)==", lock, re.MULTILINE)
rows = []
for package in PACKAGES:
    distribution = importlib.metadata.distribution(package)
    metadata = distribution.metadata
    rows.append({
        "name": distribution.name,
        "version": distribution.version,
        "license_expression": metadata.get("License-Expression"),
        "license_classifiers": [value for value in metadata.get_all("Classifier", []) if value.startswith("License ::")],
        "license_notice": metadata.get("License") if not metadata.get("License-Expression") else None,
        "requires_python": metadata.get("Requires-Python"),
    })
output = {"application_provenance": "Original work; no copied third-party application source", "runtime_external_services": [], "production_data": False, "locked_packages": rows}
(ROOT / "licenses").mkdir(exist_ok=True)
(ROOT / "licenses/report.json").write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n")
print(json.dumps(output, indent=2, ensure_ascii=False))
