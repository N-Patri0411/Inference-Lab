"""Compare matched PC conditions by trial and by round, using measured decode time."""
import argparse
import json
import sys
from pathlib import Path
from statistics import mean, median

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("pc", type=Path, help="closeout-007-timing/pc")
args = parser.parse_args()
modes = ("plain", "traced", "observed", "grouped")
settings = {"plain": "0 separate 0", "traced": "1 separate 1",
            "observed": "1 separate 1", "grouped": "1 grouped 1"}
results = {mode: [] for mode in modes}
trials = sorted((p for p in args.pc.iterdir() if p.is_dir()), key=lambda p: int(p.name.split("-")[1]))
if len(trials) != 12:
    parser.error("Need all 12 trials")
reference = None
mixed_controls = False
for index, path in enumerate(trials):
    mode, number = path.name.split("-")
    actual = (path / "settings.txt").read_text().strip()
    if mode == "plain" and actual == "0 separate 1":
        mixed_controls = True
    elif actual != settings[mode]:
        parser.error(f"Unexpected settings in {path}")
    if int(number) != index:
        parser.error(f"Unexpected order or settings in {path}")
    row, = json.loads((path / "bench.json").read_text())
    config = {k: v for k, v in row.items() if k not in {
        "samples_ns", "samples_ts", "test_time", "avg_ns", "avg_ts", "stddev_ns", "stddev_ts"
    }}
    if reference is None:
        reference = config
    if config != reference or (row["n_gen"], row["n_prompt"], row["n_depth"]) != (64, 0, 0):
        parser.error(f"Workload changed in {path}")
    samples = row["samples_ns"]
    if len(samples) != 3 or min(samples) <= 0:
        parser.error(f"Bad samples in {path}")
    trial = {"trial": index + 1, "ms_per_step": mean(samples) / 64e6,
             "steps_per_s": 64e9 / mean(samples)}
    trial["settings"] = actual
    log = (path / "client.log").read_text().splitlines()
    if any(line.startswith("TCP ") for line in log) != actual.endswith(" 1"):
        parser.error(f"TCP snapshot mismatch in {path}")
    if any(line.startswith("LAB ") for line in log) != actual.startswith("1 "):
        parser.error(f"Timing mismatch in {path}")
    if mode != "plain":
        spans = [line.split() for line in log if " repetition " in line and line.startswith("LAB ")]
        if len(spans) != 3:
            parser.error(f"Missing repetition spans in {path}")
        mono = [int(s[2]) - int(s[1]) for s in spans]
        trial["monotonic_ms_per_step"] = mean(mono) / 64e6
        trial["wall_minus_monotonic_ms"] = [(a-b)/1e6 for a, b in zip(samples, mono)]
        trace = json.loads((path / "tcp.json").read_text())
        if trace["steps"] != 192 or trace["mode"] != mode:
            parser.error(f"Bad trace in {path}")
        for key in ("median_write_calls", "retrans_during_get", "slow_steps", "max_ms"):
            trial[key] = trace[key]
    if mode == "observed":
        capture, = (path / "metrics").glob("*/pc/samples.jsonl")
        events = [json.loads(line) for line in capture.read_text().splitlines()]
        stop = events.pop()
        if stop["event"] != "collector_stopped" or stop["samples"] != len(events):
            parser.error(f"Collector did not stop cleanly in {path}")
        trial["samples"] = len(events)
        trial["command_errors"] = sum(event[k].get("exit_code") != 0
                                      for event in events for k in ("gpu", "sockets", "processes"))
        trial["decode_samples"] = 0
        windows = []
        for line in (path / "client.log").read_text().splitlines():
            if line.startswith("LAB ") and " repetition " in line:
                fields = line.split()
                windows.append((int(fields[1]), int(fields[2])))
        for event in events:
            tick = event["monotonic_ns"]
            if any(start <= tick <= end for start, end in windows):
                trial["decode_samples"] += 1
    results[mode].append(trial)

summary = {}
for mode, rows in results.items():
    if [(r["trial"]-1)//4 for r in rows] != [0, 1, 2]:
        parser.error(f"Expected one {mode} trial per round")
    if mode == "plain" and mixed_controls:
        continue
    ms = mean(r["ms_per_step"] for r in rows)
    summary[mode] = {"steps": 576, "ms_per_step": ms, "steps_per_s": 1000 / ms,
                     "median_trial_ms": median(r["ms_per_step"] for r in rows)}
    if mode != "plain":
        mono = [r["monotonic_ms_per_step"] for r in rows]
        summary[mode]["monotonic_ms_per_step"] = mean(mono)
        summary[mode]["monotonic_steps_per_s"] = 1000 / mean(mono)
        summary[mode]["monotonic_median_trial_ms"] = median(mono)
effects = {}
for name, base, changed in (("trace", "plain", "traced"), ("collector", "traced", "observed"),
                            ("grouping", "traced", "grouped"), ("combined", "plain", "observed")):
    if mixed_controls and base == "plain":
        continue
    metric = "ms_per_step" if base == "plain" else "monotonic_ms_per_step"
    a, b = summary[base][metric], summary[changed][metric]
    effects[name] = {"metric": metric, "delta_ms": b - a, "latency_pct": 100 * (b / a - 1),
                     "rate_pct": 100 * (a / b - 1),
                     "round_latency_pct": [100 * (y[metric] / x[metric] - 1)
                                          for x, y in zip(results[base], results[changed])]}
if mixed_controls:
    print("Mixed controls. Excluding pooled plain comparisons.", file=sys.stderr)
print(json.dumps({"mixed_controls": mixed_controls, "trials": results, "summary": summary, "effects": effects}, indent=2))
