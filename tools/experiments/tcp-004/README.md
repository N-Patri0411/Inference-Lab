# Diagnostic 004 — TCP request framing and long decode steps

The 14B run had six waits around 204 ms. Test whether grouping each RPC request reduces retransmissions or tail latency. The PC uses the timing-003 build with a separate Linux RPC library. The laptop uses the existing timing-003 worker. Keep the same direct Ethernet addresses, scoped Windows and Hyper-V firewall rules and trusted local processes. Recheck both routes and worker exposure before running. Keep Wi-Fi active. Stop if the Ethernet route is absent.

## PC preparation

From the repository in Ubuntu, run the build once in a fresh directory. It verifies the timing-003 hashes and compiles the isolated library. The loopback test verifies exact bytes through the grouped sender with an interrupted call and forced short writes.

```bash
python3 tools/experiments/tcp-004/build.py
python3 tools/experiments/tcp-004/check.py
```

The client uses LD_LIBRARY_PATH for this experiment only. LAB_RPC_SEND=grouped sends each request via sendmsg with separate buffers for the command, length, metadata and payload. The original mode uses separate sends. The server receives the same byte stream. The client logs TCP_INFO on both sides of each GET_TENSOR exchange. Fields are monotonic nanoseconds, phase, RTO and RTT in microseconds, cumulative retransmissions, retransmitted bytes, duplicate SACKs, unacknowledged segments and congestion window.

## Run

The laptop agent verifies the route, available GPU memory and firewall scope, then starts the existing instrumented worker as a normal user. Start the Windows collector per timing-003 with a new directory if available.

```bash
bash tools/experiments/timing-003/worker.sh diagnostic-004
```

After confirming the laptop is ready, the PC checks the route, library and hashes, then runs four trials in separate, grouped, grouped, separate order. Each process loads Qwen2.5-14B Q5_K_M with 36/12 blocks and PC output. Each trial has one warmup and 12 repetitions of 64 synthetic decode steps. Use a fresh ID for retries.

```bash
bash tools/experiments/tcp-004/client.sh diagnostic-004
```

After PC completion, stop the worker and collectors and confirm port 50052 is closed. The laptop can summarize the four trials together with the command below. Report the per-trial long waits by ordinal, preserving the raw logs locally.

```bash
D="$HOME/inference-lab-results/diagnostic-004/laptop"
python3 tools/experiments/timing-003/summarize.py "$D/worker.log" --activation-bytes 20480 --repetitions 48 > "$D/timing.json"
```

Check each trial's tcp.json for actual writes per step, median, p95, p99, maximum and counts above 100 ms. Compare the two trials of each mode individually. A counter increase during the result exchange is evidence of client retransmission in that interval. It can reflect a previous write. A duplicate SACK may indicate a spurious retransmission. The snapshots cannot identify a specific packet or prove physical loss. A rare stall can escape p99, so report counts and maximum as well. These synthetic tests validate placement and transfer counts. A matched numerical and text comparison is required before accepting the custom path for inference.
