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
