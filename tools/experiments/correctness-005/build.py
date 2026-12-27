"""Compile isolated capture libraries from the verified timing and grouped builds."""
from pathlib import Path
import hashlib
import shlex
import subprocess
import sys

root = Path.home() / "inference-lab-deps"
base = root / "llama-timing-003"
tools = Path(__file__).resolve().parent
role = sys.argv[1]
if role not in ("pc", "laptop"):
    raise SystemExit("Pass pc or laptop")
revision = "5595b906da7fe0e9b60bdfa70ad657db6ca9e230"
if (base / "source-revision.txt").read_text().strip() != revision:
    raise SystemExit("Unexpected source revision")
subprocess.run(["sha256sum", "-c", "instrument.sha256"], cwd=base, check=True)
src = base / "ggml/src/ggml-rpc"
flags = base / "build/ggml/src/ggml-rpc/CMakeFiles/ggml-rpc.dir/flags.make"
opts = [line.split(" = ", 1)[1] for line in flags.read_text().splitlines() if line.startswith("CXX_") and " = " in line]
compiler = ["c++", *shlex.split(" ".join(opts)), "-I", str(src)]
out = root / "llama-correctness-005"
out.mkdir()
for mode in (("separate", "grouped") if role == "pc" else ("receiver",)):
    folder = out / mode
    folder.mkdir()
    origin = root / "llama-tcp-004" if mode == "grouped" else src
    rpc = (origin / "ggml-rpc.cpp").read_text()
    if mode == "grouped" and "sock->send_grouped(" not in rpc:
        raise SystemExit("Missing grouped sender")
    if role == "pc":
        anchor = "    ctx->dispatcher->send(RPC_CMD_SET_TENSOR, request, sizeof(*request), data, size, nullptr, 0);"
        hook = "    capture_activation(tensor, data, size);"
    else:
        anchor = "        ggml_backend_tensor_set(tensor, set_tensor_buf.data(), offset + done, n);"
        hook = "        capture_activation(tensor, set_tensor_buf.data(), n);"
    if rpc.count(anchor) != 1:
        raise SystemExit("Unexpected tensor transfer path")
    rpc = rpc.replace(anchor, hook + "\n" + anchor)
    rpc = (tools / "capture.inc").read_text() + "\n" + rpc
    (folder / "ggml-rpc.cpp").write_text(rpc)
    (folder / "transport.h").write_bytes((origin / "transport.h").read_bytes())
    (folder / "transport.cpp").write_bytes((origin / "transport.cpp").read_bytes())
    subprocess.run([*compiler, "-shared", "-Wl,-soname,libggml-rpc.so.1", "-o", "libggml-rpc.so.1",
                    "ggml-rpc.cpp", "transport.cpp", str(src / "log.cpp"), "-L", str(base / "build/bin"),
                    "-lggml-base"], cwd=folder, check=True)
    with (folder / "sha256.txt").open("w") as hashes:
        subprocess.run(["sha256sum", "libggml-rpc.so.1", "ggml-rpc.cpp", "transport.cpp", "transport.h"],
                       cwd=folder, stdout=hashes, check=True)
    print(mode, hashlib.sha256((folder / "libggml-rpc.so.1").read_bytes()).hexdigest())
