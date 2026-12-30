"""Start one side of the two-host Qwen 14B lab under Ubuntu WSL."""
import argparse
from contextlib import contextmanager
import hashlib
from http.client import HTTPConnection
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import signal
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time

from gateway import Gateway

MANIFEST = Path(__file__).resolve().parents[1] / "tools/experiments/timing-003/qwen14.sha256"


def read_config(path):
    cfg = json.loads(path.read_text())
    clients = ipaddress.IPv4Network(cfg["clients"])
    if not clients.is_private or clients.prefixlen < 16:
        raise ValueError("Expected a private LAN, /16 or narrower")
    for field in ("gateway_ip", "pc_ethernet", "worker_ethernet"):
        addr = ipaddress.IPv4Address(cfg[field])
        if not addr.is_private or addr.is_loopback or addr.is_unspecified or addr.is_reserved:
            raise ValueError(f"Invalid local address for {field}")
        if (addr in clients) != (field == "gateway_ip"):
            raise ValueError("Use separate LAN and Ethernet networks")
    if cfg["worker_ethernet"] == cfg["pc_ethernet"]:
        raise ValueError("Use distinct Ethernet peers")
    for field in ("rpc_port", "https_port"):
        if type(cfg[field]) is not int or not 1024 <= cfg[field] <= 65535:
            raise ValueError(f"Invalid {field}")
    if type(cfg.get("worker_timing", False)) is not bool:
        raise ValueError("worker_timing must be true or false")
    if cfg["rpc_port"] == cfg["https_port"] or cfg["context"] not in (512, 16384):
        raise ValueError("Use distinct ports and context 512 or 16384")
    return cfg


def route(cfg, role):
    source, peer = cfg["pc_ethernet"], cfg["worker_ethernet"]
    if role == "worker":
        source, peer = peer, source
    output = subprocess.check_output(["ip", "-4", "-json", "route", "get", peer], timeout=5)
    entry = json.loads(output)[0]
    if entry.get("prefsrc") != source or "gateway" in entry or entry.get("dev") in (None, "lo"):
        raise RuntimeError("Direct Ethernet route unavailable")
    return entry["dev"]


def check(cfg, role):
    if os.getuid() == 0:
        raise RuntimeError("Use a non-root account")
    for tool in ["ip", "ss", "nvidia-smi"] + (["openssl", "sha256sum"] if role == "gateway" else []):
        if not shutil.which(tool):
            raise RuntimeError(f"Install {tool}")
    binary = Path(cfg[role + "_bin"]).expanduser().resolve()
    if not binary.is_file() or not os.access(binary, os.X_OK):
        raise RuntimeError(f"Missing executable {binary}")
    for name in ("libggml-rpc.so", "libggml-cuda.so"):
        if not (binary.parent / name).is_file():
            raise RuntimeError(f"Missing {name} beside {binary}")
    address = ((cfg["gateway_ip"], cfg["https_port"]) if role == "gateway"
               else (cfg["worker_ethernet"], cfg["rpc_port"]))
    with socket.socket() as test:
        test.bind(address)
    print("Direct interface", route(cfg, role), flush=True)
    subprocess.run(["nvidia-smi", "--query-gpu=name,memory.free,memory.total", "--format=csv"],
                   check=True, timeout=15)
    if role == "gateway":
        subprocess.run(["sha256sum", "-c", str(MANIFEST)], cwd=Path(cfg["model_dir"]).expanduser(),
                       check=True)
    elif cfg.get("worker_timing"):
        build = binary.parents[2]
        subprocess.run(["sha256sum", "-c", "binaries.sha256"], cwd=build, check=True)
        if binary != build / "build/bin/ggml-rpc-server":
            raise ValueError("Expected the timing-003 worker path")
    return binary


class Evidence:
    def __init__(self):
        self.layers = {}
        self.output = set()
        self.context = None

    def observe(self, line):
        if match := re.search(r"layer\s+(\d+) assigned to device (\w+)", line):
            self.layers[int(match[1])] = match[2]
        if match := re.search(r"tensor (output(?:_norm)?\.weight) .*buffer type overridden to CUDA0", line):
            self.output.add(match[1])
        if match := re.search(r"llama_context: n_ctx\s+=\s*(\d+)", line):
            self.context = int(match[1])

    def valid(self, context):
        return (self.context == context and len(self.output) == 2 and
                all(self.layers.get(i) == ("CUDA0" if i < 36 else "RPC0") for i in range(48)))


@contextmanager
def child(command, log, context, timing=False):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("LLAMA_ARG_", "LAB_", "GGML_RPC_"))}
    env["LD_LIBRARY_PATH"] = str(Path(command[0]).parent)
    if timing:
        env["LAB_TIMING"] = "1"
    evidence = Evidence()
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, errors="replace", env=env, start_new_session=True)

    def drain():
        for line in process.stdout:
            evidence.observe(line)
            log.backend(line)

    reader = threading.Thread(target=drain, daemon=True)
    try:
        reader.start()
        log.event("startup", child_pid=process.pid, context=context, timing=timing)
        yield process, evidence
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        reader.join(timeout=5)
        process.stdout.close()


