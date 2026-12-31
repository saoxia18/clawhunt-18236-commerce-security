import gzip
import hashlib
import io
import json
import subprocess
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build_work"
OUT.mkdir(exist_ok=True)
commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
names = subprocess.check_output(["git", "ls-tree", "-r", "--name-only", "HEAD"], cwd=ROOT, text=True).splitlines()
raw = io.BytesIO()
with tarfile.open(fileobj=raw, mode="w", format=tarfile.PAX_FORMAT) as archive:
    for relative in sorted(names):
        content = (ROOT / relative).read_bytes()
        info = tarfile.TarInfo(name=f"commerce-security-18236/{relative}")
        info.size = len(content)
        info.mtime = 0
        info.uid = info.gid = 0
        info.uname = info.gname = ""
        info.mode = 0o755 if relative.endswith((".sh", ".py")) else 0o644
        archive.addfile(info, io.BytesIO(content))
compressed = io.BytesIO()
with gzip.GzipFile(filename="", mode="wb", fileobj=compressed, mtime=0) as output:
    output.write(raw.getvalue())
data = compressed.getvalue()
name = "commerce-security-18236.tar.gz"
(OUT / name).write_bytes(data)
sha256 = hashlib.sha256(data).hexdigest()
result = {"archive_name": name, "archive_path": str(OUT / name), "archive_bytes": len(data), "archive_sha256": sha256, "source_commit": commit, "file_count": len(names)}
(OUT / "archive_info.json").write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps(result, indent=2))
