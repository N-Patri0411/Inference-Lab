"""Capture WSL pressure and process counters. Stop with Ctrl+C."""
import argparse
import datetime
import json
from pathlib import Path
import time

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("output", type=Path)
parser.add_argument("pid", type=int)
parser.add_argument("--seconds", type=int, default=900)
args = parser.parse_args()
sources = ["/proc/pressure/cpu", "/proc/pressure/memory", "/proc/pressure/io",
           "/proc/meminfo", "/proc/stat", "/proc/vmstat", f"/proc/{args.pid}/stat",
           f"/proc/{args.pid}/status", f"/proc/{args.pid}/schedstat"]
start = time.monotonic()
with args.output.open("x") as out:
    try:
        while time.monotonic() - start < args.seconds:
            sample = {"utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                      "monotonic_ns": time.monotonic_ns()}
            for path in sources:
                try:
                    sample[path] = Path(path).read_text()
                except OSError as exc:
                    sample[path] = {"error": str(exc)}
            sample["end_ns"] = time.monotonic_ns()
            print(json.dumps(sample), file=out, flush=True)
            time.sleep(max(0, 0.1 - (sample["end_ns"] - sample["monotonic_ns"]) / 1e9))
    except KeyboardInterrupt:
        pass
