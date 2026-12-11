# Progress

## 2026-12-10 — Physical LED and USB-C recovery

- The user confirmed STM LED 3 went green → blue → red and was steady red at the end. The live demo held RUNNING at simulated output 60 long enough to observe blue. The MCU recorded expiry 1,500 ms after the last heartbeat, output zero and ARM rejected with status 9.
- After the user swapped the USB-C cable, USB data worked and Linux reported a new boot ID and 27.42 seconds of uptime. Arduino Router was active and no app started automatically because no default app was configured. This verifies a real Linux reboot across the swap. The interval without power and the electrical behavior during the swap were not measured.
- A manual Seraph Live start returned SAFE at zero with no lease, no fault, and a watchdog trip tick of -1. A second snapshot two seconds later was still SAFE. ARM without a new heartbeat was rejected with status 6 and the output stayed at zero. The board was left running in SAFE with no active lease.

[Visual confirmation and live recovery evidence](evidence/seraph-visual-cable-recovery-20261210.jsonl)

---

## 2026-12-10 — Step 7 timing under passive MCU RPC load

- Extended the hardware verifier with up to two 20 Hz passive snapshot readers. They remain active through sender death and MCU expiry and confirm both RUNNING and FAULT_LATCHED. The test uses the same deployed Seraph Live app.
- Three live SIGKILL trials passed after about 15 seconds at simulated output 60 and 67 accepted heartbeats per run. Expiry was 1,500, 1,500, and 1,501 MCU ms. Each trial cleared output to zero and rejected ARM. Two trials additionally measured 91.9% nice-priority Linux CPU time with four workers.
- Across 2,271 valid snapshot replies, 112 showed FAULT_LATCHED. The largest heartbeat gap was 256 ms and the largest snapshot round trip was 19.62 ms. These are bounded-load samples. The offline test suite and Step 2 baseline checks also passed.
- Checked the Router unit and board permissions. Service control requires an interactive password, and the installed unit toggles GPIOs on stop/start. A no-interaction board reboot is also unavailable. Whole-Router outage, physical LED observation and power-cycle behavior remain outstanding.

See [timing procedure and results](QUALIFICATION.md) and [raw trial records](evidence/seraph-qual-uno-q-20261210.jsonl).

---

## 2026-12-10 — Seraph Live status display and local release

The current local project and demo use **Seraph**, inspired by the name discussed during planning. The verified AEGIS baselines and previous board imports are available under their original names. The checkout path and GitHub repository retain the historical name.

- Added the MCU's passive `aegis.snapshot()` endpoint and the Mac `scripts/watch_mcu.py` display. Snapshot reads never execute expiry or change the policy. Ordinary policy STATUS retains its existing behavior. The MCU policy tests now include a snapshot read at the expiry boundary and verify that only the following policy tick changes state.
- Host and board builds passed at 94,500 flash bytes and 40,344 bytes of global RAM. The board import passed all nine file hashes and the Seraph Live app started normally. The offline suite passed 25 C++ policy cases and 21 Python protocol checks, reported as 22 unittest methods including the C++ wrapper. The Step 2 baseline verifier passed.
- The final live demo transmitted real Bridge requests while the watcher polled the passive endpoint. All 32 samples succeeded (11 SAFE, 17 RUNNING, four FAULT_LATCHED). Output 60 was observed during RUNNING. After client loss the independent watchdog measured 1,500 ms, output fell to zero, and ARM returned status 9. The unavailable-source test returned exit 2 and emitted an unavailable record without any state data.
- The local kit includes the tested app, two Mac tools and the live test evidence. The board is running Seraph Live in FAULT_LATCHED at zero. Physical LED observation, full reboot, power cycle, and broader fault qualification remain open. No public release was published.

See [the demo and watcher instructions](DEMO.md).

---

## 2026-12-10 — Step 5 link loss, restart, and final demo

**Live pass for client transport loss, fresh-client reconnect, latched rejection, and supported App CLI restart.** The Step 3 firmware and pinned libraries are the same tested revision.

- The demo first rejected an output request of 61 (status 7), then reached simulated output 60 using valid requests. It cut the sender's Unix-socket relay to Arduino Router. The original client reported a timeout on the first run and a broken pipe on the second, with no ACK and unknown delivery in both.
- On both runs, a new process connected directly to the live Router and read the thread's trip tick. The elapsed interval was 1,500 MCU ms. The subsequent policy status reported FAULT_LATCHED, heartbeat timeout, zero output and no lease. ARM returned status 9. The observed sequence and accepted count remained unchanged after the cut.
- A deliberate separate App CLI stop and start restored SAFE/0 with counters reset and trip tick -1. ARM without a fresh heartbeat returned status 6 and left output 0 with no lease. The next full demo armed with a fresh lease and again reproduced the fault.
- Added the streaming terminal demo and packaged the already-tested board app with the scripts and evidence. No remote release was published. Full reboot was unavailable through ADB (`error: closed`) and the system reboot requires an interactive password. Cold power-cycle and direct LED observation remain open. This test targeted one client connection while Router stayed active.

See [the Step 5 guide](STEP5.md) and [the live results](evidence/step5-uno-q-20261210.jsonl).

---

## 2026-12-10 — Step 4 watchdog fault tests

**Five physical UNO Q fault trials passed.** The app ran the same Step 3 firmware from the verified bundle. App CLI stop/start between trials restored SAFE. Each run reached simulated output 60, then ended the command sender and observed autonomous expiry at 1,500 MCU ms. The MCU latched at output zero and refused ARM with status 9 every time.

