"""Exercise logging without requiring a GPU or a live worker."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))
from lab_logging import SessionLog


class WorkerLogging(unittest.TestCase):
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
