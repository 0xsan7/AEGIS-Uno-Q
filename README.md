# Seraph

Seraph is an **Arduino UNO Q proof of concept for hardware that can refuse a software command**. Linux requests changes over Arduino Bridge. The STM32 checks each request, owns the simulated output, and independently sets it to zero when the Linux heartbeat expires.

The project began as AEGIS. The name Seraph comes from the six-winged beings in Isaiah's vision. [Isaiah 6:2](https://www.biblegateway.com/passage/?search=Isaiah+6%3A2&version=NIV)

## What it does

- **Checks commands on the MCU.** The simulated output is limited to 0–60 and may increase by at most 10 per command. The MCU also rejects stale and out-of-sequence requests.
- **Stops on heartbeat loss.** The MCU records a fault, sets the output to zero, and refuses to rearm. A deliberate app restart clears this volatile fault latch. ARM still requires a fresh heartbeat.
- **Shows live state over USB.** A passive status endpoint reports the state, simulated output, heartbeat age, and fault cause. Reading it does not renew the heartbeat or trigger expiry.

## Try the demo

You need an Arduino UNO Q, a USB-C data cable, and Arduino App Lab or the board's App CLI. The only physical output is onboard **STM LED 3**. Build the importable app ZIP from a checkout with Python 3:

```sh
python3 -B scripts/package_step3.py --output dist/Seraph-UNO-Q-app.zip
```

Import the ZIP, start **Seraph Live**, and use the Mac demo script and watcher. The demo requests an invalid output, ramps through accepted values, disconnects its own Router connection, and shows the MCU refusing to rearm after a reconnect. STM LED 3 shows **green → blue → red**. [Setup and demo commands](docs/DEMO.md)

## Verified on the UNO Q

| Check | Observed result |
| --- | --- |
| Command validation | Accepted the ramp to 60, refused invalid requests, and returned to zero on STOP. |
| Sender exit and forced termination | Output fell to zero and the MCU latched the fault, including runs with Linux CPU load. |
| Passive RPC load | Three trials collected 2,271 valid snapshots. The MCU watchdog recorded expiry at **1,500–1,501 ms** after the last heartbeat. |
| Client connection loss | A fresh client could read the fault after reconnecting, and the MCU refused to rearm. |
| Physical indicator and reboot recovery | The operator observed green, blue, and steady red on STM LED 3. A USB-C cable swap produced a new Linux boot. Manually starting Seraph then returned SAFE at zero and ARM without a heartbeat was rejected. |

[Timing results](docs/QUALIFICATION.md) · [Physical observation and recovery record](docs/evidence/seraph-visual-cable-recovery-20261210.jsonl) · [Full verification history](docs/PROGRESS.md)

## Source and tests

- `apps/step3/` contains the current firmware, safety policy, and Linux app.
- `scripts/` contains the app packager, demo, live watcher, and hardware verification tools.
- `tests/` contains offline C++ policy and Python protocol checks. The repository root and `apps/step2/` preserve the earlier hardware milestones.

```sh
python3 -B -m unittest discover -s tests -v
```

The C++ tests require `clang++` or `g++`. Compile the firmware with `python3 -B scripts/compile_step3.py` using the pinned UNO Q toolchain. The historical baseline verifier also expects the original local archives. [Build and wire protocol](docs/STEP3.md) · [Step 2 baseline](baselines/README.md)

## Scope

The output is an integer in an onboard simulation. The timing figures are observations from bounded tests. Board-wide Router outage, electrical behavior during power loss, and worst-case MCU timing remain unverified. Linux retains its firmware deployment and reset capabilities on the stock UNO Q. Real equipment would require its own safety design and validation. [Architecture and threat model](docs/ARCHITECTURE.md)
