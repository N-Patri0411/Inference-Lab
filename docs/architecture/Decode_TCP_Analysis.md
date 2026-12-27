# What crosses Ethernet during generation

The PC coordinated Qwen2.5-0.5B-Instruct Q4_K_M at llama.cpp revision 5595b906da7fe0e9b60bdfa70ad657db6ca9e230. CUDA0 ran blocks 0–17 and the output projection. RPC0 ran blocks 18–23 on the laptop GTX 1650 Ti. The output weight override was `-ot '^output(_norm)?[.]weight$=CUDA0'`. Both machines used WSL mirrored networking and TCP RPC v12 on the direct Ethernet link.

## Reproduce the calculation

From the project root in PC Ubuntu run

```bash
python3 tools/experiments/audit-decode-traffic.py ~/inference-lab-results/distributed-diagnostic-002
```

The script checks pc18.log against the workload settings in pc18.json and clean18.json. It checks all 65 input groups, including the initial graph setup. The measured 64-step sequence uses graph reuse. The benchmark synchronizes between steps and feeds synthetic token IDs. The debug run took 425.266 ms. The debug-off mean was 298.836 ms over three samples in one process. The byte counts come from the debug trace. Applying them to the debug-off duration assumes the same sequence. The laptop handoff independently corroborates transfer counts across the sweep.

| PC to laptop per measured step | Tensor or request body | Framing | Total bytes |
| --- | ---: | ---: | ---: |
| Layer 17 output, 896 float32 values | 3584 | 314 | 3898 |
| Position, two cache indices, attention mask and output index | 536 | 1570 | 2106 |
| GRAPH_RECOMPUTE | 12 | 9 | 21 |
| GET_TENSOR request | 312 | 9 | 321 |
| Total | | | 6346 |

The laptop returns 3584 bytes of normalized activations plus an eight-byte length. The six writes each carry a 305-byte tensor descriptor plus a command byte and an eight-byte length. The first graph description is about 87.49 KiB during warmup. The measured steps reuse it. Per step the two directions total 9938 bytes, requiring 79.504 microseconds at 1 Gbit/s before TCP/IP and Ethernet overhead. The debug-off estimate is 10.87 Mbit/s outbound and 6.15 Mbit/s inbound. These are application rates. The PC interface peaked at 954.8 Mbit/s across a one-second interval during the sweep including model loads. The full sweep and the decode window answer different questions.

## Code path at the pinned revision

1. The [Qwen2 graph](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/src/models/qwen2.cpp#L121) feeds each block's output to the next. The [scheduler](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/ggml/src/ggml-backend.cpp#L2270-L2314) selects a copy path. RPC lacks an asynchronous cross-backend copy callback. The [generic fallback](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/ggml/src/ggml-backend.cpp#L848-L869) can allocate temporary host memory for a device-to-device copy. Measure the selected branch before optimizing it.
2. The [RPC dispatcher](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/ggml/src/ggml-rpc/ggml-rpc.cpp#L755-L885) uses a queue and worker thread. The observed synchronous buffer writes wait for local dispatch completion. The server sends no application response for each write. The graph request is asynchronous. The result read waits for the response. The dispatcher barrier drains queued work.
3. [Request framing](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/ggml/src/ggml-rpc/ggml-rpc.cpp#L531-L570) sends command, length, descriptor and optional data separately. The [socket loops](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/ggml/src/ggml-rpc/transport.cpp#L804-L855) handle partial transfers. TCP_NODELAY is enabled on connect and accept. TCP flush returns immediately. The eight requests imply 30 client send calls in the ordinary full-write case. The response uses two server sends. TCP may combine or divide these writes into segments.
4. The [worker's SET handler](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/ggml/src/ggml-rpc/ggml-rpc.cpp#L2091-L2142) synchronizes backends and receives into reusable staging memory before copying into a device tensor. [Graph reuse and synchronization](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/ggml/src/ggml-rpc/ggml-rpc.cpp#L2379-L2402) submit the cached graph to CUDA. The [read handler](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/ggml/src/ggml-rpc/ggml-rpc.cpp#L2247-L2261) synchronizes, fills a host response buffer and returns it to the PC. The PC computes vocabulary scores.

## Measurements needed for publication

- Use the original build and a separate instrumented build. Record hashes, commands, run IDs, context, model placement, power state, warmup, and independent process repetitions in alternating order. Retain raw samples and report medians and spread. Compare the same build with tracing off and on to measure observer cost. Use fixed token inputs for numerical comparisons and a real prompt for generated output. Record token IDs and logit differences against the PC-only reference.
- Record local monotonic intervals for scheduler copies, dispatcher queue delay, socket calls, worker receive, synchronization, tensor copies and graph submission. Use command order and graph IDs for correlation. GPU submission can overlap host work. A blocked receive can include remote computation. Avoid summing overlapping intervals or subtracting unsynchronized clocks.
- PC Nsight Systems 2024.6.2 captured 3145 CUDA runtime events per local probe with default and node-level graph tracing. Both reports lacked GPU kernel and device copy activity. The profiler warned about driver 13.4 and its 12.8 tracing libraries. Evidence is under ~/inference-lab-results/nsys-check-1yAG0K. Try CUDA events on the actual execution stream in a separate build, reading results after existing synchronization. Verify stream coverage and timing overhead. Test laptop support independently.
- For a network control, replay the same request sizes and response dependency with a harmless framed TCP peer. Compare latency distributions for separate writes and sendmsg with scatter/gather. Preserve framing, partial-write handling, data lifetime and errors. Then test the selected implementation with real l_out-17 data and verify numerical equivalence. Test reusable host buffers separately. For an eBPF observer, check permissions and WSL support for TCP retransmission events first. The PC has BTF and unprivileged BPF is disabled.
- For GPU placement, compare the same six blocks and context on both GPUs with controlled power and clocks. Test multiple independent sequences and record aggregate throughput alongside per-request latency. For capacity, budget weights, KV cache and compute buffers on both machines before choosing a model whose working set exceeds PC VRAM. Report the actual memory saved and any CPU spill.