def serve_worker(cfg, binary, log):
    address = cfg["worker_ethernet"]
    port = str(cfg["rpc_port"])
    command = [str(binary), "--host", address, "--port", port, "--device", "CUDA0"]
    with child(command, log, cfg["context"], cfg.get("worker_timing", False)) as (process, _):
        deadline = time.monotonic() + 30
        while process.poll() is None and time.monotonic() < deadline:
            listing = subprocess.check_output(["ss", "-Hltpn", "sport", "=", ":" + port], text=True)
            if any(row.split()[3] == f"{address}:{port}" and f"pid={process.pid}," in row
                   for row in listing.splitlines()):
                break
            time.sleep(0.25)
        else:
            raise RuntimeError("Worker failed to bind")
        log.event("ready")
        print("RPC ready on", address, port, flush=True)
        while process.poll() is None:
            route(cfg, "worker")
            time.sleep(2)
        raise RuntimeError("Worker exited unexpectedly")


def start_command(cfg, binary, port, key_file):
    model = Path(cfg["model_dir"]).expanduser() / MANIFEST.read_text().splitlines()[0].split()[1]
    return [str(binary), "--host", "127.0.0.1", "--port", str(port),
            "--api-key-file", str(key_file), "--no-slots", "--no-webui", "--no-agent",
            "--no-webui-mcp-proxy", "--offline", "-m", str(model), "-ngl", "99",
            "-np", "1", "-c", str(cfg["context"]), "-b", "128", "-ub", "128",
            "--verbosity", "5", "--no-context-shift",
            "--rpc", f"{cfg['worker_ethernet']}:{cfg['rpc_port']}", "-dev", "CUDA0,RPC0",
            "-sm", "layer", "-ts", "71/27", "-ot", "^output(_norm)?[.]weight$=CUDA0"]


def wait_ready(process, evidence, port, cfg):
    deadline = time.monotonic() + 180
    while process.poll() is None and time.monotonic() < deadline:
        conn = HTTPConnection("127.0.0.1", port, timeout=3)
        try:
            conn.request("GET", "/health")
            if conn.getresponse().status == 200 and evidence.valid(cfg["context"]):
                return
        except OSError:
            pass
        finally:
            conn.close()
        time.sleep(0.5)
    raise RuntimeError("Backend startup or 36/12 placement verification failed")


def serve_gateway(cfg, binary, log):
    address = (cfg["gateway_ip"], cfg["https_port"])
    base = Path.home() / ".local/state/inference-lab"
    base.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="session-", dir=base) as temp:
        root = Path(temp)
        cert, private = root / "certificate.pem", root / "private.pem"
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                        "-subj", "/CN=InferenceLab", "-addext", f"subjectAltName=IP:{address[0]}",
                        "-keyout", str(private), "-out", str(cert)], check=True, stderr=subprocess.DEVNULL)
        token = secrets.token_hex(32)
        backend_key = secrets.token_hex(32)
        key_file = root / "backend.key"
        key_file.write_text(backend_key)
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        command = start_command(cfg, binary, port, key_file)
        route(cfg, "gateway")
        with child(command, log, cfg["context"]) as (process, evidence):
            wait_ready(process, evidence, port, cfg)
            with Gateway(address, cfg["clients"], cert, private, token, (port, backend_key),
                         lambda: route(cfg, "gateway"), log) as server:
                pem = cert.read_text()
                profile = root / "profile.json"
                profile.write_text(json.dumps(dict(host=address[0], port=address[1], certificate=pem,
                    fingerprint=hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).hexdigest(), api_key=token)))
                log.event("ready")
                print("36/12 placement verified. Transfer this private client profile securely:", profile, flush=True)
                while process.poll() is None:
                    route(cfg, "gateway")
                    server.handle_request()
                raise RuntimeError("Backend exited unexpectedly")


def stop(*_):
    raise KeyboardInterrupt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["gateway", "worker", "check"])
    parser.add_argument("--role", choices=["gateway", "worker"], default="gateway", help="Role for check")
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--confirmed-isolation", action="store_true")
    args = parser.parse_args()
    if args.mode != "check" and not args.confirmed_isolation:
        parser.error("Confirm RPC isolation on both hosts before supplying --confirmed-isolation")
    os.umask(0o077)
    cfg = read_config(args.config)
    role = args.role if args.mode == "check" else args.mode
    binary = check(cfg, role)
    if args.mode == "check":
        print("Local checks passed. Verify firewall scope and peer readiness separately.")
        return
    from lab_logging import SessionLog
    signal.signal(signal.SIGTERM, stop)
    log = SessionLog(role)
    try:
        # Interrupt even a streaming request so the child cleanup runs on log failure.
        log.handler.on_failure = lambda: os.kill(os.getpid(), signal.SIGTERM)
        if role == "worker":
            serve_worker(cfg, binary, log)
        else:
            serve_gateway(cfg, binary, log)
    except KeyboardInterrupt:
        pass
    except Exception as exc:
        log.event("error", error_type=type(exc).__name__)
        raise
    finally:
        log.handler.on_failure = None
        log.event("stopped")
        log.close()


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
