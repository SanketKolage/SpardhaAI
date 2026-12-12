"""Restore the versioned, compressed SpardhaAI sources into ordinary source files.

This bootstrap exists only to facilitate the initial GitHub upload; the unpacked
files are authoritative after the GitHub Actions import commits them.
"""
import base64
import io
import lzma
from pathlib import Path
import tarfile

root = Path(__file__).resolve().parent
parts = sorted((root / "payload").glob("part*.txt"))
if len(parts) != 4:
    raise SystemExit("Expected four source payload files")
encoded = "".join(p.read_text(encoding="ascii").strip() for p in parts)
archive = lzma.decompress(base64.b64decode(encoded, validate=True))
expected = {
    "app/main.py", "app/manage.py", "app/__init__.py",
    "static/app.js", "static/index.html", "static/style.css",
    "tests/test_api.py",
}
with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as source:
    members = source.getmembers()
    names = {member.name for member in members}
    if names != expected or any(not m.isfile() for m in members):
        raise SystemExit("Unexpected archive contents; refusing extraction")
    for member in members:
        destination = root / member.name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(source.extractfile(member).read())
print("Restored", len(members), "SpardhaAI source files")

# Repository source import bootstrap trigger.
