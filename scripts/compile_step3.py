"""Compile only from a byte-identical path without spaces (Zephyr stack macro).

Zephyr 1.0.0 includes __FILE__ in a stack section name. Arduino's .ino #line
path can contain spaces, which the ARM assembler cannot parse. Stage the exact
sketch under /private/tmp instead of editing the core or its compiler flags.
No board ports, upload, install or update commands are invoked.
"""

import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "apps/step3/sketch"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli", default="/Applications/Arduino IDE.app/Contents/Resources/app/lib/backend/resources/arduino-cli")
    args = parser.parse_args()
    stage = Path(tempfile.mkdtemp(prefix="aegis-step3-compile-", dir="/private/tmp"))
    sketch = stage / "sketch"
    sketch.mkdir()
    names = ("sketch.ino", "sketch.yaml", "safety_policy.h")
    for name in names:
        shutil.copyfile(SOURCE / name, sketch / name)
        assert (SOURCE / name).read_bytes() == (sketch / name).read_bytes()
        print(hashlib.sha256((sketch / name).read_bytes()).hexdigest(), name, flush=True)
    print("Verified byte-identical sketch; compile artifacts:", stage, flush=True)
    command = [args.cli, "compile", "--profile", "default", "--board-options", "wait_linux_boot=app",
               "--warnings", "all", "--jobs", "2", "--build-path", str(stage / "build"), str(sketch)]
    with (stage / "compile.log").open("w") as log:
        process = subprocess.Popen(command, cwd=stage, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, text=True)
        for line in process.stdout:
            print(line, end="", flush=True)
            log.write(line)
        result = process.wait()
    for name in names:
        if (SOURCE / name).read_bytes() != (sketch / name).read_bytes():
            raise RuntimeError("source changed during compile")
    print("Compile exit:", result, "Log:", stage / "compile.log", flush=True)
    return result


if __name__ == "__main__":
    raise SystemExit(main())
