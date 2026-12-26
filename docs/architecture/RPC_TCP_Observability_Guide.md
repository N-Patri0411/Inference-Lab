# llama.cpp RPC, custom TCP and observability guide

This guide describes the candidate source revision `5595b906da7fe0e9b60bdfa70ad657db6ca9e230`. The revision remains provisional until security and reproducibility review. It distinguishes inspected code from assumptions that require an inference run.

## Local inference and unmodified distributed baseline

First, each machine runs a small model locally in WSL using its GPU. The PC completed a synthetic llama-bench CUDA execution smoke test, with logs reporting 25/25 layers on GPU. This is not a generated-output correctness comparison. The laptop CUDA build detects its GPU but the last reviewed handoff reports no model inference. The small model need not be the eventual distributed model, and the latter need not fit entirely on the laptop.

Next, after the security gate, run unmodified distributed llama.cpp using upstream's own RPC implementation and TCP transport. The PC is the proposed main process and laptop the proposed remote worker, subject to actual placement and device logs. No custom transport is required to run this baseline. A baseline is a reference for the same workload, model, engine revision, network mode, settings and correctness criteria when we later compare the modified version.

Before starting RPC, review the exact upstream warning, threat model, network exposure, Wi-Fi, both Windows/Hyper-V firewall layers and an actual isolation boundary. Scoped IP rules are not authentication. Do not start RPC unless the isolated trusted environment is established; ask the user for material security, cost or scope decisions. If it is not established, continue independent local/source work and document the blocker.

## What upstream RPC provides at this revision

The main llama.cpp process can use the ggml RPC backend to interact with devices exposed by a remote `ggml-rpc-server`. The upstream code has request/response commands for remote buffer and device operations. Examples in `ggml/src/ggml-rpc/ggml-rpc.cpp` include `SET_TENSOR`, `GET_TENSOR`, `COPY_TENSOR` and `GRAPH_COMPUTE`. The presence of such a command does not prove it carries an activation during inference; tensor transfers may include weights or other data.

The same file serializes and dispatches RPC commands and payloads, and `ggml/src/ggml-rpc/transport.cpp` implements a transport abstraction with TCP sockets, including `socket`, `connect`, `accept`, `send` and `recv` loops. Upstream already implements framing and socket handling. `tools/rpc/rpc-server.cpp` configures and starts the remote service; at this revision its default bind is loopback. Binding it to a network-accessible address changes exposure and is prohibited until the security gate is satisfied.

PC build uses `GGML_CUDA=ON`, `GGML_RPC=ON`, `GGML_RPC_RDMA=OFF`. The last switch excludes optional RDMA transport in that build; it does not disable GPU or RPC. Our target is TCP. Laptop must build the matching CUDA+RPC worker and verify model execution locally, without starting RPC before the gate.

## What we intend to write

We will write a project-owned TCP component that carries actual intermediate runtime model data across the two hosts as part of inference. Likely implementation work involves C/C++ socket programming, robust framing, bounded sizes, partial send/receive handling, sequencing, timeouts, error handling, lifecycle and observability. Exact language, API, files and integration mechanism depend on the verified boundary and upstream semantics. We may patch or extend the pinned source if no suitable extension point exists; do not assume there is a supported plugin hook.

A candidate is the path between RPC dispatcher serialization in `ggml-rpc.cpp` and TCP send/receive in `transport.cpp`. This is a hypothesis for investigation, not a decision to replace those functions blindly. We must show that the selected operation carries a tensor produced or consumed during inference, distinguish weights, cache and metadata, and preserve ownership, buffer lifetime, CUDA synchronization and request/response ordering. A whole-traffic proxy or a renamed upstream socket wrapper does not demonstrate a meaningful project-owned integrated transport. Instrument both endpoints with metadata such as run ID, operation, tensor identity where safe, byte count and timing; avoid prompt or tensor contents by default.

