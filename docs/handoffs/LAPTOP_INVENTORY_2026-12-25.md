# Laptop read-only inventory — 2026-12-25

Collected around 00:11 Eastern Standard Time (UTC-05:00), laptop HP Pavilion Gaming Laptop 15-ec1xxx. Values are snapshots, not permanent configuration. The PC owns root `STATUS.md`; this handoff does not update it.

## Permissions and scope

Filesystem and network access were available to the agent. Windows process token was medium integrity; Administrators group was deny-only, so the session was not elevated. Successful reads below do not imply privileged changes are possible. No networking, firewall, proxy, WSL configuration, drivers, or packages were changed; no service, RPC server, network test, or WSL distribution was started during the inventory.

The original local folder `C:\Users\Geniu\OneDrive\Desktop\MS\InferenceLab` contained the LLD, both handoffs, workflow guide and STATUS. The originally named `Distributed_Inference_Lab_High_Level_Design.docx` was not in that folder; a broader search was not completed. Subsequently, the shared repository's revised HLD at `docs/hld/Distributed_Inference_Lab_High_Level_Design_Revised.docx` was available and inspected. No automatic synchronization between chats or local folders is assumed.

## Windows and hardware

- Windows 11 Home Single Language, version 10.0.26300, build 26300; WSL reports Windows 10.0.26300.9974.
- AMD Ryzen 5 4600H, 6 cores and 12 logical processors. Physical memory 16,497,418,240 bytes (~15.36 GiB); free physical memory 5,957,492 KiB (~5.68 GiB) at inspection.
- Windows `nvidia-smi`: GeForce GTX 1650 Ti, 4096 MiB total, 829 MiB used, 26% GPU utilization, driver 610.88. Windows device driver version 32.0.16.1088. AMD Radeon integrated graphics also present, Windows driver 27.20.21030.11000.
- Windows GPU visibility does not prove WSL visibility or execution by llama.cpp; memory usage and utilization vary over time.

## Network snapshot

| Interface | State / IPv4 | Link speed | Profile |
| --- | --- | --- | --- |
| Ethernet, Realtek Gaming GbE | Up, 169.254.77.253/16 | 1 Gbps | Public, local network |
| Wi-Fi, Intel Wi-Fi 6 AX200 | Up, 192.168.1.68/24 | 1.2 Gbps | Public, Internet |
| vEthernet (WSL (Hyper-V firewall)) | Up, 172.25.112.1/20 | 10 Gbps virtual | Not reported |

Historical laptop Ethernet address confirmed. IPv4 route 169.254.0.0/16 is on-link via Ethernet (interface metric 25); 172.25.112.0/20 is on-link via WSL vEthernet (metric 5000); 192.168.1.0/24 is on-link via Wi-Fi, with default route via 192.168.1.1 (metric 30). Loopback and broadcast/multicast routes were also present. Bluetooth and two disconnected/virtual local connections had 169.254 addresses; they are not the selected Ethernet path.

Ethernet, Wi-Fi and WSL vEthernet each reported zero received discards, received errors, outbound discards and outbound errors at the snapshot. These cumulative counters alone cannot explain the historical measurements or establish their state during those runs. Link rate is not application throughput. Wi-Fi was active; explicitly confirm interface and source address for each future test.

## Existing proxy and firewall

`netsh interface portproxy show all` returned one IPv4-to-IPv4 mapping: listen `169.254.77.253:8765`, connect `172.25.126.92:8765`. The listener address matches current Ethernet. Ubuntu was stopped, so the target is configured historical state, not a verified current guest address. A TCP listen query for 8765 returned no listener at this snapshot; configuration does not prove a working connection. A port proxy creates separate TCP connections, and its target may become stale if a guest address changes.

Enabled Windows project rules:

| Name | Direction/action | Profile | Local | Remote |
| --- | --- | --- | --- | --- |
| Inference Lab - TCP 8765 from PC | Inbound allow TCP | Public | 169.254.77.253, port 8765 | 169.254.136.77 |
| Inference Lab - Ping from PC | Inbound allow ICMPv4 echo | Public | Any | 169.254.136.77 |

