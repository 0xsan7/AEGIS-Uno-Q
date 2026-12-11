# Step 2 — real Linux-to-STM32 communication

## Current status and preserved baseline

**Step 1 and Step 2 hardware acceptance PASS (recorded 2026-10-24). Step 2 is ready to freeze as the verified typed RPC demonstration baseline; exclusions below remain NOT VERIFIED.**

The user confirmed exactly three green flashes followed by over ten seconds of steady green on **STM LED 3** after successful Step 1 deployment and Linux startup. The constant-blue **QRB LED 2** is a different LED. Step 2 lives in `apps/step2`, a separate App Lab root. Do not import the repository root as Step 2. See [PROGRESS.md](PROGRESS.md) for acceptance evidence and historical failures.

The final validation snapshot reports Step 2 running and the imported Step 1 app stopped. The user physically confirmed **STM LED 3 steady BLUE** after the real startup request ID 1/status 0 ACK; QRB LED 2 was explicitly excluded. Preserve the imported Step 1 app and all root Step 1 source. The original `dist/AEGIS-step1.zip` is preserved but contains an obsolete empty dependency list; do not overwrite or import it unchanged for restoration.

## Recorded final hardware results — 2026-10-24

Imported app: `user:app_import_3892091462`. Normal board deployment completed with `sketch updated`, Linux startup, and exit 0. Program storage/global RAM matched the audited **87,884 / 35,452 bytes**. The user confirmed **STM LED 3 turned steady BLUE**; the separate QRB LED 2 was not used.

| Existing test | Request (ID, command) | Actual decoded ACK (version, ID, status, LED, accepted count) | Exit | Result |
| --- | --- | --- | --- | --- |
| Initial startup smoke / physical blue | (1, 1) | (1, 1, 0, blue, 1) | App start 0 | **PASS** |
| Sequential green | (101, 0) | (1, 101, 0, green, 2) | 0 | **PASS** |
| Sequential blue / ID matching | (102, 1) | (1, 102, 0, blue, 3) | 0 | **PASS** |
| Unsupported command rejection | (103, 99) | (1, 103, 1, blue, 3) | 2 expected | **PASS** |
| Nonpositive ID rejection | (0, 0) | (1, 0, 2, blue, 3) | 2 expected | **PASS** |
| Malformed packets/types/arity | Not sent | No explicit supported safe test procedure | — | **SKIPPED / NOT VERIFIED** |

Final session: **4 new hardware RPC cases PASS, 0 FAIL, 1 malformed-input category skipped**. Including the earlier accepted startup smoke/physical check, **5 named hardware cases passed**. The prior **10 offline tests** are counted separately. The client verified every echoed ID/status/schema. Both rejections reported `rejected`, preserved ACK LED blue/count 3, and never reported success. Repeated green/blue and retained-color states were ACK-observed; only the initial physical blue observation was user-confirmed. RPC timings were not measured.

Container ID/start time and main Python PID stayed unchanged, with zero restarts, no OOM/state error, and no new application errors. No formal Docker healthcheck is configured. Router logs during tests showed only the four short-lived client connect/close pairs, with no continuing parser errors. Client INFO closure messages occurred after valid responses and normal exit. Earlier deployment-time parser messages were confined to RouterBridge's startup flush; earlier build/discovery diagnostics did not prevent the successful upload and ACK.

No malformed wire data, wrong types/arity, raw UART traffic, firmware changes, dependency updates, restart, reset, or manual GPIO operation was used for final validation. The optional absent-method test was not run in this final session. Missing-endpoint/cable-loss recovery, restart reliability, load/long-run behavior, malformed-input robustness, and any Step 3 safety claims remain unverified. See [PROGRESS.md](PROGRESS.md) for the actual full JSON responses and stability evidence. All ZIPs remain preserved snapshots; these Markdown records are newer than their bundled documentation.

## Audited implementation and compatibility

