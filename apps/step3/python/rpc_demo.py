"""Explicit simulation runner. No retries; fault demo intentionally latches MCU."""

import argparse
import json
import time
from rpc_client import call


def emit(result):
    print(json.dumps(result, sort_keys=True), flush=True)
    if result["result"] != "success":
        raise RuntimeError("RPC not accepted; stop, do not retry; delivery may be unknown")
    return result["ack"]


def mutate(op, value=0):
    snapshot = emit(call())
    return emit(call(snapshot["last_id"] + 1, op, value, snapshot["observed_tick"]))


def run(mode):
    if mode == "watchdog-tick":
        # Unlike STATUS, this endpoint cannot trigger expiry on the MCU.
        from arduino.app_utils import Bridge

        tick = Bridge.call("aegis.watchdog_tick", timeout=0.5)
        if type(tick) is not int or not -1 <= tick < 2**31:
            raise RuntimeError("invalid MCU watchdog tick")
        print(json.dumps({"watchdog_trip_tick": tick}), flush=True)
        return
    initial = emit(call())
    if mode == "status":
        return
    if initial["state"] != 0 or initial["lease_active"]:
        raise RuntimeError("requires SAFE without a lease; no automatic recovery")
    # One producer, sequential calls. Every cycle targets 250 ms from its start.
    # If transport is late, there is no catch-up burst or retry. MCU owns expiry.
    for target in (0, 10, 20, 30, 40, 50, 60):
        cycle = time.monotonic()
        mutate(1)
        time.sleep(0.025)
        mutate(2 if target == 0 else 3, target)
        remaining = cycle + 0.250 - time.monotonic()
        if remaining <= 0:
            raise RuntimeError("heartbeat target missed; abort and let MCU expire")
        time.sleep(remaining)
    if mode == "ramp-stop":
        final = mutate(4)
        if final["state"] != 0 or final["output"] != 0:
            raise RuntimeError("STOP did not establish SAFE")
    elif mode == "sender-exit":
        print("Command sender exiting without STOP or another status request", flush=True)
    else:
        print("Withholding heartbeat; expect STM LED 3 RED and output zero", flush=True)
        time.sleep(1.6)
        final = emit(call())
        if (final["state"], final["output"], final["fault"]) != (2, 0, 1):
            raise RuntimeError("timeout fault not observed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("status", "ramp-stop", "timeout",
                                         "sender-exit", "watchdog-tick"))
    try:
        run(parser.parse_args().mode)
    except Exception as error:
        print(json.dumps({"result": "demo_error", "detail": str(error)}), flush=True)
        raise SystemExit(3)
