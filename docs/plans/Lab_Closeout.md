# Layer-based lab closeout and article evidence

> Historical record. See [integrated status](../../STATUS.md) and [current workflow](../handoffs/README.md) for the latest decisions.

Working record. The lab milestone is demonstrated. These three checks precede the next development cycle. Requirements review can proceed in parallel. The article may report a failed capacity test if the failure is documented.

## 1. Evidence checked for the article

The PC evidence is under ~/inference-lab-results in Ubuntu. The repository contains procedures and summarized results. Raw captures, model files, credentials, private prompts and IP addresses stay out of publication. The laptop evidence below comes from the integrated handoffs. Keep the exact source revision, model hashes, patch, build options, workload and trial order with the publication. The benchmark JSON reports the build commit as unknown. Cite the pinned source and build procedure as provenance, and obtain binary hashes for new runs.

| Claim | Evidence and limits |
|---|---|
| Network baseline | One 30-second single-stream mirrored iperf3 sender run in each direction gave 941.754 Mbit/s PC to laptop and 938 Mbit/s laptop to PC, zero sender-reported retransmissions. The reverse receiver interval was 27.54 seconds and produced an implausible 1.02 Gbit/s. Use sender values. The earlier proxy measurements were asymmetric. The cause was not isolated. See [status history](../../STATUS.md). |
| Distributed execution | The unmodified 0.5B RPC run and the instrumented 14B runs are distinct. On Qwen2.5-14B Q5_K_M, blocks 0–35 and output ran on the RTX 5070, blocks 36–47 on the GTX 1650 Ti. The laptop logged 20,480 bytes into CUDA for l_out-35 and 20,480 bytes back for norm per step. This is 5,120 FP32 values per direction. These counts exclude weights, RPC framing and TCP overhead. |
| Transport change | The project sender uses scatter/gather sendmsg for RPC request buffers. Both modes used the same instrumented worker. Median sender calls per measured step fell from 30 to 8, a 73.3% reduction. The comparison is grouped versus separate writes in the instrumented build. It is not a clean upstream versus patched speed test. |
| Correctness | PC comparison.json and [laptop receiver hashes](../handoffs/LAPTOP_CORRECTNESS_005_2026-12-27.md). One 17-token fixture and 32 greedy output decisions. All 245,760 FP32 activation values matched across three runs. Both distributed receivers matched their respective sender SHA-256 over 983,040 bytes. The distributed modes matched on 4,866,048 logits. Against PC-only, mean absolute logit difference was 0.040463 and maximum was 0.316921. All 32 output token IDs matched. Limit the claim to this fixture. |

### Four transport trials

Source on PC: diagnostic-004/pc/order.txt and the corresponding tcp.json and bench.json files. [Procedure](../../tools/experiments/tcp-004/README.md) · [Laptop timing](../handoffs/LAPTOP_DIAGNOSTIC_004_2026-12-27.md). Each trial used 12 repetitions of 64 synthetic steps, excluding warmup. The slow-step threshold was greater than 100 ms.

| Trial | Sender | Steps/s | Median ms | p95 ms | p99 ms | Max ms | Slow steps | Retransmissions in GET windows |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | Separate | 31.747 | 30.933 | 31.781 | 34.485 | 224.955 | 2 | 13 |
| 2 | Grouped | 32.282 | 30.834 | 31.774 | 34.096 | 53.066 | 0 | 9 |
| 3 | Grouped | 32.051 | 30.727 | 31.992 | 34.137 | 200.535 | 1 | 16 |
| 4 | Separate | 35.332 | 28.230 | 28.913 | 29.911 | 36.491 | 0 | 2 |

The two slow trial-1 steps coincided with retransmissions and duplicate SACKs. The laptop waited for request bytes while the PC waited for the reply. Trial 3 had a 182.05 ms PC CUDA synchronization interval before the next send, with no retransmission in that GET window. These are overlapping observations. The traces cannot locate an individual lost packet or identify the GPU operation responsible for the wait. Two trials per mode and a faster final separate trial leave the effect on rare stalls unresolved.

### Context sweep

PC files correctness-005/{local-context,context}/bench.json, three repetitions of 64 synthetic decode steps per depth. Prefix processing was outside the timed interval. Rates are steps/s, not end-to-end request throughput. The distributed configuration used grouped sends, 36/12 blocks and PC output.