Domain, Private and Public firewall profiles reported enabled; their queried default action fields were `NotConfigured`, which does not establish effective defaults. The WSL Hyper-V VM settings returned `NotConfigured` for enabled state, default inbound/outbound actions, loopback and host-policy merge. Enabled WSL-specific Hyper-V rules observed allowed selected ICMPv4/ICMPv6 and mDNS traffic. The two project Windows rules also appeared in the Hyper-V rule listing with creator scope `Any`. Effective policy and a secure RPC isolation boundary remain unverified; an address-scoped firewall rule is not application authentication.

## WSL and Docker

- WSL 3.0.5.0; reported kernel 6.18.58.1-1; default WSL version 2.
- `Ubuntu-24.04` and `docker-desktop` were both **stopped**. The latter was the default distribution. No matching WSL, vmmem, or Docker process appeared in the process query.
- No `%USERPROFILE%\.wslconfig` file existed. The Docker CLI could not connect to the Docker Desktop Linux engine pipe, so configured containers and workloads could not be enumerated. The failure does not prove that no containers are configured.
- Ubuntu was not started. Its live IP/routes/kernel/networking mode, NVIDIA visibility, iperf3, Python, compiler, CMake, Git and CUDA tools are unverified. The host virtual adapter and absent `.wslconfig` do not independently prove effective guest networking mode.

## Project and repository state

The original local document folder above was not a Git repository, had no `.git` directory beneath it, and was preserved. The shared repository was subsequently cloned separately at `C:\Users\Geniu\OneDrive\Desktop\MS\Inference-Lab-Shared`. The branch for this handoff starts from fetched `origin/main` commit `ebcb2b9a0f4d28ccc28aaf62d9433c4907ca535d`. Other unrelated directories and the stopped Ubuntu filesystem were not exhaustively searched for repositories or uncommitted work.

## Commands used

Read-only inspection used `Get-Content -Raw` for the project documents; `Get-Date`, `Get-TimeZone`, `whoami`, `whoami /groups`; `Get-CimInstance` for Win32_OperatingSystem, Win32_ComputerSystem, Win32_Processor and Win32_VideoController; `Get-NetAdapter -IncludeHidden`, `Get-NetIPAddress -AddressFamily IPv4`, `Get-NetRoute -AddressFamily IPv4`, `Get-NetConnectionProfile`, `Get-NetAdapterStatistics`; `netsh interface portproxy show all`; `Get-NetFirewallRule` with `Get-NetFirewallPortFilter` and `Get-NetFirewallAddressFilter`, `Get-NetFirewallProfile`, `Get-NetFirewallHyperVVMSetting`, `Get-NetFirewallHyperVRule`, and `Get-NetTCPConnection -State Listen -LocalPort 8765`; `wsl --version`, `wsl --status`, `wsl --list --verbose`, `Get-Process -Name 'wsl*,vmmem*,docker*'`, and `docker ps`; `nvidia-smi --query-gpu=name,memory.total,memory.used,driver_version,utilization.gpu --format=csv,noheader,nounits`; `git status --short --branch`, `git rev-parse --show-toplevel`, `Get-ChildItem`, and `rg --files`. Firewall output was filtered to project-relevant rules and WSL Hyper-V entries. A broader filename search for the original HLD was interrupted before completion.

## Open items and next action

Coordinate with the PC agent and user before starting Ubuntu for a read-only guest inventory; check active workloads again first. Confirm actual guest IP and proxy target, guest networking mode, tools and GPU visibility. Establish the actual secure isolation boundary before llama.cpp RPC. Preserve the proxy baseline and agree on endpoints, commands and timing before any network tests. Historical throughput was 488, 451 and 507 Mbps PC-to-laptop and 845 Mbps once in the reverse direction; its cause is unknown and no new measurements were made.
