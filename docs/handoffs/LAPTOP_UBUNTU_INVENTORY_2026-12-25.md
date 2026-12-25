# Laptop Ubuntu guest inventory — 2026-12-25

**Snapshot:** 2026-12-25 00:25:56 EST (UTC-05:00). Laptop Ubuntu-24.04 was stopped before inspection and was started for this inventory as requested. After inspection it was running; docker-desktop remained stopped. Docker engine API was unavailable before start, so configured containers could not be enumerated. No bandwidth tests, RPC service, proxy or firewall changes were made.

## Ubuntu observations

| Check | Result |
| --- | --- |
| Kernel | `6.18.58.1-microsoft-standard-WSL2` |
| IPv4 addresses | `eth0`: `172.25.126.92/20`; `lo`: `127.0.0.1/8` and `10.255.255.254/32` |
| IPv4 routes | Default via `172.25.112.1 dev eth0` (onlink); `172.25.112.0/20 dev eth0`, source `172.25.126.92` |
| Route to PC Ethernet `169.254.136.77` | Via `172.25.112.1 dev eth0`, source `172.25.126.92` |
| iperf3 | `iperf 3.16 (cJSON 1.7.15)` |
| WSL NVIDIA visibility | `nvidia-smi` sees NVIDIA GeForce GTX 1650 Ti; 4096 MiB total, 830 MiB used, 26% utilization, driver 610.88 at snapshot |
| Guest TCP 8765 | `ss -tanp` filtered for source or destination port 8765 returned no sockets, including no listener, at snapshot |

GPU visibility is not evidence of GPU computation by llama.cpp. The route lookup describes the selected local route, not successful connectivity. Linux socket process details can be subject to permissions; the socket table itself returned no matching entries.

## Windows proxy, Ethernet and firewall

- Ethernet address rechecked: `169.254.77.253/16`, preferred.
- Existing IPv4 TCP port proxy: `169.254.77.253:8765` → `172.25.126.92:8765`. **The target matches Ubuntu's current eth0 address.** This does not demonstrate a working service or end-to-end connectivity.
- Enabled `Inference Lab - TCP 8765 from PC` rule: inbound allow TCP, Public profile, local address `169.254.77.253`, local port `8765`, remote address `169.254.136.77`.
- Windows `Get-NetTCPConnection -LocalPort 8765` returned no matching entries at inspection. Both Windows and Ubuntu socket results are point-in-time observations; the configured port proxy remains present.

## Commands

Before startup: `wsl --list --verbose`; `Get-Process -Name 'wsl*,vmmem*,docker*'`; `docker ps --format '{{.Names}} {{.Status}}'`; `Get-NetIPAddress -InterfaceAlias Ethernet -AddressFamily IPv4`; `netsh interface portproxy show all`; and `Get-NetFirewallRule -DisplayName 'Inference Lab - TCP 8765 from PC'` with `Get-NetFirewallPortFilter` and `Get-NetFirewallAddressFilter`.

Start and inspection: `wsl -d Ubuntu-24.04 -- sh -c '...'`, containing `date -Is`, `ip -4 -br addr`, `ip -4 route`, `ip -4 route get 169.254.136.77`, `iperf3 --version`, `nvidia-smi --query-gpu=name,memory.total,memory.used,driver_version,utilization.gpu --format=csv,noheader,nounits`, `ss -tanp "( sport = :8765 or dport = :8765 )"`, and `uname -r`. Afterwards: `wsl --list --verbose` and `Get-NetTCPConnection -LocalPort 8765`.

## Next action

The PC agent and user should coordinate the endpoints, commands, timing, and interpretation before a bandwidth test. Recheck dynamic addresses and port availability immediately before testing. Preserve the existing proxy and scoped rule; do not assume this firewall scope establishes a secure isolation boundary for llama.cpp RPC.
