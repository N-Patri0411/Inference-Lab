"""Account for the steady-state 18/6 RPC trace using diagnostic 002 PC files."""
import argparse
import json
import re
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("directory", type=Path, help="PC distributed-diagnostic-002 directory")
root = parser.parse_args().directory
trace = (root / "pc18.log").read_text()
timing = next(row for row in json.loads((root / "clean18.json").read_text()) if row["n_gen"])
debug = json.loads((root / "pc18.json").read_text())[0]
for field in ("build_commit", "model_filename", "devices", "tensor_split", "tensor_buft_overrides",
              "n_prompt", "n_gen", "n_depth", "n_batch", "n_ubatch", "type_k", "type_v"):
    if timing[field] != debug[field]:
        raise ValueError(f"Different settings for {field}")
steps = timing["n_gen"]
expected_inputs = {
    "l_out-17": 3584, "inp_pos": 4, "attn_inp_k_idxs": 8, "attn_inp_v_idxs": 8,
    "attn_inp_kq_mask": 512, "out_ids": 4,
}
# One warmup graph is followed by one cached graph request per measured step.
blocks = re.split(r"(?=\[ggml_backend_rpc_buffer_set_tensor\] tensor: RPC0\[[^]]+\]#l_out-17#0)", trace)
if len(blocks) != steps + 2:
    raise ValueError("Unexpected number of activation writes")
for index, block in enumerate(blocks[1:]):
    inputs = re.findall(r"tensor: RPC0\[.*?\]#([^#]+)#0 .*?size: ([\d.]+) (KiB|B)", block)
    sizes = [(name, int(float(value) * (1024 if unit == "KiB" else 1))) for name, value, unit in inputs]
    if sizes != list(expected_inputs.items()):
        raise ValueError(f"Unexpected inputs at step {index}")
    commands = re.findall(r"\[work\] (\w+) \(in: ([^,]+), out: ([^)]+)\)", block)
    graph = ("GRAPH_COMPUTE", "87.49 KiB", "0 B") if index == 0 else ("GRAPH_RECOMPUTE", "12 B", "0 B")
    expected = [("SET_TENSOR", "305 B", "0 B")] * 6 + [graph, ("GET_TENSOR", "312 B", "3.50 KiB")]
    if commands[:8] != expected or block.count("tensor: norm [RMS_NORM, f32, [896, 1, 1, 1]]") != 1:
        raise ValueError(f"Unexpected RPC sequence at step {index}")

# Each request has a command byte and uint64 length. Only GET has a response.
tx = sum(expected_inputs.values()) + 6 * (9 + 305) + 9 + 12 + 9 + 312
rx = 8 + 3584
print(f"Verified {steps} steps plus one warmup. RPC bytes/step TX={tx} RX={rx}")
print(f"Payload serialization at 1 Gbit/s: {(tx + rx) * 8 / 1000:.3f} us/step")
for label, row in [("debug", debug), ("debug-off estimate", timing)]:
    seconds = row["avg_ns"] / 1e9
    print(f"{label}: {seconds * 1000 / steps:.3f} ms/step, "
          f"TX {tx * steps * 8 / seconds / 1e6:.2f} Mbit/s, RX {rx * steps * 8 / seconds / 1e6:.2f} Mbit/s")
