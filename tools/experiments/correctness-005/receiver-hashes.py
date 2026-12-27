"""Report only hashes for the two bounded synthetic activation captures."""
from pathlib import Path
import hashlib

path = Path.home() / "inference-lab-results/correctness-005/laptop"
sizes = [int(line.split()[1]) for line in (path / "worker.log").read_text().splitlines()
         if line.startswith("LAB_ACTIVATION ")]
if sizes != ([17 * 20480] + [20480] * 31) * 2:
    raise SystemExit(f"Unexpected capture sequence: {sizes}")
data = (path / "activation.f32").read_bytes()
width = 48 * 20480
if len(data) != width * 2:
    raise SystemExit("Incomplete activation file")
for i, mode in enumerate(("separate", "grouped")):
    print(mode, hashlib.sha256(data[i * width:(i + 1) * width]).hexdigest())
