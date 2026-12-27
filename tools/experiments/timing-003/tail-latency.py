"""Inspect long PC decode steps and bracket them with local TCP snapshots."""
import argparse
import json
from pathlib import Path
import re
from statistics import median

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("directory", type=Path, help="PC results directory containing client.log")
parser.add_argument("--threshold-ms", type=float, default=100)
args = parser.parse_args()
root = args.directory
samples, = (root / "metrics").glob("*/pc/samples.jsonl")
snapshots = [s for s in map(json.loads, samples.open()) if "sockets" in s]
events = []
for line in (root / "client.log").open(errors="replace"):
    if line.startswith("LAB "):
        _, start, end, thread, kind, size, label = line.strip().split(maxsplit=6)
        events.append((int(start), int(end), kind, int(size), label))
steps = sorted(e for e in events if e[2] == "step" and e[4] == "decode")
benchmark, = json.loads((root / "bench.json").read_text())
width = benchmark["n_gen"]
if len(steps) != width * len(benchmark["samples_ns"]):
    parser.error("Incomplete timing log")
def tcp(sample):
    lines = sample["sockets"]["stdout"].splitlines()
    matches = [line for i, line in enumerate(lines[1:], 1) if ":50052" in lines[i-1]]
    if len(matches) != 1:
        return {}
    return dict(re.findall(r"\b(rto|retrans|bytes_retrans|dsack_dups):([\d/]+)", matches[0]))

durations = [(b-a)/1e6 for a, b, *_ in steps]
print(f"{len(steps)} steps, median {median(durations):.3f} ms")
for index, (a, b, _, step, _) in enumerate(steps):
    if durations[index] <= args.threshold_ms:
        continue
    reads = [(end-start)/1e6 for start, end, event, size, _ in events
             if event == "recv" and size == 8 and a <= start and end <= b]
    pair = next(((s, t) for s, t in zip(snapshots, snapshots[1:])
                 if s["monotonic_ns"] <= a < t["monotonic_ns"]), None)
    print(f"rep {index//width+1} step {step} (zero-based) {durations[index]:.2f} ms, "
          f"8-byte reads ms {reads}, TCP snapshots around step start "
          f"{[tcp(s) for s in pair] if pair else 'missing'}")
