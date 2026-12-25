# Laptop mirrored test preparation and elevation blocker — 2026-12-25

This follows `LAPTOP_MIRRORED_NETWORKING_2026-12-25.md`. User authorized narrowly scoped firewall configuration for mirrored connectivity. No network test or test server has been started; the exact firewall rules described below have not yet been installed.

## Verified state

At 01:32 EST laptop Windows Ethernet was `169.254.77.253/16`, proxy remained `169.254.77.253:8765` → old NAT `172.25.126.92:8765`, and the active WSL Hyper-V setting remained enabled, default inbound Block/outbound Allow, host policy merge enabled. Ubuntu was started for the recheck after it had stopped. It showed Ethernet `169.254.77.253/16` on **eth1**, Wi-Fi `192.168.1.68/24` on eth0; prior startup had numbered these interfaces oppositely. `ip -4 route get 169.254.136.77` selected eth1, source 169.254.77.253. Discover by address/route rather than relying on eth0 numbering. Port 18765 had no Windows TCP sockets or guest listener at the check. PC Ethernet 169.254.136.77 is its last reported address; reverify it before test or applying scopes.

The local agent's medium-integrity Windows session attempted to add a Public-profile inbound TCP allow rule scoped to local `169.254.77.253:18765` and remote `169.254.136.77`; `New-NetFirewallRule` returned `Access is denied`. No matching Windows or Hyper-V named rules were created by the attempt. This is an OS privilege failure, not an automatic approval review rejection. Existing firewall, port proxy and IP Helper were not changed.

## Prepared administrator step

`tools/experiments/configure-laptop-mirrored-test-firewall.ps1` was prepared and syntax checked, but **not executed successfully as administrator**. It checks elevation, laptop Ethernet address and rule-name collisions, then creates two inbound Public-profile TCP exceptions: a Windows rule and WSL-creator Hyper-V rule, both scoped to local `169.254.77.253:18765` and remote `169.254.136.77`. It prints the resulting scopes. This is a test-service exception, not authentication or an authorization to expose llama.cpp RPC. If the Windows rule succeeds but the Hyper-V rule fails, the script reports the partial change and leaves the Windows rule for inspection.

