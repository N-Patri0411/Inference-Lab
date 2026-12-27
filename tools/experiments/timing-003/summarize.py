"""Summarize non-additive host intervals from a timing-003 benchmark or worker."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import statistics

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("log", type=Path)
parser.add_argument("--steps", type=int, default=64)
parser.add_argument("--repetitions", type=int, default=12)
parser.add_argument("--activation-bytes", type=int, default=3584)
args = parser.parse_args()
events = []
with args.log.open(errors="replace") as source:
    for line in source:
        if not line.startswith("LAB "):
            continue
        _, start, end, thread, event, size, name = line.strip().split(maxsplit=6)
        events.append((int(start), int(end), thread, event, int(size), name))
if not events or any(end < start for start, end, *_ in events):
    parser.error("Missing or invalid timing records")
events.sort()
steps = [e for e in events if e[3] == "step" and e[5] == "decode"]
if steps:
    if [e[4] for e in steps] != list(range(args.steps)) * args.repetitions:
        parser.error("Unexpected decode sequence")
    windows = [(start, end) for start, end, *_ in steps]
    host = "pc"
else:
    commands = [e for e in events if e[3] == "server_command"]
    windows = []
    for i, event in enumerate(commands):
        if event[5] != "GRAPH_RECOMPUTE":
            continue
        group = commands[i-6:i+2]
        if [e[5] for e in group] != ["SET_TENSOR"] * 6 + ["GRAPH_RECOMPUTE", "GET_TENSOR"]:
            parser.error("Worker sequence changed. Inspect the raw command log.")
        windows.append((group[0][0], group[-1][1]))
    host = "laptop"
if len(windows) != args.steps * args.repetitions:
    parser.error(f"Expected {args.steps * args.repetitions} windows, found {len(windows)}")
if any(a[1] > b[0] for a, b in zip(windows, windows[1:])):
    parser.error("Overlapping steps")
metrics = defaultdict(dict)
iterator = iter(events)
event = next(iterator, None)
for number, (start, end) in enumerate(windows):
    metrics["window"][number] = end - start
    while event and event[0] < end:
        a, b, thread, kind, size, name = event
        if a >= start and b <= end and kind not in ("step", "repetition"):
            key = kind
            if kind in ("dispatch_io", "dispatch_wait", "server_command"):
                key += "." + name
            if kind in ("rpc_set", "rpc_get", "h2d", "d2h", "backend_copy") and size == args.activation_bytes:
                key += f".{size}B"
            metrics[key][number] = metrics[key].get(number, 0) + b - a
        event = next(iterator, None)

def summary(values):
    samples = sorted(v / 1000 for v in values.values())
    return {"steps_present": len(samples), "median_us": round(statistics.median(samples), 3),
            "p95_us": round(samples[(95 * len(samples) - 1) // 100], 3)}

print(json.dumps({"host": host, "steps": len(windows),
                  "scope": "PC decode step or worker first SET through GET response. Nested intervals overlap.",
                  "timings": {key: summary(values) for key, values in sorted(metrics.items())}}, indent=2))
