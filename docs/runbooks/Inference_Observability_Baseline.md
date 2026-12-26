# Inference observability and baseline runbook

## What we are measuring

The first stage adds observation around the existing unmodified engine. It does not yet add application-level hooks or identify activations. The later source-instrumentation stage must preserve a clean upstream build and validate any additional hooks separately.

| Signal | Capture | Interpretation and limits |
| --- | --- | --- |
| Run identity and timing | Collector metadata, UTC timestamps and local monotonic timestamps in JSONL | Match a shared run ID across hosts. Monotonic clocks have unrelated origins, and UTC host clocks can differ. Record clock synchronization before comparing hosts. |
| GPU activity and memory | `nvidia-smi` device utilization, memory utilization, used and total memory, and power draw | Device-wide samples, not proof of a specific process or kernel. Short work may fall between samples. Unsupported values are recorded as supplied. |
| CPU and RAM | `/proc/stat`, `/proc/meminfo`, process PID, command name, CPU percentage and RSS from `ps` | CPU counters are cumulative, process CPU is a lifetime-oriented `ps` value, and host memory is not per-request. Compute counter deltas over known intervals. Process list contains all processes, but no command-line arguments. |
| Ethernet | Interface rx/tx bytes, packets, errors and drops from sysfs | Cumulative and shared by all traffic on the interface. Deltas include RPC control messages, model loading, inference and unrelated traffic. They do not identify tensor type or direction within an RPC operation. |
| TCP | `ss -tin` snapshots filtered by peer | Shows connections and available TCP information, potentially including retransmissions and RTT. Short-lived connections can be missed. Empty snapshots are not zero traffic. Port in metadata describes the expected RPC port, while socket filter includes all connections to that peer. |
| Inference | `llama-completion` raw stdout, verbose stderr and its own prompt/decode timings | Records layer placement and allocation. Engine timings cover the engine-reported portions, not automatically full request latency or time to first token. Instrument separately for exact TTFT and phase boundaries. |
| Configuration | Run notes containing source commit, model hash, device split, build flags, prompt identifier, generation parameters, timestamps | Enables comparison. Avoid saving sensitive prompt or output data unless intentionally chosen. |

No Prometheus service, eBPF program, packet capture, new application RPC hook, GPU kernel trace, or per-token timestamp is installed by this collector. These need separate implementation and validation. Collector execution calls `nvidia-smi`, `ss` and `ps` once per sample, so it adds CPU work and can miss short activity. Compare with and without collection later to assess overhead. Sampling can take longer than the requested interval and actual timestamps should be used.

The pinned engine already has RPC debug logging controlled by `GGML_RPC_DEBUG`. Level 2 includes command names and formatted input/output size fields, and may include tensor names and shapes. The reported input size does not necessarily include a separate payload, so it is not total network bytes. Level 3 adds per-message timing and further detail. Set this variable before process startup and enable engine debug verbosity where applicable. Validate actual emitted output in a separate diagnostic run because debug logs can be large, reveal metadata and affect timing. Debug events are not yet tied to prefill/decode or a run ID internally and do not alone prove activation identity.

## Source boundary identified so far

In pinned `ggml/src/ggml-rpc/ggml-rpc.cpp`, `ggml_backend_rpc_graph_compute` calls the dispatcher, which serializes and sends graph-compute requests. The server receives that command and dispatches to `ggml_backend_graph_compute_async`. The transfer operations and `transport.cpp` TCP send/receive path are candidates for later hooks. Their presence does not establish which messages or tensors crossed in a particular run. Associate message type, byte count, direction and timing with graph stages before claiming activation identity. Avoid raw prompts and tensor contents by default.

## Collection and experiment order

1. Both machines pull the project and verify Python, `nvidia-smi`, `ss`, interface names and addresses. Check available disk space and clock synchronization. Use a unique shared run ID and distinct host labels. For a bounded test, start the collector on each machine before starting inference. Example on the PC, adapt paths and interface after verifying them:

   ```bash
   python3 tools/experiments/capture-inference-metrics.py --run-id baseline-001 --host-label pc --interface eth1 --peer 169.254.77.253 --output-dir "$HOME/inference-lab-results/metrics" --interval 1 --duration 300
   ```

   The laptop uses its Ethernet interface, `--host-label laptop`, and the PC Ethernet address as `--peer`. Existing output directories are never overwritten. Stop with Ctrl+C or SIGTERM, or let the duration expire. A clean final record contains the sample count. Keep the collector process running in its own terminal. It creates no listeners and needs no root privileges.
2. Start the laptop RPC worker only after the current firewall and addresses are checked under the agreed trusted-host security boundary. Perform a longer distributed run with the existing model and record the exact command and output. Start both collectors beforehand, bracket model startup and inference with UTC timestamps on each host, and stop the collectors after the run. Save data locally and hand off a summary. Do not commit prompts, private paths, or raw process/socket details without review.
3. Repeat an equivalent PC-only workload with the same engine, model, prompt, context, seed and generation settings. The laptop collector is optional for this run. Distinguish prompt evaluation and generation, report actual generated token count and early stopping, and avoid speed conclusions from a single run.
4. Choose a larger model after checking its license and digest, current free GPU memory, expected weight sizes, context/KV cache and compute buffers. Verify it on the PC before the distributed split, then repeat the comparison. Model size is not limited to laptop VRAM, but the laptop share plus overhead must fit.
5. Trace real tensor movement and implement explicit application-level events on a separate instrumented source/build. Investigate run IDs, stage boundaries, operation, direction, byte count and timing, then establish whether particular messages carry intermediate activations. Compare with the unmodified run and quantify instrumentation effects. Prometheus or eBPF can be considered for a specific evidence gap.

The direct RPC worker is unauthenticated and upstream warns it is insecure. Bind only the verified Ethernet address and retain scoped Windows and Hyper-V firewall policy. Both hosts and local processes are trusted under the user's baseline decision. Stop the worker when done.
