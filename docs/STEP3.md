# Step 3 — MCU-owned safety simulation

The live UNO Q results are in [PROGRESS.md](PROGRESS.md). The simulated output is an STM32-owned integer. Only STM LED 3 is driven. SAFE uses green, RUNNING blue, and FAULT_LATCHED red. QRB LED 2 is the separate Linux-controlled indicator.

## Invariants and transitions (defined before implementation)

- Boot enters SAFE, output 0, no heartbeat lease. Output is always 0 outside RUNNING and always in 0..60. SET takes an absolute requested output in the simulated 0..100 domain; 61..100 is rejected, never clamped. Positive increases greater than 10 are rejected; decreases to any nonnegative value are allowed. These checks run on the MCU regardless of Python validation.
- SAFE -> RUNNING requires an accepted ARM and a live heartbeat lease. ARM leaves output 0. RUNNING -> SAFE requires accepted STOP, sets output 0, and ends the lease. STOP in SAFE also ends the lease. A new HEARTBEAT is required before rearming.
- The first accepted HEARTBEAT starts the lease even in SAFE. Each accepted HEARTBEAT renews it. At elapsed **>=1500 ms**, either SAFE with an active lease or RUNNING enters FAULT_LATCHED, output 0. Ordinary commands, queries, malformed input, rejections, duplicates and rate violations never renew it. At the exact deadline, expiry wins over a newly arriving heartbeat or STOP.
- Startup registration failure or detected backwards MCU time also latches a fault. First fault wins: an already latched cause cannot be replaced. Fault transition zeros output and disables the lease. No exit from FAULT_LATCHED exists in the RPC protocol. Queries remain available; every mutation is rejected while latched. Booting new firmware/resetting the MCU constructs a new SAFE instance; this is a maintenance boundary, not a secure physical interlock.
- No implicit ARM, automatic retry, automatic resume, or automatic fault reset. Python app startup only queries status and stays alive. A separate explicit simulation runner owns the 250 ms heartbeat target and demonstration sequence.

## Scheduling and timing

The policy engine is ordinary C++ shared by firmware and deterministic host tests. Firmware supplies Zephyr `k_uptime_get()` (MCU monotonic 64-bit milliseconds, independent of Linux clocks). A dedicated priority-0 preemptible MCU thread checks expiry every nominal 1 ms; it starts before potentially blocking Bridge initialization. `provide_safe` callbacks and this thread serialize only bounded policy work with a Zephyr spinlock. No Bridge calls, GPIO, sleeping, or allocations occur under that lock. The thread alone updates LEDs after reading state. The sketch loop yields; it does not implement the watchdog.

The installed core has main priority 14, 15 preemptible priority levels, and 10,000 clock ticks/second. Priority/symbol compatibility must compile against the unchanged core. The 1500 ms policy boundary is exact in the engine; actual observation occurs on the next scheduled check. **1 ms polling is not a demonstrated worst-case bound.** Interrupt masking, kernel/driver failure, cooperative-thread starvation, parser faults, or clock failure can defeat this software watchdog. LED indication can lag the state snapshot. Physical deadline/jitter, stack headroom and scheduling under load require later hardware measurements. No independent hardware watchdog or external energy isolation is claimed.

The read-only `aegis.watchdog_tick()` endpoint returns -1 until the safety thread itself observes heartbeat expiry. It then returns the MCU tick of that transition modulo 2³¹. Reading it does not evaluate expiry, update the policy, or renew the lease. Use it before STATUS in the sender-exit test to distinguish autonomous expiry from expiry evaluated by an incoming request.

The Seraph Live build adds `aegis.snapshot()`. The five returned int32s are state, simulated output, fault, heartbeat age in milliseconds, and lease active (0 or 1). Heartbeat age is -1 when the lease is inactive. The snapshot reports the last policy state without running expiry, advancing the policy clock, or renewing any lease. The versioned `aegis.safety` endpoint and acknowledgement are unchanged.

## Versioned request and response

