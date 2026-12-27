"""Build an isolated Linux RPC client library against the verified timing-003 build."""
from pathlib import Path
import hashlib
import shlex
import subprocess

tools = Path(__file__).resolve().parent
base = Path.home() / "inference-lab-deps/llama-timing-003"
out = base.parent / "llama-tcp-004"
subprocess.run(["sha256sum", "-c", "binaries.sha256"], cwd=base, check=True)
instrument = tools.parent / "timing-003/instrument.py"
if hashlib.sha256(instrument.read_bytes()).hexdigest() != (base / "instrument.sha256").read_text().split()[0]:
    raise SystemExit("Timing source differs from the verified build")
out.mkdir()
src = base / "ggml/src/ggml-rpc"

def change(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Unexpected source around {old}")
    return text.replace(old, new)

header = (src / "transport.h").read_text()
anchor = "    bool send_data(const void * data, size_t size);"
header = change(header, anchor, anchor + """
    bool send_grouped(uint8_t cmd, const void * input, size_t input_size,
                      const void * payload, size_t payload_size);
    void tcp_snapshot(const char * phase);""")
(out / "transport.h").write_text(header)
transport = (src / "transport.cpp").read_text()
transport = change(transport, "#  include <netinet/tcp.h>", """#  include <linux/tcp.h>
#  include <sys/uio.h>
#  include <cerrno>""")
(out / "transport.cpp").write_text(transport + "\n" + (tools / "request.inc").read_text())
rpc = (src / "ggml-rpc.cpp").read_text()
anchor = "    uint8_t cmd_byte = cmd;"
rpc = change(rpc, anchor, """    const char * mode = std::getenv("LAB_RPC_SEND");
    if (mode && std::strcmp(mode, "grouped") == 0) {
        return sock->send_grouped(cmd, input, input_size, payload, payload_size);
    }
""" + anchor)
anchor = "            const bool trace = rpc_log_debug_level() >= 3;"
rpc = change(rpc, anchor, """            if (msg_ptr->cmd == RPC_CMD_GET_TENSOR) sock->tcp_snapshot("before");
""" + anchor)
anchor = "            if (trace) {"
rpc = change(rpc, anchor, """            if (msg_ptr->cmd == RPC_CMD_GET_TENSOR) sock->tcp_snapshot("after");
""" + anchor)
(out / "ggml-rpc.cpp").write_text(rpc)
flags_file = base / "build/ggml/src/ggml-rpc/CMakeFiles/ggml-rpc.dir/flags.make"
flags = [line.split(" = ", 1)[1] for line in flags_file.read_text().splitlines() if line.startswith("CXX_") and " = " in line]
compiler = ["c++", *shlex.split(" ".join(flags)), "-I", str(src)]
subprocess.run([*compiler, "-shared", "-Wl,-soname,libggml-rpc.so.1", "-o", "libggml-rpc.so.1",
                "ggml-rpc.cpp", "transport.cpp", str(src / "log.cpp"), "-L", str(base / "build/bin"),
                "-lggml-base"], cwd=out, check=True)
subprocess.run(["sha256sum", "libggml-rpc.so.1", "transport.cpp", "ggml-rpc.cpp", "transport.h"], cwd=out, check=True)
print(out)
