# Distributed inference cluster — software requirements

> Expansion review update. The [design](../expansion/Design.md), [feature specification](../expansion/Features.md) and [delivery plan](../expansion/Sprints.md) develop the following draft for review. Native Windows, Linux and macOS now enter development together. Windows gets the first PowerShell workflow. The Linux package runs unchanged in the two available guests. An external Windows check owns host policy. The original pair remains the first distributed acceptance target. References below to deferred platform design and planning reflect the earlier proposal. R01–R03 are approved. Remaining requirements await review.

Draft 0.5 · R01–R03 approved by owner · remaining requirements under review · [Current lab evidence](../../STATUS.md) · [Original implementation plan](../plans/Distributed_Inference_Implementation_Plan.md)

## 1. Purpose and decision boundary

A person with several trusted computers should be able to determine which can run a chosen GGUF model, prepare compatible runtimes, and run inference across selected GPUs. They should be able to explain the placement, see what crosses each network link, and repeat the run on another installation.

The initial user is a lab operator who controls each host. The coordinator owns the model, placement and run record. Each worker exposes approved compute resources. A separate client can submit a question to the coordinator. A client needs no model, GPU or worker software.

This draft proposes requirements and acceptance checks. Platform priorities and operational limits await review. The approved requirements will feed a feature specification with traceability to the IDs below, then a sprint plan. Existing lab experiments remain the reference evidence.

## 2. Starting evidence

The two Windows machines ran Ubuntu in WSL 2 with mirrored Ethernet, CUDA and llama.cpp. The RTX 5070 ran transformer blocks 0–35 and the output projection. The GTX 1650 Ti ran blocks 36–47 of Qwen2.5-14B Q5_K_M. The experiment observed 20 KiB in each direction per measured decode step. The grouped TCP sender reduced the observed write count from 30 to 8.

For one fixed prompt, both distributed senders matched the PC-only run on 32 greedy output IDs. Both distributed senders produced identical logits. PC-only logits differed beyond the exploratory tolerance. The receiver hashes matched the sender captures. This establishes a useful regression fixture with a narrow correctness claim. The context sweep reached a 4,096-token prefix. Performance and numerical tolerances for other hardware remain open.

## 3. Proposed operating envelope

- First release scope confirmed by the owner. Two Ubuntu WSL 2 hosts on Windows 11 with NVIDIA CUDA. The PC coordinates and the laptop is the only enrolled worker. A third device must be able to submit a question over the local network. One active model placement at a time. Start with one request at a time. Queue limits and concurrency policy require review.
- A trusted, isolated network for worker traffic. Wi-Fi may stay active for other uses if the worker path passes isolation checks. No public RPC, automatic trust of discovered devices, or unattended changes to host security.
- Layer partitioning with the output placement recorded. A plan may use only the coordinator when it fits and is preferable. Tensor parallelism, expert parallelism, RDMA, live migration, public hosting and untrusted tenants are separate future decisions.
- Unmodified upstream RPC is the comparison baseline. The project TCP path remains selectable where validated. Each run records which path it actually used.

## 4. Platform and topology review

Only W + W in the PC coordinator and laptop worker roles is in the first release. The remaining profiles and pairings are future qualification cases. A profile includes the OS, CPU architecture, accelerator, driver, runtime and network mode. Support applies to a tested combination, including which host coordinates.

| Profile | Proposed status | Constraints to check |
|---|---|---|
| L — native Ubuntu x86-64, NVIDIA CUDA | Future qualification | Distribution and library versions, driver, GPU architecture, firewall and interface binding |
| W — Windows 11, Ubuntu x86-64 on WSL 2, NVIDIA CUDA | First release. Two-host lab evidence exists | Windows GPU driver, WSL version, mirrored networking, Windows and Hyper-V rules, guest route and host metrics |
| M — macOS on Apple silicon, Metal | Feasibility target | ARM64 binaries, unified memory under pressure, Metal operation support, local network permissions and distribution signing |
| N — native Windows x86-64, NVIDIA CUDA | Feasibility target | Windows runtime libraries, Winsock, firewall and packaging. Verify a Windows equivalent for the Linux grouped sender |
| Other | Separate qualification | Intel Macs, Linux ARM64, AMD, Intel GPUs, CPU-only workers and other distributions need their own profiles |

