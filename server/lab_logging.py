"""Session-long event and host sampling. Backend output is parsed by allowlist."""
from collections import Counter
from datetime import datetime, timezone
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import re
import secrets
import subprocess
import threading
import time

RUNS = Path(__file__).resolve().parents[1] / "Logging" / "runs"
GPU_FIELDS = "index,utilization.gpu,utilization.memory,memory.used,memory.free,power.draw,temperature.gpu"
PRIVATE = re.compile(r"authorization|credential|password|secret|api_key|prompt$|content|body|headers|messages|private_key|^token$|answer|profile", re.I)


def counters():
    cpu = Path("/proc/stat").read_text().splitlines()[0].split()[1:9]
    memory = {line.split(":")[0]: int(line.split()[1])
              for line in Path("/proc/meminfo").read_text().splitlines()
              if line.startswith(("MemAvailable:", "SwapFree:", "MemTotal:"))}
    network = {}
    for line in Path("/proc/net/dev").read_text().splitlines()[2:]:
        interface, data = line.split(":")
        numbers = list(map(int, data.split()))
        network[interface.strip()] = dict(zip(
            ("rx_bytes", "rx_packets", "rx_errors", "rx_drops", "tx_bytes", "tx_packets", "tx_errors", "tx_drops"),
            numbers[:4] + numbers[8:12]))
    lines = [s.split() for s in Path("/proc/net/snmp").read_text().splitlines() if s.startswith("Tcp:")]
    tcp = dict(zip(lines[0][1:], map(int, lines[1][1:])))
    return dict(cpu_ticks=list(map(int, cpu)), memory_kib=memory, interfaces=network,
                tcp={k: tcp[k] for k in ("InSegs", "OutSegs", "RetransSegs", "CurrEstab")})


class SessionLog:
    def __init__(self, role, *, directory=RUNS, interval=5):
        self.role = role
        self.run = os.getenv("LAB_RUN_ID", "local")
        self.session = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + secrets.token_hex(4)
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.path = directory / f"{role}-{self.session}.jsonl"
        self.path.touch(mode=0o600, exist_ok=False)
        self.handler = RotatingFileHandler(self.path, maxBytes=16*1024*1024, backupCount=8, encoding="utf-8")
        self.logger = logging.Logger(self.session, logging.INFO)
        self.logger.addHandler(self.handler)
        self.stop = threading.Event()
        self.counts = Counter()
        self.lock = threading.Lock()
        self.interval = interval
        self.event("start", pid=os.getpid(), interval_s=interval)
        self.thread = threading.Thread(target=self._sample, daemon=True)
        self.thread.start()

    def event(self, name, **fields):
        safe = {k: v for k, v in fields.items() if not PRIVATE.search(k)}
        record = dict(utc=datetime.now(timezone.utc).isoformat(), mono_ns=time.monotonic_ns(),
                      role=self.role, run_id=self.run, session=self.session, event=name, fields=safe)
        self.logger.info(json.dumps(record, ensure_ascii=True, default=str, allow_nan=False))

    def backend(self, line):
        # Count hot-path events in memory to keep disk I/O off individual token transfers.
        if line.startswith("LAB "):
            parts = line.split(maxsplit=6)
            if len(parts) == 7:
                _, start, end, _, kind, size, label = parts
                with self.lock:
                    self.counts[kind] += 1
                    if start.isdigit() and end.isdigit():
                        self.counts[kind + "_ns"] += int(end) - int(start)
                    if kind in ("h2d", "d2h") and size.isdigit():
                        self.counts[kind + "_bytes"] += int(size)
                        if size == "20480" and ((kind == "h2d" and "l_out-35" in label)
                                                or (kind == "d2h" and label.strip() == "norm")):
                            self.counts[kind + "_boundary_20k"] += 1
            return
        match = re.search(r"(prompt eval|eval) time\s*=\s*([\d.]+) ms /\s*(\d+) tokens", line)
        if match:
            self.event("engine_timing", phase=match[1], ms=float(match[2]), tokens=int(match[3]))
            return
        match = re.search(r"(CUDA0|RPC0|CPU_Mapped)(?:\[[^]]+\])?\s+(KV|model|compute) buffer size =\s*([\d.]+) MiB", line)
        if match:
            self.event("buffer", device=match[1], kind=match[2], mib=float(match[3]))
        elif "Accepted client connection" in line or "Client connection closed" in line:
            self.event("rpc_open" if "Accepted client" in line else "rpc_close")

    def _flush_counts(self):
        with self.lock:
            data = dict(self.counts)
            self.counts.clear()
        if data:
            self.event("backend_counts", **data)

    def _sample(self):
        while not self.stop.is_set():
            tick = time.monotonic()
            self._flush_counts()
            try:
                self.event("host", **counters())
            except (OSError, ValueError, KeyError, IndexError) as exc:
                self.event("observer_error", source="proc", error_type=type(exc).__name__)
            try:
                result = subprocess.run(["nvidia-smi", "--query-gpu=" + GPU_FIELDS,
                                         "--format=csv,noheader,nounits"], check=True,
                                        capture_output=True, text=True, timeout=3)
                for row in result.stdout.splitlines():
                    self.event("gpu", **dict(zip(GPU_FIELDS.split(","), map(str.strip, row.split(",")))))
            except (OSError, subprocess.SubprocessError) as exc:
                self.event("observer_error", source="nvidia-smi", error_type=type(exc).__name__)
            self.stop.wait(max(0.1, self.interval - (time.monotonic() - tick)))

    def close(self):
        if self.stop.is_set():
            return
        self.stop.set()
        self.thread.join()
        self._flush_counts()
        self.event("stop")
        self.logger.removeHandler(self.handler)
        self.handler.close()