After PC confirms its current Ethernet address, run in **elevated PowerShell** from the repository checkout:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\experiments\configure-laptop-mirrored-test-firewall.ps1
```

For rollback, after recording the actual results, use elevated PowerShell to remove only these exact named test rules (if present):

```powershell
Remove-NetFirewallRule -Name 'InferenceLab-Mirrored-Test-18765-PC-20261225'
Remove-NetFirewallHyperVRule -Name 'InferenceLab-Mirrored-Test-18765-PC-20261225-WSL'
```

Do not remove unrelated rules or change port proxy 8765. If addresses change, stop and reassess before applying the script; do not widen scopes as a shortcut.

## Coordinated path validation after rule verification

1. PC agent verifies both mirrored addresses and its route to `169.254.77.253`; laptop rechecks its route to `169.254.136.77`, both port states, rule scopes and effective policy. Agree on timing. The listener must bind **only** `169.254.77.253:18765`, not 0.0.0.0 or the Wi-Fi address.
2. Use a single-use, time-limited harmless TCP exchange from PC Ubuntu to laptop Ubuntu; record UTC-offset timestamps, exact commands, both socket endpoints, transferred non-sensitive test bytes, and exit status. Avoid port 8765: its old Windows port-proxy rule can shadow or misidentify the path. The client source should be `169.254.136.77`; verify the accepted peer, guest `ss`, and Windows Ethernet counters before/after. A route alone is not proof that firewall traversal works.
3. Confirm both ends observed the same payload and the expected endpoints; preserve evidence and remove the temporary test rules after the coordinated test if no longer needed. If connection fails, capture error and both firewall layers before making further changes. Once PC→laptop works, separately coordinate reverse initiation and the appropriate scoped rule on the receiving PC; do not assume the laptop inbound rule allows that direction.

This is not inference and does not establish secure isolation for llama.cpp RPC. Actual intermediate model-data transport and unmodified llama.cpp baseline remain later gates.

## Elevated firewall application verified — 2026-12-25 01:35 EST

The user ran the prepared script in elevated PowerShell. Laptop agent independently queried ActiveStore and verified both named rules enabled, inbound allow, Public profile, TCP local port 18765, local address 169.254.77.253 and remote address 169.254.136.77; the Hyper-V rule is scoped to the WSL creator `{40E0AC32-46A5-438A-A0B2-2B479E8F2E90}`. The previously documented two named removal commands are the rollback. Existing 8765 proxy remains unchanged. Laptop Ethernet address remains 169.254.77.253/16, guest eth1 currently mirrors it, and route to PC 169.254.136.77 selects eth1 with source 169.254.77.253. Port 18765 showed no Windows TCP socket or Ubuntu listener at inspection. No server or connection was started; effective end-to-end reachability is not yet demonstrated. PC agent should reverify its source address and coordinate the harmless one-use exchange and timing before initiating.

## Mirrored PC-to-laptop exchange — 2026-12-25 around 01:40 EST

Laptop one-use Python listener, explicitly bound `169.254.77.253:18765`, produced the following full captured output (also preserved locally at `results/raw/mirrored-connectivity-pc-to-laptop-20261225/listener-output.txt`):

```text
READY ('169.254.77.253', 18765)
PEER ('169.254.136.77', 38681)
RECEIVED b'mirrored-test-pc'
```

The server process exited 0 after `sendall(b"mirrored-test-ack")`; the PC agent's `main` commit 23ea29c independently records receiving the acknowledgement and matching endpoint. This establishes one successful PC-initiated, application-level request and reply to the expected mirrored Ethernet address on non-proxy port 18765. It does not establish reverse initiation, performance, physical-packet proof in isolation, or RPC security. The guest socket later showed TIME-WAIT for this flow; one-use listener has exited. Old 8765 proxy unchanged and was not used.

At 01:41 EST laptop Ubuntu still had 169.254.77.253/16 on eth1, and route to PC 169.254.136.77 selected eth1/source 169.254.77.253. Laptop Ethernet current counters received 3651710572 bytes, sent 3895239844 bytes and all four error/discard counters zero; there is no immediately-before laptop snapshot for this tiny exchange, so do not attribute these totals to it. Laptop is ready as client once PC confirms a narrowly bound listener, scoped firewall, actual address and timing. Reverse initiation requires its own receiving-side policy on PC; no reverse client or probe has been started.

## Mirrored iperf in both directions — 2026-12-25

PC→laptop: laptop Ubuntu one-use server `iperf3 -s -1 -B 169.254.77.253 -p 18765` reported receiver 3.29 GBytes at 941 Mbit/s over 30.03 s. Control peer was 169.254.136.77:38907 and data peer 169.254.136.77:38921; server bound 169.254.77.253:18765. Full server output: `observations/mirrored-pc-to-laptop-iperf-server-20261225.txt`. The listener time and full output were captured but exact test-start wall time was not recorded on laptop; consult PC client. Server exited successfully.

Laptop→PC: user confirmed PC listener up; laptop Ubuntu ran `iperf3 -c 169.254.136.77 -p 18765 -t 30 --connect-timeout 5000`, starting approximately 01:48:38 EST (UTC-05:00). Client data endpoint 169.254.77.253:40981 → 169.254.136.77:18765; route via mirrored Ethernet. Sender 3.27 GBytes, 938 Mbit/s over 30.00 s, zero retransmissions. Client-reported receiver 3.27 GBytes, 1.02 Gbit/s over 27.54 s; differing intervals make rates unsuitable for direct comparison, and PC server output should be inspected independently. Full laptop client output: `observations/mirrored-laptop-to-pc-iperf-client-20261225.txt`. Both output files are also retained locally under `results/raw/`.

These are one run per direction, not controlled repeated comparisons. Rates are near the 1 Gbps Ethernet link rate in these observations; they do not establish a cause for earlier proxy asymmetry or inference performance. At 01:49 EST Windows Ethernet counters showed zero cumulative receive/send errors and discards; no immediately-before snapshots for these particular tests, so no defensible delta. Existing 8765 proxies were not used. User authorized the two runs; no network/firewall configuration changed here. The PC receiving-side firewall/listener details should be confirmed by PC agent.
