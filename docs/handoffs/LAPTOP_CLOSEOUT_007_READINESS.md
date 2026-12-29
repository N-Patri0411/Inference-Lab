# Laptop closeout 007 readiness

2026-12-29, approximately 14:07 EST (UTC−05:00). Steps 1–4 of the PC handoff at `40c7350`. **Preparation only. RPC remains stopped.** The PC lead must confirm the current route, trust boundary and isolation and request the clean session. The clean launcher also needs a path correction.

## Network and trust boundary

Windows 11 Home Single Language 10.0.26300.10251, WSL 3.0.5.0, Ubuntu 24.04.5 LTS, kernel 6.18.58.1-microsoft-standard-WSL2. Windows Ethernet was up at 1 Gbit/s with 169.254.77.253. Wi-Fi stayed up at 192.168.1.68. Both profiles were Public. Ubuntu mirrored these addresses on eth0 (/16) and eth1 (/24). `ip -4 route get 169.254.136.77` selected eth0 directly with source 169.254.77.253. The default route used Wi-Fi. These addresses match the previous preflight.

Windows Public and WSL Hyper-V ActiveStore policies were enabled with inbound default Block. Host policy merge was enabled. The Windows rule `InferenceLab-RPC-50052-PC-20261226` and its WSL Hyper-V counterpart with suffix `-WSL` were enabled inbound Public TCP allows scoped to local 169.254.77.253 and remote 169.254.136.77 on port 50052. The Hyper-V constrained-interface allow for LocalSubnet and loopback still lists any local port. The scoped exceptions alone cannot establish exclusive peer access.

Windows `Get-NetTCPConnection` and Ubuntu `ss` showed zero listeners on TCP 50052. No RPC process or Windows NAT static mapping was present. The only listed port proxy was the preserved 8765 mapping to the historical WSL NAT address. No conflicting forward was observed.

The pinned `tools/rpc/README.md` warns that RPC is insecure on open or sensitive networks. The worker supports an explicit Ethernet bind. Its peer restriction depends on firewall policy and the trusted-host assumption. The previous harmless check demonstrated Ethernet acceptance and a Wi-Fi timeout from one PC source. Current PC trust and isolation require independent confirmation. Coordinate a fresh harmless check if the boundary is uncertain. No listener, traffic test or policy change was made.

## GPU and observer

The GTX 1650 Ti used NVIDIA driver 610.88. Both builds returned **3290 MiB free of 4095 MiB** through the worker's `ggml_backend_dev_memory` query on CUDA0, called directly through the local GGML libraries without launching RPC. The clean CLI device listing agreed. At preflight `nvidia-smi` reported 3935 MiB free of 4096 MiB, 0 MiB used and 2% utilization. Use the lower CUDA reading for headroom and recheck before launch.

AC power, 100% battery, Balanced plan. `df -h` showed 948 GiB available in Ubuntu and 169 GiB on Windows C:. The normal Ubuntu user had zero effective capabilities. Reading `events/tcp/tcp_retransmit_skb/id` under both `/sys/kernel/tracing` and `/sys/kernel/debug/tracing` returned permission denied. Tracepoint availability could not be established without escalation. Use TCP_INFO for the planned socket observations. No tracing or installation occurred.

## Build identity and launcher

Both the timing source record and the clean checkout HEAD matched `5595b906da7fe0e9b60bdfa70ad657db6ca9e230`. The clean checkout had empty `git status --porcelain`. The requested `~/inference-lab-deps/llama.cpp/build-cuda` is absent. The existing laptop checkout is `~/inference-lab-deps/llama-feasibility` with build directory `build-cuda-clean`. Its CMake cache identifies that checkout and Release, `GGML_CUDA=ON`, `GGML_RPC=ON`, `GGML_RPC_RDMA=OFF` and `CMAKE_CUDA_ARCHITECTURES=75`. The executable is present and `ldd` resolved the local CUDA and RPC libraries. The worker hash matches the December 26 laptop preparation record.

All three entries passed `sha256sum -c binaries.sha256` in `~/inference-lab-deps/llama-timing-003`. The clean hashes were calculated from the existing build. The missing requested path triggered the step 3 reporting condition, so the rebuild is pending.

| File under build bin | Clean SHA-256 | Timing SHA-256 |
| --- | --- | --- |
| ggml-rpc-server | `96fcc4cf879a3efe2f4ee9448745384d26f55d349b4eee20cb9bc92a6d063c23` | `08005925bd83dc4dca207a57f68f7e78bc02e966050c82dd43b6f58471872721` |
| libggml-cuda.so | `0e378861a624d89885a5fbc3d62e8ad288088750bcf90ed7f644db165d2b768d` | `95ac45190c466ecdd2926a7f2ee55a28cbd43485949db25f98f85cd46b8cd3e0` |
| libggml-rpc.so | `7fb89732e77d51bae5c748160534ab31b586a1e0abcc7a6299f9be5cb5830427` | `97314876f1222012447c5e663a1e77b206f8f55af7af74179b986bdc64bca9c3` |

The PC lead should confirm the laptop-specific clean path for `tools/experiments/closeout-007/worker.sh`. With that path confirmed, run `cmake --build build-cuda-clean --target ggml-rpc-server -j 2` from the alternate checkout and recheck the hashes. The timing path already matches the launcher. Both sessions remain gated on PC confirmation.