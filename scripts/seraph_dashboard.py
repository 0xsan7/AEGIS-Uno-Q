"""Serve passive UNO Q snapshots in a browser on this Mac."""

import argparse
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from watch_mcu import CONTAINER_NAME, DEFAULT_ADB, FAULT_NAMES, STATE_NAMES, read_snapshots


HOST = "127.0.0.1"
MAX_SAMPLE_AGE = 3.0
DISCONNECTED = {"connection": "disconnected"}


class DashboardStatus:
    def __init__(self):
        self.latest = time.monotonic(), {"connection": "connecting"}

    def update(self, result):
        data = DISCONNECTED
        if result["result"] == "success":
            snapshot = result["snapshot"]
            data = {
                "connection": "connected",
                "state": STATE_NAMES[snapshot["state"]],
                "output": snapshot["output"],
                "heartbeat_age_ms": snapshot["heartbeat_age_ms"] if snapshot["lease_active"] else None,
                "fault": FAULT_NAMES[snapshot["fault"]],
            }
        self.latest = time.monotonic(), data

    def current(self):
        received, data = self.latest
        return data if time.monotonic() - received < MAX_SAMPLE_AGE else DISCONNECTED


class DashboardHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.headers.get("Host") != f"{HOST}:{self.server.server_port}":
            self.send_error(400, "Use the dashboard's loopback URL")
            return
        if self.path == "/":
            content = self.server.page
            content_type = "text/html; charset=utf-8"
        elif self.path == "/snapshot":
            content = json.dumps(self.server.status.current()).encode()
            content_type = "application/json"
        else:
            self.send_error(404)
            return

        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(content)

    def log_message(self, format, *args):
        pass  # The browser polls continuously.


class DashboardServer(ThreadingHTTPServer):
    def __init__(self, port, status):
        self.status = status
        self.page = Path(__file__).with_suffix(".html").read_bytes()
        super().__init__((HOST, port), DashboardHandler)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adb", type=Path, default=DEFAULT_ADB)
    parser.add_argument("--serial", required=True, help="UNO Q serial from adb devices")
    parser.add_argument("--container", required=True, help="Running Seraph Live container")
    parser.add_argument("--port", type=int, default=8765, help="Loopback port (default: 8765)")
    args = parser.parse_args()
    if not CONTAINER_NAME.fullmatch(args.container):
        parser.error("invalid container name")
    if not 1 <= args.port <= 65535:
        parser.error("port must be 1..65535")

    status = DashboardStatus()
    try:
        server = DashboardServer(args.port, status)
    except OSError as error:
        parser.exit(2, f"Could not start dashboard on {HOST}:{args.port}: {error}\n")

    with server:
        http_thread = Thread(target=server.serve_forever)
        http_thread.start()
        print(f"Seraph dashboard: http://{HOST}:{server.server_port}/", flush=True)
        try:
            while True:
                # One reader per dashboard process, shared by every browser tab.
                for result in read_snapshots(args.adb, args.serial, args.container, 20, 0.5):
                    status.update(result)
                if status.current()["connection"] != "connected":
                    time.sleep(1)
        except KeyboardInterrupt:
            return 0
        finally:
            server.shutdown()
            http_thread.join()


if __name__ == "__main__":
    raise SystemExit(main())
