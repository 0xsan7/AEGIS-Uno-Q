"""Verify a running UNO Q Step 3 app over USB. The final test latches the MCU."""

import argparse
import json
import re
import subprocess
import time
from pathlib import Path


DEFAULT_ADB = Path.home() / "Library/Arduino15/packages/arduino/tools/adb/32.0.0/adb"
BOARD_CHECKS = """
import json
import sys
import time
from rpc_client import call

def require(result, expected=0):
    assert result["result"] == ("success" if expected == 0 else "rejected"), result
    ack = result["ack"]
    assert ack["status"] == expected, result
    return ack

def snapshot():
    return require(call())

def send(op, value=0, expected=0):
    time.sleep(0.025)
    a = snapshot()
    return require(call(a["last_id"]+1, op, value, a["observed_tick"]), expected)

if sys.argv[1] == "typed":
    a = snapshot()
    assert (a["state"], a["output"], a["lease_active"]) == (0, 0, 0), a
    send(1)
    send(2)
    before = send(3, 10)
    increase = send(3, 21, 8)
    limit = send(3, 61, 7)
    operation = send(99, 0, 5)
    a = snapshot()
    duplicate = require(call(a["last_id"], 1, 0, a["observed_tick"]), 2)
    skipped = require(call(a["last_id"]+2, 1, 0, a["observed_tick"]), 2)
    stale = require(call(a["last_id"]+1, 1, 0, (a["observed_tick"]-501) & 0x7fffffff), 3)
    rejected = dict(increase=increase, limit=limit, operation=operation,
                    duplicate=duplicate, skipped=skipped, stale=stale)
    assert all((ack["output"], ack["accepted_count"]) ==
               (10, before["accepted_count"]) for ack in rejected.values()), rejected
    a = snapshot()
    assert a["last_id"] == before["last_id"] + 3, a
    a = send(4)
    assert (a["state"], a["output"], a["lease_active"]) == (0, 0, 0), a
    print(json.dumps({"rejections": rejected, "after_stop": a}))
else:
    before = snapshot()
    assert (before["state"], before["fault"], before["output"], before["lease_active"]) == (2, 1, 0, 0), before
    refused = {}
    for op, value in ((1, 0), (2, 0), (3, 10), (4, 0)):
        ack = require(call(before["last_id"]+1, op, value, before["observed_tick"]), 9)
        assert (ack["state"], ack["fault"], ack["output"], ack["lease_active"]) == (2, 1, 0, 0), ack
        assert (ack["last_id"], ack["accepted_count"]) == (before["last_id"], before["accepted_count"]), ack
        refused[op] = ack
    print(json.dumps({"latched": before, "refused": refused}))
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adb", default=str(DEFAULT_ADB))
    parser.add_argument("--serial", required=True, help="Connected UNO Q serial from adb devices")
    parser.add_argument("--container", required=True, help="Running Step 3 App Lab container")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", args.container):
        parser.error("invalid container name")

    def run(*command, script=None):
        result = subprocess.run(
            [args.adb, "-s", args.serial, "shell", "-T", "docker", "exec", "-i", "-w",
             "/app/python", args.container, "/app/.cache/.venv/bin/python", "-B", *command],
            input=script or "", capture_output=True, text=True, timeout=25,
        )
        if result.returncode:
            raise RuntimeError(f"Board command failed ({result.returncode})\n{result.stdout}{result.stderr}")
        return [json.loads(line) for line in result.stdout.splitlines() if line.startswith("{")]

    assert run("rpc_demo.py", "watchdog-tick") == [{"watchdog_trip_tick": -1}]
    ramp = run("rpc_demo.py", "ramp-stop")
    assert ramp and all(item["result"] == "success" for item in ramp), ramp
    levels = [item["ack"]["output"] for item in ramp if item["ack"]["request_id"] > 0]
    assert levels == [0, 0, 0, 10, 10, 20, 20, 30, 30, 40, 40, 50, 50, 60, 0], levels
    final = ramp[-1]["ack"]
    assert (final["state"], final["output"], final["lease_active"]) == (0, 0, 0), final
    print(json.dumps({"case": "ramp-stop", "output_levels": levels, "final": final}), flush=True)

    typed, = run("-", "typed", script=BOARD_CHECKS)
    print(json.dumps({"case": "typed rejections", **typed}), flush=True)
    assert run("rpc_demo.py", "watchdog-tick") == [{"watchdog_trip_tick": -1}]

    sender = run("rpc_demo.py", "sender-exit")
    assert sender and all(item["result"] == "success" for item in sender), sender
    last = sender[-1]["ack"]
    assert (last["state"], last["output"], last["lease_active"]) == (1, 60, 1), last
    heartbeat = next(
        item["ack"] for item in reversed(sender)
        if item["ack"]["request_id"] > 0 and item["ack"]["heartbeat_age_ms"] == 0
    )
    time.sleep(2)
    # Read the thread's trip record before any call that can evaluate expiry.
    record, = run("rpc_demo.py", "watchdog-tick")
    trip_tick = record["watchdog_trip_tick"]
    assert trip_tick >= 0, record
    elapsed_ms = (trip_tick - heartbeat["observed_tick"]) & 0x7fffffff
    assert 1500 <= elapsed_ms < (1 << 30), (heartbeat, record)

    latch, = run("-", "latched", script=BOARD_CHECKS)
    assert (latch["latched"]["last_id"], latch["latched"]["accepted_count"]) == (
        last["last_id"], last["accepted_count"]
    ), latch
    print(json.dumps({"case": "sender exit", "last_heartbeat_tick": heartbeat["observed_tick"],
                      "trip_tick": trip_tick, "observed_elapsed_ms": elapsed_ms, **latch}), flush=True)
    print("PASS live ramp/STOP, six typed rejections, autonomous expiry, and all four latched rejections")


if __name__ == "__main__":
    main()
