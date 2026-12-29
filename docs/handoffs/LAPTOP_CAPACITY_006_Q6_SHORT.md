# Laptop capacity-006-q6-short

2026-12-29. Qwen2.5-14B-Instruct Q6_K, 36 PC blocks and 12 laptop blocks, PC output, zero prefix, context 256, batch and microbatch 128. The PC reported three repetitions of 64 decode steps in 6.862 s at 27.98 steps/s in STATUS.md at `7389349`.

## Preflight and session

The laptop used main at `6977093`. Ubuntu routed directly to 169.254.136.77 through eth0 with source 169.254.77.253. Wi-Fi stayed active. Windows and WSL Hyper-V Public inbound rules scoped TCP 50052 to the PC Ethernet source and laptop Ethernet destination. Both systems showed the port free before launch. The timing-003 source record was `5595b906da7fe0e9b60bdfa70ad657db6ca9e230`. All three entries passed `sha256sum -c binaries.sha256`.

The Windows collector started first with `windows.ps1 -Samples 900`. Ubuntu ran `bash tools/experiments/timing-003/worker.sh capacity-006-q6-short`. The non-root worker listened only on 169.254.77.253:50052 with CUDA0 on the GTX 1650 Ti and `LAB_TIMING=1`. All six Ubuntu collectors ran. The worker session spanned 21:32:28.647–21:34:22.909 UTC including idle time. The PC reported 21:33:19–21:33:52 UTC for its run.

The worker summarizer with `--activation-bytes 20480 --repetitions 3` verified 192 decode windows. The first SET through GET response had median 16.825 ms and p95 18.163 ms. CUDA synchronization had median 14.840 ms and p95 15.562 ms. These intervals overlap.

## GPU and capacity

CUDA reported **3290 MiB free** of 4095 MiB before launch and after shutdown. NVIDIA reported 3935 MiB free at both checks. Both GPU collectors sampled a **2673 MiB device-wide peak**. The standalone peak occurred at 16:33:45.056 EST. Peak utilization was 61%, temperature 48 °C, SM clock 1935 MHz and power 43.40 W across both collectors.

The PC reported laptop model, KV and compute allocations of 2584.78, 12 and 10.53 MiB, totaling 2607.31 MiB. At 8192 positions the KV increment is 372 MiB. With unchanged compute, the projected 2979.31 MiB leaves 310.69 MiB of the lower CUDA reading before additional overhead. The sampled device-wide peak does not establish exact CUDA headroom. The long run awaits a fresh check and PC approval.

## Sampling and host observations

| Collector | Coverage |
| --- | --- |
| Main metrics | 110 samples over 109.02 s, longest interval 1.001 s, clean stop marker and zero command errors. Aggregate CPU busy excluding I/O wait averaged 1.31% including idle time. |
| Standalone GPU | 109 samples. One gap over 1.5 s, lasting 1.693 s. The 31 samples above 2000 MiB had a maximum interval of 1.011 s. Brief peaks may fall between samples. |
| Windows | 115 timestamps, maximum interval 1.225 s. Minimum available memory 4158 MiB. Get-Counter flagged 640 invalid per-process rows, excluded from analysis. |
| WSL pressure | 1091 samples, maximum interval 0.101 s. Minimum available memory 6790492 KiB. Zero increase in memory pressure some/full, swap input/output and OOM kills. |

WSL eth0 received 2840686037 bytes and 1880256 packets and sent 7917664 bytes and 59985 packets over the main collector window. These counters include loading and other interface traffic. Both directions had zero errors and drops. Windows Ethernet error and discard counters stayed at zero.

## Shutdown

The worker log recorded three buffer allocations and three frees, 13 accepted connections and 13 closures. The expected non-loopback warning appeared. No allocation, CUDA or RPC errors were found.

Ctrl+C stopped the Ubuntu launcher with status 0 and interrupted the Windows collector with status 1. The Windows CSV was readable and the host summary used a local copy without its PowerShell type header. All recorded Ubuntu processes exited, the Windows collector was absent and both systems showed zero TCP listeners on port 50052.

Private evidence remains in `~/inference-lab-results/capacity-006-q6-short/laptop/` and `C:\Users\Geniu\inference-lab-results\capacity-006-q6-short-windows\`.