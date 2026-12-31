# Host preparation and qualification

Proposed implementation for [R01–R04, R07, R12 and D01–D05](../requirements/Cluster_Requirements.md). The owner's latest direction brings three operating systems into design and development together. Ship a tested support table with each release. Today's application evidence covers the original two Linux guests on mirrored Windows hosts. The refactored two-host launch still needs acceptance.

## One host contract, three packages

Build inventory and validation fixtures for all three targets from the start. Implement the Windows entry point in PowerShell first. Keep the same versioned data contract for Linux and macOS. Each platform adapter implements inspect, plan, prepare, verify, launch, observe and stop. A client installation needs only the HTTPS CLI and a private profile.

| Target | Initial package and native operations | Tests that require hardware |
|---|---|---|
| Native Windows x64 | Per-user ZIP with signed PowerShell entry point. Resolve binaries by absolute path under LocalAppData. Use Get-NetIPAddress, Find-NetRoute, Get-NetTCPConnection, NVIDIA APIs and explicit process handles. Launch Windows .exe files with their own DLL search path and a Job Object for child cleanup. | MSVC runtime and CUDA DLL resolution, supported GPU architecture, RPC build and socket behavior, bind and cleanup after closing a terminal. |
| Linux x86-64 | Versioned tar archive for an explicit glibc baseline, initially Ubuntu 24.04. Standard user directories, ip -j route get, ss, /proc, CUDA runtime, process groups. Resolve private shared libraries relative to the selected release. | Run identical artifact bytes in each current guest. Later validate a native Linux machine with its own driver and host firewall. |
| macOS arm64 | Per-user signed and notarized bundle with its own dylibs, Metal resources and stable application identity. Use system route and interface APIs, Metal device queries and process groups. | Launch from downloaded package, local network consent, Metal execution, unified memory pressure, sleep and wake, RPC compatibility across architectures. |

Run contract tests on all three OS runners, including missing tools, denied permissions, paths with spaces and non-ASCII characters, malformed command output and interrupted startup. CI without a GPU verifies parsing and lifecycle logic only. Record missing GPU qualification as pending. Keep binaries, dynamic libraries and acceleration flags specific to the package. [Upstream build instructions](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/docs/build.md)

### Pure Linux boundary

The Linux archive contains no WSL detection, Windows commands, drive-path conventions, host networking toggles or Windows-specific dependencies. Exercise this in CI by running with a minimal Linux PATH and no host mounts. Require the Linux inventory to report what its own OS exposes. Generic failures such as missing GPU runtime or unreachable peer carry evidence and an action for the operator.

An independent Windows operator checklist or PowerShell helper records guest power state, host driver, Windows routes, WSL version, network mode and effective Windows and Hyper-V policy. Attach this as external evidence to the same run in the controller. A stopped guest yields a pending Linux inventory. Starting it requires an explicit operator action. Before a requested WSL restart inspect running distributions, Docker and other active work, explain interruptions and obtain approval. The Linux package never requests that restart. Keep guest files in a private Linux directory. The [laptop readiness review](../handoffs/LAPTOP_REFACTOR_009.md) found Windows ACL and synchronization exposure on a mounted directory.

Run a single compute agent per physical GPU owner. When switching between Windows and Linux on the same PC, drain and release the device first. Record physical host identity and GPU UUID where available. If aliases cannot be reconciled, require the operator to map them before counting capacity. On Apple silicon report unified memory once and measure pressure during workload replay.

## What can be automated

1. **Inspect as a standard user.** Report schema version, node identity if enrolled, platform, CPU architecture, engine and libraries, device IDs, driver/runtime versions, current free and total bytes, disk budget, network interfaces, selected source and route per peer, observed privileges and missing dependencies. Each observation includes collector, UTC time, units and status such as observed, denied, unsupported or stale. Preserve conflicting readings. Use the lower comparable free-memory figure for planning and reserve runtime headroom. Inspection makes no changes.
2. **Produce a plan.** Distinguish user-local actions from operator actions. Each proposed operation lists affected host, artifact or policy, rationale, bytes, privilege, command or UI path, verification and rollback. Recheck preconditions before applying. An enrollment credential grants no shell privileges.
3. **Stage approved artifacts.** Resolve a trusted release manifest by OS, architecture, accelerator, driver minimum, engine commit, RPC version and transport. Verify signatures against a preconfigured trust root and hashes before execution. Check space for staging, active and rollback versions. Resume partial downloads only against the same immutable object. Handle offline media identically. Reject absolute archive paths and escaping links. Preserve the previous working version on failure.
4. **Activate under a local install lock.** Smoke-test the staged runtime with its exact library paths, enumerate devices and run a local fixture. Write the selected version to an atomically replaced pointer file. Keep running processes pinned to their original directories. Windows may lock loaded binaries. On failed activation restore the prior pointer. An identical rerun transfers zero unchanged bytes. Record transfer volume, elapsed time, manual steps and failure reason.
5. **Prepare the model separately.** Verify shard order, digests, revision, license, context and total bytes on the coordinator. Workers need a compatible compute runtime. Native RPC transfers assigned tensors at load time. Account for any worker-side cache in storage and cleanup plans. Redistribution requires approval for every model and library.

