"""Run one fault trial against a freshly started Step 3 app on an actual UNO Q."""

import argparse
import json
import re
import subprocess
from pathlib import Path

from verify_step3_hardware import DEFAULT_ADB


SENDER = """
import json
import os
import signal
import sys
import time

from rpc_client import call

def query():
    result = call()
    if result["result"] != "success":
        raise RuntimeError(result)
    return result["ack"]

def send(operation, value=0):
    status = query()
    result = call(status["last_id"] + 1, operation, value, status["observed_tick"])
    if result["result"] != "success":
        raise RuntimeError(result)
    return result["ack"]

mode, hold_seconds = sys.argv[1], int(sys.argv[2])
initial = query()
if (initial["state"], initial["output"], initial["lease_active"]) != (0, 0, 0):
    raise RuntimeError(initial)

heartbeat_ticks = []
outputs = []
for output in (0, 10, 20, 30, 40, 50, 60):
    cycle_end = time.monotonic() + 0.250
    heartbeat_ticks.append(send(1)["observed_tick"])
    time.sleep(0.025)
    current = send(2 if output == 0 else 3, output)
    outputs.append(current["output"])
    time.sleep(max(0, cycle_end - time.monotonic()))

hold_started = time.monotonic()
while time.monotonic() - hold_started < hold_seconds:
    cycle_end = time.monotonic() + 0.250
    heartbeat_ticks.append(send(1)["observed_tick"])
    time.sleep(max(0, cycle_end - time.monotonic()))
hold_elapsed = time.monotonic() - hold_started

print(json.dumps({"final_running": current, "heartbeat_ticks": heartbeat_ticks,
                  "ramp": outputs, "hold_elapsed_seconds": round(hold_elapsed, 3)}), flush=True)
if mode == "sigkill":
    # The command sender kills only itself. The app and Router remain running.
    os.kill(os.getpid(), signal.SIGKILL)
"""


WORKER = """
import os
import time

os.nice(5)
end = time.monotonic() + 30
while time.monotonic() < end:
    for _ in range(10000):
        pass
"""


SNAPSHOT_READER = """
import json
import select
import sys
import time

from arduino.app_utils import Bridge

period = 0.05
end = time.monotonic() + 30
states = [0, 0, 0]
max_call_ms = 0
while time.monotonic() < end:
    started = time.monotonic()
    state, output, fault, age, lease = Bridge.call("aegis.snapshot", timeout=0.5)
    max_call_ms = max(max_call_ms, (time.monotonic() - started) * 1000)
    if (state not in (0, 1, 2) or not 0 <= output <= 60 or
            (state != 1 and output != 0) or (state == 2) != (fault != 0) or
            (state == 2 and (age != -1 or lease != 0))):
        raise RuntimeError((state, output, fault, age, lease))
    states[state] += 1
    if select.select([sys.stdin], [], [], max(0, started + period - time.monotonic()))[0]:
        sys.stdin.readline()
        break
print(json.dumps({"safe": states[0], "running": states[1], "latched": states[2],
                  "max_call_ms": round(max_call_ms, 2)}))
"""