The transport prototype comes after or alongside source discovery as a debugging tool. Its localhost/two-host synthetic tests validate framing and failures only. Project acceptance requires the integrated inference run, output/tensor correctness checks and run-linked evidence of real intermediate data crossing our code.

## Source investigation checklist

1. Freeze and record the exact upstream commit, source status, build flags and model digest; verify current security advisories. Keep an unmodified comparator.
2. Read `tools/rpc/README.md`, `tools/rpc/rpc-server.cpp`, `ggml/src/ggml-rpc/ggml-rpc.cpp`, `transport.cpp` and `transport.h`, plus upstream graph scheduling and buffer code as traced. Record commit-specific source links.
3. Follow one actual request: layer/backend selection; buffer allocation; tensor production and staging; serialization and send; remote dispatch, receive, buffer population and compute; response or later data movement. Check actual call sites and ownership on both hosts.
4. Associate operations with initialization, prefill and decode. Verify actual local and remote GPU participation using engine/backend logs and appropriate per-device metrics; allocations alone do not prove computation. Capture timestamps, commands, byte counts and run IDs without sensitive payloads.
5. Determine framing, message types, device/dtype/shape/stride, concurrency, synchronization, ordering, error and timeout semantics. State what can be inferred without packet/payload capture.
6. Select and document a project-owned implementation boundary and correctness tests. If an operation carries weights only or no viable integration is established, report the gap rather than claiming success.

## Observability plan and current state

Already used: iperf3 JSON/text throughput and retransmission summaries; Linux `ip`, `ss`, `mpstat`, `pidstat`, `vmstat`, `free`, and `nvidia-smi`; Windows per-logical-processor, process, memory, paging, disk and adapter counters. Some diagnostic samples were invalid and laptop Linux coverage started late. These were ad hoc network tests and are not an active continuous inference telemetry system. WSL GPU visibility, CUDA kernel checks and engine offload logs are separate evidence levels.

Planned first inference measurements: time to first token, prompt/prefill and decode times, generated tokens per second, workload/configuration, application message count/bytes/durations, process and per-core CPU, memory and paging, network interfaces/socket statistics, and GPU memory/utilization if supported. Label missing counters and measure observer overhead. Per-host monotonic durations are preferred; do not subtract independent clocks without synchronization.

**eBPF:** no project eBPF program has been written or run. An optional focused observer may be developed once a real question and WSL kernel BTF, hooks, privileges and toolchain are verified. Examples are connection lifecycle or retransmission events. An eBPF TCP event does not automatically contain a model request ID or observe the other host/Windows proxy leg; correlation requires careful mapping.

**Prometheus:** no Prometheus server, exporter, dashboard or inference metrics pipeline has been installed or established for this project. It is optional, not an assumed prerequisite. If later justified, a collector/exporter can expose bounded metrics and Prometheus can scrape them; retain high-cardinality request/tensor detail in structured traces rather than metric labels. Start with raw structured files and simple tools where adequate.

## What the baseline can and cannot establish

A successful unmodified distributed run should demonstrate correct output or bounded tensor differences against a suitable reference, both devices doing useful work, actual placement and network traffic, and latency/throughput under an explicit configuration. It also provides a comparison for the modified transport. A single run, GPU memory allocation, a network connection or readable generated text alone does not establish distributed execution, correct mathematics, activation identity or general performance. Record warmup, settings and sample count; quantify limitations and overhead.

## Hands-on stage communication

At the start of each significant stage, both agents tell the user the objective, why it matters, commands/configuration they intend to use, expected observations, effects and rollback where relevant, and identify parts the user can run or edit. Explain and demonstrate rather than hiding changes. At the end, report what actually happened, verification, interpretation, uncertainty and next step. Respect the user's wish to participate and review decisions, while continuing routine authorized independent work; ask when a confirmed decision, security, cost or scope materially changes, when a step has real interruption or irreversible consequences, or when required information/authorization is unavailable. Record evidence and decisions in handoffs and STATUS, leaving the Notion learning journal separate.
