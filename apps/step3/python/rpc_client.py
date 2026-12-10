"""Real Bridge only. Errors never imply execution or fabricate an ACK."""

import inspect

METHOD = "aegis.safety"
FIELDS = ("version", "request_id", "status", "state", "output", "fault",
          "last_id", "accepted_count", "heartbeat_age_ms", "observed_tick", "lease_active")
NAMES = ("accepted", "version", "sequence", "stale", "rate", "operation",
         "precondition", "range", "increase", "latched")


def decode_ack(reply, request_id, operation, value):
    if not isinstance(reply, (list, tuple)) or len(reply) != len(FIELDS):
        raise ValueError("expected eleven int32 fields")
    if any(type(x) is not int or not -2**31 <= x < 2**31 for x in reply):
        raise ValueError("ACK fields must be int32")
    a = dict(zip(FIELDS, reply))
    if (a["version"] != 1 or a["request_id"] != request_id or
            not 0 <= a["status"] <= 9 or a["state"] not in (0, 1, 2) or
            not 0 <= a["output"] <= 60 or a["fault"] not in (0, 1, 2, 3) or
            min(a["last_id"], a["accepted_count"], a["observed_tick"]) < 0 or
            a["accepted_count"] > a["last_id"] or a["lease_active"] not in (0, 1)):
        raise ValueError("invalid ACK contract")
    if ((a["state"] != 1 and a["output"] != 0) or
            (a["state"] == 2) != (a["fault"] != 0) or
            (a["lease_active"] == 0 and a["heartbeat_age_ms"] != -1) or
            (a["lease_active"] == 1 and not 0 <= a["heartbeat_age_ms"] < 1500) or
            (a["state"] == 1 and a["lease_active"] != 1) or
            (a["state"] == 2 and a["lease_active"] != 0) or
            (a["status"] == 9 and a["state"] != 2)):
        raise ValueError("ACK violates state/lease invariant")
    if a["status"] == 0 and operation != 0:
        if request_id <= 0 or a["last_id"] != request_id or a["accepted_count"] == 0:
            raise ValueError("success lacks consumed ID/count")
        valid = {
            1: value == 0 and a["lease_active"] == 1 and a["heartbeat_age_ms"] == 0,
            2: value == 0 and a["state"] == 1 and a["output"] == 0,
            3: a["state"] == 1 and a["output"] == value,
            4: value == 0 and a["state"] == 0 and a["output"] == 0 and a["lease_active"] == 0,
        }
        if not valid.get(operation, False):
            raise ValueError("success does not confirm requested operation")
    return a


def call(request_id=0, operation=0, value=0, observed_tick=0, version=1, timeout=0.5):
    args = (version, request_id, operation, value, observed_tick)
    if (any(type(x) is not int or not -2**31 <= x < 2**31 for x in args) or
            type(timeout) not in (int, float) or not 0 < timeout <= 1):
        return {"result": "client_error", "delivery": "not_sent", "detail": "invalid int32 or timeout"}
    try:
        from arduino.app_utils import Bridge
        if "timeout" not in inspect.signature(Bridge.call).parameters:
            raise RuntimeError("Bridge.call lacks timeout support")
    except Exception as error:
        return {"result": "communication_error", "delivery": "not_sent", "detail": str(error)[:200]}
    try:
        reply = Bridge.call(METHOD, *args, timeout=timeout)
        ack = decode_ack(reply, request_id, operation, value)
    except Exception as error:
        return {"result": "communication_error", "delivery": "unknown", "detail": str(error)[:200]}
    return {"result": "success" if ack["status"] == 0 else "rejected",
            "reason": NAMES[ack["status"]], "ack": ack}
