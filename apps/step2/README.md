# AEGIS Step 2 — one real Bridge acknowledgement

This separate app runs on the UNO Q. Python sends `aegis.command(1, 1)` once on startup. The STM32 sets MCU-owned **STM LED 3** blue and returns a compact acknowledgement through the real Arduino Router/Bridge. The constant-blue QRB LED 2 is a different indicator.

**Step 1 and Step 2 hardware acceptance are confirmed for their documented milestone scope. Step 2 real request ID 1 returned status 0 and the user confirmed STM LED 3 steady BLUE. Four additional sequential/rejection RPC cases passed with zero failures; ten offline tests remain separate evidence. Malformed-wire handling was skipped and is not verified.** The root Step 1 application logic and corrected dependency profile are preserved. The original Step 1 ZIP contains an outdated empty dependency list and must not be used unchanged for restoration.

After explicit deployment approval, import a separately named Step 2 ZIP into Arduino App Lab and open **AEGIS Step 2**. Stop any running Step 1 app and confirm it is stopped before clicking **Run**. Run replaces the active STM32 sketch, while retaining the saved Step 1 app for restoration. Use normal App Lab deployment, not a bare MCU reset. Keep the current Zephyr 1.0.0 and six pinned libraries.

Require successful upload/Linux startup, then real Python `result: success` with ACK version 1, request ID 1, status 0, LED blue and accepted count at least 1, plus the user's observation that STM LED 3 turns blue. These initial smoke values and physical blue have now been observed; full results and limits are recorded in PROGRESS.md and STEP2.md. A running container or a steady QRB LED does not establish acceptance.

The existing `python/rpc_demo.py` sends one real command per invocation: `green`, `blue`, or `reject`, with optional `--request-id` and `--timeout`. Execute it with the actual app's managed Python interpreter inside the UNO Q container; no source edits or MCU restart are needed between commands. Capture JSON and physical observations separately. There are no automatic retries or periodic commands.

See `docs/STEP2.md` in the repository or new deployment bundle for the exact import, runtime discovery, repeated/rejection tests, missing-endpoint test, and Step 1 restore procedure. Stop on unexplained errors. No Step 3 features are included.
