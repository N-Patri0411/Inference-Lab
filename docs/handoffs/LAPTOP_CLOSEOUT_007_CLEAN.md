# Laptop closeout 007 clean worker

2026-12-29. The PC ran the clean distributed Qwen2.5-14B Q5_K_M reference. This record covers the laptop worker. The PC results are in STATUS.md at `6e66aba`.

## Preflight and build

The laptop used Ubuntu eth0 at 169.254.77.253 and Wi-Fi at 192.168.1.68. The direct route to 169.254.136.77 used eth0. Both active Public inbound Windows and WSL Hyper-V rules allowed TCP 50052 from the PC Ethernet address to the laptop Ethernet address. The broader constrained-interface rule remained in place.

The harmless listener bound both addresses at 14:18:39 EST with a 300-second timeout. At 14:19:32 it received the expected Ethernet message from the PC, sent the acknowledgment and exited with status 0. The laptop recorded no Wi-Fi acceptance. The PC reported the Wi-Fi attempt timed out. This check covers the tested paths. Windows and Ubuntu showed zero listeners on 50052 before RPC launch.

The clean checkout at `~/inference-lab-deps/llama-feasibility` was clean at `5595b906da7fe0e9b60bdfa70ad657db6ca9e230`. The Release build used CUDA architecture 75, RPC enabled and RDMA disabled. `cmake --build build-cuda-clean --target ggml-rpc-server -j 2` succeeded. The worker, CUDA and RPC SHA-256 hashes matched the [readiness report](LAPTOP_CLOSEOUT_007_READINESS.md). All three passed `sha256sum -c build.sha256` after shutdown.

## Session and shutdown

The launcher at `36ef1b3` initially stopped at `set -euo pipefail` because the Windows working copy used CRLF. From the Ubuntu repository root, the committed LF script ran with `git show HEAD:tools/experiments/closeout-007/worker.sh | bash -s -- clean --confirmed-isolation`. The worker ran as the normal Ubuntu user. `ss` showed one listener, on 169.254.77.253:50052 only. The server reported TCP and CUDA0, GTX 1650 Ti with 3290 MiB free of 4095 MiB. `LAB_TIMING=0` was present and debug, send override, activation capture and TCP instrumentation variables were absent.

The launcher recorded 19:21:22.464 to 19:32:38.499 UTC, including idle time. The log contained 60 accepted connections, each followed by a zero-byte receive and a peer closure. These are connection counts. The expected non-loopback warning and a CUDA performance advisory appeared. No RPC or CUDA errors were found.

After PC completion, Ctrl+C stopped the launcher with status 0. Windows `Get-NetTCPConnection` and Ubuntu `ss` showed zero listeners on TCP 50052. Ubuntu found no remaining RPC worker. RPC stays stopped pending the next coordinated session.

Private evidence is under `~/inference-lab-results/closeout-007-clean/laptop/` in `worker.log`, `build.sha256`, `route.txt`, `start.utc` and `stop.utc`. The diagnostic log is local at `~/inference-lab-results/closeout-007-preflight-20261229-141839.log`.
