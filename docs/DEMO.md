# Seraph demo on Arduino UNO Q

Seraph is an onboard demonstration of an STM32 enforcing limits on commands from Linux. Linux sends requests over Arduino Bridge. The STM32 owns a simulated output, trips on missed heartbeats, and refuses to rearm after the fault. The only physical output used is onboard STM LED 3.

## Set up the board

Connect the UNO Q to the Mac over USB. This demo uses the board's App CLI and App Lab-managed Python runtime.

Extract the demo kit on the Mac. Import the inner `Seraph-UNO-Q-monitor-app-20261210.zip` using Arduino App Lab or the board CLI. From a source checkout, build an equivalent app archive with `python3 -B scripts/package_step3.py --output dist/Seraph-UNO-Q-app.zip` and use that path in the import command. If the board already has the current **Seraph Live** app, use that installed copy. The original verified AEGIS archives are the earlier milestone records. The installed repository still has its historical name on disk and on GitHub.

```sh
SERAPH_ADB="$HOME/Library/Arduino15/packages/arduino/tools/adb/32.0.0/adb"
"$SERAPH_ADB" devices -l
# Set SERAPH_SERIAL to the USB serial shown above.
"$SERAPH_ADB" -s "$SERAPH_SERIAL" shell -T 'arduino-app-cli --format json app import -' < Seraph-UNO-Q-monitor-app-20261210.zip
# Set SERAPH_APP_ID to the app_id returned by import.
"$SERAPH_ADB" -s "$SERAPH_SERIAL" shell -T 'arduino-app-cli app ps'
# If another project demo is running, stop its actual app ID first.
"$SERAPH_ADB" -s "$SERAPH_SERIAL" shell -T arduino-app-cli app start "$SERAPH_APP_ID"
"$SERAPH_ADB" -s "$SERAPH_SERIAL" shell -T 'docker ps --format "{{.Names}}"'
# Set SERAPH_CONTAINER to the Seraph container shown above.
```

## Show the live demonstration

Run the watcher in one terminal and the fault demo in another, from the extracted kit or repository. Set the serial and container variables in both terminals.

```sh
python3 -B scripts/watch_mcu.py --serial "$SERAPH_SERIAL" --container "$SERAPH_CONTAINER" \
  --interval 0.5 --samples 40
python3 -B scripts/demo_step5_hardware.py --serial "$SERAPH_SERIAL" --container "$SERAPH_CONTAINER"
```

1. The board starts SAFE at simulated output zero. Watch STM LED 3 for steady green.
2. The demo arms, requests 61, and reports the MCU's rejection. Valid requests then ramp the output to 60. The LED is expected to be blue while RUNNING.
3. The demo disconnects its own Linux command channel. The watcher connects directly to Router and continues reporting the MCU reply. Expect FAULT_LATCHED, heartbeat timeout, and output zero. The LED is expected to be red.
4. The demo tries ARM after reconnect and reports the latched rejection.

The watcher uses the passive MCU snapshot endpoint. It can report the current state, simulated output, fault and heartbeat age. It cannot evaluate expiry, arm, feed the heartbeat, or change the output. The demo's timing still comes from the watchdog thread's recorded trip tick.

Use `--json` on either tool to capture the live records. The watcher marks failed reads as unavailable and exits nonzero if any sample failed. It displays the most recent sample on its own timestamped line.

To run again, stop the Seraph app and start the same ID through App CLI. A supported app restart restores SAFE at zero. ARM requires a fresh heartbeat.

## Open the local dashboard

With Seraph Live running and `SERAPH_SERIAL` and `SERAPH_CONTAINER` set, start the dashboard from the Mac checkout.

```sh
python3 -B scripts/seraph_dashboard.py --serial "$SERAPH_SERIAL" --container "$SERAPH_CONTAINER"
```

Open `http://127.0.0.1:8765/` on that Mac. The dashboard listens on loopback and displays MCU state, simulated output, heartbeat age, and fault from the same passive snapshot as the terminal watcher. Use `--port` if the default port is occupied. Press Control-C in the dashboard terminal to stop it.

Run the fault demo in another terminal. The separate dashboard reader should stay connected when the demo cuts its command channel, then show **FAULT_LATCHED** at zero with a heartbeat timeout. If the dashboard loses its own connection to the board, it shows **Disconnected** and clears all four readings. Readings also clear once the last snapshot is three seconds old. Polling resumes automatically when fresh snapshots become available from the selected container.

## Evidence and scope

- Seraph Live passed a concurrent demo with 32 passive snapshots at 250 ms intervals. The watcher reported SAFE 11 times, RUNNING 17 times, and FAULT_LATCHED four times. It observed output 60 before disconnect and output zero with the heartbeat fault afterward. The MCU thread recorded expiry at 1,500 ms while the watcher was active. [Live watcher samples](evidence/seraph-live-watcher-20261210.jsonl) · [Live demo events](evidence/seraph-live-demo-20261210.jsonl)
- The typed policy, command sender exit under Linux load, client connection loss, and app recovery were tested on a physical UNO Q. Raw trial records are in `evidence/`. [Fault trials](STEP4.md) · [Link and restart trials](STEP5.md)
- Three later runs added two 20 Hz passive snapshot clients. The watchdog tripped in 1,500–1,501 ms across 2,271 successful samples, including two trials with four Linux CPU workers. [Timing under load](QUALIFICATION.md)
- The user saw STM LED 3 go green → blue → red and remain red during a live demo. After a USB-C cable swap the board returned with a new Linux boot ID, no active app, and Router running. Manually starting Seraph Live restored SAFE at zero. ARM without a fresh heartbeat was rejected. This verifies recovery after the observed reboot. Power-rail timing, output during the disconnected interval, and a board-wide Router outage remain unmeasured. [Visual and recovery results](evidence/seraph-visual-cable-recovery-20261210.jsonl)
- The app still depends on trusted STM32 firmware and the stock UNO Q programming and reset path. The policy and tests apply to the simulated integer output and its onboard indicator.
