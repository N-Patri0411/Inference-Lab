"""Authenticated streaming requests through a source-restricted HTTPS gateway."""
import argparse
import hashlib
import ipaddress
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import signal
import socket
import ssl
import subprocess
import time

home = Path.home()
root = home / "inference-lab-deps/llama.cpp/build-cuda/bin"
models = home / "inference-lab-models"
base = home / "inference-lab-results/client-008/pc"
path = "/v1/chat/completions"
peer = "169.254.77.253"
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("mode", choices=["local", "probe", "distributed"])
parser.add_argument("--context", type=int, choices=[512, 16384], default=16384)
parser.add_argument("--resume-session", type=Path, help="Private session directory with key and TLS identity")
args = parser.parse_args()
if args.resume_session and args.mode != "distributed":
    parser.error("Session resumption requires distributed mode")
local = args.mode == "local"
context_size = 512 if local else args.context
host = "127.0.0.1" if local else "192.168.1.39"
clients = ipaddress.ip_network("127.0.0.1/32" if local else "192.168.1.0/24")
os.umask(0o077)
folder = base / (args.mode + "-" + secrets.token_hex(4))
folder.mkdir()
identity = folder if local else base / "wifi"
identity.mkdir(exist_ok=True)
cert = identity / "cert.pem"
private = identity / "private.pem"
if args.resume_session:
    for name in ("cert.pem", "private.pem"):
        (identity / name).write_bytes((args.resume_session / name).read_bytes())
    token = (args.resume_session / "key").read_text()
else:
    token = secrets.token_hex(32)
(folder / "key").write_text(token)
if not cert.exists() or not private.exists():
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                "-subj", "/CN=InferenceLab", "-addext", f"subjectAltName=IP:{host}",
                "-keyout", private, "-out", cert], stderr=subprocess.DEVNULL, check=True)
fingerprint = hashlib.sha256(ssl.PEM_cert_to_DER_cert(cert.read_text())).hexdigest()
print("Certificate", cert, fingerprint, flush=True)
if not local:
    script = Path(__file__).with_name("ask.py").read_text()
    settings = f'\nclient_settings = ("{host}", 18443, {cert.read_text()!r}, "{fingerprint}")\n'
    (identity / "ask-windows.py").write_text(settings + script)
backend_key = secrets.token_hex(32)
(folder / "backend.key").write_text(backend_key)
with socket.socket() as sock:
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]


def check_route():
    route = subprocess.check_output(["ip", "-4", "route", "get", peer], text=True)
    if not route.startswith(peer + " dev ") or "src 169.254.136.77 " not in route or " via " in route:
        raise RuntimeError("Direct Ethernet unavailable")
    return route