Endpoint: `aegis.safety(version, request_id, operation, value, observed_tick)`; all five fields are signed int32. Protocol version **1**; this new endpoint does not change Step 2's `aegis.command`.

| Operation | Code | Value / precondition |
| --- | --- | --- |
| STATUS | 0 | ID 0, value 0, tick 0; read-only snapshot (expiry is still evaluated) |
| HEARTBEAT | 1 | value 0; starts/renews lease in SAFE or RUNNING |
| ARM | 2 | value 0; SAFE with live lease only |
| SET | 3 | RUNNING; 0..100 domain, <=60, increase <=10 |
| STOP | 4 | value 0; SAFE or RUNNING, output 0, lease ended |

Every mutation requires exactly `last_id + 1`, positive through INT32_MAX. Duplicate, stale ID or skipped/out-of-order ID is rejected without consuming sequence. Correctly sequenced, fresh, admission-rate-valid mutations consume the ID even when operation/value/state is rejected; this prevents replay of that attempted operation. Only successful mutations increment `accepted_count`. The counter saturates; sequence never wraps. Exhaustion requires maintenance reboot; pending lease still expires.

`observed_tick` copies a recent STATUS/ACK MCU tick (`uptime & 0x7fffffff`); modulo-2^31 age must be <=500 ms. Older or future stamps are rejected. This handles the tick wrap but is not authentication: Linux can predict ticks, and a delayed request inside 500 ms is intentionally still eligible. Sequence prevents replay within this boot, not across resets; old packets delayed a full tick period and reboot replay are outside the guarantee. There is no cryptographic session identity.

Admitted mutations are separated by >=20 ms (at most 50/s); semantic rejections consume admission budget too. STOP is exempt from admission spacing to allow immediate safe shutdown, but still requires version, sequence and freshness. STATUS does not consume sequence, refresh heartbeat, or change output except mandatory expiry. Unbounded transport/query floods can still consume library/CPU resources; this is an application admission limit, not a proved DoS defense or output slew rate per second. Repeated +10 requests can reach 60 quickly while respecting the per-command rule.

ACK is a fixed 11-int32 array:

```text
[version, echoed_id, status, state, output, fault, last_id,
 accepted_count, heartbeat_age_ms, observed_tick, lease_active]
```

States: SAFE=0, RUNNING=1, FAULT_LATCHED=2. Faults: NONE=0, HEARTBEAT_TIMEOUT=1, STARTUP=2, CLOCK=3. Heartbeat age is -1 without an active lease, otherwise bounded/saturated to INT32_MAX. Fault output is always 0.

| Status | Meaning |
| --- | --- |
| 0 | Accepted operation / valid STATUS snapshot |
| 1 | Unsupported protocol version |
| 2 | Invalid sequence or malformed STATUS fields |
| 3 | Stale/future observed tick |
| 4 | Admission rate exceeded |
| 5 | Unsupported operation / nonzero reserved value |
| 6 | Wrong state / missing live heartbeat |
| 7 | Output outside 0..100 or above maximum 60 |
| 8 | Positive increase greater than 10 |
| 9 | Fault latched; mutation forbidden |

Precedence: evaluate local time/expiry first, then version, STATUS shape, latched fault, sequence, freshness, rate admission, consume sequence, operation/value/state/limits. First latched fault persists. A rejection cannot be represented as accepted execution. An ACK is a snapshot, not a promise that state remains unchanged after return.

Wrong wire types/arity/corrupt MessagePack may fail in RouterBridge/RPClite before the typed handler. No guarantee is made about their validation, crash resistance or execution bounds. Host tests cover typed int32 semantics and Python response validation, not deserializer fuzzing. No raw malformed-wire hardware test is planned without a separate safety review.

## Threat model and recovery boundary

Linux is untrusted for command policy and time. It can request excessive output, replay IDs, stop heartbeats, lie in its UI, and crash. Intact MCU policy rejects prohibited typed operations; MCU local expiry zeros the simulated output and latches. Linux can also send valid heartbeat/control requests deliberately: heartbeat is evidence of recent traffic, not OS trustworthiness or operator intent. No authentication, authorization, multi-client ownership, or malicious-heartbeat detection is provided. Use one command producer; racing clients can consume each other's sequence and cause rejection/expiry.

