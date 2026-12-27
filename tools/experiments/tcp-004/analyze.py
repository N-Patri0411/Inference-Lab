"""Match consecutive result requests with their PC-local TCP_INFO snapshots."""
import json
from pathlib import Path
from statistics import median
import sys

trial = Path(sys.argv[1])
bench, = json.loads((trial / "bench.json").read_text())
rows = [line.split() for line in (trial / "client.log").open() if line.startswith(("LAB ", "TCP "))]
steps = [row for row in rows if row[0] == "LAB" and row[4] == "step" and row[-1] == "decode"]
tcp = [row for row in rows if row[0] == "TCP"]
writes = [row for row in rows if row[0] == "LAB" and row[4] in ("send", "sendmsg")]
if len(steps) != bench["n_gen"] * len(bench["samples_ns"]):
    raise SystemExit("Incomplete step trace")
windows = []
calls = []
for index, step in enumerate(steps):
    start, end = int(step[1]), int(step[2])
    snapshots = [row for row in tcp if start <= int(row[1]) <= end]
    if [s[2] for s in snapshots] != ["before", "after"]:
        raise SystemExit("Missing or ambiguous TCP_INFO samples")
    before, after = snapshots
    delta = int(after[5]) - int(before[5])
    if delta < 0:
        raise SystemExit("TCP counter reset")
    calls.append(sum(1 for row in writes if start <= int(row[1]) and int(row[2]) <= end))
    windows.append({"repetition": index // bench["n_gen"] + 1, "step": int(step[5]),
                    "ms": (end-start)/1e6, "retrans": delta, "rto_us": int(before[3]),
                    "dsack_delta": int(after[7]) - int(before[7])})
durations = sorted(w["ms"] for w in windows)
slow = [w for w in windows if w["ms"] > 100]
print(json.dumps({"mode": trial.name.split("-")[0], "steps": len(steps), "mean_steps_per_s": bench["avg_ts"],
                  "median_ms": median(durations), "p95_ms": durations[(95*len(steps)-1)//100],
                  "p99_ms": durations[(99*len(steps)-1)//100], "max_ms": max(durations),
                  "slow_steps": len(slow), "slow_with_retrans": sum(w["retrans"] > 0 for w in slow),
                  "retrans_during_get": sum(w["retrans"] for w in windows),
                  "dsack_during_get": sum(w["dsack_delta"] for w in windows),
                  "median_write_calls": median(calls), "slow_details": slow,
                  "step_details": windows}, indent=2))