BOARD_TRIAL = """
import json
import signal
import subprocess
import sys
import time

from arduino.app_utils import Bridge
from rpc_client import call

def require(condition, detail):
    if not condition:
        raise RuntimeError(detail)

def cpu_ticks():
    with open("/proc/stat") as counters:
        fields = [int(field) for field in counters.readline().split()[1:9]]
    # nice is index 1. The timed workers have an increased nice value.
    return fields[1], sum(fields)

mode, count, hold, readers = sys.argv[1], *(int(value) for value in sys.argv[2:])
initial = Bridge.call("aegis.watchdog_tick", timeout=0.5)
require(initial == -1, {"watchdog_trip_tick": initial, "expected": -1})
workers = []
probes = []
try:
    start_nice, start_total = cpu_ticks()
    for _ in range(count):
        workers.append(subprocess.Popen([sys.executable, "-B", "-c", WORKER]))
    for _ in range(readers):
        probes.append(subprocess.Popen(
            [sys.executable, "-B", "-c", SNAPSHOT_READER],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
        ))
    result = subprocess.run([sys.executable, "-B", "-c", SENDER, mode, str(hold)],
                            capture_output=True, text=True, timeout=hold + 8)
    expected_exit = -signal.SIGKILL if mode == "sigkill" else 0
    require(result.returncode == expected_exit,
            {"code": result.returncode, "stdout": result.stdout, "stderr": result.stderr})
    sender = json.loads(result.stdout.splitlines()[-1])
    running = sender["final_running"]
    require(sender["ramp"] == [0, 10, 20, 30, 40, 50, 60], sender)
    require((running["state"], running["output"], running["lease_active"]) == (1, 60, 1), running)
    time.sleep(2)

    # Read the thread's record first. The policy status handler can itself detect expiry.
    trip_tick = Bridge.call("aegis.watchdog_tick", timeout=0.5)
    require(type(trip_tick) is int and trip_tick >= 0, trip_tick)
    end_nice, end_total = cpu_ticks()
    require(all(worker.poll() is None for worker in workers), "load worker exited early")
    nice_share = (end_nice - start_nice) / (end_total - start_total)
    require(count == 0 or nice_share >= 0.12, {"nice_cpu_share": nice_share})
    ticks = sender["heartbeat_ticks"]
    elapsed = (trip_tick - ticks[-1]) & 0x7fffffff
    require(1500 <= elapsed <= 1550, {"trip_tick": trip_tick, "elapsed_ms": elapsed})
    snapshot_load = []
    for probe in probes:
        response, _ = probe.communicate(input="stop\\n", timeout=3)
        require(probe.returncode == 0, {"snapshot_exit": probe.returncode, "response": response})
        summary = json.loads(response)
        require(summary["running"] > 0 and summary["latched"] > 0, summary)
        snapshot_load.append(summary)

    status = call()
    require(status["result"] == "success", status)
    latch = status["ack"]
    require((latch["state"], latch["output"], latch["fault"], latch["lease_active"]) == (2, 0, 1, 0), latch)
    blocked = call(latch["last_id"] + 1, 2, 0, latch["observed_tick"])
    require(blocked["result"] == "rejected" and blocked["ack"]["status"] == 9, blocked)
    require(blocked["ack"]["accepted_count"] == latch["accepted_count"], blocked)
    gaps = [(tick - previous) & 0x7fffffff for previous, tick in zip(ticks, ticks[1:])]
    print(json.dumps({"mode": mode, "load_workers": count, "nice_cpu_share": round(nice_share, 3),
                      "sender_exit_status": result.returncode, "hold_requested_seconds": hold,
                      "hold_elapsed_seconds": sender["hold_elapsed_seconds"],
                      "heartbeats": len(ticks), "max_heartbeat_gap_ms": max(gaps),
                      "last_heartbeat_tick": ticks[-1], "trip_tick": trip_tick, "elapsed_ms": elapsed,
                      "final": latch, "rearm_status": blocked["ack"]["status"],
                      "snapshot_readers": snapshot_load}, sort_keys=True))
finally:
    for worker in workers + probes:
        if worker.poll() is None:
            worker.terminate()
        try:
            worker.wait(timeout=2)
        except subprocess.TimeoutExpired:
            worker.kill()
            worker.wait()
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adb", type=Path, default=DEFAULT_ADB)
    parser.add_argument("--serial", required=True, help="UNO Q serial from adb devices")
    parser.add_argument("--container", required=True, help="Running Step 3 App Lab container")
    parser.add_argument("--mode", choices=("exit", "sigkill"), required=True)
    parser.add_argument("--load-workers", type=int, choices=(0, 2, 4), default=0)
    parser.add_argument("--hold-seconds", type=int, choices=(0, 15), default=0)
    parser.add_argument("--snapshot-readers", type=int, choices=(0, 1, 2), default=0,
                        help="20 Hz passive snapshot clients (requires Seraph Live)")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", args.container):
        parser.error("invalid container name")

    result = subprocess.run(
        [str(args.adb), "-s", args.serial, "shell", "-T", "docker", "exec", "-i", "-w",
         "/app/python", args.container, "/app/.cache/.venv/bin/python", "-B", "-",
         args.mode, str(args.load_workers), str(args.hold_seconds), str(args.snapshot_readers)],
        input=(f"SENDER = {SENDER!r}\nWORKER = {WORKER!r}\n"
               f"SNAPSHOT_READER = {SNAPSHOT_READER!r}\n{BOARD_TRIAL}"),
        text=True, capture_output=True, timeout=40,
    )
    if result.returncode:
        raise SystemExit(f"Trial failed ({result.returncode})\n{result.stdout}{result.stderr}")
    observations = [line for line in result.stdout.splitlines() if line.startswith("{")]
    if len(observations) != 1:
        raise SystemExit(f"Missing or ambiguous trial record\n{result.stdout}{result.stderr}")
    print(json.dumps(json.loads(observations[0]), sort_keys=True))


if __name__ == "__main__":
    main()
