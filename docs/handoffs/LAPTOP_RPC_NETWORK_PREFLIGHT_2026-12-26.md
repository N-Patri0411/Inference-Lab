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

## Active rules verified and diagnostic test prepared — 2026-12-26 02:16 EST

User confirmed PC Ethernet `169.254.136.77` and ran the firewall script. Independent ActiveStore check found both `InferenceLab-RPC-50052-PC-20261226` and `InferenceLab-RPC-50052-PC-20261226-WSL` enabled, inbound allow, Public, TCP 50052, local 169.254.77.253 and remote 169.254.136.77; Hyper-V rule scoped to WSL creator GUID. Laptop Ethernet and mirrored Ubuntu `169.254.77.253/16`; Wi-Fi `192.168.1.68/24`; route to PC Ethernet uses mirrored Ethernet. No guest/Windows TCP socket on 50052 at snapshot. Old 8765 port proxy unchanged. No RPC worker started. Linux process `iperf3` service on `*:5201` remains untouched.

Prepared syntax-checked `tools/experiments/rpc-preflight-listener.py`, not started. It binds two explicit laptop addresses, 169.254.77.253 and 192.168.1.68, on port 50052 for at most 180 seconds, accepts no model/RPC data, logs timestamp, destination and peer, and exits immediately without reading data on any Wi-Fi or unexpected-source acceptance. On Ethernet from exact PC source it accepts only `rpc-preflight-ethernet`, returns `rpc-preflight-ack` and exits. Wi-Fi bind is deliberately needed to distinguish binding behavior from firewall handling; a broader existing rule could make it reachable to other local clients during this short window. Stop if an unexpected peer connects. The script is not a proof of RPC security.

Coordinate before running; recheck addresses and listener state. Start laptop listener, capture output to a uniquely named durable local file, confirm both READY lines. PC first confirms its current Wi-Fi address and route to 192.168.1.68, then explicitly binds a client to that Wi-Fi source and attempts laptop Wi-Fi TCP 50052 with a short timeout. Report whether connect succeeds, is refused, or times out, and the actual local/peer tuple. If it succeeds, listener logs `UNEXPECTED_ACCEPT` and exits: stop and review broader policies; do not attempt RPC. A timeout/refusal from one source does not prove firewall cause or block all Wi-Fi clients. If no Wi-Fi connection is accepted, coordinate promptly: PC explicitly binds source 169.254.136.77, connects to laptop 169.254.77.253:50052, sends ASCII `rpc-preflight-ethernet`, reads and reports exact `rpc-preflight-ack`, socket tuples and timestamps. Server exits on the valid positive connection. If timer expires or listener exits, recheck and restart with a new log before retrying; do not infer a block from listener absence. No tests performed in this step.

The selected direct baseline and trusting host/local processes do not resolve the upstream critical advisory's applicability. Review remains a separate pre-RPC blocker. No RPC server is started by this diagnostic script.

## Harmless listener results — 2026-12-26 02:20–02:22 EST

Diagnostic listener bound both explicit addresses at 02:20:25 EST: Ethernet `169.254.77.253:50052` and Wi-Fi `192.168.1.68:50052`. The complete listener output is preserved in `observations/rpc-firewall-preflight-listener-20261226.txt` and locally in `results/raw/rpc-firewall-preflight-20261226/listener-0220.txt`. At 02:22:24 it accepted Ethernet local `169.254.77.253:50052` from peer `169.254.136.77:41742`, received `b'rpc-preflight-ethernet'`, and reported `ACK_SENT; STOPPING`; process exit 0. This verifies the laptop received the expected harmless Ethernet message and the server's sendall returned successfully. Confirmation that the PC received the acknowledgement must come from PC client output.

No Wi-Fi or unexpected peer acceptance appeared in the listener log while both sockets were active. The user reports the PC ran the Wi-Fi check, but its exact source, route, time, command, and client result were not yet available locally. Therefore this output alone does not prove the PC attempted Wi-Fi, establish the reason for any failure, or prove all Wi-Fi clients are blocked. Obtain PC evidence and compare its timing with 02:20:25–02:22:24 EST; a timeout cannot by itself distinguish firewall, routing or other network behavior. Both diagnostic listeners closed; no RPC worker was started. The existing scoped 50052 rules and all prior rules remain in place. Upstream advisory applicability remains an unresolved item for PC review.

## CUDA RPC worker ready — 2026-12-26 02:28 EST

After user authorized the direct Ethernet baseline under trusted-host assumptions, rechecked laptop Windows and mirrored Ubuntu address `169.254.77.253/16`, route to PC `169.254.136.77`, guest and Windows port 50052 availability, and both named Windows/Hyper-V scoped 50052 rules enabled. Started as non-root Ubuntu user `genius`:

```bash
/home/genius/inference-lab-deps/llama-feasibility/build-cuda-clean/bin/ggml-rpc-server --host 169.254.77.253 --port 50052 --device CUDA0
```

Server reports RPC v12.0.0, TCP, `CUDA0: NVIDIA GeForce GTX 1650 Ti (4095 MiB, 3290 MiB free)` at startup. `ss -ltnp` confirmed `169.254.77.253:50052`, PID 11289; it is not wildcard bound. Raw output is saved locally at `results/raw/rpc-baseline-laptop-20261226/server.log`. Running for PC coordinated test; stop after the run. Device detection is not proof of remote computation. The server emitted upstream's warning that this experimental RPC is insecure; the previously noted critical advisory's applicability remains unverified. No firewall or proxy settings were changed.

Workflow: fetched and switched to persistent `laptop/handoff` and fast-forwarded it to latest main `188e10d`; no uncommitted work was present or overwritten. Future laptop handoffs use this branch; PC integrates into main.