class Gateway(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(15)
        self.connection.do_handshake()

    def do_POST(self):
        if ipaddress.ip_address(self.client_address[0]) not in clients or self.path != path:
            self.send_error(403)
            return
        if not secrets.compare_digest(self.headers.get("Authorization", "").encode(),
                                      ("Bearer " + token).encode()):
            print("Rejected credentials" if self.headers.get("Authorization") else "Anonymous check", flush=True)
            self.send_error(401)
            return
        if args.mode == "probe":
            self.send_error(503)
            return
        length = self.headers.get("Content-Length", "")
        if not length.isdecimal() or len(length) > 6 or not 0 < int(length) <= 262144:
            self.send_error(400)
            return
        try:
            messages = json.loads(self.rfile.read(int(length)))["messages"]
        except (ValueError, TypeError, KeyError, RecursionError):
            self.send_error(400)
            return
        if not isinstance(messages, list) or len(messages) % 2 != 1:
            self.send_error(400)
            return
        history = []
        for index, message in enumerate(messages):
            role = "assistant" if index % 2 else "user"
            if not isinstance(message, dict) or message.get("role") != role:
                self.send_error(400)
                return
            content = message.get("content")
            if not isinstance(content, str) or not content.strip():
                self.send_error(400)
                return
            history.append({"role": role, "content": content})
        if sum(len(turn["content"]) for turn in history) > (256 if local else 65536):
            self.send_error(400)
            return
        # Let the backend stop at EOS or the remaining context capacity.
        body = json.dumps({"messages": history,
                           "max_tokens": 64 if local else -1, "temperature": 0, "stream": True})
        upstream = HTTPConnection("127.0.0.1", port, timeout=900)
        try:
            if not local:
                try:
                    check_route()
                except (RuntimeError, subprocess.CalledProcessError):
                    self.send_error(503, "Direct Ethernet unavailable")
                    return
            start = time.monotonic()
            upstream.request("POST", path, body, {"Content-Type": "application/json",
                             "Authorization": "Bearer " + backend_key})
            reply = upstream.getresponse()
            if reply.status == 400:
                self.send_error(400, "Invalid request or prompt too long for the context")
                return
            if reply.status != 200:
                self.send_error(502)
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for line in reply:
                self.wfile.write(line)
                if line.strip() == b"data: [DONE]":
                    self.server.done = True
                    print("Stream complete", time.monotonic()-start, "s", flush=True)
                    break
        finally:
            upstream.close()


def start_backend(log):
    model = "qwen2.5-0.5b-instruct-q4_k_m.gguf" if local else "qwen2.5-14b-instruct-q5_k_m-00001-of-00003.gguf"
    command = [str(root / "llama-server"), "--host", "127.0.0.1", "--port", str(port),
               "--api-key-file", str(folder / "backend.key"), "--no-slots", "--no-webui",
               "--no-agent", "--no-webui-mcp-proxy", "--offline", "-m", str(models / model),
               "-ngl", "99", "-np", "1", "-c", str(context_size), "-b", "128", "-ub", "128"]
    if local:
        command += ["-dev", "CUDA0"]
    else:
        (folder / "route.txt").write_text(check_route())
        # Layer placement and weight overrides are emitted at debug level.
        command += ["--verbosity", "5", "--no-context-shift", "--rpc", peer + ":50052", "-dev", "CUDA0,RPC0", "-sm", "layer",
                    "-ts", "71/27", "-ot", "^output(_norm)?[.]weight$=CUDA0"]
    return subprocess.Popen(command, stdout=log, stderr=log, env=dict(os.environ, LD_LIBRARY_PATH=str(root)))


def ready(process):
    deadline = time.monotonic() + 150
    while time.monotonic() < deadline and process.poll() is None:
        conn = HTTPConnection("127.0.0.1", port, timeout=3)
        try:
            conn.request("GET", "/health")
            if conn.getresponse().status == 200:
                break
        except OSError:
            pass
        finally:
            conn.close()
        time.sleep(0.25)
    else:
        raise RuntimeError("Backend failed to start")
    if not local:
        log = (folder / "server.log").read_text(errors="replace")
        contexts = re.findall(r"llama_context: n_ctx\s+=\s*(\d+)", log)
        if not contexts or int(contexts[-1]) != context_size:
            raise RuntimeError("Unexpected context size")
        layers = dict(re.findall(r"layer\s+(\d+) assigned to device (\w+)", log))
        if any(layers.get(str(i)) != ("CUDA0" if i < 36 else "RPC0") for i in range(48)):
            raise RuntimeError("Check layer placement")
        for name in ("output.weight", "output_norm.weight"):
            if not re.search(rf"tensor {re.escape(name)} .*buffer type overridden to CUDA0", log):
                raise RuntimeError("Check output placement")


process = None


def exit_cleanly(*_):
    raise SystemExit(0)


signal.signal(signal.SIGTERM, exit_cleanly)
try:
    if args.mode != "probe":
        with (folder / "server.log").open("x") as log:
            process = start_backend(log)
            ready(process)
    with HTTPServer((host, 18443), Gateway) as server:
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(cert, private)
        server.socket = context.wrap_socket(server.socket, server_side=True, do_handshake_on_connect=False)
        server.done = False
        server.timeout = 1
        deadline = time.monotonic() + 240
        print("Ready", host, "18443", flush=True)
        while args.mode == "distributed" or (not server.done and time.monotonic() < deadline):
            server.handle_request()
finally:
    if process:
        process.terminate()
        try:
            process.wait(10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
    if local or (args.mode == "distributed" and "server" in globals()):
        private.unlink()
    (folder / "key").unlink()
    (folder / "backend.key").unlink()
    print("Stopped", flush=True)
