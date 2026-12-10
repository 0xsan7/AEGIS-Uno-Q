"""Read-only integrity verification of the frozen Step 2 baseline."""

import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]


def verify():
    manifest = json.loads((ROOT / "baselines/step2-verified-20261024.json").read_text())
    for name, expected in manifest["files"].items():
        actual = hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
        if actual != expected:
            raise RuntimeError(f"baseline file changed: {name}: {actual}")
    for name, expected in manifest["archives"].items():
        actual = hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
        if actual != expected:
            raise RuntimeError(f"archive changed: {name}: {actual}")
        with ZipFile(ROOT / name) as archive:
            if archive.testzip() is not None:
                raise RuntimeError(f"archive CRC failure: {name}")
    for name in ("dist/AEGIS-step2-preflight-20261024.zip", "dist/AEGIS-step2-verified-20261024.zip"):
        with ZipFile(ROOT / name) as archive:
            for app_file in manifest["step2_application_members"]:
                if archive.read(app_file) != (ROOT / "apps/step2" / app_file).read_bytes():
                    raise RuntimeError(f"archive/application mismatch: {name}: {app_file}")
    print(f"PASS: {len(manifest['files'])} baseline files, {len(manifest['archives'])} ZIP hashes/CRCs; Step 2 source parity")


if __name__ == "__main__":
    verify()
