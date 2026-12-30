# Client 008 laptop evidence

The PC ran the clean Qwen2.5-14B Q5 server with 36 PC blocks, 12 laptop blocks and PC output. The laptop served CUDA0 on the GTX 1650 Ti using timing-003 with `LAB_TIMING=1`. The worker listened only on 169.254.77.253:50052. The direct Ethernet peer was 169.254.136.77. The scoped Windows and Hyper-V rules remained in place.

The [PC sequence](PC_CLIENT_008.md) at `9e9ccef` identifies the six loads and eight successful requests. The laptop trace identifies RPC work from the PC. It carries no HTTP request ID or third-device identity. The matching below uses load order, allocation boundaries, tensor names, graph events, position counts and gaps measured on the laptop clock.

## Worker trace

From the Ubuntu repository root, `python3 tools/experiments/closeout-007/worker-evidence.py "$D/worker.log" > "$D/worker-evidence.json"` produced zero malformed records. The worker log SHA-256 matched the reader's digest, `f53cd1bcdced214a9029a1edc27ebb3cdc0259d20bc329e54f85aae06b2fa5c7`. The raw trace was checked independently for event order.

All 121 accepted RPC connections closed. Six connections each contained three ALLOC_BUFFER and three FREE_BUFFER commands, giving **18 allocations and 18 releases**. Each load started with two 40960-byte layer-output inputs and two 20480-byte norm returns. These initial graph pairs also occurred on the two loads with no successful requests.

The trace contained 147 graph executions and 889 graph recomputations. All 1036 were preceded by a host-to-device copy named `l_out-35` and a CUDA submission. Of these, 789 were followed by a device-to-host `norm` copy of 20480 bytes before the next named input. The remaining 247 occurred in long prompt batches without a corresponding named return. There were **770 paired 20480-byte transfers in each direction** around graph execution. Another 217 same-size host-to-device copies had other names and were excluded. These are ordered events, not individual kernel timings.

| PC load | RPC connection | Context | Graphs including initialization | Named input positions after initialization, in order | 20480-byte pairs |
| --- | ---: | ---: | ---: | --- | ---: |
| 7bbf1ad1 | 21 | 512 | 2 | No request | 0 |
| eb752ddc | 41 | 512 | 2 | No request | 0 |
| 0c3e4079 | 61 | 512 | 158 | 37, 44 single positions, 47 single positions, 13, 63 single positions | 154 |
| 83a502d3 | 81 | 512 | 288 | 44, 285 single positions | 285 |
| 9b677683 | 101 | 16384 | 578 | 125 × 128 + 63, 320 single positions, 122 × 128 + 54, 7 single positions | 327 |
| cc820525 | 121 | 16384 | 8 | 40, 1 single position, 23, 3 single positions | 4 |

For a multi-position prompt, the final prompt evaluation supplies the first generated token. The subsequent single-position inputs therefore number one fewer than the generated tokens. The third-device TCP request had one evaluated prompt position, so its first input was also 20480 bytes.

Connection 61 contained a run of 91 single-position pairs after the 37-position input. A **55.079 s gap** between the 44th and 45th inputs separates the PC TCP request from the third-device TCP request in the PC sequence. The next 47 inputs each had a named 20480-byte `l_out-35` copy, CUDA submission, graph recomputation and a named 20480-byte `norm` return. This matches one prompt position and 46 further evaluations for 47 generated tokens. After a 414.659 s gap, the 13-position input and 63 single-position pairs match the third-device OSI request. The two requests can be distinguished by this cross-host reconciliation. The laptop alone cannot establish the originating client.

The other loads match the PC OSI request, the two long-context requests and the two chat turns. The long-context prompts total 16063 and 15670 positions. There is no additional request sequence for the rejected ledger or the argument-parsing failure.

## Collector coverage and shutdown

The launcher ran from 2026-12-30 00:31:24.416 to 01:39:21.872 UTC. The main metrics collector recorded 900 samples from 00:31:24.512 through 00:47:34.472 UTC and a clean stop marker. Its monotonic span was 899.145 s. Pressure, mpstat, pidstat and vmstat also ended around 00:47:35 UTC. The first third-device sequence fell 865.080–866.580 s after the first metrics sample. The OSI sequence began at 1281.239 s. The timed collectors covered the first two loads and both TCP requests. Later requests were checked against the raw worker trace.

The standalone GPU sampler continued until 01:39:20.768 UTC. It recorded 3722 samples, with 114 intervals over 1.5 s and a maximum interval of 4.888 s. The full-session sampled peak was 3153 MiB, compared with 2357 MiB during the main collector window. These device-wide samples can miss brief peaks.

After the PC disconnected, Ctrl+C stopped the launcher with status 0. All recorded worker and collector processes had exited. Ubuntu `ss -Hltp 'sport = :50052'` returned no rows and Windows reported zero listeners. Post-shutdown `nvidia-smi` showed **0 MiB used and 3935 MiB free**, matching the preflight reading. The log contained the expected non-loopback warning and 121 peer EOFs. No allocation, CUDA or RPC errors were found.

Original logs and the generated JSON remain private under `~/inference-lab-results/client-008/laptop/`. No tests were repeated or firewall settings changed.