- Core/profile: `arduino:zephyr:unoq`, Zephyr **1.0.0**; identical to the verified Step 1 dependency profile.
- Pinned libraries: RouterBridge **0.4.3**, RPClite **0.3.1**, MsgPack **0.4.2**, ArxContainer **0.7.0**, ArxTypeTraits **0.3.2**, DebugLog **0.8.4**. These are the required direct/transitive dependencies. No new library/core versions are needed.
- App Lab's deployed FQBN adds **`wait_linux_boot=app`**. The compile-only audit explicitly used that same option. Keep the checked-in profile unchanged; normal App Lab selects the startup option. Do not substitute a bare MCU reset for its normal upload/start sequence.
- C++ uses `Bridge.begin()` and `Bridge.provide_safe("aegis.command", handleCommand)`. The core calls `__loopHook` after loop returns, and RouterBridge uses it to service safe handlers in sketch context. The compiled ELF includes that path.
- The handler uses fixed integer fields and bounded GPIO writes, with no delay or nested Bridge/Monitor call. Router owns its UART; AEGIS never opens Serial1 or `/dev/ttyHS1` directly.
- GPIO mapping is the same as proven Step 1: `LED3_R/G/B` map to STM32 PH10/PH11/PH12. HIGH is off, LOW is on. Step 2 starts green and switches to blue only after an accepted command 1. Startup failures can set red. QRB LEDs are not the test target.
- Python calls the real `arduino.app_utils.Bridge.call` and validates its response. `main.py` sends request ID **1**, command **1**, once, then stays in `App.run()`. There are no mocks, synthetic ACKs, fallback transports, periodic requests, or automatic retries.
- The deployed runtime is python-apps-base **0.13.1**, CPython **3.13.15**. Its real managed interpreter imported `arduino.app_utils.Bridge.call` with timeout support. Startup and four later documented demo requests exercised actual MCU transport; this is now runtime evidence, not only source inspection.

