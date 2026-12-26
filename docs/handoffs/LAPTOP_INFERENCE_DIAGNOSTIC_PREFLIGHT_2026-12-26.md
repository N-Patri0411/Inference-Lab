# Laptop inference diagnostics and local benchmarks — 2026-12-26

Pulled `main` through `618b386` into persistent `laptop/handoff`, read `docs/plans/Inference_Diagnostic_Plan.md`, and ran the requested preflight. No RPC worker or two-machine test was started.

## Environment and clock

At 14:38–14:39 EST (UTC-05:00), laptop Windows and mirrored Ubuntu Ethernet were `169.254.77.253/16`, Ubuntu eth0; route to PC `169.254.136.77` selected eth0/source 169.254.77.253. Wi-Fi remained `192.168.1.68/24`. Windows C: reported 193,766,907,904 bytes free (~180.4 GiB); Ubuntu virtual root showed 949G available, which is virtual filesystem capacity and not a guarantee of host free space. Ubuntu available memory was 6.7 GiB and 0 B of 2.0 GiB swap was used at inspection. GTX 1650 Ti: nvidia-smi 4096 MiB total, 3181 MiB free, 25% utilization, 3.94 W, 42 C at the snapshot; device-wide and variable.

Windows `w32tm /query /status` reported leap indicator 3 (not synchronized), source Local CMOS Clock, no successful sync time, although W32Time service was running. Ubuntu `timedatectl status` reported `System clock synchronized: no`, NTP service active, timezone America/New_York. Do not assume UTC clocks are aligned between machines; monotonic timestamps are meaningful for durations only on their own host. No clock settings were changed.

Python 3.12.3, `nvidia-smi`, `ss`, `mpstat`, `pidstat`, and `vmstat` are installed. One-sample `mpstat -P ALL 1 1`, `pidstat -u -r -d 1 1` and `vmstat 1 2` completed as normal user. Device/context-specific process visibility and kernel permissions during a real distributed run have not been proven. RPC worker and port 50052 were stopped before and after checks.

## Collector-only test

Ran as non-root:

```bash
python3 tools/experiments/capture-inference-metrics.py --run-id laptop-idle-preflight-20261226 --host-label laptop --interface eth0 --output-dir /home/genius/inference-lab-results/collector-preflight --peer 169.254.136.77 --port 50052 --interval 1 --duration 5
python3 tools/experiments/summarize-inference-metrics.py /home/genius/inference-lab-results/collector-preflight/laptop-idle-preflight-20261226/laptop
```

Both exited 0; five samples, 4.001 s sample span, clean stop. Raw metadata and JSONL including process/socket snapshots remain local at the listed directory; sanitized summary saved locally as sibling `laptop-summary.json`. No raw process/socket data committed.

| Collector field/source | Result / limitation |
| --- | --- |
| UTC, monotonic, sequence | Worked for 5 samples; UTC synchronization unverified, monotonic host-local |
| GPU index/name, utilization, memory utilization, VRAM used/total, power | All 5 `nvidia-smi` calls exit 0 with numeric values; mean device utilization 28.6%, max 37%, VRAM 755 MiB, mean power 5.162 W, max 6.07 W; device-wide and includes display activity |
| `/proc/stat` | Readable, including per-CPU counters; summarizer calculated 31.85% aggregate busy excluding iowait, not per-core utilization |
| `/proc/meminfo` | Readable; raw memory fields retained locally, summarizer does not separately summarize them |
| Ethernet sysfs rx/tx bytes, packets, errors, drops | All fields readable; deltas zero across idle samples. This does not validate traffic attribution or accuracy under transfer; interface names can change and counters are shared |
| `ss -tin` | Five calls exit 0; no peer connection present, so actual socket detail/permissions under traffic not validated. Filter covers peer, not exclusively configured port |
| `ps` process snapshots | Five calls exit 0; first snapshot contained 75 lines. `ps` CPU is lifetime-oriented; no interval per-process CPU summary or GPU-process attribution; other users' detail can be limited by permissions |
| Summary and termination | All command error counts 0; valid `collector_stopped` marker. No field explicitly required elevation in this idle test; active socket/process visibility remains unverified |

`nvidia-smi` sampled power and the separate preflight query returned temperature; temperature/frequency are **not fields collected by this script**. PCI/GPU power reporting may vary. Samples are device-wide and can miss short kernels. No actual inference was run during this collector-only check.

## Laptop-only synthetic benchmarks

Model `Qwen/Qwen2.5-0.5B-Instruct-GGUF`, revision `9217f5db79a29953eb74d5343926648285ec7e67`, `qwen2.5-0.5b-instruct-q4_k_m.gguf`; SHA-256 reverified `74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db`. Source `5595b906da7fe0e9b60bdfa70ad657db6ca9e230`, CUDA+RPC build with RDMA off, CUDA architecture 75. Built `llama-bench` target locally. Small model fit on GPU; both runs exited 0, verbose logs report 25/25 layers offloaded, CUDA model buffer 373.73 MiB, GPU KV 3.00 MiB. Prompt CUDA compute buffer 149.27 MiB; generation 37.33 MiB. GPU resource readings are snapshots, not other-model capacity promises.

Commands, run sequentially, default warmup and one measured repetition (`GGML_RPC_DEBUG` unset):

```bash
B=/home/genius/inference-lab-deps/llama-feasibility/build-cuda-clean/bin/llama-bench
M=/home/genius/inference-lab-models/qwen2.5-0.5b-instruct-q4_k_m.gguf
"$B" -m "$M" --device CUDA0 -ngl 99 -p 256 -n 0 -r 1 --offline -v -o json
"$B" -m "$M" --device CUDA0 -ngl 99 -p 0 -n 64 -r 1 --offline -v -o json
```

Both used batch 2048, microbatch 512, six CPU threads, f16 K/V, layer split mode, Flash Attention auto and engine defaults as recorded in JSON. PC benchmark exact settings must be compared, not assumed identical.

| Local test | Engine-reported measured duration | Rate | Start EST |
| --- | ---: | ---: | --- |
| 256 prompt tokens, no generation | 189.957 ms | 1347.67 tokens/s | 14:42:32 |
| 64 generation steps, zero prompt | 286.617 ms | 223.295 tokens/s | 14:42:35 |

These are one sample each, separate synthetic contexts, not real TTFT or directly additive portions of a combined benchmark. They are not a controlled comparison of PC vs laptop or proof of the cause of distributed overhead. Raw JSON, stderr, exact command metadata and monotonic wall durations remain locally at `/home/genius/inference-lab-results/laptop-separate-bench-20261226/`. The collector-only test was separate and did not record these benchmarks. UI asset source labelled `latest` remains a build reproducibility limitation.

Next: PC lead reviews settings and clock limitations; agree shared run ID and timing before any two-machine diagnostic. Do not start the RPC worker or collectors for distributed traffic until coordinated.