- Tested normal sender exit and SIGKILL of the test sender on the existing app's managed Python runtime. The Router and passive app stayed available during the faults.
- Tested idle runs, two and four bounded Linux CPU workers, and a 15.010 s hold at 60 under four workers. That run accepted 67 heartbeats with a maximum gap of 253 ms and measured 96.9% nice-priority CPU time. Each trip tick was read before any post-exit request could evaluate the timeout.
- Added `scripts/verify_step4_hardware.py` and [the procedure and per-trial results](STEP4.md). The host and embedded Python source syntax passed. The existing offline suite and Step 2 baseline verifier also passed.
- The board was left running at simulated output zero in FAULT_LATCHED. Physical LED observation, hard timing limits, malformed-wire behavior, and external actuator testing remain open. The CPU load exercised Linux, and the measurements do not establish worst-case behavior on the STM32.

---

## 2026-12-10 — Live Step 3 deployment and autonomous timeout

**Passed on the UNO Q:** firmware build and upload, Python startup, real Bridge RPC, bounded output and STOP, typed rejections, and MCU-thread expiry after the Linux command sender exited. The output is a simulated integer. Visual inspection of the Step 3 LED colors remains open.

- Located the active checkout under `Desktop/Git projects/AEGIS`. The UNO Q enumerated over USB with App CLI and daemon 0.14.0 and active Arduino Router. Arduino IDE was running on the Mac. The installed board CLI handled import, compile, upload and startup. No desktop App Lab installation was needed.
- The October Step 2 baseline verifier passed for 14 files and four archives. The imported Step 2 source and profile hashes matched the local baseline. Step 1 and Step 2 implementation files were preserved.
- The original Step 3 preflight archive reproduced byte-for-byte and all nine imported files matched it. The first deployment compiled to 89,044 bytes of flash and 38,448 bytes of global RAM. The original app returned a real SAFE/0 startup reply, performed the ramp and STOP, rejected all six documented invalid requests, and reported a timeout latch at the next status poll. That poll could itself evaluate expiry, so a second test was needed to show autonomous timeout.
- Added `aegis.watchdog_tick()`, a read-only MCU diagnostic. Only the high-priority safety thread can record a trip tick. Reading it cannot evaluate policy or renew the lease. Added the Linux `sender-exit` demo and `scripts/verify_step3_hardware.py` so the test can repeat over USB.
- The updated revision passed all 45 named offline checks (22 unittest methods, including the C++ wrapper) and host and board compilation. Both builds used 91,884 bytes of flash and 39,476 bytes of global RAM. Board upload and Python startup succeeded. All nine imported files matched the watchdog test archive, SHA-256 `7ff94bbb296963a6ae4b4e61b4bfea7b9bfdb811fd7869cc8c9c1f4c8c707ba2`.

| Live check on the updated revision | Observed result |
| --- | --- |
| Reply before arming | Watchdog trip tick -1. Startup status SAFE, output 0, no active lease |
| Normal ramp and STOP | Accepted levels 10, 20, 30, 40, 50 and 60. STOP returned SAFE/0, no lease, accepted count 15 |
| Six invalid requests | Increase, upper bound, unknown operation, duplicate ID, skipped ID and stale timestamp rejected. Output stayed at 10 and accepted count at 18 throughout |
| Linux sender exited while RUNNING at 60 | Last heartbeat at MCU tick 25,470. The independent safety thread recorded a trip at tick 26,971, **1,501 MCU ms** later. The diagnostic was read before the first subsequent policy status query |
| Latched state | FAULT_LATCHED, HEARTBEAT_TIMEOUT, output 0, no lease. Heartbeat, ARM, SET and STOP each returned status 9. Last ID 36 and accepted count 33 stayed fixed |

The watchdog build is intentionally left running in FAULT_LATCHED with simulated output zero. Direct LED observation, timing under load, hardware watchdog behavior, external actuators, and malformed-wire handling are outside this evidence. The measured interval is one MCU-side observation. The board's wall clock reported October even though the Mac session was December 10; timing came from MCU uptime and the date label uses the Mac. The previous board app and preserved Step 1/2 archives are still available.

---

## 2026-10-24 — Step 2 preserved; Step 3 implemented and validated offline

Status: **Step 1 and Step 2 hardware PASS retained. Step 3 offline/compile PASS; hardware NOT VERIFIED. No Step 3 deployment or Step 4 work.**

### Baseline preservation

- Re-read final Step 2 acceptance: 5 hardware cases passed, 0 failed; user-confirmed STM LED 3 blue; 10 offline checks. Malformed-wire tests remain unperformed. No new physical observation or Step 2 RPC test is claimed.
- All six imported Step 2 app/profile hashes were re-read over ADB and match local files and the deployed preflight ZIP. Four root Step 1 files and all Step 2 firmware/Python/dependency files remain unchanged. The existing three ZIPs still match recorded SHA-256 and pass CRC.
- Created a new, separately named `dist/AEGIS-step2-verified-20261024.zip`, SHA-256 `f836f1ad8d8bd2329b530a099683b9d82fb77c7a15c5a304aa346560a3064ea5`, containing unchanged Step 2 app files and final acceptance documentation. No existing ZIP overwritten. `baselines/step2-verified-20261024.json` and `scripts/verify_step2_baseline.py` record/check 14 files, four ZIPs and app/archive parity. See [baseline record](../baselines/README.md).
- Five existing uncommitted preparation/doc edits were retained. Recommended separate commit `Freeze Step 2 hardware-verified RPC baseline` and annotated tag `aegis-step2-verified-20261024`, followed by a separate Step 3 commit. No commit, tag or push performed. Archives remain ignored local artifacts and need independent backup; this is not a hermetic or signed release.
- Read-only status: Step 2 app `user:app_import_3892091462` remains running, container ID/start time/PID 11643 unchanged, restart count 0, no OOM/error. Registry image digest recorded in baseline manifest. Step 1 remains stopped. No board RPC, lifecycle, upload, reset, network or GPIO action during this work.

### Step 3 implementation and evidence