Official references: [Bridge API](https://docs.arduino.cc/software/app-lab/bridge/bridge-api), [RouterBridge 0.4.3](https://github.com/arduino-libraries/Arduino_RouterBridge/tree/0.4.3), [runtime image source revision](https://github.com/arduino/app-bricks-py/blob/c261ddea2206fc35617db8725f9f96112ec4e3ed/src/arduino/app_utils/bridge.py), [App CLI 0.14.0 lifecycle](https://github.com/arduino/arduino-app-cli/blob/v0.14.0/internal/orchestrator/orchestrator.go).

## Wire contract and limits

Endpoint: `aegis.command(request_id: int32, command: int32)`.

| Command / status | Meaning |
| --- | --- |
| Command 0 | Set STM LED 3 green |
| Command 1 | Set STM LED 3 blue |
| Other int32 command | Reject, status 1 (`unsupported_command`); preserve LED/count |
| Nonpositive request ID | Reject first, status 2 (`invalid_request_id`); preserve LED/count |
| Status 0 | Accepted |

The real MCU reply is a MessagePack array serialized from `std::array<int32_t, 5>`:

```text
[protocol_version=1, echoed_request_id, status, led_code, accepted_count]
```

LED code 0 is green, 1 blue. The count starts at zero, increments on every acceptance, and saturates at INT32_MAX. Reused IDs are not deduplicated. The Python decoder requires five int32 values, version 1, the requested ID, the contract's expected status, valid LED/count, and the requested color for success. Wrong types/arity are RPC-library errors, not application rejections.

The request timeout defaults to 3 seconds, within a client-enforced range `(0, 10]`. It is not a total wall-clock bound: initial runtime connection has a separate timeout (5 seconds in the inspected image source). MCU `Bridge.begin()` and registration may block; no bounded MCU startup/recovery claim is made. The first Python request can race endpoint readiness. Stop on unexplained errors and inspect logs before an explicitly approved retry.

Success/rejection includes `ack` only after a real Bridge response passes validation. Errors yield no invented ACK. Import/signature failures report `delivery: not_sent`; errors after entering Bridge report `delivery: unknown`, because the MCU may already have changed its output. Container status `running` alone cannot establish RPC success: the existing entry point stays alive even if its one request fails.

The optional MCU startup message is a best-effort `mon/write` notification; its absence alone is not failure. A steady LED or accepted ACK proves neither continuing health nor a safety policy. No heartbeat, authentication, replay protection, or Step 3 controller is implemented.

## Non-flashing validation

From the current repository root:

```sh
python3 -B -m unittest discover -s tests -v
python3 -B apps/step2/python/rpc_demo.py --help
AEGIS_CLI='/Applications/Arduino IDE.app/Contents/Resources/app/lib/backend/resources/arduino-cli'
"$AEGIS_CLI" compile --profile default --board-options wait_linux_boot=app \
  --warnings all --jobs 2 --build-path /tmp/aegis-step2-profile-build apps/step2/sketch
```

Recorded 2026-10-24: **10 offline tests PASS**, AST parsing of all three Python files PASS, YAML/profile parity PASS, host Arduino CLI 1.3.1 profile compile exit 0. Program: **87,884 / 786,432 bytes (11%)**. Globals: **35,452 / 262,144 bytes (13%)**, **226,692 bytes** left for locals. The linked handler/safe-hook inspection is static evidence. These checks do not send RPC or verify hardware. Board App CLI/daemon 0.14.0 and Arduino CLI 1.5.1 were observed read-only.

## Package without overwriting preserved archives

The existing Step 2 ZIP passes CRC and its application logic/profile match source, but its bundled README/docs predate this audit. The existing Step 1 ZIP has an outdated profile. Preserve both original ZIPs.

The packaging helper now uses exclusive creation and refuses an existing output path. To make a new reviewable bundle:

```sh
python3 -B scripts/package_step2.py --output dist/AEGIS-step2-preflight-20261024.zip
```

This packages seven app files plus `docs/STEP2.md`, `docs/PROGRESS.md`, and `docs/HARDWARE_SETUP.md`, with `app.yaml` at the ZIP root. Verify CRC and that app files match source. Use a new filename for any later rebuild; never overwrite a preserved ZIP without approval. Bare invocation still targets `dist/AEGIS-step2.zip` and will refuse it when it exists.

## Hardware deployment plan — explicit approval required

This is the reusable procedure, not permission for another deployment. It was executed once with separate approval for the successful Step 2 deployment recorded above. Final validation issued no additional deployment or lifecycle action.

1. Confirm the selected board and preserve the existing imported **AEGIS** Step 1 app. Record its source/profile hashes from PROGRESS.md. Check live app status; if Step 1 is running, stop it through App Lab's **Stop** control or the command below, then wait for both App CLI and Docker to show it stopped. Do not use the combined `app restart`, which previously hit a transient already-running error.
2. Import the new separately named Step 2 ZIP in Arduino App Lab: open an app, choose **▼ beside its name → Import App → Import from computer**, select the new ZIP, then **Open**. Open **AEGIS Step 2**, confirm its manifest/Python/sketch/profile match the audited files, and preserve any existing app on a name conflict.
3. **Step 2 Run replaces the STM32's active Step 1 sketch.** The board cannot execute both sketches simultaneously. It does not delete the saved Step 1 app, but its Linux container must not compete with the Step 2 app. Get approval and have the observer watch **STM LED 3** before Run, not QRB LED 2.
4. Click **Run**. Normal App Lab compiles with `wait_linux_boot=app`, uploads through the supported toolchain (including its startup marker), and starts Python. Keep USB connected. Do not manually reset, change GPIOs, write startup markers, update the core, or open Router's UART. Stop on deployment errors; no automatic retry.
5. Require successful MCU build/upload, Linux startup, and live app/container status. Inspect all startup and transport errors; record their exact messages and explain any tool-shutdown noise rather than silently ignoring it.
6. Capture the startup request/result JSON: ID **1**, command **1**, `result: success`, ACK version **1**, request ID **1**, status **0**, LED `blue`, accepted_count **at least 1**. The example below describes required values; it is not an observed hardware result.
7. Require the user's physical observation that **STM LED 3 turns blue**, preferably from its green setup state. Main/Python logs, a color string, or QRB LED 2 blue alone do not pass. Do not run additional tests until this first real ACK plus physical blue passes.

Supported board-side commands, only after approval (paths/IDs returned by import must be used):

```sh
arduino-app-cli app ps --all
# Only if the saved Step 1 app is currently running:
arduino-app-cli app stop user:app_import_1111026988
# Wait for stopped status before starting Step 2.
# The same official importer accepts the ZIP from stdin over ADB:
# adb -s <confirmed-device> shell -T 'arduino-app-cli app import -' < <new-step2.zip>
# Record the returned STEP2_APP_ID; do not guess it.
arduino-app-cli app start <STEP2_APP_ID> --verbose
arduino-app-cli app ps --all
arduino-app-cli app logs <STEP2_APP_ID> --tail 100
```

## Smoke and repeated tests in the actual UNO Q runtime

The original Step 2 entry point itself is the ID-1 smoke test. Leave it unchanged. After approved deployment and first physical acceptance, use the existing demo for repeated tests **without editing any source or restarting the MCU**.

In the board shell, set `STEP2_APP_DIR` to the actual imported app directory returned/confirmed during import. Discover the single main container by its app-path label; require exactly one running match before proceeding. The commands below document the runtime discovery used for validation; do not rerun them as new hardware tests without authorization:

```sh
STEP2_APP_DIR='/home/arduino/ArduinoApps/<actual-imported-Step-2-directory>'
docker ps --filter "label=cc.arduino.app.path=$STEP2_APP_DIR" \
  --filter label=cc.arduino.app.main=true --format '{{.Names}}'
STEP2_CONTAINER='<the one confirmed running main-container name>'
docker inspect "$STEP2_CONTAINER" --format '{{.State.Status}} {{.Config.Image}}'
docker top "$STEP2_CONTAINER" -eo pid,comm,args
# Confirm the managed interpreter and real timeout API; this sends no RPC.
docker exec "$STEP2_CONTAINER" /app/.cache/.venv/bin/python -B -c \
  'import inspect; from arduino.app_utils import Bridge; print(inspect.signature(Bridge.call))'
```

If the interpreter/module is absent, stop and report the exact error; do not install a substitute Arduino package. The managed `.cache/.venv/bin/python` path comes from the inspected App Lab launcher and previous working app; verify its presence for the new app before using it.

Run each command separately, inspect its real JSON/exit status, and allow time for the observer to report the color:

```sh
docker exec "$STEP2_CONTAINER" /app/.cache/.venv/bin/python -B /app/python/rpc_demo.py green --request-id 101
docker exec "$STEP2_CONTAINER" /app/.cache/.venv/bin/python -B /app/python/rpc_demo.py blue --request-id 102
docker exec "$STEP2_CONTAINER" /app/.cache/.venv/bin/python -B /app/python/rpc_demo.py reject --request-id 103
docker exec "$STEP2_CONTAINER" /app/.cache/.venv/bin/python -B /app/python/rpc_demo.py green --request-id 0
```

| Test | Required real result | Physical / state evidence |
| --- | --- | --- |
| Startup ID 1, blue | success, ACK ID 1/status 0 | STM LED 3 blue |
| ID 101, green | success, status 0, exit 0 | green |
| ID 102, blue | success, status 0, exit 0 | blue; accepted count exactly one above ID 101 |
| ID 103, reject/99 | rejected, status 1, exit 2 | blue retained; count unchanged from ID 102 |
| ID 0, green | rejected, status 2, exit 2 | blue retained; count unchanged |

The demo exits 0 for success, 2 for MCU rejection, 3 for communication error, 4 for invalid local input. Only the known rejection tests should exit 2. Stop on any unexpected result; inspect before retrying. Repeated tests are actual Bridge traffic and require the approved hardware-test phase.

For a later approved missing-endpoint test, use an intentionally nonexistent method name in a separate Python invocation; no sketch replacement, Router stop, or source edit is necessary:

```sh
docker exec -w /app/python "$STEP2_CONTAINER" /app/.cache/.venv/bin/python -B -c \
'import json; import rpc_client; rpc_client.METHOD="aegis.audit_missing_endpoint"; r=rpc_client.send_command(1,104); print(json.dumps(r,sort_keys=True),flush=True); raise SystemExit(3 if r.get("result")=="communication_error" and "ack" not in r else 1)'
```

Require a real missing-method/timeout error, no success/ACK, exit 3, and no LED change. This selects the method sent to the real Bridge, not a mock response. Record it as an absent-method check; it does not prove cable-loss recovery or that the existing `aegis.command` endpoint was removed. Initial connection time may exceed the per-request timeout as described above.

## Restore verified Step 1

After approval, stop Step 2 normally and wait for stopped App CLI/Docker state. Start the existing saved **AEGIS** app whose four source/profile hashes match PROGRESS.md:

```sh
arduino-app-cli app stop <STEP2_APP_ID>
# Confirm stopped, then:
arduino-app-cli app start user:app_import_1111026988 --verbose
```

This recompiles/re-uploads verified Step 1 through normal tooling and starts its Linux app. Have the user watch STM LED 3 for three green flashes and steady green. Do not use `arduino-reset`, manual startup-marker writes, a competing container, or the stale preserved Step 1 ZIP. If the saved app is missing or altered, obtain approval to create a new corrected Step 1 archive from the verified source/profile; preserve the original ZIP.

## Acceptance record

Step 2 is **hardware-verified for the typed RPC milestone** using successful deployment, a real ID-1/status-0 ACK, user-confirmed STM LED 3 blue, and four passing sequential/rejection cases. Keep the explicit exclusions above when freezing the baseline. Record future checks as PASS / FAIL / NOT VERIFIED with actual JSON/logs and distinct physical evidence. Step 3 requires a separate instruction; none was implemented.
