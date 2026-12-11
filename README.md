# Seraph

**A two-processor command guard on the Arduino UNO Q.** Linux can ask for a change. The STM32 decides whether to apply it and returns the simulated output to zero if the Linux heartbeat expires.

Seraph runs on a physical UNO Q. Python sends real Arduino Bridge requests, the STM32 returns acknowledgements, and the onboard **STM LED 3** shows the microcontroller’s state. The demo needs a USB-C data cable and Arduino App Lab or the board’s App CLI. It uses no external electronics or cloud services.

[Run the demo](#run-the-demo) · [Technical design](#technical-design) · [Board results](#what-we-measured-on-the-uno-q) · [Real-world applications](#where-this-design-could-be-used)

## What happens in the demo

1. **Green · SAFE.** The STM32 boots with output at zero. The Python app can read its state. Arming requires a fresh heartbeat.
2. **Blue · RUNNING.** After arming, the demo asks for an output of 61. The STM32 rejects it. The demo then ramps the output from 0 to 60 in steps of 10.
3. **Red · FAULT_LATCHED.** The demo disconnects its own command client. The STM32’s watchdog detects the missed heartbeat, sets output to zero, and keeps the fault latched.
4. **Still red after reconnect.** A fresh client can read the fault, and ARM is rejected. Stop and start the app through App Lab or App CLI to repeat the demo. The new instance starts at zero and requires a new heartbeat before it can arm.

The output is a number stored on the STM32. The LED shows the state. The watcher reads the output and fault directly from the MCU over Bridge.

### Live board photos and demo output

Watch **STM LED 3**, the third LED in the row marked `QRB 1 2 / STM 3 4`, near the lower-right corner of the board.

<p align="center">
  <img src="docs/evidence/demo-photos/seraph-demo-stages.png" width="720" alt="Three board photos. Green STM LED 3 indicates SAFE, the center photo shows blue QRB LED 2 alongside the RUNNING result of 60 from the log, and red STM LED 3 indicates FAULT_LATCHED.">
</p>

The center photo shows the blue **QRB LED 2**. The terminal below records the STM32 in **RUNNING** at simulated output **60**, the **1,500 ms** watchdog trip, and the rejected ARM after reconnect. [Original green photo](docs/evidence/demo-photos/seraph-safe.png) · [Original blue photo](docs/evidence/demo-photos/seraph-qrb-blue.png) · [Original red photo](docs/evidence/demo-photos/seraph-fault-latched.png)

<p align="center">
  <img src="docs/evidence/demo-photos/seraph-demo-terminal.png" width="630" alt="Live terminal output showing SAFE at zero, rejection of 61, RUNNING at 60, the sender link cut, FAULT_LATCHED at zero after 1,500 ms, and rejected ARM.">
</p>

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

The UNO Q pairs a Qualcomm Dragonwing QRB2210 running Debian Linux with an STM32U585 running the Arduino core on Zephyr. The processors communicate through Arduino Bridge. [Arduino UNO Q datasheet](https://docs.arduino.cc/resources/datasheets/ABX00162-datasheet.pdf#page=19)

| Mechanism | How Seraph implements it |
| --- | --- |
| **Command protocol** | `aegis.safety` accepts five signed 32-bit fields and returns an 11-field acknowledgement containing the echoed request ID, outcome, state, output, fault, and timing information. Python validates the response and reports success, rejection, or a communication error. A timeout leaves delivery uncertain, so the client does not automatically retry it. |
| **Admission checks** | Requests that change state use sequential IDs and a recently observed MCU tick. The MCU rejects duplicate or skipped IDs and timestamps more than 500 ms old. Ordinary admitted mutations are spaced at least 20 ms apart. STOP is exempt from that spacing. |
| **Output enforcement** | SET requires RUNNING. The MCU allows values through 60 and increases of at most 10 per command. A larger request is rejected. STOP zeros the output and ends the heartbeat lease. |
| **Independent expiry** | The sender targets a 250 ms heartbeat interval. A dedicated Zephyr thread checks the 1,500 ms lease against the STM32’s monotonic clock. It starts before Bridge initialization and checks expiry at a nominal 1 ms cadence. Only an accepted HEARTBEAT renews the lease. |
| **Passive observation** | `aegis.snapshot` reports state, output, fault, heartbeat age, and lease status without running expiry or refreshing the lease. `aegis.watchdog_tick` reports the transition tick recorded by the watchdog thread itself. |

[Architecture and trust boundary](docs/ARCHITECTURE.md) · [State machine, wire format, and rejection codes](docs/STEP3.md)

## What we measured on the UNO Q

| Physical-board check | Observed result |
| --- | --- |
| Command validation and STOP | The MCU accepted the ramp to 60, rejected invalid commands, and returned to zero on STOP. |
| Sender exit and forced termination | The output fell to zero and the fault latched, including runs with Linux CPU load. |
| Passive RPC load | Across three runs, two readers collected **2,271 valid snapshots**. The MCU thread recorded expiry **1,500–1,501 ms** after the last accepted heartbeat. Two runs also used four Linux CPU workers. |
| Loss of a client connection | A new client could read the fault after reconnecting. The MCU rejected ARM while latched. |
| LED sequence and restart | The operator saw green → blue → steady red. After a USB-C cable swap, Linux rebooted. A manual app start restored SAFE at zero, and ARM without a fresh heartbeat was rejected. |

The timing figures are elapsed time on the MCU in those runs. The tests read the watchdog’s trip record independently of policy STATUS, so a later command query could not cause the expiry being measured. Worst-case scheduling latency, electrical behavior during power loss, and a board-wide Router outage remain unmeasured. [Timing and raw trial data](docs/QUALIFICATION.md) · [LED and recovery record](docs/evidence/seraph-visual-cable-recovery-20261210.jsonl) · [Full verification history](docs/PROGRESS.md)

## Where this design could be used

Seraph is usable today as a teaching demo and a hardware test bed. It lets a team stop a command process or disconnect a client and observe how a separate processor responds to the failure.

| Example | How the separation could help |
| --- | --- |
| **Robot or camera positioning** | A Linux vision process proposes motion. A separate controller checks requested speed and operating state, and initiates a fallback if the host heartbeat expires. |
| **Environmental automation** | Linux handles scheduling and telemetry for greenhouse or building equipment. A local controller enforces equipment limits and selects a defined fallback if the host disappears. |
| **Industrial test fixtures** | A general-purpose computer runs the test sequence. A separate controller can enforce local limits and record why a command was refused or a run stopped. |

These examples describe the design pattern. Real equipment needs its own hazard analysis, hardware interlocks where required, and validation of the physical fallback. On the stock UNO Q, privileged Linux can reset or reflash the STM32, and the fault latch is volatile. A heartbeat proves recent traffic. Command authentication, power isolation, and a guaranteed cutoff deadline are outside the prototype’s scope.

## Run the demo

From the repository root, build an Arduino App Lab import archive with Python 3:

```sh
python3 -B scripts/package_step3.py --output dist/Seraph-UNO-Q-app.zip
```

Connect the UNO Q over USB, import the ZIP in App Lab, and run **Seraph Live**. Start the watcher and fault demo from the Mac using the board serial and the running app’s container name. [Exact setup and demo commands](docs/DEMO.md)

## Source and local checks

- [`apps/step3/`](apps/step3/) contains Seraph Live, including the C++ policy, Arduino sketch, and Python client.
- [`scripts/`](scripts/) contains the app packager, live watcher, fault demo, and hardware verification tools.
- [`tests/`](tests/) contains offline C++ policy tests and Python protocol tests. [`apps/step2/`](apps/step2/) preserves the earlier Bridge milestone.

```sh
python3 -B -m unittest discover -s tests -v
python3 -B scripts/compile_step3.py
```

The C++ tests require `clang++` or `g++`. The compile script expects the pinned UNO Q toolchain. [Build details](docs/STEP3.md#validation-and-deployment) · [Earlier baseline](baselines/README.md)

The project began as AEGIS. The name Seraph comes from the six-winged beings in Isaiah’s vision. [Isaiah 6:2](https://www.biblegateway.com/passage/?search=Isaiah+6%3A2&version=NIV)
