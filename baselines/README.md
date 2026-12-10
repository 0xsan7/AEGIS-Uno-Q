# Step 2 verified baseline

The 2026-10-24 manifest preserves 14 source/profile/document/test/tool hashes and four archives. The six imported Step 2 application/profile hashes were re-read from the UNO Q and match local source and the deployed preflight ZIP. Hardware evidence remains 5 passing cases, 0 failures, and user-confirmed **STM LED 3 blue**. Ten offline checks pass independently. Malformed-wire testing remains unperformed.

A new snapshot `dist/AEGIS-step2-verified-20261024.zip` includes the final Step 2 acceptance documents and unchanged application logic/profile. SHA-256:

```text
f836f1ad8d8bd2329b530a099683b9d82fb77c7a15c5a304aa346560a3064ea5
```

The two original ZIPs and the deployed preflight ZIP are unchanged. The original Step 1 ZIP still has obsolete dependencies and must not be used unchanged for restoration. ZIPs remain local ignored artifacts; preserve a separate backup of these exact bytes. The manifest verifies their identity but cannot retrieve missing artifacts.

Run `python3 -B scripts/verify_step2_baseline.py` to check file hashes, archive hashes/CRC and app/archive parity. This is an integrity snapshot, not a cryptographically signed or hermetic build. Source/tool dependencies are pinned, but App Lab runtime selection and tool availability can change. Runtime observed read-only on the UNO Q:

- python-apps-base tag `0.13.1`, image ID `sha256:cb4b25a861ca0773d60ea7768beb057e747c2bdf349501619ca6437bcf7fce5a`.
- Registry digest `ghcr.io/arduino/app-bricks/python-apps-base@sha256:d861e0957da802816d82cbb021c97c064c6582edbc83e1c5f5daac3d05f9c374` (recorded, not installed/reconfigured).
- App `user:app_import_3892091462`, container `app_import_3892091462-main-1`; unchanged container ID `1b2d0a9c813cc1d7dc9c600d1d5ea5aad1747fef94e793fd4bf2448df52447b3`, start `2026-10-23T20:50:22.119069034Z`, process PID 11643, restart count 0 during preservation. No RPC, app stop/start, reset or upload was issued.

## Recommended Git checkpoint

Starting HEAD was `b9827a4900fa0c36039b4205e8329f742721ab0e` on `main`. Five files already had uncommitted Step 2 preparation/acceptance edits: README.md, apps/step2/README.md, docs/PROGRESS.md, docs/STEP2.md, scripts/package_step2.py. They were retained. Step 1/2 application logic was clean relative to HEAD and still is.

Recommended checkpoint: a dedicated commit **`Freeze Step 2 hardware-verified RPC baseline`**, with annotated tag **`aegis-step2-verified-20261024`**, followed by a separate Step 3 implementation commit. Stage only Step 2 acceptance/preparation changes plus this baseline manifest/verifier; use interactive staging for shared README/progress files to exclude new Step 3 text. Review the staged diff before committing. Do not use `git add .` to mix milestones. No commit/tag was created automatically because this phase requested a checkpoint recommendation; no push was performed.

The new ZIP preserves the pre-Step-3 documentation even while shared progress files evolve. The manifest intentionally excludes evolving root README/PROGRESS from live-file checks; their frozen Step 2 copies are preserved inside the ZIP. apps/step2/README.md, docs/STEP2.md and all Step 1/2 application files remain checked. Step 3 has its own app root, protocol endpoint, tests, packaging helper and deployment approval boundary.