### Pair matrix

Every unordered pair appears below. For unlike profiles, test both coordinator directions before claiming both. For the initial W + W pair, qualify the existing roles first. Reverse roles require separate validation. A local-only run is a prerequisite for each candidate host.

| Pair | Proposed disposition | Additional check |
|---|---|---|
| L + L | Future qualification | Different GPU generations and available memory |
| L + W | Future qualification | Native-to-mirrored routing, firewall enforcement and return path |
| W + W | First release, lab reference | Reinstall from clean user directories and reproduce the reference run |
| L + M | Investigate | CUDA/Metal graph placement and tensor compatibility across architectures |
| W + M | Investigate | Same mixed backend checks plus WSL network boundary |
| M + M | Investigate | Metal remote execution and memory pressure on both machines |
| L + N | Investigate | Native Windows worker and coordinator, protocol and socket behavior |
| W + N | Investigate | Distinct physical machines, host versus guest endpoint selection |
| M + N | Investigate | ARM64/x86-64, CUDA/Metal and platform-specific transport |
| N + N | Investigate | Windows runtime, firewall, shutdown and transport parity |

For three or more hosts, qualify the full topology. Two Linux hosts plus a Mac require L + L and L + M checks, followed by a real three-host run. Test Linux and Mac coordinators separately. Verify the actual worker-to-worker paths where used, layer boundaries, return traffic, contention and loss of one worker. Apply the same rule to any mixture of L, W, M and N. Pair success alone cannot establish multi-worker support. A Windows or Mac client using the inference API is a separate compatibility question.

**Qualification gate.** Record the exact build and dependency manifest. Verify local GPU inference, route and isolation, RPC handshake, remote device enumeration, real layer execution, tensor integrity, reference output, cleanup and failure behavior. Test each advertised transport independently. A successful handshake proves connectivity and protocol negotiation only. Publish the tested roles, model, context, backend and limitations.

## 5. Functional requirements and acceptance

| ID | Requirement | Acceptance evidence |
|---|---|---|
| R01 | Read-only inventory of each host and its accessible operating environments, as specified in §5.1. Produce human-readable output by default and versioned JSON on request. | Exercise the platform, partial-result, route, privacy and non-mutation cases in §5.1. Distributed readiness stays pending until later checks. |
| R02 | Automatically discover coordinators and enroll workers with one-time operator-confirmed pairing and safe resource limits, as specified in §5.2. Track identity independently of network address and availability. | Exercise discovery, pairing, changed address, changed key, revocation and lease expiration under the acceptance cases in §5.2. |
| R03 | Automatically select and validate a suitable network path and verify the intended isolation before exposing RPC, with bounded recovery queue and explicit client retry behavior as specified in §5.3. | Exercise route changes, allowed and denied paths, incomplete negative evidence, listener ownership and interrupted streams under §5.3. |
| R04 | Select a compatible runtime for each host and verify its provenance and dependencies before execution. | An empty user directory can be prepared from approved artifacts. A corrupt or incompatible package fails before launch. |
| R05 | Check model fit for the requested context, batch and output length. Account for weights, KV cache, compute buffers, runtime overhead and headroom. | Show estimates by device, reasons for rejection and measured peaks after launch. An over-budget request fails clearly. |
| R06 | Explain the placement and expected data paths before starting. Record actual device assignments and any fallback. | For the reference model show the 36/12 split and PC output. A deliberate placement mismatch stops the run. |
| R07 | Start, verify and stop the selected workers and coordinator under ordinary user accounts. | One successful run and one partial startup failure both leave no orphaned workers or unintended listeners. |
| R08 | Run a fixed inference fixture and support an ordinary question through the coordinator. Keep client access separate from worker access. | A third device sends an authenticated question to the PC over the approved local network and receives a generated answer. Verify actual laptop participation. An unapproved client is rejected and the third device cannot reach worker RPC. External API exposure requires explicit approval and access controls. |
| R09 | Match upstream and custom transport runs under controlled inputs. Verify real intermediate transfers and output correctness. | Record sender and receiver hashes for the same boundary, token IDs, logits and tolerances. Flag differences and distinguish transport parity from local versus distributed numerical variation. |
| R10 | Handle worker arrival, departure and failure predictably. Keep an active placement stable. | A joining worker is eligible for the next placement. A planned departure drains work. Sudden loss ends the affected run with a clear error. Retry requires a fresh fit check and state reconstruction. |
| R11 | Give the operator a reproducible run record with per-host evidence. | A second operator can reconstruct the configuration, identify the participating devices and compare the two transport modes without private captures. |
| R12 | Show planned actions, reasons, expected side effects and verification results at each stage. | The operator can inspect commands and approve privileged changes separately. A failed check identifies the responsible host and next action. |

