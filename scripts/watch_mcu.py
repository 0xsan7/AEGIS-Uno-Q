"""Display live UNO Q status from the running App Lab app over USB."""

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryFile
from threading import Event, Timer


DEFAULT_ADB = Path.home() / "Library/Arduino15/packages/arduino/tools/adb/32.0.0/adb"
CONTAINER_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")
STATE_NAMES = ("SAFE", "RUNNING", "FAULT_LATCHED")
FAULT_NAMES = ("none", "heartbeat timeout", "startup", "clock")

BOARD_READER = """
import json
import sys
import time

from arduino.app_utils import Bridge

samples, period = int(sys.argv[1]), float(sys.argv[2])
for index in range(samples):
    started = time.monotonic()
    try:
        values = Bridge.call("aegis.snapshot", timeout=0.5)
        if not isinstance(values, (list, tuple)) or len(values) != 5 or any(
            type(value) is not int for value in values
        ):
            raise ValueError("invalid MCU snapshot")
        state, output, fault, age, lease = values
        if not (state in (0, 1, 2) and 0 <= output <= 60 and fault in (0, 1, 2, 3)
                and -1 <= age <= 2147483647 and lease in (0, 1)
                and (state == 1 or output == 0) and (state == 2) == (fault != 0)
                and (lease == 0) == (age == -1) and (state != 1 or lease == 1)
                and (state != 2 or lease == 0)):
            raise ValueError("invalid MCU snapshot state")
        result = {"result": "success", "snapshot": dict(
            state=state, output=output, fault=fault, heartbeat_age_ms=age, lease_active=lease
        )}
    except Exception as error:
        result = {"result": "unavailable", "detail": str(error)[:200]}
    print(json.dumps(result), flush=True)
    if index + 1 < samples:
        time.sleep(max(0, started + period - time.monotonic()))
"""


def display(result, json_output, stream=sys.stdout):
    timestamp = datetime.now().astimezone().isoformat(timespec="milliseconds")
    if json_output:
        print(json.dumps({"received_at": timestamp, **result}, sort_keys=True),
              file=stream, flush=True)
        return
    if result["result"] != "success":
        print(f"{timestamp}  UNAVAILABLE  {result.get('detail', result['result'])}",
              file=stream, flush=True)
        return
    ack = result["snapshot"]
    age = f"{ack['heartbeat_age_ms']} ms" if ack["lease_active"] else "inactive"
    print(f"{timestamp}  {STATE_NAMES[ack['state']]:13}  "
          f"Output {ack['output']:2}  Heartbeat {age:8}  Fault {FAULT_NAMES[ack['fault']]}",
          file=stream, flush=True)


def read_snapshots(adb, serial, container, samples, interval):
    """Run a bounded batch of passive Bridge reads through the board's app container."""
    command = [str(adb), "-s", serial, "shell", "-T", "docker", "exec", "-i", "-w",
               "/app/python", container, "/app/.cache/.venv/bin/python", "-B", "-",
               str(samples), str(interval)]
    seen = 0
    expired = Event()
    with TemporaryFile(mode="w+t") as source, TemporaryFile(mode="w+t") as diagnostics:
        source.write(BOARD_READER)
        source.seek(0)
        try:
            with subprocess.Popen(command, stdin=source, stdout=subprocess.PIPE,
                                  stderr=diagnostics, text=True) as process:
                def stop_at_deadline():
                    expired.set()
                    process.kill()

                # Bridge can take up to five seconds to make its first connection.
                timer = Timer(15 + samples * max(interval, 0.75), stop_at_deadline)
                timer.start()
                try:
                    for line in process.stdout:
                        if not line.startswith("{"):
                            continue
                        result = json.loads(line)
                        if (not isinstance(result, dict) or result.get("result") not in
                                ("success", "unavailable")):
                            raise ValueError("invalid snapshot record")
                        seen += 1
                        yield result
                    code = process.wait()
                finally:
                    timer.cancel()
                    if process.poll() is None:
                        process.terminate()
                        try:
                            process.wait(timeout=2)
                        except subprocess.TimeoutExpired:
                            process.kill()
                            process.wait()
        except (OSError, ValueError) as error:
            yield {"result": "unavailable", "detail": str(error)}
            return
        diagnostics.seek(0)
        if expired.is_set() or code or seen != samples:
            detail = diagnostics.read().strip() or (
                f"board process ended with exit {code} after {seen} of {samples} samples"
            )
            yield {"result": "unavailable", "detail": detail}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adb", type=Path, default=DEFAULT_ADB)
    parser.add_argument("--serial", required=True, help="UNO Q serial from adb devices")
    parser.add_argument("--container", required=True, help="Running Step 3 container")
    parser.add_argument("--samples", type=int, default=60)
    parser.add_argument("--interval", type=float, default=1.0, help="Seconds between samples")
    parser.add_argument("--json", action="store_true", help="Emit one JSON record per sample")
    args = parser.parse_args()
    if not CONTAINER_NAME.fullmatch(args.container):
        parser.error("invalid container name")
    # Bound remote work even if the local display is interrupted.
    if not 1 <= args.samples <= 300 or not 0.25 <= args.interval <= 5:
        parser.error("samples must be 1..300 and interval 0.25..5 seconds")
    if args.samples * args.interval > 300:
        parser.error("requested display duration must be at most 300 seconds")

    if not args.json:
        print("SERAPH / UNO Q live MCU status. Output is simulated.", flush=True)
    failed = False
    try:
        for result in read_snapshots(args.adb, args.serial, args.container, args.samples,
                                     args.interval):
            display(result, args.json)
            failed |= result["result"] != "success"
    except KeyboardInterrupt:
        return 130
    return 2 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