## Permission and automation barriers

| Blocker | Owner action and evidence required to proceed |
|---|---|
| Windows inbound rules | An elevated operator applies a scoped rule where needed. Review interface, profile, protocol, local IP, port and authorized remote IPs, plus conflicting rules. Domain policy can suppress local rules. Ask IT for deployment if local merging is disabled. Check effective policy after every approved change. [Windows Firewall](https://learn.microsoft.com/en-us/windows/security/operating-system-security/network-security/windows-firewall/rules) |
| PowerShell execution policy, app control or antivirus | Provide signed releases and a verifiable publisher. Report blocked execution and the policy owner. Keep system policy intact. A blocked executable cannot participate. |
| Mirrored networking | Windows operator verifies both host and Hyper-V enforcement. A guest route and a successful ping cover only part of the path. Use harmless allowed and denied probes before RPC. [WSL networking](https://learn.microsoft.com/en-us/windows/wsl/networking) |
| GPU provisioning | Administrator installs host drivers and handles required restarts. For the current guests the Windows driver supplies GPU access. Keep guest toolkit installation separate. [CUDA on WSL](https://docs.nvidia.com/cuda/wsl-user-guide/index.html) |
| Linux policy and services | Host administrator handles system packages, device permissions, persistent services and firewall configuration. Ordinary agent uses unprivileged ports. Treat raw capture, eBPF and restricted counters as optional operator-managed diagnostics. [Linux capabilities](https://man7.org/linux/man-pages/man7/capabilities.7.html) |
| macOS distribution and network access | Release owner signs nested code and notarizes the distribution. Operator handles local network consent and firewall prompts. Test the actual launch context because terminal and packaged app identities can differ. [Apple privacy guide](https://developer.apple.com/documentation/technotes/tn3179-understanding-local-network-privacy) · [Notarization](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution) |
| Guest Wi-Fi isolation, VLANs, VPN or multicast suppression | Use an explicit peer endpoint when multicast fails. Verify source, return path and approved traffic in each direction. An unreachable peer needs network-owner intervention. Revalidate after address or interface changes. |
| Insufficient isolation | Keep upstream RPC on a trusted isolated segment. Check allowed Ethernet and denied Wi-Fi paths with a harmless listener. Confirm actual RPC binding after start. Block launch when managed policy, forwarding or another allowed source makes exposure uncertain. [RPC warning](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/tools/rpc/README.md) |

Record pre-existing policy separately from changes made by the operator. Offer rollback scoped to changes explicitly approved for this installation. Preserve existing lab rules. Failed optional telemetry appears as a gap. Failed mandatory isolation or runtime checks block launch.

## Interoperability test plan

N = Windows native, L = Linux native, W = same Linux artifact on a Windows-managed guest, M = macOS. Each cell requires a separate directional test. The first W/W case uses the PC as coordinator. The reverse direction gets its own result.

| Coordinator / worker | N | L | W | M |
|---|---|---|---|---|
| N | Windows pair | Winsock/Linux | Winsock/mirrored | CUDA/Metal |
| L | Linux/Winsock | Linux pair | Linux/mirrored | CUDA/Metal |
| W | Mirrored/Winsock | Mirrored/Linux | Reference pair | Mirrored/Metal |
| M | Metal/Winsock | Metal/Linux | Metal/mirrored | Metal pair |

For each cell, record exact builds and profiles, coordinator/worker route, approved and denied trials, protocol negotiation, device enumeration, allocation, remote layer evidence, transfer hashes, fixture output within predeclared backend tolerances, shutdown and forced loss. Exercise each advertised transport independently. Linux grouped sends need separate Windows scatter/gather and Darwin socket qualification. Publish unsupported cases with the first failing operation. Cross-platform management can succeed even if a compute backend fails this matrix.

Next exercise three distinct physical machines with one worker of each other OS. Rotate coordinator role, test both worker orders, shared-link contention, reverse paths and loss of either worker. Repeat for two Linux machines plus one Mac. Measure which transfers the coordinator relays. Separately test Windows, Linux and Mac clients through the authenticated API. A passed chat-client test qualifies only the client.
