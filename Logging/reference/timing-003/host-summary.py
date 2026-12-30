"""Summarize Windows counters and WSL pressure without exporting process names."""
import argparse
import csv
import json
from pathlib import Path
import statistics

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("windows", type=Path, help="windows.csv copied locally to WSL")
parser.add_argument("pressure", type=Path, help="pressure.jsonl")
args = parser.parse_args()
counters = {}
invalid = 0
stamps = set()
with args.windows.open(encoding="utf-8-sig", newline="") as source:
    for row in csv.DictReader(source):
        stamps.add(row["utc"])
        if row["Status"] not in ("0", "1"):
            invalid += 1
            continue
        path = row["Path"].lower()
        if "\\process(" in path:
            continue
        name = path.split("\\", 3)[-1]
        counters.setdefault(name, []).append(float(row["CookedValue"]))
samples = [json.loads(line) for line in args.pressure.open()]
if len(samples) < 2 or not counters:
    parser.error("Insufficient host data")
summary = {"windows_samples": len(stamps), "invalid_windows_rows": invalid,
           "windows_counters": {key: {"count": len(data), "min": min(data), "max": max(data),
                                      "median": statistics.median(data)} for key, data in counters.items()},
           "wsl_samples": len(samples), "wsl_span_s": (samples[-1]["monotonic_ns"] - samples[0]["monotonic_ns"]) / 1e9,
           "wsl_pressure_us": {}}
for resource in ("memory", "cpu", "io"):
    key = "/proc/pressure/" + resource
    if any(not isinstance(s[key], str) for s in samples):
        summary["wsl_pressure_us"][resource] = None
        continue
    totals = [dict((line.split()[0], int(line.split("total=")[1])) for line in s[key].splitlines()) for s in samples]
    summary["wsl_pressure_us"][resource] = {k: totals[-1][k] - totals[0][k] for k in totals[0]}
available = [int(line.split()[1]) for s in samples if isinstance(s["/proc/meminfo"], str)
             for line in s["/proc/meminfo"].splitlines() if line.startswith("MemAvailable:")]
summary["wsl_min_available_kib"] = min(available, default=None)
print(json.dumps(summary, indent=2))
