# Distributed inference implementation plan

Prepared 2026-12-25, America/New_York. This is the coordinated execution plan for the PC lead and laptop agent. The user will trigger each agent separately and wants explanations of significant choices, observations, commands, and limitations. Exchange handoffs through GitHub. The PC agent integrates root STATUS.md; laptop work belongs on a separate branch and handoff file. Neither session can directly message the other.

## Goal and acceptance

Use llama.cpp for correct distributed inference. First demonstrate an unmodified two-node baseline. Then implement a project-owned TCP component integrated into the actual inference path, with evidence that it carries real intermediate model data during inference. Compare correctness and observations against the unmodified baseline. Standalone TCP tests, request wrappers, model-load weights and plausible generated text alone do not meet the requirement. Throughput gains are not required. Mirrored WSL networking is the chosen path; Windows and virtualization remain involved.

## Verified starting point and limits

- Both machines reached approximately 940 Mbit/s sender throughput in one 30-second mirrored TCP test in each direction. The proxy slowdown investigation is closed by the user; its exact mechanism and the reverse receiver timing discrepancy remain historical limitations. Network benchmark does not establish inference performance.
- Both WSL guests reported their respective NVIDIA GPUs and both machines passed independent CUDA kernel checks. GPU visibility and a kernel test alone do not prove model inference.
- PC ran a local offline llama-bench smoke test with CUDA and 25/25 reported GPU layers, using the small Qwen model listed below. This validates execution, not output correctness or distributed behavior. Laptop CUDA llama-cli build succeeded and listed GTX 1650 Ti; its handoff explicitly reported no model inference yet.
- Both investigated upstream revision `5595b906da7fe0e9b60bdfa70ad657db6ca9e230`. Treat it as a provisional shared candidate until the lead reviews the current upstream security advisories and both build reports; do not silently update either checkout. Preserve source licenses. The builds downloaded UI assets labelled `latest`; these artifacts are not fully reproducibly pinned and need remedy or documentation.
- PC has built CUDA plus RPC support with `GGML_RPC_RDMA=OFF` and repeated the local GPU smoke test. Initial configuration failed because RDMA auto-detection found one dependency but not librdmacm; disabling the optional backend made the TCP-focused build succeed. This is a build choice, not proof of hardware RDMA capability or absence. No RPC server has been started.
- Direct Ethernet, active Wi-Fi and scoped IP-based rules do not by themselves establish that RPC is safe. The exact pinned upstream RPC README warns the proof-of-concept is insecure on open or sensitive networks. No RPC service until the isolation gate below is met.

## Stage 1 — Local reproducibility and GPU inference

**PC lead** checks the upstream revision and security advisories, records compiler, CUDA, GPU, build flags, environment and source state. Investigate how to disable or pin the build's `latest` UI asset; distinguish source reproducibility from artifact reproducibility. Retain clean unmodified source and local build logs. Verify a local GPU inference run and an output/correctness reference in addition to the existing synthetic benchmark.

**Laptop agent** pulls the latest main without overwriting local work and reports any existing dirty checkout. Finish a local model inference smoke test and capture engine logs proving which GPU layers execute. The common candidate for this early check is official `Qwen/Qwen2.5-0.5B-Instruct-GGUF` Q4_K_M, revision `9217f5db79a29953eb74d5343926648285ec7e67`, file `qwen2.5-0.5b-instruct-q4_k_m.gguf`, SHA-256 `74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db`. Verify publisher metadata and license. This small smoke model is not a limit on the eventual distributed model size. Report model hash, command, device, layer offload, memory use, output and limitations.

**Laptop agent** prepares and builds `ggml-rpc-server` from the same candidate source with CUDA and RPC enabled, explicit local CUDA architecture 75 and `GGML_RPC_RDMA=OFF`. Report build flags, revision, executable and errors. Building and running `--help` or `--version` where it does not start a listener is acceptable; do not start an RPC service.

**Exit evidence:** both hosts have matching reviewed source revisions, local model/GPU execution evidence, reproducible build metadata and a proposed single-node correctness reference. Account for the unpinned UI asset and avoid committing models or sensitive logs.

## Stage 2 — RPC security and network gate

**PC lead and laptop agent** inspect current Ethernet addresses/routes, Wi-Fi, listening interfaces, Windows and Hyper-V firewall policy, and the exact pinned RPC server defaults. Describe assets, trusted devices/users, exposure paths and how a proposed boundary prevents untrusted connections and protects sensitive workloads. A firewall address allowlist is not authentication; a direct cable and mirrored mode do not by themselves prove isolation. Assess concrete options, their tradeoffs, rollback and any impact on unrelated work. Do not alter network security or interrupt workloads without the user being informed and approving a material security or scope change.

The user reviews any option that materially changes security, cost or scope. If an isolated trusted environment cannot be established, do not start RPC; document the blocker and continue local/source work. Before WSL shutdown, recheck all WSL distributions and Docker workloads, identify what would stop and explain it. Keep existing proxy baseline and `.wslconfig` history. Do not disable the firewall globally.

