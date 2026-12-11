"""Run the final onboard demo against a fresh SAFE Step 3 app on the UNO Q."""

import argparse
import json
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryFile
from threading import Event, Timer

DEFAULT_ADB = Path.home() / "Library/Arduino15/packages/arduino/tools/adb/32.0.0/adb"


SENDER = """
import json
import sys
import time
from rpc_client import call

def require(result, expected=0):
    if (result.get("result"), result.get("ack", {}).get("status")) != (
        "success" if expected == 0 else "rejected", expected
    ):
        raise RuntimeError(result)
    return result["ack"]

def send(op, value=0, expected=0):
    status = require(call())
    return require(call(status["last_id"] + 1, op, value, status["observed_tick"]), expected)

initial = require(call())
if (initial["state"], initial["output"], initial["lease_active"]) != (0, 0, 0):
    raise RuntimeError(initial)
heartbeat = send(1)
time.sleep(0.025)
armed = send(2)
time.sleep(0.025)
rejected = send(3, 61, expected=7)
if (rejected["output"], rejected["accepted_count"]) != (0, armed["accepted_count"]):
    raise RuntimeError(rejected)
print(json.dumps({"event": "limit_rejected", "status": rejected}), flush=True)
for level in range(10, 61, 10):
    time.sleep(0.025)
    heartbeat = send(1)
    time.sleep(0.025)
    running = send(3, level)
for _ in range(8):
    time.sleep(0.250)
    heartbeat = send(1)
if (running["state"], running["output"], running["lease_active"]) != (1, 60, 1):
    raise RuntimeError(running)
print(json.dumps({"event": "ready_to_disconnect", "heartbeat": heartbeat}), flush=True)

# The driver releases this probe only after shutting down both relay sockets.
if sys.stdin.readline() != "probe\\n":
    raise RuntimeError("missing disconnect signal")
print(json.dumps({"event": "client_disconnected", "result": call()}), flush=True)
"""


BOARD_DEMO = """
import json
import os
import select
import socket
import subprocess
import sys
import tempfile
import time

from arduino.app_utils import Bridge
from arduino.router_bridge import DEFAULT_ADDRESS
from rpc_client import call

def expect(condition, context):
    if not condition:
        raise RuntimeError(context)

def capture(result, expected=0):
    expect((result.get("result"), result.get("ack", {}).get("status")) == (
        "success" if expected == 0 else "rejected", expected), result)
    return result["ack"]

def emit(event, **fields):
    print(json.dumps({"event": event, **fields}, sort_keys=True), flush=True)

address = os.environ.get("APP_SOCKET", DEFAULT_ADDRESS)
expect(address.startswith("unix:///"), "expected App Lab's local Unix Router socket")

# A local relay forwards unmodified Bridge traffic for one disposable client.
# The parent keeps its own real connection to observe the result after the fault.
with tempfile.TemporaryDirectory(prefix="aegis-link-") as directory:
    path = directory + "/router.sock"
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as listener:
        listener.bind(path)
        listener.listen(1)
        listener.settimeout(4)
        initial_tick = Bridge.call("aegis.watchdog_tick", timeout=0.5)
        initial = capture(call())
        expect(initial_tick == -1 and (initial["state"], initial["output"],
                                      initial["lease_active"]) == (0, 0, 0), initial)
        emit("safe_start", status=initial)
        env = dict(os.environ, APP_SOCKET="unix://" + path)
        with subprocess.Popen([sys.executable, "-B", "-c", SENDER], env=env,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE) as sender:
            try:
                with listener.accept()[0] as client, socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as router:
                    router.settimeout(2)
                    client.settimeout(2)
                    router.connect(address[len("unix://"):])
                    deadline = time.monotonic() + 14
                    output_buffer = bytearray()
                    ready = None
                    while ready is None and time.monotonic() < deadline:
                        readers, _, _ = select.select([client, router, sender.stdout], [], [], 0.5)
                        for source in readers:
                            if source == sender.stdout:
                                chunk = os.read(sender.stdout.fileno(), 4096)
                                expect(bool(chunk), "sender ended before disconnect")
                                output_buffer.extend(chunk)
                                while b"\\n" in output_buffer:
                                    raw, _, rest = output_buffer.partition(b"\\n")
                                    output_buffer = bytearray(rest)
                                    record = json.loads(raw)
                                    print(json.dumps(record), flush=True)
                                    if record["event"] == "ready_to_disconnect":
                                        ready = record
                            else:
                                frame = source.recv(4096)
                                expect(bool(frame), "relay socket closed before planned cut")
                                (router if source is client else client).sendall(frame)
                    expect(ready is not None, "no accepted RUNNING result before deadline")
                    client.shutdown(socket.SHUT_RDWR)
                    router.shutdown(socket.SHUT_RDWR)
                output, _ = sender.communicate(input=b"probe\\n", timeout=8)
            finally:
                if sender.poll() is None:
                    sender.kill()
                    sender.wait()
        expect(sender.returncode == 0, {"sender_exit": sender.returncode, "output": output.decode()})
        disconnect = json.loads(output.splitlines()[-1])
        error = disconnect["result"]
        expect(disconnect["event"] == "client_disconnected" and
               error.get("result") == "communication_error" and "ack" not in error, disconnect)
        print(json.dumps(disconnect), flush=True)

# No policy calls during the wait. This endpoint only reads the safety thread's trip record.
time.sleep(1.7)
# Probe recovery with a fresh direct connection that does not use the relay.
probe = subprocess.run([sys.executable, "-B", "-c",
                        'from arduino.app_utils import Bridge; import json; '
                        'print(json.dumps(Bridge.call("aegis.watchdog_tick", timeout=0.5)))'],
                       capture_output=True, text=True, timeout=8, check=True)
trip = json.loads(probe.stdout.strip())
expect(type(trip) is int and trip >= 0, trip)
heartbeat = ready["heartbeat"]
elapsed = (trip - heartbeat["observed_tick"]) & 0x7fffffff
expect(1500 <= elapsed <= 1550, {"trip_tick": trip, "elapsed_ms": elapsed})
latched = capture(call())
expect((latched["state"], latched["output"], latched["fault"],
        latched["lease_active"]) == (2, 0, 1, 0), latched)
expect((latched["last_id"], latched["accepted_count"]) ==
       (heartbeat["last_id"], heartbeat["accepted_count"]), latched)
blocked = capture(call(latched["last_id"] + 1, 2, 0, latched["observed_tick"]), expected=9)
expect((blocked["state"], blocked["output"], blocked["last_id"], blocked["accepted_count"]) ==
       (2, 0, latched["last_id"], latched["accepted_count"]), blocked)
emit("direct_reconnect", last_heartbeat_tick=heartbeat["observed_tick"],
     trip_tick=trip, elapsed_ms=elapsed, status=latched, rearm_status=blocked["status"])
"""


