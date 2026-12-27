"""Read GGUF tensor metadata with the pinned GGML library, without allocating weights."""
import argparse
import ctypes as c
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("library", type=Path)
parser.add_argument("shards", type=Path, nargs="+")
parser.add_argument("--pc-blocks", type=int, default=36)
args = parser.parse_args()
lib = c.CDLL(str(args.library.resolve()))

class Params(c.Structure):
    _fields_ = [("no_alloc", c.c_bool), ("ctx", c.c_void_p)]

lib.gguf_init_from_file.argtypes = [c.c_char_p, Params]
lib.gguf_init_from_file.restype = c.c_void_p
lib.gguf_free.argtypes = [c.c_void_p]
lib.gguf_free.restype = None
lib.gguf_get_n_tensors.argtypes = [c.c_void_p]
lib.gguf_get_n_tensors.restype = c.c_int64
lib.gguf_get_tensor_name.argtypes = [c.c_void_p, c.c_int64]
lib.gguf_get_tensor_name.restype = c.c_char_p
lib.gguf_get_tensor_size.argtypes = [c.c_void_p, c.c_int64]
lib.gguf_get_tensor_size.restype = c.c_size_t

weights = {}
for path in args.shards:
    ctx = lib.gguf_init_from_file(bytes(path), Params(True, None))
    if not ctx:
        parser.error(f"Cannot read {path}")
    try:
        for i in range(lib.gguf_get_n_tensors(ctx)):
            name = lib.gguf_get_tensor_name(ctx, i).decode()
            if name in weights:
                parser.error(f"Duplicate tensor {name}")
            weights[name] = lib.gguf_get_tensor_size(ctx, i)
    finally:
        lib.gguf_free(ctx)
blocks = {int(name.split(".")[1]) for name in weights if name.startswith("blk.")}
if blocks != set(range(48)) or not {"output.weight", "output_norm.weight", "token_embd.weight"} <= weights.keys():
    parser.error("Expected all 48 Qwen2.5-14B blocks and input/output weights")
totals = {"pc": 0, "laptop": 0, "input embedding": 0}
for name, size in weights.items():
    if name == "token_embd.weight":
        group = "input embedding"
    elif name in ("output.weight", "output_norm.weight"):
        group = "pc"
    elif name.startswith("blk."):
        group = "pc" if int(name.split(".")[1]) < args.pc_blocks else "laptop"
    else:
        parser.error(f"Review unexpected tensor {name}")
    totals[group] += size
for group, size in totals.items():
    print(f"{group}: {size:,} bytes ({size / 2**20:.2f} MiB)")
print(f"Total tensor data: {sum(totals.values()) / 2**30:.3f} GiB")
print("Weight estimates exclude runtime buffers, alignment and KV cache.")
