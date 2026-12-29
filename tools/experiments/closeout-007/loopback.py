"""Run one authenticated streaming fixture on PC loopback. No remote worker."""
from http.client import HTTPSConnection
import json
from pathlib import Path
import secrets
import socket
import ssl
import subprocess
import tempfile
import time

home = Path.home()
server = home / "inference-lab-deps/llama.cpp/build-cuda/bin/llama-server"
model = home / "inference-lab-models/qwen2.5-0.5b-instruct-q4_k_m.gguf"
with socket.socket() as probe:
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
with tempfile.TemporaryDirectory() as private:
    key = secrets.token_hex(32)
    key_path = Path(private) / "key"
    key_path.write_text(key + "\n")
    key_path.chmod(0o600)
    cert = Path(private) / "cert.pem"
    private_key = Path(private) / "private.pem"
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                    "-subj", "/CN=localhost", "-addext", "subjectAltName=IP:127.0.0.1",
                    "-keyout", private_key, "-out", cert], check=True, stderr=subprocess.DEVNULL)
    context = ssl.create_default_context(cafile=str(cert))
    args = [str(server), "--ssl-cert-file", str(cert), "--ssl-key-file", str(private_key), "--no-slots", "--host", "127.0.0.1", "--port", str(port), "--api-key-file", str(key_path),
            "--no-webui", "--no-agent", "--no-webui-mcp-proxy", "--offline", "-m", str(model),
            "-dev", "CUDA0", "-ngl", "99", "-c", "512", "-np", "1"]
    start = time.monotonic()
    with open("server.log", "x") as log, subprocess.Popen(args, stdout=log, stderr=log) as process:
        try:
            deadline = start + 90
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    raise RuntimeError("Server exited. See server.log")
                conn = HTTPSConnection("127.0.0.1", port, context=context, timeout=5)
                try:
                    conn.request("GET", "/health")
                    response = conn.getresponse()
                    if response.status == 200:
                        break
                except ConnectionRefusedError:
                    pass
                finally:
                    conn.close()
                time.sleep(0.2)
            else:
                raise TimeoutError("Server not ready")
            ready = time.monotonic()
            body = json.dumps({"messages": [{"role": "user", "content": "What does TCP do? Answer briefly."}],
                               "stream": True, "temperature": 0, "max_tokens": 32})
            conn = HTTPSConnection("127.0.0.1", port, context=context, timeout=60)
            conn.request("POST", "/v1/chat/completions", body, {"Content-Type": "application/json"})
            denied = conn.getresponse().status
            conn.close()
            if denied not in (401, 403):
                raise RuntimeError(f"Unexpected anonymous status {denied}")
            conn = HTTPSConnection("127.0.0.1", port, context=context, timeout=60)
            begin = time.monotonic()
            conn.request("POST", "/v1/chat/completions", body,
                         {"Content-Type": "application/json", "Authorization": "Bearer " + key})
            response = conn.getresponse()
            if response.status != 200:
                raise RuntimeError(f"Request failed with HTTP {response.status}")
            first = None
            chunks = []
            for line in response:
                if not line.startswith(b"data: "):
                    continue
                if line.strip() == b"data: [DONE]":
                    break
                choices = json.loads(line[6:]).get("choices")
                if choices and (content := choices[0]["delta"].get("content")):
                    if first is None:
                        first = time.monotonic()
                    chunks.append(content)
            else:
                raise RuntimeError("Stream ended without completion")
            conn.close()
            if first is None:
                raise RuntimeError("Empty answer")
            print(json.dumps({"scope": "PC loopback HTTPS", "anonymous_http": denied, "authenticated_http": 200,
                              "ready_s": ready-start, "first_text_ms": (first-begin)*1000,
                              "complete_ms": (time.monotonic()-begin)*1000, "answer": "".join(chunks)}))
        finally:
            process.terminate()
            try:
                process.wait(10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", port)) == 0:
            raise RuntimeError("Listener remains open")
