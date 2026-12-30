"""Add host-side intervals to an isolated archive of the pinned llama.cpp revision."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
header = r'''
#pragma once
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <thread>
#include <functional>

namespace lab {
inline long long now() {
    return std::chrono::duration_cast<std::chrono::nanoseconds>(
        std::chrono::steady_clock::now().time_since_epoch()).count();
}
struct Span {
    const char * event;
    const char * label;
    size_t bytes;
    long long start;
    Span(const char * event, const char * label = "-", size_t bytes = 0)
        : event(event), label(label), bytes(bytes), start(0) {
        static const bool enabled = [] {
            const char * setting = std::getenv("LAB_TIMING");
            return setting && std::strcmp(setting, "1") == 0;
        }();
        if (enabled) start = now();
    }
    ~Span() {
        if (!start) return;
        const auto end = now();
        const auto thread = std::hash<std::thread::id>{}(std::this_thread::get_id());
        std::fprintf(stderr, "LAB %lld %lld %zu %s %zu %.64s\n",
                     start, end, thread, event, bytes, label);
    }
};
}
'''
edits = {
    "ggml/src/ggml-cuda/ggml-cuda.cu": [
        ("ggml_backend_cuda_buffer_set_tensor(", 'lab::Span copy("h2d", tensor->name, size);'),
        ("ggml_backend_cuda_buffer_get_tensor(", 'lab::Span copy("d2h", tensor->name, size);'),
        ("ggml_backend_cuda_set_tensor_async(", 'lab::Span copy("h2d_async", tensor->name, size);'),
        ("ggml_backend_cuda_get_tensor_async(", 'lab::Span copy("d2h_async", tensor->name, size);'),
        ("ggml_backend_cuda_synchronize(", 'lab::Span sync("cuda_sync");'),
        ("ggml_backend_cuda_graph_compute(", 'lab::Span graph_span("cuda_submit");'),
    ],
    "ggml/src/ggml-backend.cpp": [
        ("ggml_backend_tensor_copy(", 'lab::Span transfer("backend_copy", src->name, ggml_nbytes(src));'),
        ("ggml_backend_sched_copy_input(", 'lab::Span transfer("scheduler_input", split->inputs[input_id].tensor->name);'),
    ],
    "ggml/src/ggml-rpc/transport.cpp": [
        ("socket_t::impl::send_data(", 'lab::Span io("send", "-", size);'),
        ("socket_t::impl::recv_data(", 'lab::Span io("recv", "-", size);'),
    ],
    "ggml/src/ggml-rpc/ggml-rpc.cpp": [
        ("rpc_server::set_tensor(", 'lab::Span set_span("server_set", "-", input_size);'),
        ("rpc_server::get_tensor(", 'lab::Span request_time("server_get", "-", request.size);'),
        ("rpc_server::sync_all_backends(", 'lab::Span sync("server_sync");'),
        ("rpc_server::graph_compute(", 'lab::Span graph_span("server_graph");'),
        ("rpc_server::graph_recompute(", 'lab::Span graph_span("server_recompute");'),
        ("rpc_dispatcher::send(", 'lab::Span wait("dispatch_wait", rpc_cmd_name(cmd), input_size + payload_size);'),
        ("rpc_dispatcher::synchronize(", 'lab::Span wait("dispatch_barrier");'),
        ("ggml_backend_rpc_buffer_set_tensor(", 'lab::Span transfer("rpc_set", tensor->name, size);'),
        ("ggml_backend_rpc_buffer_get_tensor(", 'lab::Span transfer("rpc_get", tensor->name, size);'),
    ],
}
def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Expected exactly one occurrence of {old}")
    return text.replace(old, new)

for file, functions in edits.items():
    if sys.argv[2:] == ["--resume"] and not file.endswith(("ggml-rpc.cpp", "ggml-cuda.cu")):
        continue
    path = root / file
    source = path.read_text()
    for signature, insert in functions:
        line = next(line for line in source.splitlines() if signature in line and line.endswith("{"))
        source = replace(source, line, line + "\n    " + insert)
    if file.endswith("ggml-rpc.cpp"):
        anchor = "        bool ok = false;\n        try {\n            switch (cmd) {"
        source = replace(source, anchor, '        lab::Span command("server_command", rpc_cmd_name((enum rpc_cmd)cmd));\n' + anchor)
        anchor = "            const bool trace = rpc_log_debug_level() >= 3;"
        source = replace(source, anchor, '            lab::Span request_time("dispatch_io", rpc_cmd_name(msg_ptr->cmd), msg_ptr->input_size + msg_ptr->payload_size);\n' + anchor)
    if file.endswith(".cu"):
        for direction in ("HostToDevice", "DeviceToHost"):
            line = next(line for line in source.splitlines() if "cudaMemcpyAsync" in line and direction in line and "cudaStreamPerThread" in line)
            sync = "    CUDA_CHECK(cudaStreamSynchronize(cudaStreamPerThread));"
            source = replace(source, line + "\n" + sync, '    {\n        lab::Span submit("copy_submit", tensor->name, size);\n    ' + line + '\n    }\n    lab::Span wait("copy_sync", tensor->name, size);\n' + sync)
    path.write_text('#include "lab_timing.h"\n' + source)
    (path.parent / "lab_timing.h").write_text(header)
if sys.argv[2:] == ["--resume"]:
    sys.exit(0)
bench = root / "tools/llama-bench/llama-bench.cpp"
source = bench.read_text()
anchor = "        batch.add(token, pos++, 0, true);"
source = replace(source, anchor, '        lab::Span step("step", n_gen == 1 ? "warmup" : "decode", i);\n' + anchor)
anchor = "                bool res = test_gen(ctx, t.n_gen, t.n_threads);"
source = replace(source, anchor, '                lab::Span repetition("repetition", "decode", i);\n' + anchor)
bench.write_text('#include "lab_timing.h"\n' + source)
(bench.parent / "lab_timing.h").write_text(header)
