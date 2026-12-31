# Distributed inference cluster — software requirements

> Expansion review update. The [design](../expansion/Design.md), [feature specification](../expansion/Features.md) and [delivery plan](../expansion/Sprints.md) develop the following draft for review. Native Windows, Linux and macOS now enter development together. Windows gets the first PowerShell workflow. The Linux package runs unchanged in the two available guests. An external Windows check owns host policy. The original pair remains the first distributed acceptance target. References below to deferred platform design and planning reflect the earlier proposal. Requirement approval remains open.

Draft 0.2 for owner review · [Current lab evidence](../../STATUS.md) · [Original implementation plan](../plans/Distributed_Inference_Implementation_Plan.md)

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
| R01 | Inspect both compute hosts without changing configuration. Report Windows and WSL versions, architecture, runtime, GPU and CUDA availability, total and free VRAM, storage, network interfaces, selected peer route and available permissions. Show the source and time of each reading. Flag a stopped guest and explain that guest checks require starting it. | On the current pair, an unplugged cable must identify the Wi-Fi fallback and block RPC readiness. Missing tools or denied readings are explicit. A check must never start a worker, install packages, change firewall rules or restart WSL. |
| R02 | Enroll workers with operator approval. Track identity separately from address, availability and last contact. | A new or changed endpoint requires verification. An expired worker is excluded from placement. |
| R03 | Validate the route, source address, listener scope, port conflicts and effective isolation before exposing RPC. | An unplugged cable, Wi-Fi fallback, wildcard listener or unverified firewall blocks the run. A permitted peer succeeds and a disallowed path fails using a harmless test listener. |
| R04 | Select a compatible runtime for each host and verify its provenance and dependencies before execution. | An empty user directory can be prepared from approved artifacts. A corrupt or incompatible package fails before launch. |
| R05 | Check model fit for the requested context, batch and output length. Account for weights, KV cache, compute buffers, runtime overhead and headroom. | Show estimates by device, reasons for rejection and measured peaks after launch. An over-budget request fails clearly. |
| R06 | Explain the placement and expected data paths before starting. Record actual device assignments and any fallback. | For the reference model show the 36/12 split and PC output. A deliberate placement mismatch stops the run. |
| R07 | Start, verify and stop the selected workers and coordinator under ordinary user accounts. | One successful run and one partial startup failure both leave no orphaned workers or unintended listeners. |
| R08 | Run a fixed inference fixture and support an ordinary question through the coordinator. Keep client access separate from worker access. | A third device sends an authenticated question to the PC over the approved local network and receives a generated answer. Verify actual laptop participation. An unapproved client is rejected and the third device cannot reach worker RPC. External API exposure requires explicit approval and access controls. |
| R09 | Match upstream and custom transport runs under controlled inputs. Verify real intermediate transfers and output correctness. | Record sender and receiver hashes for the same boundary, token IDs, logits and tolerances. Flag differences and distinguish transport parity from local versus distributed numerical variation. |
| R10 | Handle worker arrival, departure and failure predictably. Keep an active placement stable. | A joining worker is eligible for the next placement. A planned departure drains work. Sudden loss ends the affected run with a clear error. Retry requires a fresh fit check and state reconstruction. |
| R11 | Give the operator a reproducible run record with per-host evidence. | A second operator can reconstruct the configuration, identify the participating devices and compare the two transport modes without private captures. |
| R12 | Show planned actions, reasons, expected side effects and verification results at each stage. | The operator can inspect commands and approve privileged changes separately. A failed check identifies the responsible host and next action. |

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

Review one requirement at a time, starting with R01. Each review covers the user action, normal result, failure behavior, permissions and acceptance evidence. Keep changes provisional until the owner accepts them. Review D01–D05, security and quality criteria before freezing the requirements. Feature design and sprint planning follow approval.

Remaining decisions include the client device and access method, authentication and network scope, installation authority, concurrency, model limits, timeouts and measurable quality targets. See the [lab closeout and evidence](../plans/Lab_Closeout.md) for the separate experiment gates.

## References

- [Pinned llama.cpp RPC guide and security warning](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/tools/rpc/README.md)
- [Pinned RPC negotiation and transport implementation](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/ggml/src/ggml-rpc/ggml-rpc.cpp)
- [Pinned llama.cpp build guide](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/docs/build.md)
- [Microsoft WSL networking and firewall](https://learn.microsoft.com/en-us/windows/wsl/networking)
- [NVIDIA CUDA on WSL](https://docs.nvidia.com/cuda/wsl-user-guide/index.html)
- [Apple local network privacy](https://developer.apple.com/documentation/technotes/tn3179-understanding-local-network-privacy) and [macOS notarization](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution)
- [Reference correctness procedure](../../tools/experiments/correctness-005/README.md) and [TCP study](../plans/Two_Day_Network_Study.md)
