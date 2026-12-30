# Laptop refactor 009 readiness

2026-12-30 UTC. The clean `laptop/handoff` checkout fast-forwarded from `920297b` to `5740c3f2b633837dafee25ded12685e1eed1a82d` with no divergent commits. This revision integrates [Client 008](LAPTOP_CLIENT_008.md). The laptop passed offline checks. Live acceptance awaits explicit authorization.

## Environment and network

Ubuntu 24.04.5 LTS started from a stopped state for the requested checks. WSL 2 version 3.0.5.0, kernel 6.18.58.1, mirrored networking, non-root user. Ethernet was up at 1 Gbit/s. Ubuntu eth0 used 169.254.77.253/16 and routed directly to 169.254.136.77 with that source. A source-bound ping received a reply. Wi-Fi remained active at 192.168.1.68/24 on eth1.

The effective Windows and WSL Hyper-V Public inbound rules allowed TCP 50052 from the PC Ethernet address to the laptop Ethernet address. Both firewalls defaulted to blocking inbound traffic. The broader Hyper-V constrained-interface rule for LocalSubnet and loopback remains present. The port proxy covered 8765 only. No rules were changed. A successful route and ping establish reachability. Confirm peer isolation separately before launching unauthenticated RPC.

Windows and Ubuntu showed zero TCP 50052 listeners before and after the checks. Ubuntu showed zero RPC workers. No inference or new RPC session ran.

## Dependencies and builds

Python 3.12.3, Git 2.43.0, CMake 3.28.3, OpenSSL 3.0.13, build-essential, coreutils, iproute2, `ip`, `ss`, `sha256sum` and `nvidia-smi` were available. CUDA Toolkit 12.8.93 and Windows NVIDIA driver 610.88 were present. The documented `libssl-dev` package is absent. The existing worker binaries resolve all shared libraries and the offline HTTPS tests passed with the OpenSSL executable. No installation or rebuild was needed.

Both builds trace to `5595b906da7fe0e9b60bdfa70ad657db6ca9e230`. The clean checkout had no changes. Its Release build uses CUDA architecture 75, RPC enabled and RDMA disabled. Both executables resolved their adjacent CUDA and RPC libraries using the launcher's library path. All six SHA-256 values matched the [recorded build identities](LAPTOP_CLOSEOUT_007_READINESS.md). The timing manifest also passed `sha256sum -c binaries.sha256`.

- Default clean worker `~/inference-lab-deps/llama-feasibility/build-cuda-clean/bin/ggml-rpc-server`
- Instrumented worker `~/inference-lab-deps/llama-timing-003/build/bin/ggml-rpc-server`

The GTX 1650 Ti was visible as CUDA0. CUDA reported **3290 MiB free of 4095 MiB**. NVIDIA reported **3935 MiB free of 4096 MiB**. The launcher reports only the NVIDIA figure. Use the lower reading for planning. The prior 16K laptop allocation of 3036.45 MiB leaves about 254 MiB before additional runtime costs. Refresh both readings before acceptance.

## Configuration and tests

Created the previously absent `server/config.json` from the example with the clean worker, `worker_timing=false` and context 16384. The worker check passed with the matching Ethernet addresses, executable, libraries, temporary bind, direct route and visible GPU. The clean check validates file presence while the separate hash comparison verifies build identity. The PC owns the model and gateway settings. Confirm matching context and a shared fresh `LAB_RUN_ID` before the live session.

| Ubuntu command | Result |
| --- | --- |
| `python3 -m unittest discover -s client -v` | 6 passed |
| `python3 -m unittest discover -s server -v` | 4 passed |
| `python3 -m unittest discover -s tests -v` | 2 passed |
| `python3 server/lab.py check --config server/config.json --role worker` | Passed on eth0 |

## Logging and limitations

A logger-only check wrote JSONL under `Logging/runs/` with two host and GPU samples, a final flush and a stop event. Synthetic input verified that named boundary copies were counted separately from a same-size weight. Test content and credential fields were excluded. Git ignored the actual log, rotation paths and private configuration. The logger samples every five seconds until shutdown and rotates at 16 MiB with eight backups. Live rotation and long-session overhead remain untested. The clean worker provides connection events and host samples. Detailed CUDA transfer counts require the timing build.

The checkout is on a OneDrive-backed Windows drive mounted through DrvFs. Ubuntu reported mode 0777 for both newly created files despite restrictive creation masks. The Windows ACL grants inherited modify access to additional principals. Git exclusion does not control Windows access or synchronization. Verify the intended privacy boundary for this location before live logging. No permission or sync settings were changed.

The worker remains stopped. The remaining acceptance checks are live supervisor startup and cleanup, actual layer placement, authenticated streaming, follow-up recall and matching run logs across hosts.