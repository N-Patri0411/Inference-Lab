# Laptop mirrored WSL networking — 2026-12-25

Snapshot approximately 01:30 EST (UTC-05:00); based on fetched `main` commit `925cd21` and PC status, with proxy throughput cause deferred. No connectivity server, network test, RPC, firewall or proxy changes were made.

## Workload and configuration before change

At initial inspection and immediately before shutdown, `wsl --list --verbose` showed Ubuntu-24.04 and docker-desktop stopped; no WSL/vmmem/Docker processes appeared in the corresponding process query. `docker ps` could not connect to the Docker Desktop Linux engine pipe, so configured stopped containers could not be enumerated. No active WSL distributions were reported; no unrelated WSL work was knowingly interrupted. A WSL shutdown stops all running distributions and processes, including Docker Desktop's Linux engine and containers, if running. Recheck immediately before any future shutdown.

`%USERPROFILE%\.wslconfig` did not exist; checked again immediately before creation. Created a new UTF-8 without BOM file with CRLF line endings:

```ini
[wsl2]
networkingMode=mirrored
```

SHA-256 immediately after creation: `F0257C640F72D3300E8802F7878CEFA85374D2CBBDE465F8D32ECF7294BD9311`. No previous settings existed to merge. After rechecking workload state, ran `wsl --shutdown` and started Ubuntu for inspection. Ubuntu was running at the subsequent check; docker-desktop remained stopped.

## Current interfaces and route

Ubuntu kernel `6.18.58.1-microsoft-standard-WSL2`; `ip -4 -br addr` showed `eth0 169.254.77.253/16`, `eth1 192.168.1.68/24`, and loopback `127.0.0.1/8`, `10.255.255.254/32`. Windows Ethernet and Wi-Fi addresses matched eth0/eth1 respectively. Ubuntu IPv4 routes included `169.254.0.0/16 dev eth0` metric 281, `192.168.1.0/24 dev eth1` metric 286, and default via `192.168.1.1 dev eth1` metric 30. `ip -4 route get 169.254.136.77` selected `dev eth0 src 169.254.77.253`. These interfaces and routes are consistent with mirrored mode, but they do not prove peer connectivity or bypass of a particular firewall path.

Existing Windows IPv4 port proxy remains `169.254.77.253:8765` → `172.25.126.92:8765`. The target is the previous NAT guest address and is not the current Ubuntu eth0; preserve the rule as a baseline, do not use TCP 8765 to validate mirrored mode, and revalidate it after any rollback. IP Helper remains running.

## Firewall and proposed test port

Windows Ethernet and Wi-Fi both Public. `Get-NetFirewallProfile -PolicyStore ActiveStore` reported Domain, Private and Public profiles enabled, inbound default Block, outbound default Allow, inbound and local rules allowed. `Get-NetFirewallHyperVVMSetting -PolicyStore ActiveStore` for WSL reported enabled, inbound Block, outbound Allow, loopback enabled, host policy merge enabled. Hyper-V active profiles also showed enabled, inbound Block and outbound Allow. Active WSL-specific default ICMP/mDNS allows and default policy rules were listed. These are policy observations; they do not by themselves establish the effective outcome for a specific connection or a secure RPC isolation boundary.

Existing enabled project Windows rules remain: Public TCP 8765 inbound, local `169.254.77.253`, remote `169.254.136.77`; and Public ICMPv4 echo inbound from `169.254.136.77`. Host policy merge is enabled, but effective processing of the intended mirrored path and any other applicable rules must be verified; do not assume this port-8765 rule permits a different port.

Proposed TCP **18765** as a candidate distinct from 8765. Windows `Get-NetTCPConnection -LocalPort 18765` and guest `ss -ltn 'sport = :18765'` showed no socket/listener at inspection. Availability can change and the PC has not yet checked this port. No service was started; no firewall rule was added. Coordinate exact endpoint, binding, peer/source, firewall scope, test command and timing with PC before any test or rule change.

## Rollback

The exact prior state was an absent user-profile `.wslconfig`. Before rollback, inspect all WSL/Docker workloads and determine whether shutdown would interrupt work. Inspect the current file and compare it to the recorded content/hash. If unchanged and no unrelated work will be interrupted, remove only the newly created `%USERPROFILE%\.wslconfig`, run `wsl --shutdown`, restart Ubuntu as coordinated, and verify its resulting addresses, routes, firewall state and existing port-proxy target before using the proxy baseline. If the file was edited since this change, preserve later edits and remove only this recorded setting after checking its context; do not delete unrelated configuration. WSL address assignment may change; historical proxy destination is not guaranteed valid after rollback.

## Commands

`git fetch origin main`, `git pull --ff-only origin main`, `git show origin/main:STATUS.md`; `wsl --list --verbose`, `Get-Process -Name 'wsl*,vmmem*,docker*'`, `docker ps`; profile `.wslconfig` existence/content/hash inspection, creation, then `wsl --shutdown`; `wsl -d Ubuntu-24.04 -- sh -c` with `date -Is`, `ip -4 -br addr`, `ip -4 route`, `ip -4 route get 169.254.136.77`, `ss -ltn` and `uname -r`; `Get-NetIPAddress`, `Get-NetConnectionProfile`, `Get-NetTCPConnection`, `netsh interface portproxy show all`; `Get-NetFirewallProfile -PolicyStore ActiveStore`, `Get-NetFirewallHyperVVMSetting -PolicyStore ActiveStore`, `Get-NetFirewallHyperVProfile -PolicyStore ActiveStore`, `Get-NetFirewallHyperVRule -PolicyStore ActiveStore`, and active project `Get-NetFirewallRule` with port/address filters.

## Next action

PC and laptop agents should agree on a scoped, short harmless TCP test using a non-proxy port (candidate 18765), chosen listener address, peer address, relevant Windows/Hyper-V firewall handling and timing. Record exact source/destination and verify physical path. Do not launch llama.cpp RPC until an actual isolated security boundary is established.