### 5.1 R01 — approved inventory contract

**Purpose.** Let an operator understand each machine's available resources, network path and missing information before preparing a runtime or proposing a placement. Inspect as an ordinary user. Collect locally; display the report immediately.

| Inventory area | Required observations and purpose |
|---|---|
| Machine | Human-readable machine name, OS and version, architecture and logical CPU count for identification and package selection. |
| GPU | Each visible device's vendor, model, identifier when available, driver, detected backend and tool access. Record whether local GPU execution has been tested; inventory alone leaves that check pending. |
| Memory | System total and available RAM, available swap where exposed, and device total and free memory where exposed. Preserve separately sourced NVIDIA and CUDA readings when available. For unified memory, report system memory, available pressure information and Metal's recommended working set separately. Never present that recommendation as free VRAM or add unified GPU and system memory as separate capacity. |
| Storage | Proposed runtime, cache and model locations and available bytes. If a path does not exist, inspect its existing parent and label the path status. Do not create directories as part of inventory. |
| Runtime | Presence, executable access, path and version of relevant runtime and tools where configured. Distinguish missing, inaccessible and unknown versions. Do not infer GPU execution from a detected executable. |
| Interfaces | Interface name, state, assigned IPv4 and IPv6 addresses and prefixes. Report link speed and source where available. Link speed does not establish throughput. |
| Route | When a peer address is supplied, report the OS-selected interface, source address and next hop or on-link status. Compare with an operator-supplied expected interface when provided. Distinguish an unexpected interface, no route and unavailable lookup. A route does not prove reachability or isolation. |
| Permissions | Report the result of ordinary access checks for the selected device, directories and executables. Report denied readings without preventing other observations. Avoid changing files to test access. |
| Host boundary | A Windows-side report may include Windows version, WSL version and guest state. A stopped guest has unavailable guest inventory and is not started by R01. Linux reports Linux-visible facts without WSL detection, Windows commands or host dependencies. Associate host and guest reports externally. |

**Platform methods.** Windows uses PowerShell, CIM and networking cmdlets, with NVIDIA tooling when available. Linux uses standard Linux interfaces including OS metadata, `/proc`, filesystem statistics and `ip`, with NVIDIA and CUDA interfaces when available. macOS uses native system and route interfaces plus a Metal probe when available. These are implementation choices to verify on each platform; macOS GPU behavior needs physical hardware qualification.

**Report format and privacy.**

- Default to a readable terminal report. Offer versioned JSON containing the same observations. Show a report ID, UTC collection time, section outcomes and overall status. Use bytes in JSON and MiB or GiB in the terminal.
- Each observation carries its value, source, observation time, unit where applicable and status. Supported statuses are `observed`, `unavailable`, `denied`, `unsupported`, `not_checked` and `stale`. Missing values are null with a reason. A zero is an observed zero.
- Use `inventory_complete`, `inventory_incomplete` or `attention_required` for the overall inventory result. Missing optional observations can produce a partial section without implying a failed machine. Distributed inference readiness remains pending until the later runtime, execution and isolation checks have passed.
- Show the report immediately. Save a file only when requested. Local output may contain full IP addresses and GPU identifiers. Offer an explicit redacted export for sharing and label redacted fields. Report the age of a saved report. A placement-specific freshness threshold is deferred.
- Use a label for the machine name. Match a host and guest GPU using reliable identifiers when available; otherwise mark the mapping unknown and request an operator mapping before counting capacity.