- Separate `apps/step3/`, preserving Step 1/2 logic. Architecture and invariants defined before implementation in [STEP3.md](STEP3.md). Versioned `aegis.safety` endpoint; SAFE/RUNNING/FAULT_LATCHED; simulated integer output 0..60 within requested domain 0..100; positive increase <=10; explicit ARM/STOP; MCU-owned 1500 ms heartbeat expiry; no RPC fault reset. Only onboard STM LED 3 is driven. No external actuator pins.
- A dedicated Zephyr priority-0 thread checks the same C++ policy tested on the host; expiry does not depend on Linux, sketch loop completion or Bridge response. Spinlocked policy work is bounded and allocation-free. Actual scheduler delay, kernel/parser failures and physical timing remain unverified; this is not an independent hardware watchdog.
- Strict next-ID matching, 500 ms MCU-tick freshness and >=20 ms mutation admission (valid STOP exempt) are enforced on the MCU. Semantic rejections consume sequence but not accepted_count; failed admission/sequence/freshness do not consume IDs. Heartbeat target 250 ms is implemented in the explicit Python simulation runner. Passive app startup never arms or feeds automatically; no retries or automatic recovery.
- **24 C++ policy cases PASS**, including boundary/cross-product tests and 20,000 deterministic adversarial typed operations under undefined-behavior sanitizer. **11 Step 3 Python checks PASS**, including synthetic transport/error tests. **10 preserved Step 2 offline checks PASS**. Unittest reports 22 methods because one wrapper runs the 24 C++ cases: **45 named checks total, 0 failures**, not 22+24. None is a hardware test.
- Syntax, YAML/profile parity and CLI help checks passed. Dependency metadata is byte-identical to Step 2: Zephyr 1.0.0; RouterBridge 0.4.3, RPClite 0.3.1, MsgPack 0.4.2, ArxContainer 0.7.0, ArxTypeTraits 0.3.2, DebugLog 0.8.4. No install/update.
- **Compile-only PASS:** Arduino CLI 1.3.1, `arduino:zephyr:unoq:wait_linux_boot=app`; **89,044 bytes program (11%), 38,448 bytes global RAM (14%), 223,696 bytes remaining**. Log `/private/tmp/aegis-step3-compile-_kqmimuq/compile.log`; linked policy/handler/safety task/loop hook inspected. No upload.
- Direct compilation initially hit an installed Zephyr stack-section macro bug with the space in `Git projects`. The saved assembler line identified the cause. `scripts/compile_step3.py` now copies byte-identical sketch files into a fresh no-space temporary path, checks parity and compiles there, preserving core/profile/firmware logic. No speculative dependency fix was applied.
- `scripts/package_step3.py` creates a new deterministic App Lab archive and refuses overwrite. Future deployment and typed rejection/timeout acceptance commands are documented, require explicit approval and are not executed here.
- Prepared `dist/AEGIS-step3-preflight-20261024.zip`, SHA-256 `8579a8ea4a11e168a0abcd8a6d4d095c5c0fe70c4d0123a7ba41d58b7c65441f`. All nine members match current app/docs source, CRC passed, a separate temporary rebuild was byte-identical, and an overwrite attempt against that temporary copy was correctly refused. Final firmware source still matches the successful compile staging copy. No import or deployment.

### Open limits / deployment gate

No physical Step 3 LED, upload, actual Bridge response, heartbeat deadline/jitter, thread stack headroom, load/flood, malformed-wire, restart or power-loss validation has occurred. Full INT32_MAX exhaustion is guard-reviewed, not billions-of-requests tested. MCU reset/reflash clears the software latch; Linux-root retains those board capabilities. A malicious Linux process can send valid heartbeats, so liveness is not trust. No external actuator use is authorized or supported. **Stop for explicit approval before stopping Step 2 or deploying Step 3.**

## 2026-10-24 — Step 2 physical acceptance and final hardware RPC validation

Status: **Step 1 hardware PASS. Step 2 hardware PASS for the typed command/acknowledgement milestone; ready to freeze as a verified baseline with the limits below. No Step 3 work.**

This record supersedes earlier Step 2 `NOT VERIFIED` statements. Earlier preparation/build entries and immutable archives remain historical evidence. No baseline commit, tag, or GitHub push was performed by this validation.

### Confirmed deployment and physical observation

- Imported app: `user:app_import_3892091462` (AEGIS Step 2). The approved ZIP `dist/AEGIS-step2-preflight-20261024.zip` passed CRC and its ten imported files matched byte-for-byte before deployment. ZIP SHA-256: `912fc8fd091817f6907b6d1715bd2fee0265979757090e8359a77cc540228a5c`.
- Normal board App CLI deployment exited **0**, reported `sketch updated`, then `App "AEGIS Step 2" started successfully`. It used Zephyr **1.0.0**, FQBN **`arduino:zephyr:unoq:wait_linux_boot=app`**, and the six unchanged pinned libraries. Board compilation reported **87,884 bytes program storage** and **35,452 bytes global RAM** (226,692 bytes left for locals).
- The actual app runtime is CPython **3.13.15**, python-apps-base **0.13.1**, with the real `arduino.app_utils.Bridge.call(method_name, *params, timeout=...)`. The startup call was `aegis.command(1, 1)` and returned the real decoded ACK shown below: ID **1**, status **0**, version **1**, blue, accepted count **1**. No offline fixture or mock was used.
- **Physical PASS: the user explicitly confirmed STM LED 3 turned steady BLUE. QRB LED 2 was not used for confirmation.** This satisfies the Step 2 physical output criterion together with the actual request/ACK and successful deployment/runtime evidence.
- Deployment diagnostics included a missing bootloader-artifact message, normal flash alignment padding/extra erase-range warning, and discovery-helper shutdown/EOF messages. Deployment nevertheless exited 0. Router parser errors were confined to MCU startup before the first ACK and were consistent with RouterBridge 0.4.3's deliberate text flush before its MessagePack transport starts. No continuing parse errors appeared after successful initialization or during the tests below.

