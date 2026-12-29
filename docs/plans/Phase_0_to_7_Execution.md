# Inference Lab execution plan through Phase 7

Use [HLD §17](../hld/Distributed_Inference_Lab_High_Level_Design_Revised.docx) for phase numbering and the [LLD](../lld/Low_Level_Design.md) for technical acceptance. This plan resumes the original lab. The [cluster requirements](../requirements/Cluster_Requirements.md) review is paused until lab closeout.

## Phase 0–7 completion checklist

| Phase | Current position | Action and exit evidence |
|---|---|---|
| 0 · Proxy prerequisite | Preserved | Index the available proxy captures and configuration. Keep historical findings and label any missing raw files. |
| 1 · Mirrored networking | Operationally complete | Reconcile sender and receiver records. Publish the two 30-second sender rates, 941.754 and 938 Mbit/s, with the reverse receiver timing discrepancy and unresolved proxy mechanism. No further proxy runs. |
| 2 · Framed TCP prerequisite | Partial | Reuse the existing grouped sender and a private loopback peer. Test exact bytes, fragmented reads, interrupted and short writes, early EOF, deadlines and invalid lengths. Record payload size, elapsed time, throughput and cleanup. Document which checks belong to the custom sender versus upstream RPC. |
| 3 · GPU and engine feasibility | Demonstrated | Verify pinned source, build flags, dependency hashes, model shards and local CUDA evidence on both hosts. Repeat local inference only if the build or fixture changes. Recheck RPC isolation for every live session. |
| 4 · Unmodified distributed baseline | Demonstrated on 0.5B | Establish an unmodified 14B reference on the same split and fixture as Phase 6. Record actual layer placement, output overrides, worker execution, generated IDs and benchmark results. Preserve the original smoke test separately. |
| 5 · Observability | Partial | Quantify overhead of timing hooks and collectors. Separate host intervals, network counters, and loading from measured decode. Evaluate whether an authorized eBPF observer can correlate a TCP retransmission with a long GET wait. If unavailable, record why and retain the narrower socket evidence. |
| 6 · Custom integration | Real activation path demonstrated | Compare the clean upstream reference against the grouped sender under matched settings. Verify activation hashes and output parity in a separate correctness run. Test disconnect and timeout cleanup. Record the integration boundary and remaining upstream responsibilities. |
| 7 · Extensions | Two selected experiments | Run the over-12-GiB working-set study and the authenticated third-device question. Document actual placement, memory, network paths, latency and failures. Complete the article evidence review and close the lab. |

## Execution order

1. **PC offline checks.** Finish the Phase 0–2 evidence audit and local transport tests. Prepare separate clean and instrumented builds from the same revision. Record source and binary hashes, patch, build settings and test outcomes. No remote listener is needed.
2. **Laptop preflight.** The owner triggers the laptop agent. It checks CUDA free memory, build identity, direct Ethernet route, scoped Windows and Hyper-V rules, port availability and observer support. It provides a handoff before starting a worker. The PC independently verifies its route and trust boundary. Stop on any unverified exposure, unexpected fallback or insufficient headroom.
3. **One matched comparison.** Use Qwen2.5-14B Q5_K_M, 36/12 blocks, PC output, fixed context, batch, seed, warmup and workload. Compare clean upstream, instrumented separate writes and grouped writes. Hold the worker build fixed for sender-only comparisons. Compare clean end-to-end builds separately. Use balanced order and three measured repetitions per condition. Toggle collectors separately from timing hooks. Publish per-trial results and changes in latency, throughput and calls. Keep correctness captures out of speed trials. Do not extend the study merely to obtain a favorable result.
4. **Capacity.** Start with the verified Q5_K_M model at 16,384 allocated tokens. Its GPU weights and F16 KV alone require 12,577.88 MiB against 12,227 MiB total on the PC. Recalculate the split using live readings and include compute buffers. Run the short control and long context with both hosts observed. Then qualify the larger Q6_K artifact separately after verifying its download, hashes and memory budget. Record explicit rejection, allocation failure or verified success. Distinguish GPU-only placement from CPU fallback.
5. **Third-device request.** Verify the local inference service first. With owner approval for the exact client and access rules, expose only the authenticated PC endpoint on the trusted LAN. Verify a real answer, laptop activity, first streamed token and completion time. Confirm rejected access and blocked client-to-RPC connectivity. Check loss of Ethernet between requests. Stop services and verify listener cleanup.
6. **Article and handoff.** Reconcile raw artifacts with the laptop handoff. Record experiment IDs, commands, hashes, per-host evidence, limitations and reproducible tables. Review every claim against its source. Preserve the historical proxy uncertainty and distinguish TCP waits from CUDA waits. Deliver a publication-ready draft for owner review and update STATUS.md before returning to R01.

## Controls

The PC lead owns integration, experiment design, analysis and STATUS.md. The laptop agent owns its local evidence and worker lifecycle. The owner triggers each agent and approves material access, security, cost or scope changes. At each stage explain the hypothesis, action and acceptance check before execution, then report observations and limitations. Keep credentials, raw prompts, tensors, binaries and model files outside Git.

Use the [closeout evidence and runbook](Lab_Closeout.md), [transport procedure](../../tools/experiments/tcp-004/README.md) and [correctness fixture](../../tools/experiments/correctness-005/README.md). The selected Phase 7 scope ends with the two experiments above. Tensor and expert parallelism, RDMA and other platforms remain follow-on investigations.