**Acceptance.**

1. A standard user receives a report on each supported OS. A missing command, denied GPU query or unavailable field produces an explanatory partial result while other checks continue. JSON and terminal views represent the same observations and preserve sources and units.
2. On the reference pair, inspect the route to the peer with Ethernet connected and disconnected. Report the actual OS route or no route, compare against the expected interface, and flag a fallback only when observed. Unexpected or unknown routes do not establish RPC readiness.
3. Confirm inventory performs no active peer connection, worker startup, installation, firewall change or WSL start/restart. Route lookup is read-only. Listener and isolation tests belong to R03.
4. Confirm the Linux artifact runs without Windows tools or WSL-specific code. A stopped guest remains stopped. Host and guest device identities do not result in duplicate capacity.
5. Check human and JSON output, null versus zero, timestamp and units, explicit file saving and redacted export. Inspect the exported file to ensure addresses and device identifiers are redacted while the local report retains them.
6. Record the exact tested OS, hardware and limitations. Exercise Windows and the same Linux artifact on the available machines. Use macOS fixtures until a physical Mac can be tested; fixture results alone do not qualify Metal execution.

### 5.2 R02 — approved discovery and enrollment contract

**Purpose.** A person operating trusted machines can find a cluster on the local network, approve a machine once and have it reconnect without manual IP entry. R02 manages identity and resource eligibility. R03 establishes network isolation and R10 governs active-run recovery.

**Discovery.** The coordinator advertises its control service with mDNS/DNS-SD on operator-selected interfaces. Workers browse automatically and show cluster name, endpoint and observed interface. Default to discovery in the first release. Provide a manual endpoint fallback and actionable diagnostics for blocked multicast, unavailable interfaces or unreachable peers. Advertisements are unauthenticated hints, never enrollment approval. Publish only the information needed for discovery. Do not publish keys, pairing secrets or hardware inventory. Ordinary R01 inventory remains passive; R02 discovery actively uses the network.

**One-time pairing.** Agents generate persistent local identities and use an established TLS implementation. The worker selects a discovered coordinator. The operator explicitly verifies the coordinator and worker public certificate fingerprints through a trusted independent channel and approves the machine. Store the verified identity and association on both sides. A successful match proves possession of the corresponding private keys during subsequent mutually authenticated control sessions. Clearly display the selected cluster, device and fingerprint before approval. A name, IP address or discovery record is insufficient for trust. Reject an unapproved peer.

This initial fingerprint flow is selected for the first implementation. A shorter pairing code can replace it only after a cross-platform candidate is qualified, including its connection binding, offline and deployment dependencies, expiry and failure behavior. Do not design a new short-code cryptographic protocol. See [pairing research](../expansion/Pairing-Research.md).

**Automatic reconnection.** A paired worker reconnects automatically using its existing identity. Separate node identity, cluster identity, current endpoints, availability and last contact. If its address changes, authenticate the known identity, rediscover or use the manual fallback, then recheck the endpoint and intended route before eligibility for a new plan. A certificate or key change requires explicit reapproval. A revoked identity is rejected. Restrict private keys to the local user or supported OS credential store. Never include keys or pairing secrets in reports or logs.

**Resource policy.** Approving a worker makes its detected compute devices eligible for planning by default. The operator does not have to approve GPUs individually. The planner applies a conservative, visible and configurable per-host budget and reserve. Refresh available memory and account for model, cache, compute and runtime overhead before allocation. On unified-memory machines count shared system memory once and consider current availability, memory pressure and Metal's recommended working set separately. If measurements or a safe budget are unknown, mark planning eligibility pending and explain why. An enrolled or connected status never guarantees a fit or grants unrestricted operating-system resources. No numerical reserve is fixed until measurement and review.

