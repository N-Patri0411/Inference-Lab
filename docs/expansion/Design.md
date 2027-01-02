# Inference Lab expansion • system design

Proposal for review against [requirements 0.2](../requirements/Cluster_Requirements.md). The [feature specification](Features.md) defines acceptance and the [sprint plan](Sprints.md) sequences delivery. The original [lab design](../hld/High_Level_Design.md) describes the measured baseline.

## What the operator should be able to do

Install a user-space agent on each trusted computer, inspect available resources, explicitly form a cluster, preview an inference placement and ask a question from another device. From one console, explain which peers ran it, where the time went, what crossed each link and which measurements are missing. A contributor should reproduce this from a clean user directory without editing a launcher.

The expansion adds three concurrent workstreams for native Windows, portable Linux and macOS. Windows gets the first native PowerShell workflow. Ubuntu under WSL supplies the first Linux test environment. A separate Windows operator check covers the host boundary. Native Linux and Apple silicon qualification depend on access to real hardware. The initial distributed acceptance pair remains the existing desktop and laptop. A mixed three-compute-host run is a distinct milestone. The Wi-Fi requester occupies no compute slot.

## Why a hybrid peer network fits

A torrent swarm can fetch independent verified pieces from several peers and retry one missing piece. A transformer stage consumes the previous stage's result, and subsequent tokens depend on state already built for that sequence. Discovering more peers can add capacity. Recruiting a slow peer can also add a synchronization delay to every token. A departing peer can take a portion of the live KV cache with it.

Adopt peer identity, automatic local discovery, one-time operator-confirmed pairing, availability announcements, health leases and eventually verified artifact exchange. Put one operator-selected coordinator in charge of each cluster's placement, request admission and evidence. Allow a capable machine to serve a different role on a later run after qualification. This is a hybrid design with a central scheduler. A fully decentralized scheduler would additionally require agreement on resource ownership and recovery after partitions.

```mermaid
flowchart TB
    U[Operator CLI] --> C[Coordinator: membership and run state]
    X[Third-device CLI] -->|HTTPS chat| G[Gateway]
    G -->|loopback| E[Local engine and GPU]
    C -->|approved plan| E
    A[Worker agent] -->|outbound mTLS control| C
    A -->|local supervision| W[RPC worker and GPU]
    E <-->|isolated Ethernet RPC| W
    A -->|bounded telemetry upload| O[Central run store]
    C --> O
    G --> O
    O --> V[Operator timeline and export]
```

The arrows show logical roles. Control and telemetry can share a physical cable with inference. Measure that contention. The coordinator may communicate separately with each worker. Record actual socket peers before drawing any worker-to-worker edges. The OS chooses routes. The application chooses endpoints, checks interfaces and schedules work. Conventional LAN routing suffices for the first topology.

## Implementation boundaries

| Component | Proposed contract | Existing code to reuse |
|---|---|---|
| Portable core | Python 3.10+ typed records and versioned JSON. A CLI with human and JSON output calls the same operations. Stable error codes identify the host, cause, remedy and retryability. | Python client and supervisor tests |
| Platform providers | inspect, devices, routes, listener ownership, disk and process lifecycle. PowerShell returns JSON on Windows. Linux uses Linux tools and APIs exclusively. macOS uses native inventory and backend probes. | Extract checks from server/lab.py. Isolate fcntl, /proc, Unix signals and executable names behind providers. |
| Outer environment | The operator attaches separate policy evidence keyed to a node and interface. Windows can report WSL state and Hyper-V policy. Linux consumes only a generic network admission decision. | Existing Windows inspection procedures |
| Coordinator | Local CLI initially. Persist cluster, identities, approvals, inventory generations, plans, runs and command outcomes in local SQLite. One writer per cluster. Keep secret material in protected OS-local storage. | Replace manually shared configuration and run labels incrementally |
| Peer agent | Initiate a mutually authenticated session. Accept an allowlist of inspect, prepare, reserve, start, health, drain and stop operations scoped to a signed-in peer and approved plan. Resolve artifact IDs locally. | Foreground worker supervisor |
| Engine adapter | capabilities, estimate, render plan, start, observe placement, run fixture, stop. Return unsupported for missing capabilities. Version log parsers with the binary. | Pinned llama.cpp, upstream RPC, optional grouped sender, launcher evidence parser |
| Service | Keep the authenticated chat endpoint and streaming CLI. Issue separate roles for operator, agent and chat. Initially one active sequence, with a bounded cancellable queue during path recovery and explicit retry after interrupted streams. | server/gateway.py and client/chat.py |
| Evidence | Local bounded recorder, independent exporter and central per-cluster query surface. | server/lab_logging.py, Logging and diagnostic fixtures |

The first package may require a supported Python interpreter. Define dependency locks per platform before adding external libraries. Keep TLS, key management and signing in maintained libraries. The current Python HTTPS server is a lab baseline. Before shared deployment, isolate slow clients with bounded connection handling, body limits, timeouts and admission control.