### Existing documented hardware tests executed

Only the existing `python/rpc_demo.py` was executed with the running app's managed interpreter. There was no reflash, application restart, standalone MCU reset, dependency update, GPIO manipulation, protocol change, or test retry during final validation.

```sh
docker exec app_import_3892091462-main-1 /app/.cache/.venv/bin/python -B /app/python/rpc_demo.py green --request-id 101
docker exec app_import_3892091462-main-1 /app/.cache/.venv/bin/python -B /app/python/rpc_demo.py blue --request-id 102
docker exec app_import_3892091462-main-1 /app/.cache/.venv/bin/python -B /app/python/rpc_demo.py reject --request-id 103
docker exec app_import_3892091462-main-1 /app/.cache/.venv/bin/python -B /app/python/rpc_demo.py green --request-id 0
```

| Case | Request (ID, command) | Actual ACK (version, ID, status, LED, accepted count) | Demo exit | Result |
| --- | --- | --- | --- | --- |
| Earlier startup smoke + user physical blue | (1, 1) | (1, 1, 0, blue, 1) | App start exited 0 | **PASS** |
| Sequential valid green | (101, 0) | (1, 101, 0, green, 2) | 0 | **PASS** |
| Sequential valid blue / ID correlation | (102, 1) | (1, 102, 0, blue, 3) | 0 | **PASS** |
| Unsupported command | (103, 99) | (1, 103, 1, blue, 3) | 2 (expected rejection) | **PASS** |
| Invalid request ID | (0, 0) | (1, 0, 2, blue, 3) | 2 (expected rejection) | **PASS** |
| Malformed wire/type/arity tests | Not sent | No explicit documented safe malformed-request procedure | Not run | **SKIPPED / NOT VERIFIED** |

**Exact final-session count: 4 hardware RPC cases passed, 0 failed, 1 malformed-input category skipped.** The earlier startup smoke/physical acceptance is a separate passed case, so there are **5 passing named hardware cases including startup**. The previous **10 offline protocol tests** remain a separate result and are not included in either hardware count. No unrelated optional missing-endpoint, cable-loss, or stress test was added to this final run.

Actual decoded JSON returned by the real startup and demo client, in the table's order:

```jsonl
{"ack": {"accepted_count": 1, "led": "blue", "request_id": 1, "status": 0, "version": 1}, "command": 1, "reason": "accepted", "request_id": 1, "result": "success"}
{"ack": {"accepted_count": 2, "led": "green", "request_id": 101, "status": 0, "version": 1}, "command": 0, "reason": "accepted", "request_id": 101, "result": "success"}
{"ack": {"accepted_count": 3, "led": "blue", "request_id": 102, "status": 0, "version": 1}, "command": 1, "reason": "accepted", "request_id": 102, "result": "success"}
{"ack": {"accepted_count": 3, "led": "blue", "request_id": 103, "status": 1, "version": 1}, "command": 99, "reason": "unsupported_command", "request_id": 103, "result": "rejected"}
{"ack": {"accepted_count": 3, "led": "blue", "request_id": 0, "status": 2, "version": 1}, "command": 0, "reason": "invalid_request_id", "request_id": 0, "result": "rejected"}
```

Every response echoes its request ID and satisfies the existing decoder. Accepted count progressed **1 -> 2 -> 3**, then stayed **3** for both rejections. Both invalid requests reported `result: rejected`, never success, with the documented reasons. ACK state remained blue and the accepted count did not increase. This verifies the reported MCU state/contract; no extra physical green/blue switching or rejection-retention observations were supplied by the user, so those visual subchecks are not independently claimed.

### Runtime stability, logs, and scope

