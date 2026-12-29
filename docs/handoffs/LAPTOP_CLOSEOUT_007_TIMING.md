# Laptop closeout 007 timing worker

2026-12-29. The PC confirmed isolation before the matched comparison. The laptop used the timing-003 build with its instrumentation disabled throughout. The PC recorded the comparison and client-side settings in STATUS.md at `419c561`.

## Preflight and launch

The direct route to PC 169.254.136.77 used Ubuntu eth0 with source 169.254.77.253. Wi-Fi remained active at 192.168.1.68. The active Windows and WSL Hyper-V Public inbound rules allowed TCP 50052 from the PC Ethernet address to the laptop Ethernet address. Windows and Ubuntu showed zero listeners before launch. The historical port proxy remained on 8765.

The timing build source record matched `5595b906da7fe0e9b60bdfa70ad657db6ca9e230`. From `~/inference-lab-deps/llama-timing-003`, `sha256sum -c binaries.sha256` passed for the worker, CUDA and RPC libraries. All three hashes matched the [readiness report](LAPTOP_CLOSEOUT_007_READINESS.md).

From the Ubuntu repository root, the committed LF launcher ran with `git show HEAD:tools/experiments/closeout-007/worker.sh | bash -s -- timing --confirmed-isolation`. The non-root worker used the timing-003 executable. Ubuntu `ss` showed a single TCP listener on 169.254.77.253:50052. The live environment showed `LAB_TIMING=0` with `GGML_RPC_DEBUG`, `LAB_TCP_INFO`, `LAB_RPC_SEND` and `LAB_ACTIVATION_FILE` unset. The worker reported CUDA0 on the GTX 1650 Ti with 3290 MiB free of 4095 MiB. Preflight `nvidia-smi` reported 3935 MiB free and 2% utilization.

## Log review and shutdown

The launcher recorded 19:34:20.399 to 20:13:34.194 UTC, including idle time. The worker log showed 180 accepted connections, each followed by a zero-byte receive and a peer closure. These counts describe TCP connections. The expected non-loopback warning and CUDA performance advisory appeared. No RPC or CUDA errors were found.

After PC completion, Ctrl+C stopped the launcher with status 0. Windows `Get-NetTCPConnection` and Ubuntu `ss` showed zero listeners on TCP 50052. Ubuntu found no remaining RPC worker. All three files passed `sha256sum -c build.sha256` after shutdown. RPC remains stopped.

Private evidence remains under `~/inference-lab-results/closeout-007-timing/laptop/` in `worker.log`, `build.sha256`, `route.txt`, `start.utc` and `stop.utc`.
