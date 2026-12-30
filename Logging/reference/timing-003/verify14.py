"""Validate the measured Qwen2.5-14B placement and principal transfers."""
import json
from pathlib import Path
import re
import sys

log = Path(sys.argv[1]).read_text(errors="replace")
result, = json.loads(Path(sys.argv[2]).read_text())
placement = {int(i): dev for i, dev in re.findall(r"layer\s+(\d+) assigned to device (\w+)", log)}
if any(placement.get(i) != ("CUDA0" if i < 36 else "RPC0") for i in range(48)):
    raise SystemExit("Unexpected transformer block placement")
for name in ("output.weight", "output_norm.weight"):
    if not re.search(rf"tensor {re.escape(name)} .*buffer type overridden to CUDA0", log):
        raise SystemExit(f"Missing PC override for {name}")
steps = result["n_gen"] * len(result["samples_ns"])
for event, name in (("rpc_set", "l_out-35"), ("rpc_get", "norm")):
    count = sum(1 for line in log.splitlines()
                if line.startswith("LAB ") and f" {event} 20480 " in line and name in line)
    if count != steps + 1:
        raise SystemExit(f"Expected {steps + 1} {event} transfers of {name}, saw {count}")
print(f"Verified 36/12, PC output, and {steps} measured transfers each way plus warmup.")