RouterBridge, RPClite, MsgPack, Arduino/Zephyr, MCU memory and time remain trusted. A compromised parser/kernel or corrupted firmware can bypass policy. Stock UNO Q Linux has MCU programming/reset capabilities; Linux-root can clear this volatile latch by reset or replace the entire firmware. The application has no remote RESET opcode, but this does **not** protect against those maintenance paths. No secure boot, persistent fault storage, locked debug/programming interface, independent power domain, physical reset button policy, or certified functional safety is asserted.

Recovery policy: stop testing on a latch; inspect cause and operator observations, remove the cause, then separately authorize the supported App Lab deployment/start sequence that reinitializes MCU firmware. Never automatically reset or retry. A bare MCU reset is not a supported replay procedure for `wait_linux_boot=app`. Hardware authorization is procedural only, not enforced against Linux-root by this software.

## Validation and deployment

The first Step 3 board deployment used the preserved October preflight package. The December validation record lists subsequent builds and live checks. App Lab boots and uploads one MCU sketch at a time.

### Recorded offline validation — 2026-10-24

- **24 C++ policy cases PASS**, running the actual `safety_policy.h` with injected MCU time, compiled with `-Wall -Wextra -Werror -fsanitize=undefined -fno-sanitize-recover=all`. Includes all transitions, 0/10/11/60/61/100/101 and int32 edges, every requested value -1..101 at each 0..60 ramp level, decreases, 1499/1500/1501 ms, renewal at 1499, expiry at renewal+1500, no feeding by commands/rejections/queries, fault precedence, no RPC recovery, 19/20 ms admission, 500/501 ms freshness, future timestamps, duplicate/skipped IDs, reserved fields, tick wrap, >32-bit uptime, backwards time, and 20,000 deterministic adversarial typed operations. These are host tests, not live MCU traffic.
- **11 Step 3 Python tests PASS**: wire shapes/int32 types, correlation, state/output/fault/lease consistency, operation-specific success, rejection, local guards, timeout delivery uncertainty/no retry, unsupported API fail-before-send, and exact five-argument order. Three use explicitly injected offline transport fixtures; production imports only the real Bridge. No test fixture is packaged in the app.
- **10 preserved Step 2 offline tests PASS** again. `unittest` reports **22 tests** because one wrapper executes the 24 C++ cases; do not count that wrapper as another independent safety case. Total named checks: 24 C++ + 11 Step 3 Python + 10 Step 2 Python, **45 PASS / 0 FAIL**.
- Python AST checks, manifest parsing, exact Step 2/3 dependency profile parity and CLI help passed. Baseline integrity verifier checks 14 files and all four Step 1/2 ZIP hashes/CRCs, plus source parity with deployed/preflight and verified snapshots.
- **Compile-only PASS**, host Arduino CLI 1.3.1, Zephyr 1.0.0, `arduino:zephyr:unoq:wait_linux_boot=app`, unchanged RouterBridge 0.4.3 and five pinned transitive libraries. **89,044 / 786,432 bytes program storage (11%); 38,448 / 262,144 bytes global RAM (14%); 223,696 bytes remaining.** Link map contains `safetyTask`, `handleSafety`, `safetyStack`, and RouterBridge `__loopHook`. Compile log: `/private/tmp/aegis-step3-compile-_kqmimuq/compile.log`. This is build evidence only; thread creation, scheduling and on-board loading remain unverified.
- The direct compile in `~/Desktop/Git projects/...` initially failed with assembler `junk at end of line, first unrecognized character is 'p'`. Saved assembly identified `.noinit./Users/.../Git projects/.../sketch.ino.0`: Zephyr's `K_THREAD_STACK_DEFINE` embeds `__FILE__` in an unquoted section name. `scripts/compile_step3.py` stages byte-identical sketch files under a new no-space `/private/tmp` path, checks parity before and after, and compiles without changing core flags/source. An intermediate save-temps diagnostic also encountered a sandbox temporary-file permission error; the diagnostic was rerun with permission. Neither failure touched the board.