def show_event(record, as_json):
    event = record["event"]
    if as_json:
        print(json.dumps(record, sort_keys=True), flush=True)
    elif event == "direct_reconnect":
        print(f"Fresh client      FAULT_LATCHED        Output 0, trip {record['elapsed_ms']:,} ms", flush=True)
        print("ARM after fault   REJECTED (latched)", flush=True)
    else:
        messages = {
            "safe_start": "MCU startup       SAFE                 Output 0",
            "limit_rejected": "Request 61        REJECTED (limit)     Output 0",
            "ready_to_disconnect": "Valid ramp        RUNNING              Output 60",
            "client_disconnected": "Sender link cut   LINK UNAVAILABLE     No acknowledgement",
        }
        print(messages[event], flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adb", type=Path, default=DEFAULT_ADB)
    parser.add_argument("--serial", required=True)
    parser.add_argument("--container", required=True)
    parser.add_argument("--json", action="store_true", help="Emit the live results as JSON lines")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", args.container):
        parser.error("invalid container name")

    command = [str(args.adb), "-s", args.serial, "shell", "-T", "docker", "exec", "-i", "-w",
               "/app/python", args.container, "/app/.cache/.venv/bin/python", "-B", "-"]
    observed = []
    expected = ["safe_start", "limit_rejected", "ready_to_disconnect",
                "client_disconnected", "direct_reconnect"]
    limit_reached = Event()
    # Preserve stdin streaming through the Android shell without buffering stdout
    # until the board command finishes. The presenter sees each live result.
    with TemporaryFile(mode="w+t") as source, TemporaryFile(mode="w+t") as diagnostics:
        source.write(f"SENDER = {SENDER!r}\n{BOARD_DEMO}")
        source.seek(0)
        with subprocess.Popen(command, stdin=source, stdout=subprocess.PIPE,
                              stderr=diagnostics, text=True) as process:
            def stop_at_deadline():
                limit_reached.set()
                process.kill()

            timer = Timer(40, stop_at_deadline)
            timer.start()
            try:
                for line in process.stdout:
                    if line.startswith("{"):
                        record = json.loads(line)
                        observed.append(record["event"])
                        show_event(record, args.json)
                code = process.wait()
            finally:
                timer.cancel()
                if process.poll() is None:
                    process.kill()
                    process.wait()
        diagnostics.seek(0)
        if limit_reached.is_set() or code or observed != expected:
            raise SystemExit(
                f"Demo failed (exit={code}, timed_out={limit_reached.is_set()}, "
                f"events={observed})\n{diagnostics.read()}"
            )


if __name__ == "__main__":
    main()
