# Laptop capacity-006-q5-long

2026-12-29. Qwen2.5-14B-Instruct Q5_K_M, 36 PC blocks and 12 laptop blocks, PC output, batch and microbatch 128. The PC verified 16320 prefix positions plus 64 decode steps at context 16384. The PC results in STATUS.md at `ba80c02` report three measured repetitions, 192 decode steps and 20.41 steps/s using monotonic intervals.

## Launch and coverage

The laptop used main at `90310c3`. Ubuntu routed directly to 169.254.136.77 via eth0 with source 169.254.77.253. Wi-Fi stayed active. Both Windows and WSL Hyper-V Public inbound rules scoped TCP 50052 to the PC Ethernet source and laptop Ethernet destination. Windows and Ubuntu showed the port free. The timing-003 source revision was `5595b906da7fe0e9b60bdfa70ad657db6ca9e230`. All three entries passed `sha256sum -c binaries.sha256`.

Windows counters started first with `windows.ps1 -Samples 900`. The Ubuntu command was `bash tools/experiments/timing-003/worker.sh capacity-006-q5-long`. The non-root worker listened only on 169.254.77.253:50052 with `LAB_TIMING=1` and CUDA0 on the GTX 1650 Ti. All six Ubuntu collectors were active. The session spanned 21:13:51.745–21:25:29.430 UTC, including idle time. The PC reported 21:19:39–21:23:07 UTC for its run. The laptop collectors covered that window and the local worker activity. Cross-host clock alignment was not assumed.

## GPU and allocations

CUDA reported 3290 MiB free of 4095 MiB at launch and after shutdown. NVIDIA reported 3935 MiB free at both preflight checks. Both GPU collectors sampled a **3151 MiB device-wide peak**, 820 MiB above the Q5 short peak. The first standalone peak was at 16:20:16.127 EST. GPU utilization reached 100%, temperature 54 °C, power 42.42 W and SM clock 1935 MHz. The 189 samples above 2000 MiB used averaged 69.1% GPU utilization, including loading and state transfers.

The PC reported laptop weights, KV and compute allocations of 2243.45, 768 and 25.00 MiB respectively. The 3036.45 MiB total leaves 253.55 MiB against the launch CUDA reading before other runtime costs. The sampled device-wide peak does not establish exact remaining CUDA capacity.

The raw worker log recorded three ALLOC_BUFFER commands and three FREE_BUFFER commands, 15 accepted connections and 15 closures. No allocation failure, CUDA error or RPC error appeared. The expected non-loopback warning was present. The first through last RPC timing records spanned 190.905 s on the laptop monotonic clock. The log contains 67 GRAPH_COMPUTE and 254 GRAPH_RECOMPUTE commands across the session. The prefix, warmup and state operations change the command sequence, so these counts are not decode steps. The PC records the phase-specific timings.

## Sampling and host observations

| Collector | Evidence |
| --- | --- |
| Main metrics | 649 samples over 648.10 s, maximum interval 1.001 s, clean stop marker and zero command errors. Aggregate CPU busy excluding I/O wait averaged 2.40% including idle time. |
| Standalone GPU | 644 samples. 18 intervals exceeded 1.5 s, maximum 5.323 s. Six such gaps occurred while usage exceeded 2000 MiB, maximum 3.944 s. Brief peaks may have been missed. |
| Windows | 626 timestamps, maximum interval 1.233 s. Minimum available memory 4282 MiB. Get-Counter flagged 19356 per-process rows, excluded from analysis. |
| WSL pressure | 6465 samples, maximum interval 0.128 s. Minimum available memory 6698228 KiB. Zero increase in memory pressure some/full, swap input/output and OOM kills. |

Over the main collector window eth0 received 4804142765 bytes and 3276161 packets and sent 817213461 bytes and 128306 packets. These totals include loading, state operations and other interface traffic. Both directions had zero errors and drops. Windows Ethernet error and discard counters remained zero.

## Shutdown and evidence

Ctrl+C stopped the Ubuntu launcher with status 0 and interrupted the Windows collector with status 1. The Windows CSV remained readable. The host summary used a local copy with the PowerShell type header removed. All recorded Ubuntu processes exited and the Windows collector was absent. Windows and Ubuntu showed zero listeners on TCP 50052.

Private evidence remains under `~/inference-lab-results/capacity-006-q5-long/laptop/` and `C:\Users\Geniu\inference-lab-results\capacity-006-q5-long-windows\`. Q6 awaits separate coordination.