**Liveness.** Initial configurable values are five-second heartbeats, suspect after 15 seconds and lease expiry after 30 seconds. Measure local intervals monotonically. These are starting values for failure tests. Exclude suspect or expired peers from new placements, display last contact and avoid claiming the remote process stopped until shutdown evidence arrives.

**Acceptance.**

1. With mDNS available, two unpaired machines discover a coordinator on the selected LAN without manually entering its IP, display the endpoint and interface, complete an operator-confirmed two-sided fingerprint exchange and establish a mutually authenticated session. Exercise Windows, Linux and macOS builds on available hardware. Clearly label fixture-only platform results.
2. Stop multicast or use separate network links and demonstrate manual endpoint fallback. A spoofed name, altered advertised endpoint or unexpected identity never obtains enrollment. Disabling discovery does not remove existing enrollment.
3. Verify cancellation, wrong fingerprints, unapproved peers, replayed or concurrent pairing attempts, changed and expired credentials, revocation and key replacement. None silently becomes an approved worker. Confirm a restarted agent reconnects automatically using its stored identity.
4. Change a worker IP or selected interface. Preserve its known identity only after successful authentication, re-evaluate the route and mark the worker ineligible while endpoint checks remain unresolved.
5. Approve a multi-GPU worker once and show each detected device and its budget without a per-GPU approval step. Check missing or stale readings, competing allocations, unified memory and pressure. Reject an unknown or over-budget placement before launch. Verify the operator can inspect and adjust the reserve.
6. Delay, drop and restore heartbeats. Record suspect, expiry and reconnection transitions using monotonic durations. Verify expired workers are excluded from new plans and an unconfirmed remote shutdown is displayed honestly.
7. Run the same user-facing pairing workflow on Windows, Linux and macOS. Preserve the pure Linux boundary. Check interface selection, permission-denied paths and absence of plaintext secrets from diagnostics and shared exports.

### 5.3 R03 — approved network validation and recovery contract

**Path selection.** Automatically discover candidate worker addresses and consult each OS for route, interface, source address, next hop and link state in both relevant directions. Prefer a verified direct or otherwise approved Ethernet path between the selected coordinator and worker. An active Ethernet interface alone does not establish a path to that peer. If a suitable Ethernet path is unavailable, consider Wi-Fi and independently validate its route and isolation before RPC use. Show candidates, selected path, evidence and reason. Allow operator confirmation or override of the interface. Never silently switch an active placement to a different path.

**Isolation and automation.** Bind the worker to the selected local address and port. Inspect relevant effective policy, unexpected broader access, forwarding and port ownership to the extent each platform permits. Automate checks and propose narrowly scoped changes with affected host, interface, address, port, privilege, verification and rollback. Apply privileged changes only with the operator's authorization. Preserve existing rules and avoid global firewall changes. Windows and Hyper-V evidence is collected on the Windows host separately from the pure Linux package. Account for Linux firewall managers, macOS application firewall and host/network controls without assuming equivalent policy features. An mTLS agent control channel does not authenticate callers of the separate llama.cpp RPC socket. Treat reachable processes on an allowed host as trusted under the initial firewall model.

**Positive and negative tests.** Before first use and after material endpoint or policy changes, start a temporary harmless challenge listener at the intended worker address and port. Verify that the approved coordinator can connect and the challenge succeeds. Test a reachable independent unauthorized path when available. An unreachable route or missing test device is not a passed negative test. Close the test listener and verify cleanup before launching RPC. Record source, destination, port, interface, time, result and test limitations.

When an independent negative-path test cannot be performed, the operator may proceed only after the system or operator verifies the effective host policy and isolated topology for the intended boundary. Label the result **policy and topology verified, independent negative test unavailable**. Record who or what supplied the evidence and why the test was unavailable. Do not report the negative test as passed. Unknown or contradictory isolation evidence blocks direct RPC startup.

