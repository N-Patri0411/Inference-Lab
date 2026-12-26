# Proposed inference lab trust boundaries

Status: design proposal for review. No tunnel, user account, key, firewall change, network service, or RPC listener has been configured by this document. The user requires Wi-Fi and a third-client serving path as a long-term goal. Do not make disconnecting Wi-Fi a prerequisite for the lab as a whole.

## Goal and threat model

Separate the future client-facing inference service from the experimental llama.cpp RPC control plane. Permit the RPC backend to be accessed only through a deliberately authorized path between trusted PC and laptop components, while retaining ordinary Wi-Fi access. Distinguish authenticated user/service identity from strict process isolation: a credential, firewall rule, loopback listener, or SSH tunnel does not alone prove that only one local process can reach RPC. Account for other local users, Windows-to-WSL localhost forwarding, IPv4 and IPv6, shared credentials, compromised peers and the experimental RPC backend's privileges.

The exact upstream revision warns the RPC backend is fragile/insecure on open or sensitive networks. Its security policy cautions against RPC and server functionality on untrusted networks/environments. An upstream security advisory describes unauthenticated remote code execution in affected RPC versions and lists no patched version in that advisory; applicability to our provisional commit has not been determined. Review the exact version and current vendor guidance before implementation. Never conclude that a tunnel patches the RPC service. Use least privilege, non-sensitive inputs, documented residual risk and user review. Direct public or untrusted-client deployment is outside the current evidence and requires a separate design/security decision.

## Proposed separation

```text
Trusted third device                PC host / WSL                 Laptop host / WSL
client request -> authenticated -> inference frontend             RPC server
                  frontend         + coordinator --- SSH tunnel --> loopback only
                  on Wi-Fi          |     Ethernet             |
                                    |                          restricted worker
                              no public RPC             no Ethernet RPC listener
```

The frontend and its client-facing interface are a distinct future work package. Its authentication, transport protection, bind address, trusted client identity, logging, access policy, rate limits, input/model handling, patching and isolation need an explicit review. Do not expose llama-server or other service on untrusted networks merely because it has an API wrapper. Upstream guidance applies to untrusted inputs and server functionality. Initially consider only a trusted test client on the user's LAN after a separate review; internet exposure is not authorized.

## Candidate authenticated inter-host transport

Run the laptop RPC service on its own loopback interface and the PC's RPC client against a local loopback tunnel endpoint. An SSH server on the laptop accepts a narrowly scoped, key-authenticated connection from the PC over the dedicated Ethernet addresses. SSH forwards the PC-local connection through the encrypted/authenticated channel to the laptop-local RPC listener. No raw RPC port is intentionally exposed on Ethernet or Wi-Fi. Confirm that both source and destination routing, bind addresses and actual listener sockets match that intent.

SSH's `ListenAddress`, forwarding restrictions such as `PermitOpen`, and key-level restrictions are possible controls. A dedicated service identity and key should be limited to the required forwarding target; disable interactive shell/command execution and unrelated forwarding where compatible, and verify effective behavior with positive and negative tests. Use a verified/pinned host key and secure local key permissions. A firewall on both Windows and Hyper-V should restrict the SSH listener by interface, source address, destination and port where supported; verify effective policy including broad existing allows and block precedence. The single SSH port is an additional listening service and a security-sensitive change, not free isolation. Exact SSH implementation, WSL service support, account configuration, host-key provisioning and firewall commands remain unselected pending inventory and user review.

Important residual risks: a loopback RPC port can be reachable by other processes on the same host, including possible Windows/WSL localhost forwarding. A local tunnel endpoint may be reachable by other local processes. Host firewall scoping and an SSH identity do not prove per-process authorization; a compromised PC or stolen key can access the worker. A shell-capable account could create alternate forwarding paths. Stronger isolation may require separate restricted users, process/service sandboxing and/or separate network namespaces with explicit egress, verified CUDA/WSL compatibility and host-to-guest accessibility tests. Do not promise a process-only guarantee until tested. Treat both machines and their privileged operators as part of the trust boundary.

This approach keeps application binaries unmodified but changes the network path relative to the previously measured direct mirrored iperf link. Encryption, tunnel multiplexing, extra copying and CPU work can affect throughput, latency and what probes observe. The unmodified llama.cpp baseline should document the tunnel; compare any custom transport under the same boundary and conditions, and measure tunnel overhead separately where feasible. Record inner RPC endpoints and outer SSH/Ethernet connections separately.

## Alternative options

- Ethernet-specific bind plus scoped firewall, without application authentication: smaller setup but cannot distinguish a trusted process from another allowed host/process and is not sufficient on its own to claim a secure RPC boundary.
- Mutual-TLS sidecars: service-to-service authentication and encryption are possible, with certificate lifecycle and process/loopback exposure to design. Equivalent residual risks and overhead apply.
- A dedicated trusted isolated network or VMs plus an authenticated gateway: a stronger containment direction if compatible with GPU access and the user's environment; assess security, resource costs and configuration impact before adopting.

## Evaluation and gates

1. Inventory both machines read-only: SSH client/server availability and existing configuration, WSL mode, IPv4/IPv6 addresses/routes, listener ownership, SSH host identity provisioning, Windows and Hyper-V firewall policy, network bridges/sharing/VPNs, local users, GPU access, and service/sandbox capability. Do not overwrite existing SSH configuration or generate/replace credentials without understanding it.
2. Produce a concrete reviewable design with accounts, permitted peers and ports, authentication, host-key verification, listener bindings, least-privilege service identities, planned firewall scope, lifecycle, logging, rollback and exact costs/interruptions. Explain it to the user before material security changes. Verify official documentation for the installed versions and that the design actually enforces its claimed restrictions.
3. Use a harmless loopback test service first. Verify legitimate forwarding works and record endpoints. Attempt authorized negative tests for direct access to the worker's Ethernet and Wi-Fi addresses, access from a non-authorized third client, other forwarding destinations and unwanted interactive access. Test local Windows/WSL access to loopback and the tunnel endpoint. An unreachable route or one failed probe alone is not proof of complete isolation.
4. Assess whether the resulting environment is sufficiently isolated and trusted in light of the upstream warning and the user's risk tolerance. If not, stop RPC use and present alternatives. Do not treat consent, SSH or scoped IP filtering as proof of isolation.
5. Only then coordinate the unmodified distributed baseline with explicit model hash, matching source/build, narrow bound RPC service, non-sensitive workload, both-node computation evidence and output/tensor reference. Capture and stop services, inspect listeners and restore only agreed temporary settings. Future frontend access requires its own review.

Owners: PC lead designs and integrates security and baseline. Laptop agent inventories the worker's SSH/service state and reports on CUDA, existing access and firewall; it must not create keys, install services, open ports or start RPC before coordinated review. Both agents explain start and end of each significant stage and allow user participation. Git is a handoff, not live cross-chat communication.

Sources: https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/tools/rpc/README.md ; https://github.com/ggml-org/llama.cpp/security/policy ; https://github.com/ggml-org/llama.cpp/security/advisories/GHSA-j8rj-fmpv-wcxw ; https://man.openbsd.org/sshd_config ; https://learn.microsoft.com/en-us/windows/wsl/networking
