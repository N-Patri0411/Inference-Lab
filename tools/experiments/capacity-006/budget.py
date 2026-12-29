"""Estimate per-GPU weights and KV for the Qwen2.5-14B lab fixture."""
import argparse
from pathlib import Path
import subprocess
import sys

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("library", type=Path)
parser.add_argument("shards", nargs="+", type=Path)
parser.add_argument("--context", type=int, default=16384)
parser.add_argument("--pc-blocks", type=int, choices=range(1, 48), default=37)
parser.add_argument("--pc-free", type=float, required=True, help="Free CUDA MiB")
parser.add_argument("--laptop-free", type=float, required=True, help="Free CUDA MiB")
args = parser.parse_args()
if args.context <= 0 or args.context % 256:
    parser.error("Use a positive allocated context divisible by 256")

reader = Path(__file__).resolve().parents[1] / "timing-003" / "qwen14-budget.py"
report = subprocess.check_output(
    [sys.executable, str(reader), str(args.library), *map(str, args.shards),
     "--pc-blocks", str(args.pc_blocks)], text=True
)
weights = {}
for line in report.splitlines():
    if " bytes (" in line:
        name, value = line.split(": ")
        weights[name] = int(value.split()[0].replace(",", "")) / 2**20

# Qwen2.5-14B has 8 KV heads of width 128. F16 K and V each use 2 bytes.
kv_per_block = args.context * 8 * 128 * 2 * 2 / 2**20
print(f"Context {args.context}, input embedding on host {weights['input embedding']:.2f} MiB")
print("All values in MiB. Remainder must cover compute, allocator and runtime overhead.")
for name, blocks, weight, free in (
    ("PC alone", 48, weights["pc"] + weights["laptop"], args.pc_free),
    ("PC", args.pc_blocks, weights["pc"], args.pc_free),
    ("Laptop", 48 - args.pc_blocks, weights["laptop"], args.laptop_free),
):
    kv = blocks * kv_per_block
    total = weight + kv
    print(f"{name} ({blocks} blocks) weights {weight:.2f}, KV {kv:.2f}, "
          f"minimum {total:.2f}, remaining {free - total:.2f}")
    if total > free:
        print("  Reject full offload at this free-memory reading.")
