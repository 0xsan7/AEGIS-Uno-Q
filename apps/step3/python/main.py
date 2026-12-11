"""Passive startup: no automatic arm, heartbeat, output request or recovery."""

import json
from arduino.app_utils import App
from rpc_client import call

if __name__ == "__main__":
    print("Seraph: reading initial MCU status. Output is simulated.", flush=True)
    print(json.dumps(call(), sort_keys=True), flush=True)
    App.run()
