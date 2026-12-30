"""One streaming inference slot on an authenticated HTTPS listener."""

from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, HTTPServer
import ipaddress
import json
import secrets
import ssl
import subprocess
import time
import uuid

PATH = "/v1/chat/completions"


def parse_messages(data):
    messages = json.loads(data)["messages"]
    if not isinstance(messages, list) or len(messages) % 2 != 1:
        raise ValueError("Expected a conversation ending with a user message")
    history = []
    for index, message in enumerate(messages):
        role = "assistant" if index % 2 else "user"
        if not isinstance(message, dict) or message.get("role") != role:
            raise ValueError("Invalid role")
        content = message.get("content")
        if not isinstance(content, str) or not content.strip():
            raise ValueError("Expected text")
        content.encode("utf-8")
        history.append({"role": role, "content": content})
    if sum(len(turn["content"]) for turn in history) > 65536:
        raise ValueError("Conversation too long")
    return history


class Gateway(HTTPServer):
    def __init__(self, address, clients, cert, private_key, key, backend, route_check, log):
        self.clients = ipaddress.IPv4Network(clients)
        self.key = key
        self.backend = backend
        self.route_check = route_check
        self.log = log
        self.timeout = 1
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(cert, private_key)
        super().__init__(address, Handler)
        self.socket = tls.wrap_socket(self.socket, server_side=True, do_handshake_on_connect=False)

    def verify_request(self, request, client_address):
        return ipaddress.ip_address(client_address[0]) in self.clients

    def handle_error(self, request, client_address):
        self.log.event("connection_error")


class Handler(BaseHTTPRequestHandler):
    timeout = 15

    def log_message(self, *args):
        # HTTP request strings and headers can contain sensitive text.
        pass

    def do_POST(self):
        start = time.monotonic()
        try:
            request_id = uuid.UUID(self.headers.get("X-Request-ID", ""))
        except ValueError:
            request_id = uuid.uuid4()
        self.metrics = dict(request_id=str(request_id), status=0, first_text_ms=None,
                            turns=0, finish_reason=None, completed=False)
        try:
            self.forward(start)
        except (OSError, HTTPException, ValueError, KeyError, TypeError) as exc:
            self.metrics["error_type"] = type(exc).__name__
            if not self.metrics["status"]:
                self.send_error(502)
        finally:
            self.server.log.event("request", elapsed_ms=round((time.monotonic()-start)*1000, 3),
                                  **self.metrics)

    def send_response(self, code, message=None):
        super().send_response(code, message)
        if hasattr(self, "metrics"):
            self.metrics["status"] = int(code)
            self.send_header("X-Request-ID", self.metrics["request_id"])

    def forward(self, start):
        if self.path != PATH:
            return self.send_error(404)
        auth = self.headers.get("Authorization", "").encode()
        if not secrets.compare_digest(auth, ("Bearer " + self.server.key).encode()):
            return self.send_error(401)
        length = self.headers.get("Content-Length", "")
        if (self.headers.get("Transfer-Encoding") or not length.isdecimal()
                or len(length) > 6 or not 0 < int(length) <= 262144):
            return self.send_error(400)
        try:
            messages = parse_messages(self.rfile.read(int(length)))
        except (ValueError, TypeError, KeyError, RecursionError):
            return self.send_error(400)
        self.metrics["turns"] = len(messages)
        try:
            self.server.route_check()
        except (OSError, RuntimeError, subprocess.SubprocessError):
            self.server.log.event("route_failure")
            return self.send_error(503)
        port, key = self.server.backend
        conn = HTTPConnection("127.0.0.1", port, timeout=900)
        try:
            body = json.dumps(dict(messages=messages, max_tokens=-1, temperature=0, stream=True))
            conn.request("POST", PATH, body, {"Content-Type": "application/json",
                                             "Authorization": "Bearer " + key})
            reply = conn.getresponse()
            if reply.status != 200:
                return self.send_error(400 if reply.status == 400 else 502)
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            for line in reply:
                self.wfile.write(line)
                if line.strip() == b"data: [DONE]":
                    self.metrics["completed"] = True
                    return
                if line.startswith(b"data: "):
                    for choice in json.loads(line[6:]).get("choices", []):
                        if choice.get("delta", {}).get("content") and self.metrics["first_text_ms"] is None:
                            self.metrics["first_text_ms"] = round((time.monotonic()-start)*1000, 3)
                        reason = choice.get("finish_reason")
                        if reason in ("stop", "length", "error"):
                            self.metrics["finish_reason"] = reason
        finally:
            conn.close()
