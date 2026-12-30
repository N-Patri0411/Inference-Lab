"""Loopback-only check of the CLI, TLS gateway and structured logging."""
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import ssl
import subprocess
import sys
import tempfile
import threading
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))
from gateway import Gateway
from lab_logging import SessionLog


class Backend(BaseHTTPRequestHandler):
    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.turns.append(len(data["messages"]))
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'data: {"choices":[{"delta":{"content":"fixture reply"},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n')

    def log_message(self, *args):
        pass


class ChatFlow(unittest.TestCase):
    def test_conversation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cert, private = root / "cert.pem", root / "private.pem"
            subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                            "-days", "1", "-subj", "/CN=localhost", "-addext",
                            "subjectAltName=IP:127.0.0.1", "-keyout", private, "-out", cert],
                           check=True, capture_output=True)
            log = SessionLog("test", directory=root, interval=0.2)
            log.backend("LAB 1 5 3 h2d 20480 l_out-35")
            log.backend("prompt eval time = 42.0 ms / 3 tokens")
            log.backend("untrusted private question")
            log.event("privacy", api_key="fixture password")
            with HTTPServer(("127.0.0.1", 0), Backend) as backend, Gateway(
                    ("127.0.0.1", 0), "127.0.0.1/32", cert, private, "fixture password",
                    (backend.server_port, "internal"), lambda: None, log) as gateway:
                backend.turns = []
                for server in (backend, gateway):
                    threading.Thread(target=server.serve_forever, daemon=True).start()
                pem = cert.read_text()
                profile = root / "profile.json"
                profile.write_text(json.dumps(dict(host="127.0.0.1", port=gateway.server_port,
                    certificate=pem, fingerprint=hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).hexdigest(),
                    api_key="fixture password")))
                try:
                    cmd = [sys.executable, ROOT / "client/chat.py", "--profile", profile, "--timings"]
                    for key in ("incorrect", ""):
                        result = subprocess.run(cmd, input="private question\nagain\n/clear\nonce\n/exit\n",
                            env=dict(os.environ, INFERENCE_LAB_API_KEY=key), capture_output=True,
                            timeout=15, text=True, check=True)
                        if key:
                            self.assertIn("401", result.stderr)
                            self.assertEqual([], backend.turns)
                    self.assertEqual([1, 3, 1], backend.turns)
                    self.assertEqual(result.stdout.count("fixture reply"), 3)
                finally:
                    gateway.shutdown()
                    backend.shutdown()
                    log.close()
            raw = log.path.read_text()
            for sensitive in ("fixture password", "private question", "fixture reply"):
                self.assertNotIn(sensitive, raw)
            events = [json.loads(line) for line in raw.splitlines()]
            self.assertEqual(events[-1]["event"], "stop")
            self.assertTrue(any(e["event"] == "host" for e in events))
            self.assertTrue(any(e["event"] == "engine_timing" for e in events))
            self.assertTrue(any(e["fields"].get("h2d_boundary_20k") == 1 for e in events))
            completed = [e["fields"] for e in events if e["fields"].get("completed")]
            self.assertEqual(len(completed), 3)
            for request in completed:
                self.assertIn(request["request_id"], result.stderr)
                self.assertIsNotNone(request["first_text_ms"])
