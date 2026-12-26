# Laptop distributed diagnostic 002 · 2026-12-26

Run `distributed-diagnostic-002` used unmodified llama.cpp `5595b906da7fe0e9b60bdfa70ad657db6ca9e230`, Qwen2.5-0.5B-Instruct Q4_K_M and TCP RPC v12. The laptop ran CUDA0 on the GTX 1650 Ti. The PC ran the benchmarks and supplied the timings below in main `32d0442`.

## Layer sweep and timing

The PC used layer splitting with `-dev CUDA0/RPC0 -sm layer -ngl 99`. The PC-output cases used `-ot '^output(_norm)?[.]weight$=CUDA0'`. The verbose debug sweep used one measured repetition after warmup. The separate debug-off comparison used three measured repetitions per phase with default warmup. Times are milliseconds for separate 256-token prompt and 64-step generation tests. A dash indicates no result reported.

| PC/laptop blocks | Output | Debug prompt | Debug generation | Debug-off prompt mean | Debug-off generation mean |
| --- | --- | ---: | ---: | ---: | ---: |
| PC only | PC | — | — | 8.361 | 88.146 |
| 13/11 | Laptop | 124.718 | 1145.076 | 103.490 | 716.827 |
| 13/11 | PC | 116.138 | 488.436 | 113.760 | 302.053 |
| 16/8 | PC | — | 597.503 | — | — |
| 18/6 | PC | 72.867 | 425.266 | 70.836 | 298.836 |
| 21/3 | PC | 43.875 | 429.133 | 67.005 | 404.552 |
| 23/1 | PC | — | 464.805 | — | — |

At 13/11, moving the output to the PC reduced mean generation time by 57.9% and increased prompt time by 10.27 ms. Among distributed configurations, 18/6 had the lowest debug-off generation mean and 21/3 the lowest prompt mean. The PC ran these sequentially with repetitions within each process. The measurements leave the contribution of individual costs unresolved.

## Laptop evidence

The level-2 server logged 10 GRAPH_COMPUTE and 388 GRAPH_RECOMPUTE handler events on device 0, 3,244 SET_TENSOR, 499 INIT_TENSOR and 398 GET_TENSOR commands. The worker exposed only CUDA0. The trace supports remote graph dispatch. Kernel timing requires separate instrumentation.

The 398 reads comprised 331 `norm` (RMS_NORM, f32 [896,1,1,1], 3.50 KiB) and 67 `result_output` (MUL_MAT, f32 [151936,1,1,1], 593.50 KiB). The PC traces assign 65 reads to each generation test and two to each prompt test including warmup. The laptop totals agree with five PC-output generation tests and three PC-output prompt tests, plus one control of each kind. Returning 896 values instead of 151,936 reduces this tensor payload by about 170 times. The sizes describe tensor data and exclude framing and other traffic.

The incoming layer outputs were `l_out-12`, `l_out-15`, `l_out-17`, `l_out-20` and `l_out-22`, consistent with 13, 16, 18, 21 and 23 PC blocks. The trace showed 390 single-token transfers of 3.50 KiB and eight 256-token transfers of 896 KiB. Two uploads of `output.weight` were also present. The server log lacks phase timestamps. The PC trace supplies phase attribution. Debug and timing logs respectively show 210 and 86 accepts with matching peer EOF and closure counts. No explicit error, failure or fatal messages appeared.

## Capture and shutdown

Both workers ran as the normal Ubuntu user on mirrored Ethernet `169.254.77.253:50052`, scoped to PC `169.254.136.77` by the Windows and WSL Hyper-V inbound rules. The worker command was

```bash
/home/genius/inference-lab-deps/llama-feasibility/build-cuda-clean/bin/ggml-rpc-server --host 169.254.77.253 --port 50052 --device CUDA0
```

Verified `GGML_RPC_DEBUG=2` in PID 369 and absence of that variable in PID 1300 after restarting with `env -u GGML_RPC_DEBUG`. The original launcher was paused to keep the shared samplers running during the change. The first replacement pidstat attempt missed the PID. The corrected capture began at 15:29:11 EST, 28 seconds after the timing worker started, before the first sampled timing connection at 15:29:56. The earlier readiness report gave a later start estimate.

The main collector used `capture-inference-metrics.py --run-id distributed-diagnostic-002 --host-label laptop --interface eth0 --peer 169.254.136.77 --port 50052 --interval 1 --duration 1200`. Additional captures used `mpstat -P ALL 1 1200`, `pidstat -u -r -d -p <worker-pid> 1 1200`, `vmstat -t 1 1200` and a one-second nvidia-smi sampler. The summarizer reported 450 samples over 449.063 monotonic seconds, a clean stop and zero GPU, process or socket command errors. Laptop UTC ran from 20:24:54 to 20:33:00 with clock synchronization unavailable. Use local monotonic durations. The following values span the capture including idle time.

- GPU utilization averaged 9.28% and peaked at 48%. Peak VRAM was 1,118 MiB and peak power 28.52 W. Temperature ranged 41–49 °C, graphics clocks 300–1,935 MHz and memory clocks 405–6,000 MHz. Device readings include display activity.
- Guest CPU averaged 0.68% busy excluding I/O wait. Logical CPU 0 had the highest sampled non-idle peak at 66.34%. Worker CPU peaks were 58% and 65% of one logical CPU, with peak RSS 430,944 and 428,648 KiB respectively. All 449 vmstat rows showed zero swap flow.
- Ethernet received 1,588,894,477 bytes in 1,094,175 packets and sent 169,073,938 bytes in 79,726 packets. Error and drop deltas were zero. These totals include model loading and background traffic. Only 24 peer socket snapshots showed connections. One-second samples can miss brief work.

At 20:32:59.991 UTC the timing worker and its pidstat received SIGINT. Resuming the launcher reaped the old processes and stopped the shared collectors by 20:33:01.023 UTC. At 20:33:05 UTC the recorded PIDs were absent and Ubuntu ss and Windows Get-NetTCPConnection showed no listener on 50052.

Local evidence under `/home/genius/inference-lab-results/distributed-diagnostic-002/` includes `rpc-server.log` (872,827 bytes, SHA-256 `6482ecc370ffe9f82f28148af40b60515e4657f77aa18b9e7d1827e4c7f48471`), `rpc-server-timing.log`, `sweep-end.json`, `timing-verified.json`, `timing-stop.json`, `manifest.json`, `summary.json`, `metrics/distributed-diagnostic-002/laptop/`, `mpstat.log`, `pidstat.log`, `pidstat-timing-1300.log`, `vmstat.log` and `gpu-extra.csv`. Raw traces and process and socket snapshots stay local.
