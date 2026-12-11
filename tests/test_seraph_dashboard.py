"""Check that the dashboard only displays fresh, available snapshot data."""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
with patch.object(sys, "path", [str(SCRIPTS), *sys.path]):
    from seraph_dashboard import DashboardStatus


class DashboardSnapshots(unittest.TestCase):
    @patch("seraph_dashboard.time.monotonic")
    def test_silent_transport_ages_out_the_snapshot(self, clock):
        clock.return_value = 10
        status = DashboardStatus()
        self.assertEqual(status.current(), {"connection": "connecting"})
        status.update({"result": "success", "snapshot": {
            "state": 1, "output": 60, "fault": 0, "heartbeat_age_ms": 0, "lease_active": 1,
        }})
        clock.return_value = 12.999
        self.assertEqual(status.current(), {"connection": "connected", "state": "RUNNING",
                                           "output": 60, "heartbeat_age_ms": 0, "fault": "none"})
        clock.return_value = 13
        self.assertEqual(status.current(), {"connection": "disconnected"})

    def test_failure_drops_readings_and_next_snapshot_recovers(self):
        status = DashboardStatus()
        status.update({"result": "success", "snapshot": {
            "state": 0, "output": 0, "fault": 0, "heartbeat_age_ms": -1, "lease_active": 0,
        }})
        self.assertEqual(status.current()["state"], "SAFE")
        status.update({"result": "unavailable", "detail": "board offline"})
        self.assertEqual(status.current(), {"connection": "disconnected"})
        status.update({"result": "success", "snapshot": {
            "state": 2, "output": 0, "fault": 1, "heartbeat_age_ms": -1, "lease_active": 0,
        }})
        self.assertEqual(status.current(), {"connection": "connected", "state": "FAULT_LATCHED",
                                           "output": 0, "heartbeat_age_ms": None,
                                           "fault": "heartbeat timeout"})
