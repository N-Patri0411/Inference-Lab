# Distributed inference diagnostic plan

## Question and existing evidence

The first combined synthetic 256-prompt/64-generation benchmark took 112.47 ms PC-only and 908.92 ms distributed, one measured run each. The laptop worker confirms debug was disabled. This is an observed difference, not a decomposition of network, GPU and scheduling costs. The RPC server is stopped. PC-only separate tests subsequently reported 12.112 ms for 256 prompt tokens and 93.310 ms for 64 generation steps; these are separate benchmark tests, not a decomposition of the earlier combined run. Their rates were 21,136.7 prompt tokens/s and 685.9 generation tokens/s, respectively. Neither test measures user-facing TTFT or checks answer quality.

## Competing explanations and tests

| Hypothesis | Evidence that would support it | Evidence that limits the conclusion |
| --- | --- | --- |
| Laptop compute is slower | Laptop-only GPU benchmark for the same model, workload and build, plus simultaneous GPU/CPU samples | Full-model laptop-only and distributed assigned layers are different workloads. Windows display use and power state can affect results. |
| Network or RPC synchronization dominates | RPC trace of operation frequency and sizes, separately timed prompt/decode, TCP RTT, retransmissions, network counters, and a split-ratio comparison | Interface bytes include weights and background traffic. RPC message counts are not activation counts. RTT samples may miss short connections. Correlation does not uniquely isolate cause. |
| Layer placement, memory or CPU work is important | Device placement logs, GPU memory/utilization, per-core/process CPU, memory pressure and different split ratios | Sampled utilization can miss brief kernels. `ps` CPU percentage is lifetime-oriented. GPU utilization is device-wide. |
| Observation changes performance | Same workload with and without instrumentation, one targeted comparison | A short run and normal variability can obscure overhead. Compare elapsed and per-phase times, not just one percentage. |

## Metric collection and known gaps

Use `capture-inference-metrics.py` on both hosts with the same run ID and individual host labels. `summarize-inference-metrics.py` summarizes each host's data locally. The PC collector and summarizer passed a two-sample idle check. Laptop still needs to pull and test the same scripts. The summarizer reports aggregate CPU and GPU sample statistics and interface-counter deltas. Detailed socket and process snapshots remain in raw JSONL. It does not calculate interval per-process CPU or packet attribution. The `ss` filter includes all sockets for the peer and does not enforce the recorded port.

Add `mpstat -P ALL 1`, `pidstat -u -r -d -p <PID> 1` and `vmstat 1` where supported, timestamped and bracketed with the same run ID. Confirm process PIDs and actual tool support before relying on output. GPU device-wide utilization and VRAM via `nvidia-smi` are sampled and may miss very short kernels. Check sustained power, frequency and temperature where the installed tools report them. Interface bytes include other traffic and all phases. Confirm clock status and record UTC and local monotonic elapsed time on each machine. Do not subtract unrelated monotonic clocks or treat uncertain UTC alignment as exact.

For meaningful real-inference measurements, use the same non-sensitive prompt and generation settings on PC-only and distributed runs, capture actual output and the engine's separate prompt and decode timings. A human-readable answer is a smoke check, not numerical correctness. Record token counts and early stop. Exact request-to-first-token requires a separately validated timestamp at request submission and first emitted generated token; CLI buffering, prompt echo, templates and startup must be addressed before claiming TTFT. Do not infer exact per-token latency from one-second host samples.

## Experimental sequence

1. Both agents verify scripts, GPU counters, Linux tools, clock state, disk space, current Ethernet addresses, firewall scopes and the non-root RPC worker. Coordinate run IDs, workload, logging and stop/rollback. Capture baseline idle samples. Do not launch the worker until user-coordinated readiness.
2. Under matched explicit settings, run separate 256-token prompt and 64-step generation synthetic benchmarks on PC-only and distributed setups, preserving output. Run laptop-only equivalents if model and device memory permit. They isolate different benchmark phases, but generation-only is its own context and is not exactly the decode portion of the combined run. Use a small number of repetitions only if needed to distinguish variation from the observed gap.
3. Run an actual longer, fixed, non-sensitive prompt with requested output on PC-only and distributed, record engine prompt/decode timing and output. Configure the same context, model, seed, sampling, threads and batch settings. Check log allocation and output, and record startup/warmup separately. Exact TTFT remains pending validated instrumentation.
4. Run a separate diagnostic with pinned upstream `GGML_RPC_DEBUG=2` and compatible engine verbosity on PC and laptop. Confirm actual event output and stage boundaries rather than assuming support. Level 2 can include command and tensor metadata, including names, shapes and addresses; avoid publishing raw trace without review. Report which size fields omit separate payloads. If justified, use level 3 separately for message timing and compare debug on/off. Mark prefill and decode with validated engine or application events, rather than guessing from timestamps. Source-trace specific transfers to classify them as weights, activations, cache or metadata.
5. If cost attribution remains unclear, change one variable at a time: e.g. remote layer allocation and comparable PC-only/laptop-only execution, then interpret with network and GPU evidence. Avoid assuming a causal answer from one correlation. A larger model is a later distinct comparison after memory budgeting.
6. Stop RPC and collectors, confirm listener shutdown, aggregate each host separately and integrate the laptop summary into STATUS. Keep existing firewall and proxy rules unless separately changed by the user.

The RPC server is experimental and unauthenticated. Keep the previously agreed trusted-host, Ethernet-address-bound and scoped-firewall boundary, with non-sensitive input and no public listener. More observability does not fix that exposure.
