# Step 5 — Link loss, recovery, and the final demo

The onboard UNO Q demo shows the STM32 rejecting an out-of-bounds request, accepting a valid ramp to 60, and clearing its simulated output when the Linux client loses its Router connection. A fresh client can read the fault and sees ARM refused. A deliberate App CLI stop and start reinitializes the volatile state.

## Run the demo

Use either the repository or the demo kit ZIP. The kit contains the same verified Step 3 App Lab bundle, the Mac demo script, and the verification records. The outer kit is for the Mac. Import the inner `AEGIS-step3-verified-20261210.zip` into App Lab or the board CLI. Keep the UNO Q connected over USB and leave any external actuators disconnected.

Use the existing board app if it matches that bundle. A completed demo leaves the app running with a latched fault. Use separate App CLI stop and start commands to prepare another run. List the real app ID and running container first:

```sh
AEGIS_ADB="$HOME/Library/Arduino15/packages/arduino/tools/adb/32.0.0/adb"
"$AEGIS_ADB" devices -l
# Set AEGIS_BOARD_SERIAL and AEGIS_APP_ID from the actual device and app listings.
"$AEGIS_ADB" -s "$AEGIS_BOARD_SERIAL" shell -T 'arduino-app-cli app list; arduino-app-cli app ps'
"$AEGIS_ADB" -s "$AEGIS_BOARD_SERIAL" shell -T arduino-app-cli app stop "$AEGIS_APP_ID"
"$AEGIS_ADB" -s "$AEGIS_BOARD_SERIAL" shell -T arduino-app-cli app start "$AEGIS_APP_ID"
"$AEGIS_ADB" -s "$AEGIS_BOARD_SERIAL" shell -T 'docker ps --format "{{.Names}}"'
# Set AEGIS_CONTAINER to the running Step 3 container.
python3 -B scripts/demo_step5_hardware.py --serial "$AEGIS_BOARD_SERIAL" --container "$AEGIS_CONTAINER"
```

Skip the stop command if the app is already stopped. The script runs in the actual App Lab Python environment over USB and prints each live result as it arrives. Watch STM LED 3 for green, blue, then steady red. The LED shows state and the CLI shows the numeric simulated output. Add `--json` to capture all five events for an evidence record.

## Board results on 2026-12-10

| Check | Live result |
| --- | --- |
| Invalid output request | Requested 61 and received status 7. Output stayed at 0 and the accepted count stayed at 2. |
| Valid commands | The simulated output reached 60 with an active MCU heartbeat lease. |
| Client-to-Router connection cut | The live client returned a communication error with unknown delivery and no acknowledgement. The two recorded runs reported a timeout and a broken pipe respectively. |
| Fresh direct Router connection | A separate process read the watchdog trip record before any policy status request. The STM32 recorded expiry at 1,500 ms after the last heartbeat in both runs. Status then showed heartbeat fault, output 0, and no lease. |
| ARM after reconnect | Rejected with status 9. Reconnecting left the simulated output, sequence, and accepted count unchanged. |
| Deliberate App CLI stop and start | Returned to SAFE at 0, with no fault, lease, or accepted operations. A new ARM without a heartbeat was rejected with status 6. |

The test relay forwards unmodified bytes on one disposable client's Unix-socket path and shuts that path down. The shared Arduino Router remains running. This covers application transport loss and reconnection. Board-wide Router outage, physical USB or interprocessor disconnection, full reboot, and a cold power cycle are separate cases. The no-interaction reboot commands were rejected on this image, so no full reboot took place. The Step 3 LED transitions still need a direct observer. [Live records](evidence/step5-uno-q-20261210.jsonl)

For a standalone board recovery check, save the current app state, restart the board with its physical button, reconnect, then start Step 3 explicitly. Check for SAFE at zero and confirm that ARM requires a new heartbeat. A cold-power test additionally requires removing and restoring the board's power. [Arduino UNO Q user manual](https://docs.arduino.cc/tutorials/uno-q/user-manual/)