- Final test window was approximately **2026-10-23 20:54:26–20:57:40 UTC** (2026-10-24 in the user's local timezone). Successful requests were logged around 20:55:16 and 20:56:01 UTC; rejections around 20:56:22 and 20:56:35 UTC. RPC durations were **not measured**; tool/approval latency is not RPC latency.
- The container stayed `running`, not restarting, with **restart count 0**, `OOMKilled: false`, `Dead: false`, and an empty state error. Container ID and start time were unchanged; Python `main.py` remained PID **11643**, started **2026-10-23T20:50:22.119069034Z** at the container level. Step 1 remained stopped.
- No Docker healthcheck is configured: the operational check is app status, process continuity, container state, live RPC, and logs, not a formal `healthy` status. An initial read-only inspection template attempted an absent `Health` field and failed; reading the actual JSON state corrected the diagnostic without changing the app.
- Router logs in the test window contain exactly four accepted connections and four `Connection closed by peer` INFO entries for the short-lived demo clients. Each client also logged `Connection closed by router` at INFO after its successful response/rejection and normal exit. These matched client shutdown; no ongoing parser error, unexpected communication error, Python traceback, App CLI service error, crash, or container restart was observed. The main container emitted no new errors during the test window.
- No invalid command was reported accepted. No MCU reset was issued; the continuous accepted-counter progression supports state continuity but is not a reboot-identity guarantee.
- **Malformed-request handling is not hardware-verified.** Wrong MessagePack schemas, types, arity, corrupt packets, or out-of-range wire encodings would bypass the documented typed client and exercise library paths without an explicit safe hardware procedure. They were skipped rather than adding raw UART/fuzz traffic or changing firmware. Nonpositive ID rejection above is a valid int32 request, not a malformed-packet test.
- The optional absent-method test, cable-loss recovery, restart reliability, long-duration stability, and hard real-time/safety behavior remain outside this final acceptance. The client/MCU startup limitations documented in STEP2.md still apply. A steady LED does not prove continuing execution or a safety policy.

### Preserved verified baseline

Firmware, Python application/client/demo, manifests, and dependency profiles for both steps remained unchanged. Root Step 1 and all Step 2 implementation hashes continue to match the prior audit. All three ZIPs (original Step 1, original Step 2, and preparation bundle) remain preserved; their embedded documentation is an immutable older snapshot, not the latest verification record.

This validation updates only Markdown verification/status documentation. Step 2 is ready to freeze as a **verified typed RPC demonstration baseline**, with the exclusions above. No Step 3 functionality, commits, tags, pushes, firmware changes, or new protocol features were introduced.

---

## 2026-10-24 — Step 1 accepted; Step 2 deployment preparation

Status: **Step 1 hardware acceptance PASS. Step 2 offline/compile checks PASS; Step 2 hardware acceptance NOT VERIFIED. No Step 3 work.**

This entry supersedes older statements below that Step 1 physical acceptance is pending. Historical records remain unchanged to preserve the sequence of observations.

### Step 1 physical acceptance and preserved baseline

- Hardware: Arduino UNO Q, 4 GB RAM / 32 GB storage (variant reported by the user). Arduino App Lab desktop version recorded during deployment: 1.0.0; board App CLI/daemon: 0.14.0; Arduino CLI: 1.5.1; Zephyr core: 1.0.0. Device identifiers and network details remain omitted from this public record.
- The normal Step 1 App Lab start completed successfully (exit 0). Its upload path reported `sketch updated`, then `App "AEGIS" started successfully`. Linux logs contained `App started` and `AEGIS Step 1: Linux app started; MCU startup is indicated by LED 3.` The container was running with zero restarts and no Python traceback at that acceptance check. No container health check was configured.
- **User-confirmed physical PASS:** STM32 LED 3 flashed green exactly three times, then stayed green for over 10 seconds. The separate QRB LED 2 was constant blue; that is not STM LED 3 and is not the acceptance indicator.
- The prior standalone MCU reset and combined App CLI restart attempts did not establish acceptance. The bare reset did not replay the sequence; the combined restart stopped the container but rejected its start as already running. A subsequent separately approved normal start succeeded. The later user confirmation establishes the Step 1 physical result.
- Normal App Lab deployment uses `wait_linux_boot=app`. The installed core's upload script resets the MCU and writes its startup marker after reset; the bare reset utility omits that marker. Do not use a standalone MCU reset or manually write GPIOs/startup markers as a substitute for the normal deployment path.
- The repository was found at its moved location under `Desktop/Git projects/AEGIS`; Git initially reported a clean `main`, up to date with its remote. No remote operations were performed.
- Root Step 1 application logic is unchanged. Compared with the original implementation, only the previously approved dependency-profile correction remains in `sketch/sketch.yaml`.

| Preserved file | SHA-256 |
| --- | --- |
| `app.yaml` | `b4947871b57929281f883332de3ceef3dd1aabd8c2b59898b71e35f8d32e985f` |
| `python/main.py` | `451f50b3c47ff8757839d668e9ad5023493e5c8a6f1c615f0384dde6ab60071b` |
| `sketch/sketch.ino` | `4c5e9100cc38775d6de51e9570fc0ad8839a1669fc364fb568d1575802ed40ca` |
| `sketch/sketch.yaml` | `46f0c79abfd9e04755661d3a878d9688cbd51fa35bb958ddf62c92209bf6d2ef` |
| Original `dist/AEGIS-step1.zip` | `4d8dbc583d3c2a2cc35793bb9eacdb68fb501db3d82e4fe741becc8ca2245323` |

The preserved Step 1 ZIP passes CRC, but its profile still has `libraries: []`. Its manifest, Python entry point, and sketch match current source; its dependency profile does not. **It was not overwritten and must not be used unchanged to restore the verified app.** Restore the existing imported Step 1 app whose four source/profile hashes match this table, or obtain approval to create a separately named corrected archive. Older packaging examples that reuse the preserved ZIP's name are historical, not authorization to overwrite it.

### Step 2 audit and validation

| Check | Result | Evidence and limit |
| --- | --- | --- |
| Step 1 baseline preservation | **PASS** | Root app/profile and preserved ZIP hashes match the recorded baseline. Board-side imported Step 1 hashes also match. |
| Current board snapshot | **STOPPED** | At this preparation check App CLI reports Step 1 stopped, no app container is running, and its old container reports exited/255. This is a later state, not the successful acceptance-time state. No stop, start, reset, upload, or RPC was issued in this audit. |
| Step 2 source and profile audit | **PASS (static)** | All seven app files inspected. Same UNO Q/core and six pinned C++ dependency versions as verified Step 1. No application logic, protocol, or dependency edits were needed. |
| Existing Step 2 ZIP | **PASS (archive/source)** | CRC passes; ten expected members; manifest, three Python modules, sketch and profile match source at audit start. Original archive preserved, SHA-256 `0d15c96fe7c7c14c8878a248df2488e526c67c1365170eb2b105b37e18de99a9`. Its bundled documentation predates this audit. |
| Offline protocol suite | **PASS: 10 tests** | `python3 -B -m unittest discover -s tests -v`; synthetic decoder fixtures/local guards only, no Bridge call or mock transport. |
| Python syntax / demo help | **PASS** | AST parsing of all three Step 2 Python files; `rpc_demo.py --help` succeeds. No live Arduino import or RPC is claimed. |
| YAML / dependency parity | **PASS** | PyYAML validation; Step 2 profile exactly equals the verified root Step 1 profile, including core 1.0.0 and all six library pins. No Bricks, ports, or pip requirements requested. |
| Host profile compile, matching App Lab option | **PASS** | Mac Arduino CLI 1.3.1; `compile --profile default --board-options wait_linux_boot=app --warnings all --jobs 2 --build-path <temporary-directory> apps/step2/sketch`; exit 0, no upload flag. Build metadata confirms the exact FQBN option. This is a host build, not a new board build. |
| Compiler storage | **PASS** | **87,884 / 786,432 bytes (11%)** program storage; **35,452 / 262,144 bytes (13%)** global RAM; **226,692 bytes** remaining for locals. Compiler figures are not a full runtime memory guarantee. |
| Real library / safe dispatch | **PASS (static)** | Cached RouterBridge 0.4.3 archive checksum matches Arduino's library index; header matches compiled cache. ELF contains `handleCommand`, `BridgeClass::update_safe`, and a nonempty `__loopHook`. |
| Board Python API compatibility | **SOURCE CHECK PASS; LIVE IMPORT NOT VERIFIED** | Cached image metadata identifies python-apps-base 0.13.1 and its official source revision. That revision exposes `Bridge.call(..., timeout=...)`. Read-only copy attempts from the stopped container could not find its former Python/interpreter paths; no container was started to investigate. Check the actual environment after approved deployment. |
| Step 2 upload / Linux startup / real ACK / physical blue | **NOT VERIFIED** | No Step 2 hardware deployment or RPC was performed. All acceptance checks still require explicit approval and real board evidence. |

The endpoint/schema agree across C++ and Python: `aegis.command(request_id, command)` returns `[1, request_id, status, led_code, accepted_count]`. The client enforces int32 fields, matching ID, version, expected status, and accepted LED. Status 0 accepts green/blue; 1 rejects unsupported commands; 2 rejects nonpositive IDs. Rejections preserve LED/count. IDs correlate responses but do not deduplicate commands. No synthetic ACK or automatic retry exists.

The 3-second request timeout does not bound all startup time: the runtime's initial router connection has a separate 5-second budget, and MCU Bridge startup/registration can block. The one-shot startup call may race endpoint readiness. A running Python container alone is insufficient: main deliberately remains alive even when the RPC result is a communication error. Require the real success JSON plus observed STM LED 3 blue. Stop and inspect unexplained errors before any manual retry.

### Preparation changes and deployment gate

- Updated this progress record, the root status summary, Step 2 README, and `docs/STEP2.md` to reflect Step 1 acceptance, distinguish QRB LED 2 from STM LED 3, and document exact deployment/restore/runtime smoke-test steps.
- Updated only the packaging helper to accept `--output` and create archives exclusively. Existing archives are refused rather than overwritten. A new separately named Step 2 preparation archive can include current documentation; preserved ZIPs remain intact.
- Step 2 firmware, manifest, dependency profile, and all Python modules remain unchanged. The detailed procedure uses the existing demo from the actual app container, without editing main.py or resetting between repeated commands.
- **Approval required before hardware deployment.** Step 2 Run replaces the active STM32 sketch. If any Step 1 container is running then, stop it through App Lab/CLI and wait until stopped before starting Step 2; the present audit did not stop it. Keep the imported Step 1 app for restoration. Prefer separate Stop/status-check/Start operations over the previously failing combined restart command.
- No Step 3 implementation or hardware acceptance claim was made. See [Step 2 deployment and acceptance](STEP2.md).

---

## 2026-10-24 — Pause checkpoint for public source backup

Status: **Step 1 profile compilation PASS; Step 1 hardware acceptance NOT VERIFIED; Step 2 hardware acceptance NOT VERIFIED. No Step 3 implementation.**

The entries below are historical records. This checkpoint supersedes their statements about absent USB hardware, an empty Step 1 library list, and blocked Step 1 profile compilation.

- USB/ADB access to a physical UNO Q was established. The existing Step 1 archive imported successfully through the installed board-side Arduino App CLI. Device identifiers, Wi-Fi details, and local network addresses are omitted from this public record.
- Initial deployment failed before upload because package-host DNS resolution was refused. Subsequent read-only HTTPS checks confirmed DNS, TCP 443, verified TLS, and HTTP 200 for the Arduino package index. No network configuration was changed.
- A later deployment resolved the pinned Zephyr 1.0.0 core and tools but compilation failed on the core's RouterBridge stub. RouterBridge 0.4.3 already existed globally and in caches; the Step 1 profile's empty library list excluded it from the isolated build.
- With user approval, only the local and imported Step 1 `sketch/sketch.yaml` profiles were updated to pin RouterBridge 0.4.3, RPClite 0.3.1, MsgPack 0.4.2, ArxContainer 0.7.0, ArxTypeTraits 0.3.2, and DebugLog 0.8.4. Application logic and Step 2 source remained unchanged.
- The board-side compile-only command used `arduino-cli compile --profile default --board-options wait_linux_boot=app --warnings all --build-path /tmp/aegis-step1-profile-20261023 <imported-app>/sketch` and exited 0. No upload flag or app start was used after this dependency correction.
- Compiler report: **75,256 / 786,432 bytes program storage (9%); 30,636 / 262,144 bytes global RAM (11%); 231,508 bytes remaining for local variables**. These are compiler-reported figures, not full runtime resource guarantees.
- Local and board-side profile SHA-256 matched: `46f0c79abfd9e04755661d3a878d9688cbd51fa35bb958ddf62c92209bf6d2ef`. The Step 1 sketch remained `4c5e9100cc38775d6de51e9570fc0ad8839a1669fc364fb568d1575802ed40ca`.
- The original local Step 1 ZIP was preserved and still contains the older profile. It is a generated artifact excluded from Git; regenerate from the current checkout before any future import. Step 2's generated archive is also excluded and can be recreated using `scripts/package_step2.py`.

Resume with explicit approval for Step 1 upload/run, then collect successful upload and Linux startup logs and the user's observation of exactly three green flashes followed by at least ten seconds of steady green on MCU LED 3. Do not mark hardware PASS from compilation alone. Step 2 must wait for Step 1 acceptance and separate authorization to resume it.

---

## 2026-10-22 — Step 2: interprocessor communication

Status: **implementation and local checks complete; physical success condition NOT VERIFIED. Stop after Step 2.**

### Baseline and physical verification gate

- Read ARCHITECTURE.md and this progress record before implementation. Step 1 import/upload, Python startup, physical LED behavior, and repeat-run acceptance remain **NOT VERIFIED**. The user confirmed compilation/static validation, not hardware integration.
- The four root implementation files (`app.yaml`, `python/main.py`, `sketch/sketch.ino`, `sketch/sketch.yaml`) and original `dist/AEGIS-step1.zip` were hash-checked before/after and preserved byte-for-byte. Step 2 is a separate app under `apps/step2`; root Step 1 remains available for the outstanding checklist.
- Read-only host inspection found App Lab installed but not running. macOS USB inventory reported a service error. A sandboxed ADB attempt could not start its daemon; a subsequent permitted `adb devices -l` outside the sandbox completed successfully and returned an empty attached-device list. No USB board was available through ADB in this session; network-only connectivity was not established. No board was flashed, reset, or claimed tested.

### Implemented

- MCU `aegis.command(int32 request_id, int32 command)` registered through official `Bridge.provide_safe`. Commands 0/1 set MCU RGB LED 3 green/blue. Invalid IDs and unsupported commands return explicit rejection without updating the LED/count.
- Fixed-size structured reply `[1, request_id, status, led_code, accepted_count]`. Short integer messages, no UART access, no waits or nested Bridge/Monitor calls in the handler, and an immediately returning sketch loop.
- Python uses only real `arduino.app_utils.Bridge.call`, checks finite-timeout API support, sends once, validates the reply, and distinguishes accepted/rejected/local-invalid/communication-error outcomes. A timeout means delivery unknown. No mock transport, fallback ACK, periodic retry, or simulated hardware path exists.
- One startup request in App Lab's Python entry point; repeatable `rpc_demo.py` with exit codes and one command per invocation. MCU best-effort startup notification to Router's Monitor method and accepted-count reply; Python request/result logging. No safety policy controller, heartbeat, or dashboard.
- Added `docs/STEP2.md`, app README, packaging script, and offline contract tests. Updated root README and architecture with the separate Step 2 scope. Nothing committed or pushed.

### API and dependency compatibility

Reviewed current official Bridge API, Python implementation, examples, and installed MCU source. Local tested versions are core `arduino:zephyr` 1.0.0; RouterBridge 0.4.3; RPClite 0.3.1; MsgPack 0.4.2; ArxContainer 0.7.0; ArxTypeTraits 0.3.2; DebugLog 0.8.4. All C++ dependencies are pinned in the Step 2 profile. No extra Python packages or Bricks are requested.

Installed `provide_safe` executes from RouterBridge's `__loopHook`, called by the Zephyr sketch core. Both `Bridge.begin` and endpoint registration return booleans in the installed API. Startup Bridge handshakes can block in this library; no bounded-startup/recovery claim is made. Review caught an unnecessary synchronous Monitor startup dependency; it was replaced with the library's `mon/write` notification path, without waiting for monitor connectivity/version replies. The official Python API supports `timeout`; the actual board-side Python installation remains uninspected and must pass the client compatibility check on hardware.

### Actual verification results

| Check | Result | Evidence / scope |
| --- | --- | --- |
| Step 1 implementation/archive preservation | **PASS** | SHA-256 equality for four root app files and original ZIP before/after development. Documentation was extended separately. |
| Step 2 App Lab layout / YAML / Python syntax | **PASS (static)** | Independent app root contains required four paths and three Python modules; manifest has no Bricks/ports; YAML parses and pins UNO Q/core/libraries. Python AST parsing passed. |
| Firmware with installed core/libraries | **PASS** | CLI 1.3.1 `--fqbn arduino:zephyr:unoq --warnings all`, byte-identical `.ino` copy without profile, exit 0. Actual RouterBridge source appears in compilation database; no fake headers/stubs. |
| Full pinned profile compilation | **PASS** | `compile --profile default --warnings all apps/step2/sketch`, exit 0. Initial sandbox cache-write failure was resolved by allowing CLI cache population; the subsequent full profile build compiled the repository source and declared library versions. No upload flag used. |
| Compiler report (both final builds) | **PASS** | 87,884 / 786,432 bytes program storage (11%); globals 35,452 / 262,144 bytes (13%), leaving 226,692 bytes. Toolchain-reported values after removing the synchronous Monitor startup dependency. |
| Safe dispatch linked into firmware | **PASS (static)** | ARM ELF symbol/disassembly inspection found `handleCommand`, `BridgeClass::update_safe`, and the nonempty RouterBridge `__loopHook`. This does not prove on-board scheduling. |
| Offline protocol tests | **PASS: 10 tests** | `python3 -m unittest discover -s tests -v`. Explicit synthetic decoder fixtures and local argument validation only; no Arduino module/Bridge mocks. These are not MCU responses. |
| Demo CLI / absent local runtime | **PASS (negative local check)** | `--help` works. Mac command `rpc_demo.py blue --request-id 101` exits 3 with `communication_error`, `ModuleNotFoundError`, `delivery: not_sent`, and no ACK. This is not a physical communication-error test. |
| Step 2 package | **PASS** | ZIP CRC and exact 10-file membership/source-byte checks passed; separate app at ZIP root plus three documentation files. Step 1, caches, binaries, and Git metadata excluded. |
| Step 1 hardware acceptance | **NOT VERIFIED** | Follow Step 1 gate in STEP2.md / HARDWARE_SETUP.md before recording integration success. |
| Board-side Python API/runtime compatibility | **NOT VERIFIED** | Current official API inspected; actual UNO Q runtime not accessed. |
| First physical Linux→STM32 ACK + LED | **NOT VERIFIED** | Requires actual App Lab Run, valid MCU reply, and observed LED 3 blue. No physical success result was fabricated. |
| Repeated physical commands/rejection/link failure | **NOT VERIFIED** | Run only after first physical ACK; exact procedures in STEP2.md. |

Step 2 compiled sketch SHA-256: `624a429324de35c0a95faaeb6f17eaa7140f5467470fe2c7aa4a377777ba6151`.

### Remaining hardware actions and next milestone

Import/run the preserved Step 1 app and record its physical checks first. Then import/run **AEGIS Step 2**, capture the actual request/ACK JSON and observe MCU LED 3 change green→blue. Only after that first real acknowledgement, exercise repeat/rejection and missing-endpoint checks. Record board variant, App Lab/core/Bridge/Python runtime versions, actual outputs, colors, and pass/fail here.

The next development milestone requires a separate instruction after hardware acceptance: define and implement a bounded MCU-side safety policy. No further controller features were added before obtaining the first physical acknowledgement.

---

The following Step 1 record is retained as historical evidence; its physical checks are still outstanding.

## 2026-10-22 — Step 1: architecture and application foundation

Status: **implementation complete; hardware acceptance pending. Stop at Step 1.**

### Repository and environment inspection

- The supplied workspace was empty. Git initially discovered an unrelated ancestor repository; no changes were made there.
- Cloned `https://github.com/0xsan7/AEGIS-Uno-Q.git` into this workspace. The remote was empty (no commits or project instructions). No existing user source files were overwritten.
- Host: Darwin arm64 / Apple Silicon. Python 3.14 and PyYAML 6.0.3 were already available for static checks; PyYAML is not an application dependency.
- Arduino App Lab 1.0.0 and Arduino IDE are installed. Arduino CLI is not on PATH but IDE bundles version 1.3.1 (`08ff7e2b`). Globally installed core: `arduino:zephyr` 1.0.0.
- A read-only USB inventory attempt produced a macOS USB-service error and did not confirm a board. No hardware connection or board identity is asserted.

### Completed work

- Read the official UNO Q user manual, Arduino App specification, Bridge API reference, MCU blink app, and Python-to-sketch Bridge example. Sources are linked in ARCHITECTURE.md; Arduino's raw documentation sources were used where the documentation website returned an empty rendered page.
- Defined Linux/MCU responsibilities, conditional trust assumptions, runtime threats, and limits around Linux-controlled firmware programming, reset, shared power, and MCU integrity.
- Added root `app.yaml`, `python/main.py`, `sketch/sketch.ino`, and `sketch/sketch.yaml`. Selected the documented onboard LED 3 APIs; no invented RGB library or external hardware.
- Added a startup-only MCU sequence: 500 ms off, three 250 ms green flashes separated by 250 ms off, then steady green. No application Bridge calls, validation policy, heartbeat, dashboard, or safe-state enforcement.
- Added `.gitignore`, README, architecture, setup instructions, and this progress record. Python uses only the App Lab-supplied lifecycle framework; no extra Bricks, pip dependencies, or sketch libraries.
- Prepared `dist/AEGIS-step1.zip` as an ignored deployment artifact. Git remains uncommitted; nothing was pushed.

### Actual verification results

| Check | Result | Evidence / scope |
| --- | --- | --- |
| Official app structure | **PASS (static)** | Root name `AEGIS` is allowed; exact mandatory filenames are present, sketch basename matches folder, metadata fields have appropriate types, no ports/Bricks requested. Compared with official app spec and blink template. |
| YAML parsing and sketch profile | **PASS (static)** | Both YAML documents parsed; default profile exists and selects `arduino:zephyr:unoq`, platform `arduino:zephyr (1.0.0)`, and empty libraries. This is not App Lab runtime validation. |
| Python syntax | **PASS** | Parsed `python/main.py` using Python AST; no runtime import substitution or simulated board was used. |
| Official LED symbols | **PASS (source inspection)** | UNO Q manual and installed core `variants/arduino_uno_q_stm32u585xx/variant.h` confirm LED3_R/G/B. Core GPIO implementation and manual confirm LOW-on behavior. |
| Repository profile compilation | **BLOCKED / NOT VERIFIED** | CLI attempted isolated profile installation and could not create a temporary directory under `~/Library/Arduino15/tmp` within the sandbox. This is not a source compilation error. |
| Firmware compilation with installed core | **PASS** | CLI 1.3.1, `--fqbn arduino:zephyr:unoq`, installed Zephyr 1.0.0; exit code 0. Byte-identical source copied into `/tmp/aegis-step1-installed/sketch` without the profile file. No mocked headers or stubs. |
| Compiler size report | **PASS** | Program storage: 75,256 / 786,432 bytes (9%). Globals: 30,636 / 262,144 bytes (11%); 231,508 bytes remaining. These are toolchain-reported figures, not total board resource guarantees. |
| Archive integrity | **PASS** | ZIP CRC check passed; exactly nine source/documentation files, each byte-identical to the working tree; no Git metadata, caches, or binaries. |
| Board-side Python/App Lab lifecycle | **NOT VERIFIED** | No board-side execution performed; the Mac syntax check does not test `arduino.app_utils`. |
| App Lab import/build/upload | **NOT VERIFIED** | Documented actions supplied; no device was flashed. |
| Physical LED behavior / re-run | **NOT VERIFIED** | Requires the manual checklist in HARDWARE_SETUP.md. No hardware observation has been fabricated. |

Compiled sketch SHA-256: `4c5e9100cc38775d6de51e9570fc0ad8839a1669fc364fb568d1575802ed40ca`.

### Blockers and next milestone

The remaining Step 1 acceptance work is physical: connect the UNO Q, import/run AEGIS, check board-side dependency compatibility and the LED pattern, then record the results here. The sandbox prevented the isolated profile build, but the available installed-core compile passed. Hardware/runtime results must not be inferred from that compile.

After hardware acceptance and a separate instruction to proceed, the next milestone is to define a small bounded command contract and implement/test MCU-side validation and explicit safe-state behavior using onboard resources. Resolve Bridge callback threading against the installed library first. Heartbeat/liveness behavior and a dashboard remain future work; no Step 2 implementation was started.
