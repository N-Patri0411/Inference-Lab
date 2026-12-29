# Laptop capacity-006-q5-short

2026-12-29. The PC ran Qwen2.5-14B-Instruct Q5_K_M with 36 PC blocks, 12 laptop blocks, PC output, context 256, zero prefix, batch and microbatch 128. The PC recorded three repetitions of 64 decode steps at 31.59 steps/s in STATUS.md at `6f6c473`. The laptop served CUDA0 on the GTX 1650 Ti.

## Configuration and timing

Ubuntu routed directly to 169.254.136.77 via eth0 with source 169.254.77.253. Wi-Fi remained active. Both scoped Windows and WSL Hyper-V Public inbound rules allowed TCP 50052 from the PC Ethernet address to the laptop Ethernet address. The port was free before launch. The timing-003 source record matched `5595b906da7fe0e9b60bdfa70ad657db6ca9e230` and all three entries passed `sha256sum -c binaries.sha256`.

The Windows collector ran first with `windows.ps1 -Samples 900`. The Ubuntu command was `bash tools/experiments/timing-003/worker.sh capacity-006-q5-short`. The non-root worker listened only on 169.254.77.253:50052 with `LAB_TIMING=1` and RPC debug unset. All six Ubuntu collectors were verified running. The worker session spanned 20:33:39.669–21:06:06.160 UTC including coordination and idle time. PC-reported benchmark time was 20:47:33–20:48:02 UTC. The laptop worker log and GPU activity place the workload within the collection window. The clocks were not aligned for cross-host latency calculations.

The worker summarizer with `--activation-bytes 20480 --repetitions 3` verified 192 steps. Median and p95 for the first SET through GET response were 14.414 and 16.444 ms. CUDA synchronization within those windows had median 12.667 ms and p95 13.970 ms. These intervals overlap.

## GPU and headroom

Before launch and after shutdown CUDA reported 3290 MiB free of 4095 MiB. NVIDIA reported 3935 MiB free. Planning uses the lower CUDA reading. Both GPU collectors sampled a peak of 2331 MiB used. The first standalone peak occurred at 15:47:53.768 EST. Peak utilization was 45%, temperature 48 °C, power 43.96 W and SM clock 1935 MHz. The 25 samples above 2000 MiB used averaged 14.2% GPU utilization, including loading. These are device-wide readings.

The PC reported laptop model, KV and compute allocations of 2243.45, 12 and 10.53 MiB respectively, totaling 2265.98 MiB. The worker log does not independently identify these buffers. The long context at 16384 positions adds 756 MiB of KV, giving 3021.98 MiB with unchanged compute. At 3290 MiB free that leaves **268.02 MiB** before additional runtime costs. The sampled peak includes device-wide usage and cannot establish the exact CUDA allocation margin. Recheck both hosts and obtain PC approval for the split and headroom before launch.

## Host and network evidence

| Collector | Coverage and limitations |
| --- | --- |
| Windows | 900 timestamps, 20:33:12–20:50:19 UTC. Maximum interval 1.331 s. Minimum available memory 4311 MiB. Peak pages input 12391/s across the full window. Get-Counter flagged 13744 invalid per-process rows, excluded from analysis. |
| WSL pressure | 8974 samples over 899.99 s. Maximum interval 0.119 s. Minimum available memory 6816092 KiB. Memory pressure some/full increased by zero, with no swap input, swap output or OOM kills. |
| Main metrics | 900 samples over 899.13 s. Maximum interval 1.002 s. Clean stop marker and zero GPU, socket or process command errors. Aggregate CPU busy excluding I/O wait averaged 0.57% including idle time. |
| Standalone GPU | 1777 samples over the worker session. 54 intervals exceeded 1.5 s, maximum 3.957 s. One 3.883 s gap occurred around the workload. Short peaks may be missing. |

The timed collectors reached their configured limits after the workload. The GPU sampler continued until shutdown. WSL eth0 deltas over the main metrics window were 2466504635 bytes and 1633111 packets received, 7852060 bytes and 58987 packets sent. These include loading and other interface traffic. Both directions had zero errors and drops. Windows Ethernet error and discard counters stayed at zero.

## Cleanup and evidence

Ctrl+C stopped the Ubuntu launcher with status 0. The Windows collector had already exited with status 0 after 900 samples. All recorded Ubuntu processes exited. Windows and Ubuntu showed zero listeners on TCP 50052. No worker or sampler remained. The worker logged the expected non-loopback warning and no RPC or CUDA errors.

Windows PowerShell added a CSV type header that the host summarizer rejected. Removing only that header in a local copy allowed the summary to run. The raw file was preserved. Private evidence remains in `~/inference-lab-results/capacity-006-q5-short/laptop/` and `C:\Users\Geniu\inference-lab-results\capacity-006-q5-short-windows\`. The long run remains pending.