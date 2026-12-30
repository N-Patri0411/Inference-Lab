# Runtime logging and research evidence

## Temporary storage limit

Each checkout permits 5 GB (5,000,000,000 bytes) across all files under `Logging/runs/`, including rotated logs. The supervisor checks before its first record and every subsequent write. If the next record would exceed the limit, startup fails or the running supervisor stops its child and exits with an error. Archive older sessions outside this directory before retrying. The quota never purges older sessions. Existing per-session rotation still applies. This limit covers the new service logs only.

The gateway and worker each write JSON Lines to `Logging/runs/` in their own checkout. Set the same non-secret `LAB_RUN_ID` on both hosts. Use a new value for every pair of launches. A unique session suffix separates process restarts. Keep logs local. The active file rotates at 16 MiB and retains eight previous segments per session. Older sessions stay on disk until the operator archives them.

- Every event includes UTC, local monotonic nanoseconds, role, session, run ID, event name and fields. Use UTC for rough alignment. Compute durations from the same host only.
- The client supplies an HTTP request UUID. Match it to request status, first text, elapsed time, completion and turn count on the gateway. RPC has no HTTP UUID. Match worker operations by run, sequence and timing. Serial requests simplify matching. Initialization and prefill also submit graphs.
- Every five seconds until shutdown the background sampler reads WSL CPU ticks, available RAM and swap in KiB, guest TCP totals and interface counters, plus NVIDIA device activity, memory and temperature. Use deltas for cumulative counters. These include unrelated activity. GPU memory activity measures busy time accessing memory. GPU memory used and free are MiB. Unsupported GPU readings may be N/A. Check observer_error and sampling gaps.
- Backend records include parsed memory allocations, prompt and generation timings, RPC connection events and aggregated LAB spans when the instrumented engine emits them. Durations can overlap. The clean worker provides fewer details. Raw backend lines and request content are excluded. Existing diagnostic logs may contain sensitive data.
- The host counters do not isolate individual sockets or Windows host pressure. Use the historical TCP_INFO and Windows tools for those questions. See [measurements](evidence.md). Measure logging overhead separately for this build.

Use `tail -F Logging/runs/<session>.jsonl` to follow rotation. Search the JSON lines for a request UUID to find the corresponding gateway record. Logs and private client profiles are excluded from Git.

## Reference collectors

The reference folder contains frozen copies of the original collectors and analyzers. The [experiment tree](../tools/experiments) preserves their original layout for scripts that rely on relative paths. Files retain their original names inside experiment directories. Use the matching README and run ID for reproduction.
