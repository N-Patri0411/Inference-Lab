"""Replay Qwen2.5-0.5B transfer sizes from diagnostic 001, without starting RPC."""
import argparse
import math
import re
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("trace", type=Path, help="PC generation.log from distributed-diagnostic-001")
args = parser.parse_args()
trace = args.trace.read_text()
weights = {}
for name, size, unit in re.findall(
    r"buffer_set_tensor\] tensor: (\S+\.weight) .*?size: ([\d.]+) (B|KiB|MiB)", trace
):
    if name in weights:
        raise ValueError(f"Repeated weight transfer: {name}")
    weights[name] = float(size) * {"B": 1, "KiB": 1024, "MiB": 1024**2}[unit]
if {int(n.split(".")[1]) for n in weights if n.startswith("blk.")} != set(range(13, 24)):
    raise ValueError("Expected the recorded 13/11 split")
if not {"output.weight", "output_norm.weight"} <= weights.keys():
    raise ValueError("Missing output weights")
if trace.count("#l_out-12#0 [NONE, f32, [896, 1, 1, 1]]") != 65 or trace.count(
    "get_tensor_async] tensor: result_output [MUL_MAT, f32, [151936, 1, 1, 1]]"
) != 65:
    raise ValueError("Expected one warmup and 64 measured steps")

print("PC blocks | laptop blocks | output | -ts | upload MiB/load | return KiB/step | link ms/64 | link ms/prompt")
for remote in (11, 8, 6, 3, 1):
    local = 24 - remote
    # The loader divides 25 slots, including the output. Use the midpoint
    # of the interval that assigns exactly local blocks to the PC.
    ratio = (2 * local - 1, 51 - 2 * local)
    assert math.ceil(25 * ratio[0] / sum(ratio)) == local
    blocks = sum(size for name, size in weights.items()
                 if name.startswith("blk.") and int(name.split(".")[1]) >= local)
    for output in ("laptop", "PC"):
        upload = blocks
        if output == "laptop":
            upload += weights["output.weight"] + weights["output_norm.weight"]
        outbound = 896 * 4
        returned = 151936 * 4 if output == "laptop" else outbound
        # Payload serialization only. The return depends on the input.
        decode_ms = 64 * (outbound + returned) * 8 / 1e6
        prompt_ms = (256 * outbound + returned) * 8 / 1e6
        print(f"{local} | {remote} | {output} | {ratio[0]}/{ratio[1]} | "
              f"{upload/1024**2:.2f} | {returned/1024:.1f} | {decode_ms:.2f} | {prompt_ms:.2f}")
