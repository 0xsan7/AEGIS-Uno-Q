# Step 4 — watchdog fault tests

Step 4 exercises the verified Step 3 firmware on the physical UNO Q. A Linux command sender ramps the simulated MCU output to 60, then exits normally or is killed with SIGKILL. The STM32 must clear its output to zero, latch the heartbeat fault, and refuse to rearm. The test uses the onboard LED simulation.

## What the test measures

The trial reads the MCU watchdog thread’s trip tick before calling the policy STATUS endpoint. The diagnostic cannot itself run the timeout logic. The difference between the trip tick and the last accepted heartbeat tick is the observed expiry interval in MCU milliseconds.

The 1,500–1,550 ms range is a test acceptance window for this demonstration. It includes the configured 1,500 ms timeout and a 50 ms observation allowance. It does not establish a worst-case timing bound. The load modes run two or four low-priority CPU workers on the UNO Q’s Linux processor. The workers are time-bounded and cleaned up at the end of the trial. The harness reports the Linux CPU time spent on nice-priority work, which checks that the load was active. This test does not saturate or measure the STM32’s own worst-case workload.

## UNO Q results on 2026-12-10

All five trials passed with the same Step 3 watchdog firmware. The MCU reported `FAULT_LATCHED`, simulated output 0, and heartbeat-timeout cause in every run. ARM returned status 9 in each trial.

| Sender stopped by | Linux CPU workers | Nice CPU time | Hold at 60 | Accepted heartbeats | Largest heartbeat gap | MCU expiry |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Normal exit | 0 | 0% | — | 7 | 252 ms | 1,500 ms |
| SIGKILL | 0 | 0% | — | 7 | 252 ms | 1,500 ms |
| SIGKILL | 2 | 48.3% | — | 7 | 251 ms | 1,500 ms |
| SIGKILL | 4 | 96.9% | 15.010 s | 67 | 253 ms | 1,500 ms |
| Normal exit | 4 | 88.9% | — | 7 | 252 ms | 1,500 ms |

The host date labels these results. Timing uses the MCU monotonic clock. Nice CPU time is the share of aggregate Linux CPU time from the trial’s `/proc/stat` samples. The forced-exit trials confirmed that the sender subprocess ended with signal 9 while the parent app and Router remained available. The recorded heartbeats, fault, and timing came from live Bridge replies. No direct LED observation was made during these trials. [Saved trial records](evidence/step4-uno-q-20261210.jsonl)

## Repeat on the board

Deploy the tested Step 3 app described in [STEP3.md](STEP3.md). From the Mac, use the serial reported by `adb devices -l` and the Step 3 container shown by `docker ps` on the UNO Q:

```sh
python3 -B scripts/verify_step4_hardware.py \
  --serial <uno-q-serial> --container <running-step3-container> \
  --mode sigkill --load-workers 4 --hold-seconds 15
```

For a normal sender exit, use `--mode exit`. For an idle trial, omit `--load-workers`. Without `--hold-seconds`, the sender exits after reaching 60. After a successful run, the board remains at output zero with the fault latched. For another independent trial, stop the Step 3 app and start the same app normally through App CLI. This reinitializes its volatile latch. Run one trial at a time and keep other command producers stopped.

For an in-person demo, watch **STM LED 3**. Expect green at startup, blue while the sender is active, and steady red after the sender exits and its lease expires. The separate Linux-controlled QRB LED does not report this state. The script validates the MCU’s reply and timing record. Visual LED confirmation requires observing the board.
