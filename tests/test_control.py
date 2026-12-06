"""Safety checks for dashboard-to-host demo requests."""

import os
import tempfile
import time
import unittest
from pathlib import Path

from dashboard.control import request_action, worker_state


class ControlTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name)

    def tearDown(self):
        self.directory.cleanup()

    def test_unavailable_worker_rejects_request(self):
        with self.assertRaisesRegex(RuntimeError, "unavailable"):
            request_action("start", self.path)
        self.assertFalse((self.path / "request").exists())

    def test_only_one_allowed_action_is_queued(self):
        (self.path / "heartbeat").touch()
        request_action("start", self.path)
        self.assertEqual((self.path / "request").read_text(), "start\n")
        with self.assertRaisesRegex(RuntimeError, "already"):
            request_action("pause", self.path)
        with self.assertRaises(ValueError):
            request_action("arbitrary-command", self.path)

    def test_restore_requires_verified_snapshot_marker(self):
        (self.path / "heartbeat").touch()
        with self.assertRaisesRegex(RuntimeError, "baseline snapshot"):
            request_action("restore", self.path)
        (self.path / "reset-enabled").touch()
        request_action("restore", self.path)
        self.assertEqual((self.path / "request").read_text(), "restore\n")

    def test_stale_worker_is_offline(self):
        heartbeat = self.path / "heartbeat"
        heartbeat.touch()
        old = time.time() - 10
        os.utime(heartbeat, (old, old))
        self.assertFalse(worker_state(self.path)["online"])


if __name__ == "__main__":
    unittest.main()