| Prefix tokens | PC only | Distributed |
|---:|---:|---:|
| 0 | 56.67 | 32.63 |
| 512 | 55.99 | 31.37 |
| 1,024 | 55.00 | 32.73 |
| 2,048 | — | 32.73 |
| 4,096 | — | 28.57 |

At 4,096 tokens, distributed throughput was 12.4% lower than at zero depth. This was a single sequential sweep. There is no PC-only result at the two longest depths. The laptop sampler had gaps, so its peak cannot be attributed to a specific depth.

### Before publication

- Preserve sanitized tables, exact commands, model and source revisions, per-run manifests, raw file checksums and an explanation of how timings were derived. Network captures reconciled. The PC evidence index is in the private closeout-FzpHAd folder. Proxy warmup senders reached 388.935 and 734 Mbit/s, with a separate 408.643 Mbit/s forward diagnostic.
- Separate startup, loading, prefill, first-token latency, decode and request completion. Collect a real client trace. Report observer overhead using matched instrumented and minimally instrumented runs or explicitly limit the claims to observed configurations.
- Confirm clock and sampling limitations. Use event IDs and local monotonic intervals. Keep warmup, measured samples and startup traffic separate.
- Verify the two new results below, then review the article against its evidence. Avoid claims of a universal speedup, packet-count reduction or root cause.

## 2. Capacity experiment

**Preflight only.** All three existing Q5_K_M shards passed the pinned SHA-256 checks. The metadata reader measured 9,505.88 MiB of GPU weights with 510.47 MiB of host input embeddings. The measured context configuration uses 48 blocks, 8 KV heads, width 128 and F16 keys and values. At 16,384 allocated tokens the KV cache is 3,072 MiB. The full GPU lower bound is 12,577.88 MiB before compute and runtime overhead. The PC has 12,227 MiB total. This is a working-set test, not a claim that the file itself exceeds 12 GiB.

[Budget tool](../../tools/experiments/capacity-006/budget.py) results below use a PC WSL reading of 10,156 MiB free and the previous laptop CUDA reading of 3,290 MiB. These are not simultaneous. Refresh both before a launch. A positive remainder is not proof of fit.

| PC/laptop blocks | PC minimum MiB | Laptop minimum MiB | PC remainder MiB | Laptop remainder MiB |
|---|---:|---:|---:|---:|
| 36/12 | 9,566.43 | 3,011.45 | 589.57 | 278.55 |
| 37/11 | 9,810.96 | 2,766.92 | 345.04 | 523.08 |
| 38/10 | 10,055.50 | 2,522.38 | 100.50 | 767.62 |

A prior PC compute allocation alone was about 307 MiB at batch 512. Start with a smaller batch and remeasure the actual buffers. Prefer 36/12 if the laptop has enough headroom. Re-evaluate 37/11 if it does not. Avoid a full-offload PC-only launch predicted to exceed total VRAM. Record that outcome as a preflight rejection. A PC-only CPU-offload comparison requires explicit placement and separate reporting.

