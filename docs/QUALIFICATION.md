# Seraph timing under snapshot and Linux CPU load

The previous tests applied load to the Linux processor. These trials add work the STM32 must handle by running two passive snapshot clients at a target of 20 reads per second each. Both clients stay active after the command sender exits, so they also exercise the RPC path while the watchdog is waiting for expiry.

Each trial starts from a fresh Seraph Live app, ramps to simulated output 60, and holds that output for about 15 seconds with regular heartbeats. The sender then kills its own process with SIGKILL. The harness reads the watchdog thread's recorded trip tick before evaluating policy STATUS. It also requires the passive readers to have observed both RUNNING and FAULT_LATCHED. The trial ends with output zero and a rejected ARM.

## UNO Q results on 2026-12-10

| Trial | Linux CPU workers | Nice-priority CPU time | Passive snapshots | Largest heartbeat gap | MCU expiry |
| --- | ---: | ---: | ---: | ---: | ---: |
| Snapshot readers only | 0 | 0% | 757 | 252 ms | 1,500 ms |
| Snapshot readers and Linux load | 4 | 91.9% | 757 | 256 ms | 1,500 ms |
| Repeated combined load | 4 | 91.9% | 757 | 255 ms | 1,501 ms |

All three trials passed. Each accepted 67 heartbeats before the sender exited. The 2,271 successful reads include 112 snapshots of the latched state. The slowest observed snapshot call was 19.62 ms, measured on Linux and including transport and client overhead. Every trial ended with MCU fault cause HEARTBEAT_TIMEOUT, output zero, no active lease, and ARM rejected with status 9. [Raw board results](evidence/seraph-qual-uno-q-20261210.jsonl)

## Repeat the test

Start Seraph Live using the procedure in the [demo guide](DEMO.md). From the Mac, run the verifier against the selected board and its actual Seraph Live container:

```sh
python3 -B scripts/verify_step4_hardware.py \
  --serial "$SERAPH_SERIAL" --container "$SERAPH_CONTAINER" \
  --mode sigkill --snapshot-readers 2 --load-workers 4 --hold-seconds 15
```

The verifier starts its own read-only clients. Each trial intentionally leaves the board latched. To repeat it, stop and start the app through App CLI. For the standalone snapshot-load case, omit `--load-workers`. Output values and timing come from real MCU messages over Arduino Bridge.

## Physical observation and remaining checks

- A user observed STM LED 3 go green → blue → red and remain red. The MCU trip record for that run was 1,500 ms.
- The USB-C cable swap was followed by a fresh Linux boot. With no default app configured, the board returned with no app running. A manual Seraph Live start returned SAFE/0 with no lease, and ARM without a new heartbeat returned status 6. This checks post-reboot recovery. It does not measure the duration of the power interruption or what the pins did while USB was disconnected. [Visual and recovery results](evidence/seraph-visual-cable-recovery-20261210.jsonl)
- A board-wide Router outage needs a controlled setup and operator credentials. This board requires a password for service control. Its installed Router service also toggles board GPIOs during stop and startup, so a clean interprocessor outage test must account for those side effects. The earlier client-socket trials cover loss of a single client's connection to Router.

The timing results are sample observations on this board. A bounded stream of passive RPCs and Linux CPU load do not cover worst-case MCU interrupt or scheduler behavior. Physical signal timing and external actuator qualification require separate measurements.