**Real listener and path changes.** After RPC starts, verify the actual listening address, port and process ownership. Bind failure, wildcard binding outside approved scope or unverified ownership blocks readiness and triggers cleanup. Monitor route, endpoint and worker state. If the approved path fails or changes, stop dispatching new inference to the affected placement, mark active streams incomplete and begin recovery or teardown. Host policy must enforce isolation between checks; monitoring is not instantaneous.

**Client behavior during recovery.** The gateway may accept new requests into a bounded recovery queue while dispatch is paused. Show waiting status where the protocol supports it, support cancellation and bound both queue length and waiting time. Return an explicit retryable failure if the queue is full, a request expires, the client disconnects or recovery fails. Once a placement is revalidated, execute eligible queued requests in order. An interrupted stream receives a protocol-level error if possible; otherwise the client detects a missing completion marker, marks the answer incomplete and offers an explicit retry. Retrying creates a new attempt and must not be represented as continuation or silently duplicate a completed result. Initial capacity and timeout values remain to be selected during the serving and lifecycle reviews.

**Acceptance.**

1. With wired and wireless candidates, select a working approved Ethernet route. With Ethernet disconnected, report the actual no-route or Wi-Fi result and validate the new isolation boundary before enabling it. Reject a wrong source, unexpected interface and route drift.
2. A permitted coordinator completes the harmless challenge. An independently reachable unauthorized source is blocked when available. Explicitly distinguish a denied attempt from no route and missing test device. Test policy-and-topology-only continuation and ensure its limitation remains visible in the run record.
3. Exercise an occupied port, unexpectedly broad listener, missing process ownership, broader firewall allow and unavailable host-policy permissions. Verify failure is reported, temporary listeners close and no RPC launches when required isolation remains unknown.
4. Verify actual RPC socket and process after launch. Change the route or disconnect a worker during streaming. Confirm incomplete client status, no new dispatch, bounded queue, cancellation, timeout and full-queue error. Restore and revalidate the path before queued work executes.
5. Test a retry after interruption with a new attempt identifier. Verify an already completed request is not silently re-executed. Record request outcomes and limitations without exposing prompts or credentials.
6. Exercise Windows host and Hyper-V checks separately from the unchanged Linux package, and use macOS fixtures until actual platform checks are qualified. Verify approved privileged changes and targeted rollback preserve pre-existing policy.

## 6. Installation and dependency transfer

**D01 — Host prerequisites.** Detect GPU driver, supported OS, WSL configuration where applicable, available disk and network access. Host drivers, OS components, firewall changes and restarts remain operator-controlled. A missing prerequisite produces a precise instruction and a recheck.

**D02 — Portable distribution.** Select an artifact by OS, architecture, accelerator, runtime compatibility and engine revision. A worker should need neither a source checkout nor a compiler when a compatible package exists. Record the upstream revision, patches, build flags, protocol version, library requirements, artifact digests, licenses and redistribution constraints. Use an approved source or a verified offline bundle. Verify a trusted manifest and artifact integrity before execution.

**D03 — Transfer and recovery.** Support a local cache and a documented offline installation path. Reuse verified artifacts. Interrupted transfers must leave the last working installation usable. Reject tampered files and report version conflicts. Re-running preparation with identical inputs should transfer no unchanged packages. Test clean install, repeat install, interruption, rollback and insufficient disk space.

**D04 — Model lifecycle.** Obtain the model separately from the runtime, with explicit source, revision, license, shard hashes, size and storage location. The coordinator owns the model files for the initial RPC design. Workers receive assigned data during initialization. Explain network transfer and cache use before starting. Never assume permission to redistribute a model or proprietary runtime.

**D05 — Compatibility.** A shared release may contain different binaries for each profile. Check wire compatibility, supported operations and actual device execution. A missing compatible package must produce a clear unsupported result or an operator-approved build path. Silent CPU fallback is a failure for a GPU-qualified run.

## 7. Permissions and security

