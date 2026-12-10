# Seraph Live

Separate App Lab root for a simulated STM32-owned safety controller. The simulated output is an MCU integer. STM LED 3 indicates SAFE in green, RUNNING in blue, and FAULT_LATCHED in red.

See [architecture, wire contract, results and deployment](../../docs/STEP3.md) in the repository, or `docs/STEP3.md` inside a packaged app. Uses the same Zephyr 1.0.0 and six pinned libraries as verified Step 2.

App startup only queries status. In the deployed app, the managed Python can execute:

```sh
python -B python/rpc_demo.py status
python -B python/rpc_demo.py ramp-stop
python -B python/rpc_demo.py timeout
python -B python/rpc_demo.py watchdog-tick
```

Use the managed interpreter and `/app/python/rpc_demo.py` inside the actual imported container as documented. `ramp-stop` heartbeats at a 250 ms target, arms at output 0, requests 10..60, then stops to SAFE/0. `timeout` performs the same ramp and withholds heartbeats to verify FAULT_LATCHED/0. Any rejection, transport error, or missed heartbeat scheduling target ends the runner without retries. Delivery may be unknown; MCU expiry is the fallback. No command can clear the fault, and rerunning after a fault is refused.

The output, deadline, rate and sequence checks are MCU-owned. The watchdog tick records expiry in the MCU safety thread. The firmware evidence covers the onboard simulation and bounded typed requests. See the Step 3 guide for measurement limits.

The Mac watcher uses `aegis.snapshot()` to display the MCU state, simulated output, heartbeat age, and fault without evaluating expiry. See the release demo guide for the watcher and live fault demonstration.