**Exit evidence:** documented acceptable trust boundary, verified effective listener exposure and route, and any user decision on material changes. Repeat verification immediately before use.

## Stage 3 — Unmodified distributed baseline

**PC lead** selects and records a supported baseline model, quantization, license and digest, inference parameters, source commit and a preliminary GPU layer split from both hosts' actual free memory and runtime needs. Do not require the whole eventual model to fit in laptop VRAM. Keep the small local test as a correctness/reference aid, then assess a larger model if useful. Determine actual device order and supported split controls from this revision and logs. Do not assume simple pipeline behavior or a particular remote role without evidence.

**Laptop agent** executes the approved remote worker on the agreed isolated path only after Stage 2, with explicit narrow binding and device scope. Capture GPU/worker logs, memory, endpoint and runtime metrics. **PC lead** runs the unmodified client with pinned configuration, collects local evidence, verifies that both GPU backends actually execute useful work, and records model loading, prefill and decode separately. Compare deterministic output and/or tensors to an appropriate reference, document precision/tolerance and any limitations. A sensible-looking response or allocation alone is insufficient proof of both-node execution or correctness.

Capture run IDs, exact commands, timestamps/time zone, source/build identity, model digest, prompts or fixtures only where safe, generation settings, split, memory, metrics, run result and missing evidence. Do not collect sensitive prompts or tensor contents by default. Save raw evidence outside Git when appropriate and publish sanitized summaries with paths/digests. Keep unsynchronized-clock limitations explicit. Stop services after the run and record actual state.

**Exit evidence:** correct unmodified inference with both nodes participating, reproducible configuration, security boundary and preserved evidence. If a required gate fails, report the finding rather than changing engines or relabeling a synthetic transfer.

## Stage 4 — Find the actual intermediate-data boundary

**PC lead** inspects pinned ggml RPC commands and source paths, graph scheduling, tensor/buffer lifecycle and transfer code. Trace from local production of a runtime intermediate through serialization, TCP, remote receipt and consumption. Distinguish initialization weights, cache, commands and activations. Use metadata and counters linked to a run; avoid payload contents. Explain what the evidence proves and does not prove. Record exact file/line or commit links and a decision on interception point, compatibility and ownership.

**Laptop agent** verifies remote-side operation and logs, device execution, measured transfer sizes and any staging/synchronization behavior. If no feasible actual intermediate path can be shown, report the blocker and options for user review.

**Exit evidence:** specific verified runtime operation(s), intermediate-data identity/metadata, sizes, source/destination and a testable integration design.

## Stage 5 — Custom transport and integration

**PC lead** implements bounded framing, versioning, partial read/write handling, ordering, timeouts, cleanup, errors and instrumentation. Test locally with fragmented frames, malformed lengths, disconnects and bounded allocations. **Laptop agent** runs the corresponding peer tests and documents interoperability and failure behavior.

Integrate both ends at the verified llama.cpp boundary while retaining the clean upstream comparator. Record source patch/version, buffer lifetime, GPU/host staging, synchronization and supported layouts; avoid assumptions about zero-copy. Prove project-owned TCP code carries real intermediate model data in a live inference run, not just a synthetic or weight transfer. Compare intermediate values or deterministic outputs with appropriate tolerances and explicitly record any mismatch. No claim of faster inference is required.

**Exit evidence:** passing transport and integration tests, run-linked proof of real intermediate transfer, correctness and reproducible modified build.

## Stage 6 — Inference-driven measurements and learning

**Both agents** collect a matched comparison of baseline and custom transport under controlled model, prompt fixture, context, output size, seed, split, warmup, concurrency, hardware and network conditions. Record prefill/decode time, time to first token, tokens per second, transfer counts/bytes/durations, CPU, memory and GPU metrics; add focused socket or optional eBPF observations only after verifying capabilities and permissions. Measure observer overhead. Distinguish local monotonic durations from unsynchronized cross-host timestamps and each TCP leg from end-to-end inference. Capture failures and uncertainty. PC lead consolidates results and a user-reviewable learning narrative; Notion journal remains separate from operational STATUS.md.

**Exit evidence:** raw manifests, correctness, comparable results, limitations and explanation of what is learned. The previous proxy root-cause investigation remains closed unless user chooses to reopen it.

## Later investigations

After the initial layer-oriented implementation, investigate tensor parallelism, mixture-of-experts expert parallelism and combinations, subject to engine, model, hardware and one-gigabit network feasibility. Study required collectives, token routing and transport changes; do not assume that point-to-point framing provides those semantics. RDMA and Soft-RoCE are separate capability-dependent research options, not current requirements. Hardware offload, GPU direct access and bypass of Windows must not be assumed.

## Coordination and handoff

PC owns architecture, pinning, security integration, source analysis, transport and consolidated results. Laptop owns local build, GPU/worker validation, peer integration and measurements. Use separate laptop branches and handoff files. Record exact commands, source SHA, dirty state, date/time, changes and rollback, evidence paths, claims and limits, blockers and next owner. User triggers each agent and relays the branch name or commit. No remote changes beyond the authorized repository, no access-setting changes, and no unrelated configuration changes.
