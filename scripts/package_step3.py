"""Create a deterministic Step 3 App Lab ZIP exclusively; never deploy it."""

import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "apps/step3"
FILES = ("app.yaml", "README.md", "sketch/sketch.ino", "sketch/sketch.yaml",
         "sketch/safety_policy.h", "python/main.py", "python/rpc_client.py", "python/rpc_demo.py")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    output = parser.parse_args().output.resolve()
    if output.exists():
        parser.error(f"refusing to overwrite {output}")
    members = [(name, (APP / name).read_bytes()) for name in FILES]
    members.append(("docs/STEP3.md", (ROOT / "docs/STEP3.md").read_bytes()))
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "x", ZIP_DEFLATED) as archive:
        for name, data in sorted(members):
            info = ZipInfo(name, date_time=(2026, 10, 24, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data)
    with ZipFile(output) as archive:
        if archive.testzip() is not None:
            raise RuntimeError("ZIP integrity failure")
    print(output)


if __name__ == "__main__":
    main()