Reproduce from the repository root, with the existing tools/dependencies already installed:

```sh
python3 -B scripts/verify_step2_baseline.py
python3 -B -m unittest discover -s tests -v
python3 -B scripts/compile_step3.py
python3 -B apps/step3/python/rpc_demo.py --help
# Exclusive creation; choose a NEW filename for subsequent snapshots:
python3 -B scripts/package_step3.py --output dist/AEGIS-step3-preflight-20261024.zip
```

The compile helper invokes only `compile`, no upload/install/update. The packager includes the policy header, manifest, pinned profile, sketch, three Python files, README and this document. ZIP entries have fixed metadata and ordering; existing destinations are refused. App Lab generates runtime startup configuration; no docker-compose override, additional dependency or pip install is needed. The future board import path should contain no spaces; confirm this before compilation.

### Not demonstrated offline

Hard deadline and jitter under load; high-priority/cooperative task interference; 2048-byte safety-thread stack headroom; runtime symbol loading; parser behavior on malformed types/arity/packets; power/reset/startup LED transients; real transport delays; physical LED color transitions; prolonged soak/flood resilience; failure of GPIO writes (Arduino API has no checked return here); corrupted clocks/memory; full INT32_MAX command-count/sequence exhaustion (guard inspected, not billions of calls executed). Startup Bridge initialization can block indefinitely while output remains SAFE/0. A healthy Python container alone does not prove MCU execution.

The tested 1500 ms predicate must not be represented as a proved physical worst-case cutoff. A stopped/hung MCU or privileged Linux reset/reflash can defeat this software-only latch. These limitations preclude any external actuator use.

### Board deployment and acceptance procedure

1. For a visual check, have an observer watch **STM LED 3**. Use the onboard-only setup with empty actuator headers. Reserve the timeout test for the end because it latches the simulated controller until a normal supported deployment reinitializes it.
2. Re-run baseline verification, Step 3 offline tests and compile-only check. Verify the prepared new ZIP's CRC, SHA-256 and every packaged app file against source. Keep all Step 1/2 ZIPs. Record the connected UNO Q serial locally, along with current services, Step 2 status and its source hashes.
3. If an app is running, stop its actual ID with `arduino-app-cli app stop <running-app-id>` and wait until App CLI and Docker both show it stopped. Preserve the imported app directory for restoration. Use the normal App CLI lifecycle to prepare the sketch for `wait_linux_boot=app`.
4. Package the current revision with `python3 -B scripts/package_step3.py --output dist/AEGIS-step3-demo.zip`. Import that ZIP through App Lab or the board CLI:

   ```sh
   AEGIS_ADB="$HOME/Library/Arduino15/packages/arduino/tools/adb/32.0.0/adb"
   "$AEGIS_ADB" -s "$AEGIS_BOARD_SERIAL" shell -T 'arduino-app-cli app import -' < dist/AEGIS-step3-demo.zip
   ```

   Set `AEGIS_BOARD_SERIAL` to the UNO Q serial listed by `"$AEGIS_ADB" devices -l`. Record the returned app ID and compare the imported files with the ZIP. The firmware includes `sketch/safety_policy.h`.