| Action | Default authority | Escalation or failure behavior |
|---|---|---|
| Inventory, user-local install, inference and ordinary TCP sockets | Standard user with device access | Report denied GPU, file or network access. Never run inference as administrator or root. |
| Linux drivers, system packages, firewall, device groups and system services | Host administrator | Show the exact proposed change, impact and rollback. Recheck access after approval. |
| Windows or WSL host changes | Windows administrator where required | Guest sudo cannot authorize Windows changes. Verify Windows and Hyper-V policy. Before any WSL restart, inspect active distributions and Docker workloads, explain interruption and obtain approval. |
| macOS access and packaging | User consent or administrator depending on policy | Check local network privacy, firewall and Gatekeeper behavior. Verify signing and notarization requirements for the distribution method. |
| Packet capture, kernel tracing or privileged counters | Optional, separately authorized | Use ordinary process, socket and GPU telemetry where available. Mark missing observations explicitly. |
| Installation, credentials and remote execution | Explicit per-host authorization | No default remote administrator access, password collection, broad firewall exceptions or automatic execution on discovered hosts. |

**Security boundary.** Upstream RPC is experimental and insecure. Restrict its use to an isolated, trusted environment. A source-IP rule trusts processes on the permitted host. Worker registration does not authenticate individual RPC callers. If the deployment requires process identity, untrusted peers or a shared network, block direct RPC until a stronger design is approved and verified. Keep service credentials, prompts, raw tensors and sensitive captures out of shared logs and source control.

## 8. Quality and release evidence

- **Reproducibility.** Record run ID, host profiles, source and artifact versions, model hashes, placement, context, prompt fixture, seed, warmup, concurrency, network path, transport and observer settings.
- **Performance.** Report startup and model loading separately from prefill, time to first token, decode rate and end-to-end latency. Record bytes and calls by direction, socket waits, retransmissions, CPU, memory, GPU and observer overhead where available. Use monotonic durations per host. Align clocks or correlate events by ID before attributing cross-host delays.
- **Correctness.** Use a fixed public fixture and explicit comparison rules. Establish tolerances per model and backend before qualification. A matching answer alone cannot certify tensor integrity. Performance gains are an experiment outcome, not the release criterion.
- **Reliability.** Exercise missing dependencies, incompatible versions, blocked routes, worker loss, interrupted installs and cleanup. Record unsupported combinations and reasons. Avoid declaring a platform supported from a single smoke test.
- **Usability.** A new operator should be able to prepare a clean pair from documented prerequisites and reproduce a run without editing source. Measure setup time, intervention count and download volume before setting numerical targets.

## 9. Decisions needed before feature design

Owner decisions recorded. The first release targets the two existing WSL machines and a third client. Native Linux hardware is unavailable. The client is a requester only.

R01–R03 are approved in §§5.1–5.3. Review the remaining requirements one at a time, including user action, normal result, failure behavior, permissions and acceptance evidence. Keep R04–R12, D01–D05, security and quality criteria provisional until the owner accepts them. The design, feature specification and sprint plan are proposals and can evolve with the review.

Remaining decisions include the client device and access method, authentication and network scope, installation authority, concurrency, model limits, timeouts and measurable quality targets. See the [lab closeout and evidence](../plans/Lab_Closeout.md) for the separate experiment gates.

## References

- [Pinned llama.cpp RPC guide and security warning](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/tools/rpc/README.md)
- [Pinned RPC negotiation and transport implementation](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/ggml/src/ggml-rpc/ggml-rpc.cpp)
- [Pinned llama.cpp build guide](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/docs/build.md)
- [Microsoft WSL networking and firewall](https://learn.microsoft.com/en-us/windows/wsl/networking)
- [NVIDIA CUDA on WSL](https://docs.nvidia.com/cuda/wsl-user-guide/index.html)
- [Apple local network privacy](https://developer.apple.com/documentation/technotes/tn3179-understanding-local-network-privacy) and [macOS notarization](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution)
- [Reference correctness procedure](../../tools/experiments/correctness-005/README.md) and [TCP study](../plans/Two_Day_Network_Study.md)
