# Laptop diagnostic 003 · Qwen2.5-14B · 2026-12-27

Run `distributed-diagnostic-003-14b` completed with 768 measured steps and one warmup. The PC reported 30.74 steps/s across 12 repetitions of 64 steps, with blocks 0–35 and both output weights on the PC and blocks 36–47 on the laptop. See PC status in `d50d227` for the Q5_K_M model revision and placement. Laptop setup used `b7ccdd5`.

## GPU and timing

The GTX 1650 Ti reported 3,290 MiB free at worker startup. Peak sampled device use was **2,368 MiB** in both GPU captures. PC allocation logs report 2,243.45 MiB of laptop weights, 12 MiB KV and 10.53 MiB compute buffers. No allocation failure or CUDA error appeared. Device-wide sampling every second may miss brief peaks. Peak utilization was 46%, temperature 51 °C, power 45.22 W, SM clock 1,935 MHz and memory clock 6,000 MHz.

The worker trace had 768 valid sequences of six SET_TENSOR commands, GRAPH_RECOMPUTE and GET_TENSOR. Every measured step included a 20,480-byte host-to-device copy of `l_out-35` and a 20,480-byte device-to-host copy of `norm`. There was one additional pair for warmup. The worker recorded 15 peer EOFs and closed connections. No explicit worker error, failure or fatal message was found.

| Laptop interval | Median ms | p95 ms |
| --- | ---: | ---: |
| First SET through GET response | 15.360 | 16.063 |
| GET_TENSOR command | 13.811 | 14.126 |
| CUDA synchronization | 13.538 | 13.840 |
| 20 KiB layer input copy | 0.231 | 0.407 |
| 20 KiB norm return copy | 0.190 | 0.272 |

The intervals overlap. CUDA synchronization includes waiting for prior work. The longest CUDA synchronization in the measured sequence was 16.75 ms.

Six worker windows exceeded 100 ms. Each included a blocking receive of 201–206 ms. The table gives one-based repetition and zero-based step to match the PC tail script.

| Repetition | Step | Worker window ms | Receive bytes | Receive ms |
| ---: | ---: | ---: | ---: | ---: |
| 2 | 19 | 207.63 | 312 | 205.79 |
| 3 | 30 | 205.50 | 1 | 203.85 |
| 6 | 58 | 206.94 | 1 | 205.16 |
| 7 | 11 | 205.12 | 312 | 203.13 |
| 8 | 9 | 203.97 | 1 | 201.96 |
| 10 | 15 | 203.09 | 312 | 201.41 |

The 312-byte waits occurred inside GET_TENSOR. The one-byte waits occurred between commands. The PC reported six long response-length reads and an RTO of 204 ms. Compare the ordinals above with the PC trace. The duration and receive location support investigating request delivery and TCP recovery. The laptop timings alone cannot identify a lost packet or establish the cause of each wait.

## Capture and shutdown

The original laptop checkout was clean at llama.cpp `5595b906da7fe0e9b60bdfa70ad657db6ca9e230`. The timing build was absent. I used the pinned archive and instrument.py from the shared build script with CUDA architecture 75, RPC enabled and RDMA disabled. I reused 172 unchanged CUDA objects after comparing source files, compiler flags and include paths, and rebuilt the changed units and server. I limited the target to ggml-rpc-server. The script's final hash command returned an error for the omitted llama-bench target. The three worker artifacts passed SHA-256 verification and both backend libraries contained LAB_TIMING. The build and hashes are under `~/inference-lab-deps/llama-timing-003/`.

Windows and WSL confirmed Ethernet 169.254.77.253 and the route to PC 169.254.136.77 via eth0. Both active Public firewall rules allowed inbound TCP 50052 from that PC to laptop Ethernet. The laptop was on AC with Balanced power mode. Windows reported unsynchronized time and Ubuntu reported synchronized time. Local monotonic records place the first measured step around 07:36:39 UTC on the laptop. Use step order for cross-host comparisons.

Windows ran `windows.ps1 -Samples 900` in a fresh `distributed-diagnostic-003-14b-windows` directory. Ubuntu ran `bash tools/experiments/timing-003/worker.sh distributed-diagnostic-003-14b`. Worker PID 404 ran as the normal user with LAB_TIMING=1, debug unset, CUDA0 and an Ethernet-only TCP listener. I sent TERM to the launcher, which stopped and waited for its children at 07:39:24 UTC, then interrupted the Windows collector. All recorded processes exited. Ubuntu ss and Windows Get-NetTCPConnection confirmed no listener on port 50052.

The main collector recorded 247 samples over 246.03 monotonic seconds with a clean stop and zero command errors. Across the full capture including idle time and model loading, Ethernet received 2,481,237,975 bytes and sent 20,032,850 bytes, with zero error or drop deltas. The worker peaked at 59% of one logical CPU and 375,932 KiB RSS. WSL showed zero memory pressure delta and zero swap activity. Windows available memory reached a minimum of 2,241 MiB. Peak Pages Input/sec was 19,723, which can include file-backed reads. Windows Get-Counter reported invalid samples. I excluded 4,390 invalid process rows and one truncated final line from the local analysis copy. The original CSV remains intact. The resulting summary covers 262 timestamps.

Local evidence is under `~/inference-lab-results/distributed-diagnostic-003-14b/laptop/` and Windows `%USERPROFILE%\inference-lab-results\distributed-diagnostic-003-14b-windows\`. The worker log, pressure and metrics captures, pidstat, mpstat, vmstat, GPU CSV and Windows data remain local. I ran `python3 tools/experiments/timing-003/summarize.py "$D/worker.log" --activation-bytes 20480` into timing.json, with D set to the laptop run directory. The other summaries are host.json and metrics-summary.json.