5. With the observer watching STM LED 3, execute board-side `arduino-app-cli app start <returned-Step3-ID> --verbose` once (equivalent to App Lab Run). Allow the normal pinned build/upload/startup marker/Linux startup. **Stop on error; no automatic retry.** Verify build numbers, upload completion, real startup STATUS ACK, process/container state, and logs. Expected initial state SAFE, output 0, fault NONE, no lease; physical LED green. Startup STATUS might race endpoint registration; investigate any error before a separately authorized retry.
6. Discover the imported main container by its actual app-path label. Verify its managed interpreter `/app/.cache/.venv/bin/python` and real Bridge timeout API. Use `docker exec <actual-container> /app/.cache/.venv/bin/python -B /app/python/rpc_demo.py status`; require version 1, consistent state fields, and no synthetic transport. This queries without arming or feeding.
7. Run the same command with `ramp-stop`. It sends HEARTBEAT, ARM, then absolute SET values 10..60, targeting a heartbeat each 250 ms, followed by STOP. Capture all JSON; require matching IDs, status 0, accepted-count progression, outputs <=60 with increases <=10, final SAFE/0/no lease. Physically expect green -> blue -> green. LED blue indicates RUNNING, not measurement of numeric output.
8. If all prior checks pass, exercise typed int32 rejection cases with the provided `rpc_client.call` and one producer. The following script is suitable inside the actual container with `docker exec -i -w /app/python <container> /app/.cache/.venv/bin/python -B -`. It stops on the first unexpected response:

   ```python
   import json, time
   from rpc_client import call
   def require(result, status):
       print(json.dumps(result, sort_keys=True), flush=True)
       assert result.get('ack', {}).get('status') == status, result
       assert result['result'] == ('success' if status == 0 else 'rejected'), result
       return result['ack']
   def snapshot():
       return require(call(), 0)
   def send(op, value=0, expected=0):
       time.sleep(.025)
       a = snapshot()
       return require(call(a['last_id']+1, op, value, a['observed_tick']), expected)
   a = snapshot()
   assert a['state'] == 0 and a['lease_active'] == 0
   send(1); send(2); send(3, 10)
   before = snapshot()
   send(3, 21, 8); send(3, 61, 7); send(99, 0, 5)
   a = snapshot()
   require(call(a['last_id'], 1, 0, a['observed_tick']), 2)  # duplicate
   require(call(a['last_id']+2, 1, 0, a['observed_tick']), 2)  # skipped ID
   require(call(a['last_id']+1, 1, 0, (a['observed_tick']-501) & 0x7fffffff), 3)
   after = snapshot()
   assert after['output'] == 10 and after['accepted_count'] == before['accepted_count']
   send(4)  # SAFE/0, lease ended
   ```

   If transport is slow enough for expiry, the test must fail/stop and report the fault; do not renew/reset speculatively. Sequence is consumed by the three semantic rejections, not by duplicate/skipped/stale checks. Rejected requests must not report success or increment accepted_count. This plan does not include live malformed-wire fuzzing.
9. From SAFE without a lease, run `rpc_demo.py timeout`. It ramps under heartbeat, then intentionally withholds heartbeat and queries after 1.6 seconds. Require FAULT_LATCHED/0/HEARTBEAT_TIMEOUT, physically RED. Capture MCU reported state and observer timing; this delayed poll alone does not prove a 1500 ms physical deadline. Measure timing separately before making any real-time claim. After the latch, use STATUS and typed HEARTBEAT/ARM/SET/STOP requests to verify status 9, unchanged output/count, and no recovery. Do not restart/reset to continue testing.
10. Recheck container identity, restart count, process and Router logs. Record real JSON and physical observations separately. To restore Step 2, stop Step 3 and run the preserved Step 2 app through App CLI. That deployment replaces the sketch and clears the volatile latch.

For autonomous expiry verification on the revision with the watchdog diagnostic, start from SAFE with no lease. In the imported app's managed Python container, run `rpc_demo.py watchdog-tick` and require -1. Run `rpc_demo.py sender-exit` and confirm the sender exits after the final RUNNING ACK without issuing STOP or another status query. After at least two seconds without any policy RPC, run `rpc_demo.py watchdog-tick` **before** STATUS. A recorded tick shows the MCU thread evaluated expiry before any subsequent policy query could do so. Compare it to the last accepted heartbeat tick modulo 2³¹, then confirm FAULT_LATCHED and output 0 using STATUS. That measures an observed MCU timing result for that run. It does not establish a worst-case timing bound or verify the physical LED.

From the Mac, the same checks are automated by `python3 -B scripts/verify_step3_hardware.py --serial <device-serial> --container <running-step3-container>`. It starts from a fresh SAFE deployment and leaves the simulated controller latched at zero. Use the container name shown by `docker ps` on the UNO Q.
