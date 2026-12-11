"""Package Step 2 to a new archive; never overwrite a preserved bundle."""

import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "apps" / "step2"
FILES = (
    "app.yaml", "README.md", "python/main.py", "python/rpc_client.py",
    "python/rpc_demo.py", "sketch/sketch.ino", "sketch/sketch.yaml",
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, default=ROOT / "dist" / "AEGIS-step2.zip",
        help="New archive path; existing files are never overwritten.",
    )
    destination = parser.parse_args().output.resolve()
    if destination.exists():
        parser.error(f"refusing to overwrite existing archive: {destination}; choose a new --output")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(destination, "x", ZIP_DEFLATED) as archive:
        for name in FILES:
            archive.write(APP / name, name)
        for name in ("STEP2.md", "PROGRESS.md", "HARDWARE_SETUP.md"):
            archive.write(ROOT / "docs" / name, "docs/" + name)
    with ZipFile(destination) as archive:
        if archive.testzip() is not None:
            raise RuntimeError("archive CRC validation failed")
    print(destination)


if __name__ == "__main__":
    main()
