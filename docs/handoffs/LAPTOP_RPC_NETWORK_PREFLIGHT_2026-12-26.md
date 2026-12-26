# Laptop direct RPC network preflight — 2026-12-26

Read `main` at `dc8ab18` and user decision: direct Ethernet baseline, Wi-Fi remains active, both hosts/local processes trusted. No RPC worker has been started. At approximately 02:12 EST (UTC-05:00), laptop Windows Ethernet `169.254.77.253/16` and Wi-Fi `192.168.1.68/24` were preferred, both Public. Mirrored Ubuntu had the same IPv4s on eth0/eth1 and route to PC `169.254.136.77` selected eth0, source `169.254.77.253`. PC address is from PC status; recheck on PC immediately before applying/testing. Interface names can change on restart.

RPC executable `/home/genius/inference-lab-deps/llama-feasibility/build-cuda-clean/bin/ggml-rpc-server`, source revision `5595b906da7fe0e9b60bdfa70ad657db6ca9e230`, binary SHA-256 `96fcc4cf879a3efe2f4ee9448745384d26f55d349b4eee20cb9bc92a6d063c23`. Source inspection shows `-H/--host` bind address (default 127.0.0.1), `-p/--port` (default 50052), `-d/--device` and `-t/--threads`. Choose dedicated TCP 50052, distinct from preserved 8765 proxy; no guest TCP socket or Windows socket on that port at check. Do not start RPC yet.

## Firewall observations

Windows Public profile active on Ethernet/Wi-Fi; ActiveStore profiles enabled with inbound Block, outbound Allow, local rules permitted. WSL Hyper-V ActiveStore enabled with inbound Block/outbound Allow and host-policy merge True; all active Hyper-V profiles show enabled/block inbound/allow outbound. Existing proxy `169.254.77.253:8765` → historical NAT `172.25.126.92:8765` unchanged, so port 8765 must not be used for direct RPC.

Inspected enabled inbound Windows TCP/Any rules relevant to local port 50052 or Any on Public/Any profiles, including program/service and package filters. Broad port/address matches include Windows Store/packaged-app or service/application-restricted rules; `Program=Any` alone does not make an app-package-constrained rule universal. Hyper-V ActiveStore also includes `MPSSVC Constrained Interface Allow Rule` with Any local port/address and remote LocalSubnet/loopback, plus loopback allow; these have special interface/policy conditions not determined from a name or simple filter alone. Existing 18765 rules are separately scoped to PC/laptop Ethernet and are not port 50052 rules. These observations do not establish whether the intended RPC flow is allowed or whether Wi-Fi is blocked. Do not delete broader existing rules; verify actual traffic and avoid claiming the narrower rule overrides any broader applicable allow.

## Prepared rule, not yet applied

The local agent is medium-integrity and cannot create Windows firewall rules. Prepared syntax-checked `tools/experiments/configure-laptop-rpc-firewall.ps1`: creates named Windows and Hyper-V inbound Public TCP 50052 allow rules scoped to local 169.254.77.253 and remote 169.254.136.77, with WSL creator GUID for Hyper-V. It checks elevation, current local Ethernet address and existing names; it reports if one rule is created but the second fails. It is prepared, not applied. The exact local/remote address allow is not RPC authentication and does not exclude trusted local processes. The PC user must reverify source address before applying.

From elevated laptop PowerShell, after reviewing and confirming PC source:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "C:\Users\Geniu\OneDrive\Desktop\MS\Inference-Lab-Shared\tools\experiments\configure-laptop-rpc-firewall.ps1"
```

Afterwards re-query active Windows rule and address/port filters and the matching Hyper-V rule before testing. To remove only the two new rules later, use elevated `Remove-NetFirewallRule -Name 'InferenceLab-RPC-50052-PC-20261226'` and `Remove-NetFirewallHyperVRule -Name 'InferenceLab-RPC-50052-PC-20261226-WSL'`. Existing proxy and firewall rules are preserved.

## Planned harmless positive and Wi-Fi negative checks

Both currently **not performed**. PC agent and user agreed they can coordinate PC Ethernet and PC Wi-Fi attempts. To test firewall treatment rather than merely showing that an Ethernet-only bind cannot accept Wi-Fi, use a very short-lived harmless diagnostic listener explicitly designed to observe and log all connections and bound to the intended test address(es), with no RPC loaded or model data. A wildcard or Wi-Fi-bound temporary listener could be exposed to other local hosts if a broader existing rule applies: limit its lifetime, send only innocuous bytes, monitor/record every accepted peer, and stop immediately on unexpected acceptance. Agree exact bind, timeout, test order and PC source with user/PC agent before launch. Have PC explicitly bind to current Wi-Fi source and target `192.168.1.68:50052` for negative check, then use source 169.254.136.77 to target 169.254.77.253:50052 for positive check. Record both endpoints, time, payload and actual outcome; a timeout alone is not proof of a firewall block, as routing or listener state can also explain failure. Assess Windows/Hyper-V policy and route on both hosts. The future RPC server should bind only the laptop Ethernet address, not wildcard. Tests on one Wi-Fi source cannot prove all possible clients/interfaces are blocked.

Upstream warns RPC is fragile/insecure on open or sensitive networks; direct scoped policy and user trust do not authenticate clients, remediate RPC vulnerabilities, or establish process-level isolation. An upstream critical advisory was noted in PC status but applicability to this revision is not determined. Do not start the RPC worker before the user-directed checks and PC review.