**Additional model candidate.** [Qwen2.5-14B-Instruct Q6_K](https://huggingface.co/bartowski/Qwen2.5-14B-Instruct-GGUF/blob/05244aa5d871c661c80082a15d3bce44714d068d/Qwen2.5-14B-Instruct-Q6_K.gguf) is a different quantization of the same architecture. The [registry metadata](https://huggingface.co/api/models/bartowski/Qwen2.5-14B-Instruct-GGUF?blobs=true) lists 12,124,684,416 bytes, about 11.29 GiB. At an 8,192-token context, the expected F16 KV size is 1,536 MiB. Download verified. Measured GGUF tensor metadata gives 10,948.23 MiB of GPU weights, plus a 609.08 MiB host embedding. The GPU lower bound is 12,484.23 MiB at context 8,192. A 37/11 split gives minima of 9,762.84 MiB and 2,721.38 MiB before compute. Recheck available memory and verify actual placement during the run. SHA-256 expected 18cd6b7d5feb00c57ff81ede8f2164ffd86be90dbee9c05bf09ded1ab179740d. This isolates quantization and memory demand while keeping the architecture fixed.

**Run gates.** Reconnect Ethernet. Verify both live routes, scoped Windows and Hyper-V rules, listener isolation, free memory and matching builds. The PC first routed the laptop address via Wi-Fi while Ethernet was disconnected. Ethernet later came up and the route returned to the direct interface. RPC remains gated on the laptop and isolation checks. Ask the laptop agent to check readiness without starting a listener. Confirm the selected split and headroom before starting the worker.

**Preflight incident.** An attempted route rejection test invoked the live launcher after Ethernet had returned. The PC started llama-bench before laptop confirmation. It may have attempted a connection. The PC process was stopped, no benchmark result was produced, and no active RPC connection remained. Exclude capacity-006-blocked from the study. The launcher now requires explicit confirmation in addition to route checks. The missing confirmation and simulated Wi-Fi rejection paths passed without launching a process.

**Run procedure.** Use the existing [timing collectors](../../tools/experiments/timing-003/README.md) on both hosts and a new run ID. Record actual placement and output overrides, memory allocations, GPU usage, Windows and guest memory pressure, CPU, interface counters, retransmissions, timings, errors and cleanup. For a 16,384-token context use a 16,320-token prefix and 64 decode steps. Use matched short-context controls at the same batch size. Verify actual context and any automatic fallback. Report initialization separately from prefill and decode. Save raw output on each machine. Stop the worker and verify the closed port after the test.

**Session policy.** Use one bounded worker session for compatible runs, with a fresh PC run ID for each. The worker does not load a GGUF itself. Its device, binary, instrumentation and listener settings must remain compatible. Record each client start/stop interval, verify buffer release and GPU recovery, and use the ordered worker events to distinguish runs. Recheck the live Ethernet route, security boundary, memory and collector coverage before each client. Stop if a check fails. Keep the session within the collectors' 900-second window, stop it when finished and confirm port closure. Use a separate session for a different worker build or instrumentation setting.

The Q5 16K test established the capacity result. Q6 8K adds a second quantization result. The Q6 short control is complete. If the owner wants the second long run, use the following commands after rechecking both machines. No new short control is required.

```bash
# Laptop, once for the authorized session
bash tools/experiments/timing-003/worker.sh capacity-006-q6-long
# PC, after laptop readiness and live checks
bash tools/experiments/capacity-006/client.sh capacity-006-q6-long 36 8128 --confirmed-isolation q6
```

The client records run-specific evidence and verifies the actual context and layer placement. Its timings cover measured decode. Use the raw worker log for prefix analysis. The previous worker summarizer assumes a decode-only command sequence and should not be applied blindly to the prefix.

## 3. Third-device routing

**Proposed path.** Client on the trusted Wi-Fi LAN → authenticated HTTPS endpoint on the PC → local inference service → dedicated Ethernet RPC worker on the laptop. Response returns through the PC to the same client connection. Keep the inference service on loopback behind the client endpoint. No IP forwarding or bridge is necessary. For the initial test, use one active request and a single loaded model.

The PC currently has a Public Wi-Fi profile and disabled IPv4 forwarding on Wi-Fi and Ethernet. The clean build now includes llama-server. A local authenticated HTTPS test succeeded on the 0.5B model. The client rejected a mismatched certificate fingerprint in a separate offline check. Recheck live state. The client device, network trust, authentication and certificate handling need review before exposure. Do not share RPC or a general management endpoint with the client. No new firewall rules or listeners were created.

1. Validate a loopback inference request on the PC. Build the pinned server separately from the experiment binaries. Confirm the upstream RPC warning and isolation before remote execution.
2. With operator approval, expose only the chosen client endpoint to the authorized device. Restrict address, interface and port. Check both host and Hyper-V policy where applicable. Test a harmless listener first. A ping establishes ICMP reachability only.
3. Verify an authenticated question returns generated text and a rejected request does not start inference. Confirm the client cannot reach worker RPC. Correlate client timing, PC request events and laptop execution. Record first streamed token and completion separately.
4. Verify the RPC route stays on Ethernet. Simulate loss safely between runs and check that a new request fails clearly rather than falling back to Wi-Fi. Stop both listeners, verify ports and review temporary firewall rules with the owner.

[WSL networking](https://learn.microsoft.com/en-us/windows/wsl/networking) · [Pinned server options](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/tools/server/README.md) · [RPC warning](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/tools/rpc/README.md)
