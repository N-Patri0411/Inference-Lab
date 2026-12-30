"""Exercise logging without requiring a GPU or a live worker."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))
from lab_logging import LogQuotaExceeded, SessionLog


class WorkerLogging(unittest.TestCase):
    def test_full_directory_refuses_start_without_erasing_logs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            old = root / "worker-old.jsonl.1"
            old.write_bytes(b"1234")
            with self.assertRaisesRegex(LogQuotaExceeded, "Log storage full"):
                SessionLog("gateway", directory=root, limit=4)
            self.assertEqual(old.read_bytes(), b"1234")
            self.assertFalse(list(root.glob("*.jsonl")))

    def test_live_limit_stops_writes_and_signals_supervisor(self):
        with tempfile.TemporaryDirectory() as directory, patch("lab_logging.counters", return_value={}), patch(
            "lab_logging.subprocess.run", side_effect=FileNotFoundError
        ):
            failures = []
            log = SessionLog("worker", directory=Path(directory), limit=4096,
                             on_failure=lambda: failures.append(True))
            log.event("large", data="x" * 4096)
            with self.assertRaises(LogQuotaExceeded):
                log.close()
            self.assertEqual(failures, [True])
            self.assertLessEqual(log.path.stat().st_size, 4096)
            self.assertNotIn("large", log.path.read_text())

    def test_final_events_and_sanitization(self):
        with tempfile.TemporaryDirectory() as directory, patch(
            "lab_logging.subprocess.run", side_effect=FileNotFoundError
        ):
            log = SessionLog("worker", directory=Path(directory))
            try:
                log.event("test", api_key="sensitive", prompt="sensitive")
                log.backend("arbitrary sensitive backend output")
                log.backend("LAB 10 20 1 h2d 20480 l_out-35")
                log.backend("LAB 30 55 1 d2h 20480 norm")
            finally:
                log.close()
            raw = log.path.read_text()
            self.assertNotIn("sensitive", raw)
            events = list(map(json.loads, raw.splitlines()))
            self.assertEqual(events[-1]["event"], "stop")
            counts = [e["fields"] for e in events if e["event"] == "backend_counts"]
            for key, expected in {"h2d_ns": 10, "d2h_ns": 25, "h2d_bytes": 20480,
                                  "h2d_boundary_20k": 1, "d2h_boundary_20k": 1}.items():
                self.assertEqual(sum(c.get(key, 0) for c in counts), expected)
