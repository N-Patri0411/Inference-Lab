# Laptop diagnostic 004 · 2026-12-27

The laptop recorded 3,072 measured decode steps and four warmups for Qwen2.5-14B Q5_K_M. The PC reported 36 local and 12 remote blocks with the output projection on the PC. Trial order follows the PC client script and results in main `5c98efa`. The four GRAPH_COMPUTE events preceded measured step counts of 0, 768, 1,536 and 2,304. Each trial had 12 repetitions of 64 steps. All 3,076 steps including warmups had a 20,480-byte CUDA copy of `l_out-35` into the laptop GPU and a 20,480-byte copy of `norm` back to host memory.

## Measured worker intervals

The worker window runs from the first SET through the GET response. Across all trials the median was 14.245 ms and p95 was 15.102 ms. Median CUDA synchronization was 12.674 ms. These intervals overlap. The table uses the same percentile indexing as timing-003 for the laptop, with PC results from STATUS.md.

| Trial | Client sends | Worker median ms | p95 ms | p99 ms | Max ms | Worker steps >100 ms | PC steps >100 ms | PC GET retransmissions |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | Separate | 14.227 | 14.959 | 18.353 | 192.461 | 2 | 2 | 13 |
| 2 | Grouped | 14.285 | 15.494 | 16.821 | 24.840 | 0 | 0 | 9 |
| 3 | Grouped | 14.203 | 14.772 | 16.624 | 51.188 | 0 | 1 | 16 |
| 4 | Separate | 14.288 | 14.922 | 15.792 | 18.101 | 0 | 0 | 2 |

The two long worker windows occurred in trial 1. Repetitions start at 1 and step indices start at 0.

| Trial | Rep | Step | Worker window ms | 312-byte GET request receive ms | PC response length read ms |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 1 | 50 | 192.28 | 190.37 | 209.22 |
| 1 | 2 | 10 | 192.46 | 190.55 | 209.56 |

The client reported a retransmission and duplicate SACK during each GET exchange. The laptop waited for the request descriptor while the PC waited for the response. These waits overlap. The trace cannot identify a lost packet or establish why the bytes arrived late.

Trial 3 repetition 3 step 28 had a 214.63 ms gap between the previous worker response and the next first SET. The PC recorded 182.05 ms of local CUDA synchronization before sending the activation. The gap falls outside the laptop step window. Three additional laptop CUDA waits of 173.07, 247.31 and 208.59 ms occurred in the warmup GETs for trials 2, 3 and 4 respectively. The longest individual CUDA synchronization inside measured windows was 45.64 ms.

Grouped sends reduced the PC median write count from 30 to 8. Both grouped trials avoided measured worker waits above 100 ms, as did the final separate trial. The PC observed 25 GET retransmissions with grouped sends and 15 with separate sends. Two long receives across four trials leave the effect on rare stalls uncertain.

## Capture and shutdown

The existing timing-003 worker and libraries passed their recorded checksums. Ubuntu routed via eth0 from 169.254.77.253 to 169.254.136.77. Both Public inbound TCP 50052 rules matched those endpoints. The non-root worker listened only on 169.254.77.253:50052 with CUDA0 GTX 1650 Ti, 3,290 MiB free, LAB_TIMING=1 and debug unset.

Windows collection began at 19:11:37 UTC in `%USERPROFILE%\inference-lab-results\diagnostic-004-windows\`. Ubuntu ran `bash tools/experiments/timing-003/worker.sh diagnostic-004` at 19:11:57 UTC. The PC reported 19:12:51–19:16:04 UTC. Step matching uses command order and local monotonic intervals. At 19:20:51 UTC the launcher completed cleanup after TERM. I interrupted the Windows collector and verified all recorded processes exited and port 50052 had no listener in Windows or Ubuntu.

The main collector stopped cleanly with 495 samples over 494.06 seconds and zero command errors. Peak sampled VRAM was 2,333 MiB. Ethernet received 9,923,911,234 bytes and sent 78,907,100 bytes across the full capture including model loads. Error and drop deltas were zero. WSL recorded zero memory pressure and swap traffic. Windows available memory reached 2,603 MiB. The Windows summary covers 527 timestamps after excluding 18,022 invalid process rows and trimming a partial last line in a local copy. The worker log showed no explicit error messages.

Local evidence is under `~/inference-lab-results/diagnostic-004/laptop/`. The worker log, pressure data, GPU and CPU samples, raw socket and process records and Windows CSV remain local. The combined timing summary used

```bash
D="$HOME/inference-lab-results/diagnostic-004/laptop"
python3 tools/experiments/timing-003/summarize.py "$D/worker.log" --activation-bytes 20480 --repetitions 48 > "$D/timing.json"
```

Other local summaries are `metrics-summary.json` and `host.json`.