## State and consistency

- A cluster has a stable ID and one coordinator identity. A node has a persistent identity, current certificate, boot ID, endpoint set and dated inventory. An IP address can change without changing ownership. Store hardware observations separately from permissions to use it.
- A plan freezes the model manifest, runtime digests, transport, devices, block ranges, context, slots, memory budgets, route evidence and inventory generations. Hash its canonical representation to identify the exact approved input. Invalidate approval after a material change.
- A run has a unique ID, plan ID, monotonically increasing attempt, coordinator generation and participants. Commands carry an idempotency key and expected state. Persist intent before dispatch. Repeating a completed command returns its recorded result. Query ambiguous outcomes before retrying.
- Agents reserve each device exclusively for a bounded lease. A local reservation prevents competing supervisors claiming the same GPU. Recheck memory immediately before load. Reject stale coordinator generations and old connections after reenrollment.
- On restart reconcile recorded process ownership with boot ID, start time, executable and run ID. Reclaim only verified children. Quarantine ambiguous state for operator review. A coordinator outage blocks new placements. Expired leases trigger bounded local cleanup.

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Checked
    Checked --> Reserved
    Reserved --> WorkersReady
    WorkersReady --> Loading
    Loading --> Verified
    Verified --> Serving
    Serving --> Draining
    Draining --> Stopped
    Reserved --> Cleanup: failure
    WorkersReady --> Cleanup: failure
    Loading --> Cleanup: failure
    Verified --> Cleanup: mismatch
    Serving --> Cleanup: lost worker
    Cleanup --> Failed
    Failed --> Draft: fresh attempt
```

### Placement algorithm for the first model

1. Filter by approval, lease, device capability, matching builds, isolation evidence and freshness. Include a local candidate when feasible. Separate a request for maximum capacity from an explicit distributed experiment.
2. Use exact shard metadata and tensor types. Sum each device's assigned weights, KV allocation for the configured sequence budget, compute buffers, measured runtime overhead and a profile-specific reserve. Treat missing estimates as provisional. Count unified memory once. Keep the input, chat template and requested output within the context limit.
3. Enumerate supported contiguous cuts and output location. For 48 blocks, try the verified 36/12 and PC output first for the reference fixture. Map desired cuts to engine settings, then inspect actual assignments. A ratio alone cannot certify placement.
4. Rank feasible plans using measured prefill and decode separately. For a single sequence estimate step time from stage compute plus required transfer time, synchronization and non-overlapping waits. Use payload / measured goodput plus measured protocol delay when timings are unavailable. Avoid double-counting a measured RPC span and its internal work. Expose uncertainty and ties. Prefer an operator selection when calibration is missing.
5. Show local and distributed alternatives, load cost and per-token paths. A representative single boundary vector was 5,120 FP32 values or 20 KiB each way. At 30 steps/s that is 600 KiB/s in each direction before framing and auxiliary traffic. Contrast this with weight loading and batched prefill when interpreting bulk link utilization.
6. Verify device execution and peak usage under a fixture. On placement mismatch, GPU fallback, changed route or failed worker, stop admission, unwind started children in reverse order and report a new plan. Keep running placements immutable.

## Evolution and limits

| Coupling or obstacle | Initial decision | Exit criterion for a larger design |
|---|---|---|
| Engine command flags, RPC wire format and debug strings can change together | Pin revisions, builds and parser fixtures. Preserve the clean reference. | Demonstrate a second adapter with a capability matrix before standardizing an engine-independent scheduling API. |
| Current grouped sender uses Linux socket behavior | Carry a versioned optional patch. Compare calls, payload, output and latency. | Qualify equivalent scatter/gather and partial writes on each OS before enabling. |
| Trust of the entire RPC host | Restrict direct RPC to verified isolated peers. | Evaluate long-lived authenticated relays, endpoint process restrictions and network namespaces before shared-network deployments. |
| Central coordinator failure | Fail closed and rebuild the run with a new attempt. | Add replicated metadata, leader fencing and recovery tests when uptime warrants the cost. |
| One model and one slot | Keep latency attribution simple. | Benchmark queueing, continuous batching, KV admission and replica routing with concurrent clients. |
| Coordinator artifact bandwidth | Verified local bundles and approved HTTP source first. | Add a peer chunk cache after measuring duplicate transfers, checking redistribution rights and testing tampered chunks. |
| Fixed layer path | Learn where two machines help capacity. | Compare tensor collectives, expert routing, prefill/decode separation and RDMA on suitable hardware. |

See [network protocol](Networking.md), [platform constraints](Platforms.md) and [central observability](Observability.md). The [article evidence](../article/Distributed_Inference_Network_Study.md) establishes the measured values. The [pinned RPC documentation](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/tools/rpc/README.md) defines the current backend boundary.
