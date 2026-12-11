# Seraph

Seraph is an Arduino UNO Q proof of concept for MCU-owned command validation. Python on Linux sends requests over Arduino Bridge. The STM32 decides which commands to apply and sets its simulated output to zero when the heartbeat expires. Onboard **STM LED 3** shows the controller’s state.

[Run the demo](#run-the-demo) · [Technical design](#technical-design) · [Board results](#board-results) · [Applications](#applications)

## Live demo

1. **Green · SAFE.** The STM32 starts at zero. Arming requires a fresh heartbeat.
2. **Blue · RUNNING.** The STM32 rejects 61 and accepts a ramp to 60 in steps of 10.
3. **Red · FAULT_LATCHED.** The demo cuts the sender’s connection. The MCU watchdog zeros the output. A fresh client reads the fault and ARM is still rejected.

<p align="center">
  <img src="docs/evidence/demo-photos/seraph-demo-stages.png" width="720" alt="Three board photos. Green STM LED 3 indicates SAFE, the center photo shows blue QRB LED 2 alongside the RUNNING result of 60 from the log, and red STM LED 3 indicates FAULT_LATCHED.">
</p>

The center photo shows **QRB LED 2**. The terminal records the STM32’s **RUNNING** state at output **60**. [Original green photo](docs/evidence/demo-photos/seraph-safe.png) · [Original blue photo](docs/evidence/demo-photos/seraph-qrb-blue.png) · [Original red photo](docs/evidence/demo-photos/seraph-fault-latched.png)

<p align="center">
  <img src="docs/evidence/demo-photos/seraph-demo-terminal.png" width="630" alt="Live terminal output showing SAFE at zero, rejection of 61, RUNNING at 60, the sender link cut, FAULT_LATCHED at zero after 1,500 ms, and rejected ARM.">
</p>

## Run the demo

Connect the UNO Q over USB-C. From the repository root, build an app ZIP with Python 3.

```sh
python3 -B scripts/package_step3.py --output dist/Seraph-UNO-Q-app.zip
```

Import and start **Seraph Live** with Arduino App Lab or the UNO Q’s App CLI. Run the fault demo from the Mac. Stop and start the app before each repeat to clear the latch. [Setup, demo, and dashboard commands](docs/DEMO.md)

## Technical design

```mermaid
flowchart LR
    subgraph Linux["QRB2210 · Debian Linux"]
        Client["Python command client"]
        Watcher["Read-only watcher"]
    end
    Router["Arduino Router / Bridge"]
    subgraph MCU["STM32U585 · Arduino on Zephyr"]
        Handler["Versioned RPC handler"]
        Policy["C++ state machine"]
        Watchdog["Local watchdog thread"]
        LED["STM LED 3"]
    end
    Client <-->|"Command / acknowledgement"| Router
    Watcher <-->|"Passive snapshot"| Router
    Router <-->|"Typed RPC"| Handler
    Handler <-->|"Validate / report state"| Policy
    Watchdog -->|"Check expiry against MCU time"| Policy
    Watchdog -->|"Show MCU state"| LED
```

- **RPC.** `aegis.safety` takes five signed 32-bit fields and returns a fixed 11-field acknowledgement. Python checks the reply and reports success, rejection, or a communication error. Delivery is uncertain after a timeout, so the client never retries automatically.
- **Admission.** Commands that change state need the next request ID and an MCU tick no more than 500 ms old. Admitted mutations are spaced at least 20 ms apart, with an exception for STOP. SET requires RUNNING and respects the output range and per-command increase limit.
- **Expiry.** Linux targets a 250 ms heartbeat interval. A dedicated Zephyr thread checks the 1,500 ms lease against the MCU’s monotonic clock. Only an accepted heartbeat renews the lease.
- **Observation.** `aegis.snapshot` reads MCU state and heartbeat age without running expiry or renewing the lease. `aegis.watchdog_tick` exposes the expiry tick recorded by the watchdog thread.

[Architecture and trust boundary](docs/ARCHITECTURE.md) · [Wire format, states, and status codes](docs/STEP3.md) · [UNO Q datasheet](https://docs.arduino.cc/resources/datasheets/ABX00162-datasheet.pdf#page=19)

## Board results

In three hardware trials, two passive clients collected **2,271 snapshots** during the hold at output 60 and after the command sender terminated. Two trials also ran four Linux CPU workers. The MCU recorded expiry **1,500–1,501 ms** after the last accepted heartbeat. All three trials ended at zero with ARM rejected. [Timing and raw results](docs/QUALIFICATION.md)

The operator observed green → blue → steady red on STM LED 3. After a USB-C cable swap rebooted Linux, a manual app start restored SAFE at zero and ARM without a heartbeat was rejected. [Physical observation and recovery record](docs/evidence/seraph-visual-cable-recovery-20261210.jsonl)

The output is simulated. Worst-case MCU latency, electrical behavior during power loss, and board-wide Router failure remain unmeasured. Privileged Linux can reset or reflash the STM32 on the stock UNO Q, and an MCU reset clears the volatile latch.

## Applications

Use Seraph as a hardware test bed for command validation and host failure. The same separation could let a robot’s motion controller enforce speed limits, a greenhouse controller choose a local fallback when the scheduler disappears, or a test fixture enforce limits independently of the test runner. Each physical deployment needs its own fallback design and validation.

## Source and checks

The app is in [`apps/step3/`](apps/step3/), with the offline policy and protocol suite in [`tests/`](tests/).

```sh
python3 -B -m unittest discover -s tests -v
python3 -B scripts/compile_step3.py
```

The tests require `clang++` or `g++`. The compile command uses the pinned UNO Q toolchain. [Build details](docs/STEP3.md#validation-and-deployment) · [Verification history](docs/PROGRESS.md)
