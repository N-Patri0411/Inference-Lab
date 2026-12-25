# Laptop diagnostic run 1 analysis — 2026-12-25

Requested transfer window: 01:13:48–01:14:18 EST (UTC-05:00), inclusive by sample timestamp. PC client, laptop server, laptop Windows TCP proxy; compare the PC's raw timing and outputs. Server summary 1.42 GBytes, 429 Mbit/s over 28.54 s. Full raw server output: local ignored `results/raw/diagnostic-pc-to-laptop-01/iperf-server.txt`; Windows and Linux raw telemetry is in the same run directory. This path is local to the laptop and is not pushed. No new test was run.

## Observations

### Windows processor time

The supplied collector yielded 31 status-0 samples per logical processor within the window. For each `Processor Information(0,n)` below, values are mean and peak percent busy, respectively; these are logical processors, not physical cores. Means describe sampled intervals, not continuous tracing.

| Logical processor | Mean % | Peak % | Samples ≥80% |
| --- | ---: | ---: | ---: |
| 0 | 51.24 | 72.08 | 0 |
| 1 | 15.63 | 44.70 | 0 |
| 2 | 40.95 | 72.08 | 0 |
| 3 | 19.14 | 59.67 | 0 |
| 4 | 53.77 | 81.39 | 4 |
| 5 | 31.56 | 66.20 | 0 |
| 6 | 69.22 | 89.21 | 5 |
| 7 | 69.77 | 84.51 | 6 |
| 8 | 59.07 | 84.54 | 2 |
| 9 | 48.12 | 78.28 | 0 |
| 10 | 29.42 | 64.32 | 0 |
| 11 | 10.90 | 34.85 | 0 |

### Windows processes and other counters

Process CPU and PID were paired only when both valid values shared the exact sample timestamp and full process instance path (including `#` suffix). 28 matched samples per listed process in the window. Percentages use the Process counter convention: 100% is approximately one fully occupied logical processor; values can exceed 100% for multithreaded processes. This convention differs from host-wide percentage. Top means and interval peaks:

| PID / process | Mean % | Peak % |
| --- | ---: | ---: |
| 23568 `vmmemWSL` | 73.62 | 110.65 |
| 13588 `svchost` hosting IP Helper | 64.86 | 97.97 |
| 8476 `SearchProtocolHost` | 59.32 | 75.38 |
| 4016 `AppHelperCap` | 44.18 | 55.48 |
| 9916 `SearchFilterHost` | 40.77 | 57.09 |
| 1808 `dwm` | 29.70 | 52.56 |

The largest observed individual process interval was `vmmemWSL` 110.65% at 01:14:08.639 EST. The IP Helper PID matched 28 samples, range 0–97.97%; service enumeration before the run showed only `iphlpsvc` at that PID, but svchost process CPU is not a direct per-service measurement and PID association can change. There was substantial background Windows search and app activity. The captured IP Helper process counter is not proof of which threads or proxy operations consumed its CPU.

Windows Available MBytes ranged 4,116–4,210, mean 4,161.48 (31 valid samples). Pages Input/sec ranged 0–196.44, mean 35.55; this counter can include file-backed reads and is not exclusively pagefile input. PhysicalDisk(_Total), 28 valid samples: Disk Bytes/sec mean 501,417 and peak 1,364,294 bytes/s; Avg. Disk sec/Transfer mean 0.001326 s, peak 0.004141 s; Current Disk Queue Length 0–1, mean 0.036. These are whole-host aggregate observations and do not prove an application is waiting on disk.

Windows DPC time aggregate mean 3.67%, peak 5.96%; aggregate interrupt time mean 2.25%, peak 4.94% (28 samples). Per-logical-processor interval peaks: DPC 42.34% on processor 0,4 at 01:13:54.218; interrupt 22.21% on processor 0,0 at 01:14:15.060. These counter categories can overlap processor-time accounting; do not add them to process CPU or infer a specific driver from them.

### Ubuntu partial capture

Linux collection began 01:14:05, late in the transfer; 01:14:06–01:14:18 provides 13 one-second mpstat samples. Peak observed non-idle was 56.78% on guest CPU 5 at 01:14:06, including 48.31% softirq; CPU 5 mean non-idle 28.71%. Guest CPU numbering and host scheduling cannot be assumed to map one-to-one. `pidstat` showed iperf3 PID 392 at 27–32.67% CPU across those 13 samples, mostly system CPU (24–30.69%); process CPU convention is per logical CPU. This is separate from Windows host process CPU and must not be summed with it.

`vmstat` 01:14:06–01:14:18 showed 0 swap-in and swap-out on each sample, 0 KiB swap in use, 6,534,500–6,538,000 KiB free; system idle 93–97%. Its first 01:14:05 line is since-boot rather than a one-second interval and is excluded from interval assessment. `ss -tin` observed two established connections from laptop Ubuntu port 8765 to Windows gateway `172.25.112.1` ports 63870/63871. On the data socket `bytes_received` increased from 676,353,605 at 01:14:05 to 1,375,230,333 at 01:14:18. These socket measurements cover the proxy-to-guest TCP leg, not the PC-to-Windows leg; they cannot establish the original sender's RTT or retransmissions.

### Ethernet counters

Windows adapter before/after snapshots bracket the collector window, which is wider than the exact transfer window: received bytes 2,118,719,082 → 3,651,657,826 (**+1,532,938,744**); sent bytes 3,882,738,418 → 3,895,165,167 (**+12,426,749**). Received errors, received discards, outbound errors and outbound discards were all 0 before and after (delta 0). Byte counts include traffic outside the exact transfer and protocol overhead; adapter counters do not isolate iperf or every possible loss source.

## Missing data and hypotheses

Ubuntu's first ~17 seconds of the requested window are missing. Windows main counters cover the full window, but 30 extra-counter records within it had invalid status `2147485649` (15 process ID and 15 process CPU) and were excluded; process-pair availability may be incomplete. Across the entire 40-s capture 62 extra records were invalid. Sample timestamps mark sampled intervals, and clocks have not been synchronized for cross-host latency arithmetic. The collector's first main sample was 01:13:43.582 and last 01:14:22.984; CPU/process sample windows do not align exactly. Network and CPU collection introduces overhead.

The elevated IP Helper process CPU and DPC/interrupt activity make host processing a reasonable hypothesis to compare with the fixed-placement `-R` test; they do not establish the cause of the asymmetry. No single logical processor remained near 100% across all Windows samples. Available memory and zero observed guest swap movement provide no clear evidence of severe memory pressure, but paging input and background activity merit comparison. Aggregate disk metrics do not show sustained high queueing in these samples; they cannot exclude all storage effects. Only one partially instrumented direction is available, so no causal conclusion or controlled directional comparison is justified.
