# RPC isolation assessment for the distributed baseline

Status: historical assessment. The user requires Wi-Fi and future third-device access, so the proposed offline-only design below is not the long-term direction. See `docs/architecture/RPC_Network_Segmentation_Proposal.md` for the current candidate and its security gate. No RPC server has been started as part of this document. Recheck dynamic facts.

## Why this gate exists

The exact candidate llama.cpp revision `5595b906da7fe0e9b60bdfa70ad657db6ca9e230` describes the RPC backend as fragile and insecure and warns against use on open networks or sensitive environments. A reachable RPC server exposes remote computation resources; do not assume authentication, encryption, or protection from hostile RPC requests. A firewall IP allow rule filters reachability and is not an identity or integrity guarantee.

The candidate server source defaults to `127.0.0.1:50052`. Loopback limits network exposure but does not accept a remote laptop/PC connection as a direct listener. Explicitly binding the laptop Ethernet address changes the reachable interface. Verify actual bind and exposure rather than relying on configuration alone. Port 50052 is a candidate, not an instruction to start a server or create rules.

## Current evidence

- Both machines used WSL mirrored networking with a direct Ethernet cable; both Windows and Ubuntu showed Wi-Fi and Ethernet addresses at their recent checks. PC IPv4 forwarding was disabled on Ethernet and Wi-Fi at inspection. Windows SharedAccess service was running; that alone neither proves Internet Connection Sharing is enabled nor proves it is disabled. Bridging, sharing, forwarding, VPN and other paths on both hosts require inspection.
- Windows and WSL Hyper-V firewalls were enabled with inbound default block at recent checks. Existing scoped 18765 test rules and 8765 historical proxies are separate from any future RPC rule. Default policy does not establish effective policy for a specific port, and local or merged rules can change it.
- The laptop reports an existing `iperf3` listener on port 5201 owned by another user; do not stop or change it. Its outside reachability was not established. Recheck all listener owners and paths without disrupting unrelated workloads.
- PC and laptop greedy local reference outputs match as text for the same model digest and prompt. They are useful execution/reference evidence, not proof of identical logits, numerical correctness or distributed execution. The small model made factual errors.

## Proposed boundary to evaluate with the user

The strongest simple candidate for this experiment is a temporary trusted two-host environment over the dedicated Ethernet cable, with Wi-Fi and any other network paths disconnected on both hosts during RPC, no bridging or sharing that reconnects the segment to another network, both machines and local accounts trusted, and no sensitive data or workloads exposed. Establish that these assumptions are true; local untrusted processes or compromised hosts remain threats even on an isolated cable. Agree on exact controls and acceptable residual risks with the user. Disconnecting Wi-Fi may interrupt internet, GitHub, this chat, and other workloads; coordinate timing and reconnection. This is a proposal, not a claim of achieved isolation.

If Wi-Fi must stay active, a specific Ethernet-address bind, effective interface/address/port-scoped Windows and Hyper-V firewall policies, default-deny posture and verified routing reduce exposure but do not authenticate peers or alone establish that the upstream warning has been addressed. If the trust boundary cannot be defended, do not start RPC. Review alternatives and scope/security changes with the user.

## Before any change

1. Both agents record current WSL/Docker workloads, processes and network use. A Wi-Fi interruption can affect the user's current chat and other applications. No shutdown or Wi-Fi change without discussing impact. Before any WSL restart, recheck distributions and Docker workloads and explain what would stop.
2. Record current interface addresses/routes, firewall profile and effective rules, port-proxy rules, WSL config and exact existing state; preserve rollback. Inspect other active adapters, bridges, forwarding, sharing and VPNs. Treat inaccessible or inconclusive checks as unknown rather than evidence of isolation.
3. Check candidate port availability on both Windows and WSL. Check existing broader inbound allows, block/allow precedence, network profiles, local policy merge and Hyper-V policy on both machines. Recheck scope immediately before use. Do not globally disable firewall or modify old proxy rules.
4. Define which users/processes can reach the service, who controls each host and cable, what non-sensitive data will be used, exact server binding and device, test duration, and how to stop and revert. Explain residual risks and ask the user to decide any material security/scope change.

## Validate without RPC

After agreeing on the boundary, use a short-lived harmless test listener on a separate, specifically chosen unused port with least privilege. Verify actual bind address, route, accepted peer, payload and connectivity between the intended hosts. Where safe and feasible, attempt a negative connection from a non-allowed interface/source or show it is physically disconnected. A failed probe is supporting evidence, not proof that every path is blocked. Check Windows and Hyper-V policies and other paths on both hosts; record which checks were possible.

## Before starting the baseline

Only after the boundary is established and documented: verify current revision, model digest, CUDA+RPC builds, source/destination and exact approved scope. The laptop agent starts the upstream server only for the coordinated run, bound narrowly to the intended Ethernet address and using an agreed unused RPC port. Recheck actual listeners and effective access, capture only non-sensitive telemetry, then stop the server promptly. No blanket firewall disable, wildcard bind, or assumption that firewall alone authenticates.

## After the run

Confirm the listener stopped, document exact rules and changes, and remove or restore only the explicitly identified temporary configuration when no longer required. Restore Wi-Fi and other affected state only as agreed. Recheck WSL/Docker workloads before any shutdown. Record run evidence, residual risk and unresolved checks in a separate laptop handoff and PC-integrated STATUS.
