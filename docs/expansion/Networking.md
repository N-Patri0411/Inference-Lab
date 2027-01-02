# How peers form a cluster and run one question

Proposed network contract for [R01–R12 and D01–D05](../requirements/Cluster_Requirements.md). The existing experiment covers the client and engine links. Pairing, membership leases, managed placement and central telemetry are new work. All timers and limits below are starting points for fault tests.

## What to borrow from BitTorrent

A tracker helps peers find each other. BitTorrent peers can request and verify different pieces from different sources. We can borrow peer identities, availability announcements, bounded retries, verified caches and eventually peer-assisted downloads of licensed artifacts. The first distribution path uses approved packages or an offline bundle. A torrent protocol, DHT and internet rendezvous are unnecessary for this LAN. [BitTorrent protocol](https://www.bittorrent.org/beps/bep_0003.html)

Inference adds an ordering constraint. Block 36 consumes the state produced by block 35. The next decode step depends on the sampled token, and attention needs the sequence's earlier keys and values. Replacing a peer with a spare GPU midway requires restoring weights, buffers and per-sequence state. Treat a lost worker as a failed run. A new placement can reconstruct state from authorized input if the operator elects to retry.

Use an operator-selected coordinator with direct links to enrolled peers. Its registry is the authoritative membership view. There is no leader election. A peer may offer compute without accepting arbitrary work. Clients know only the gateway. A coordinator failure makes the cluster unavailable until recovery.

```mermaid
flowchart LR
    C[Client] -->|HTTPS chat| G[Gateway]
    G -->|Loopback| L[Local llama-server]
    W[Worker agent] -->|Outbound mutual TLS control| K[Coordinator agent]
    K -->|Manage local child| L
    W -->|Manage local child| R[RPC worker]
    L <-->|Isolated Ethernet TCP| R
    K -.-> O[Central observations]
    W -.-> O
```

Arrows on control links show who opens the connection. Both sides send messages. Use a separate authenticated stream for telemetry so a stalled dashboard cannot delay membership renewals. The 18443 client and 50052 worker ports are lab examples. Allocate distinct configurable unprivileged control and telemetry endpoints, report conflicts and expose only explicitly permitted interfaces. Multiple workers require a reachable private fabric such as a dedicated switch with verified access controls. A single cable connects two endpoints.

## First join and trust

1. **Inspect offline.** Inventory reads local interface state and asks the OS which route and source it would select. Show interface index, source, prefix, next hop, selected destination, link status and available policy evidence. Stop at this point in R01. Active probes belong to R03.
2. **Discover and pair.** The coordinator advertises its control service using interface-scoped mDNS/DNS-SD. The worker browses automatically and the operator selects a cluster. Each agent generates a local key pair. The operator verifies both complete certificate fingerprints over an independent trusted channel and approves the machine once. Pin both certificates before granting access. Bind enrollment to a stable random node ID and record key versions separately. A copied node ID gives no admission rights. All detected compute devices are eligible under a conservative configurable budget. [TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html)
3. **Authenticate.** The worker opens the control connection to the approved interface. Match the authenticated certificate to the enrollment record. Refuse wrong-cluster, stale, revoked or unknown credentials. Require explicit approval for key replacement. On revocation disconnect the session, cancel its leases, stop its managed worker and require shutdown evidence. During a partition, rely on the local lease watchdog and report shutdown as unconfirmed.
4. **Reconnect.** Rediscover an enrolled coordinator and authenticate automatically on subsequent sessions. Treat advertisements as hints, keep capabilities and credentials private, and verify identities independently. Provide manual addressing when multicast is blocked or discovery cannot cross a network boundary. [mDNS](https://www.rfc-editor.org/rfc/rfc6762.html) · [DNS-SD](https://www.rfc-editor.org/rfc/rfc6763.html)

## Proposed control protocol v1

Use TLS with a bounded, length-prefixed UTF-8 JSON protocol. Encode the payload length as four unsigned big-endian bytes. Read exactly the announced bytes, cap frames at 64 KiB before allocating, reject malformed input, enforce a frame deadline and terminate on partial EOF. Limit outstanding commands per worker to one in the first release. Keep heartbeats independent of slow commands. Bulk downloads use a separate path. TCP presents ordered bytes, so receivers must tolerate split frames and several frames in one read. [TCP specification](https://www.rfc-editor.org/rfc/rfc9293.html)

Each envelope carries protocol major and minor, type, cluster ID, node ID, session ID, monotonically increasing sequence number and typed payload. Mutations also carry a unique command ID, coordinator epoch, placement generation and run ID. Verify identity against the connection and validate every message against its schema. Fail closed on unsupported major versions or mandatory capabilities. Reserve extension fields for additive minor changes.

| Exchange | Decision or side effect |
|---|---|
| HELLO → WELCOME | Negotiate compatible versions, fresh session, coordinator epoch and heartbeat interval. Reject concurrent duplicate identities. |
| INVENTORY → ACK | Publish device IDs, source, sample age, compatible runtime digests, usable memory and allowed endpoint. Missing data stays unknown. |
| PING ↔ PONG | Renew liveness on valid, sequenced challenge replies. Each side measures elapsed time locally. |
| PREPARE → PREPARED or REJECTED | Recheck route, policy, free memory and allowed build. Reserve devices briefly under the exact plan digest. |
| START → READY or FAILED | Check lease and digest, launch the named verified local runtime and verify child PID, socket and selected devices. |
| DRAIN → DRAINED | Exclude new work, finish the active request within its deadline, then release the placement. |
| STOP → STOPPED | Stop owned children only, release reservations and verify the listener closed. Repeated STOP returns current state. |
| STATUS → STATE | Reconcile an uncertain result by command ID, generation, child state and observed listener before retrying. |

Persist a command intent before launching, then store its outcome. Return the prior result for a duplicate ID and identical payload. Reject ID reuse with different content or stale generations. Recover an interrupted intent by checking child identity, start time and endpoint. An ambiguous child blocks further launch pending inspection. Allow only typed operations on approved artifacts. Never accept shell text, executable paths or arbitrary launch arguments from a peer.

## Liveness, placement and failure handling

- Exchange heartbeats every 5 seconds. At 15 seconds without a valid renewal mark the peer suspect, pause admissions and exclude it from plans. At 30 seconds expire the lease on each side independently. The worker terminates its owned child and frees reservations. The coordinator closes affected streams with a recorded failure and stops dependent children. Explicit RPC failure can fail a request sooner. Use monotonic timers and revalidate after sleep or network change.
- Reconnect with jittered exponential backoff capped at 30 seconds. Authenticate again, refresh inventory and route evidence, reconcile outstanding commands and grant a new lease. On coordinator restart increment the durable epoch and reconcile old placements before admitting new work. Keep recovering and newly joined workers out of the current placement.
- Prepare all participants before starting any. If one rejects or fails startup, release all reservations and stop every child started for that generation. Start the local engine after workers are ready. Gate client admission on observed placement and health. Record partial HTTP streams as interrupted, even after HTTP 200. Never silently replay generated output.
- Telemetry loss marks the dashboard stale. Continue local bounded recording and preserve control heartbeats. Local log exhaustion still follows the [service quota](../../Logging/README.md). Propagate the resulting worker loss through the same failure path.

## Network enforcement and llama.cpp constraints

The OS selects paths via its routing table. The scheduler chooses devices and endpoints. TCP forwarding, routing protocols and an SDN controller are unnecessary here. Check both directions and bind the approved local address wherever the API permits. Require an isolated worker interface. An outgoing control connection can succeed while inbound RPC is blocked.

Prefer an approved Ethernet path after validating actual routes to the peer. If unavailable, consider Wi-Fi only after checking its isolation boundary. Before launch, inspect effective policy and competing listeners. Start a harmless one-use challenge listener on the proposed worker endpoint and require the selected coordinator path to succeed. Test a reachable independent unauthorized path when available. A missing route or test device is not a passed negative test. When an independent test is unavailable, the operator may proceed with verified effective host policy and isolated topology, recording that limitation. Unknown or contradictory isolation evidence blocks startup. Close the listener and validate the real bound socket and process immediately after launch. On route drift, pause dispatch, interrupt affected streams and requalify. A bounded recovery queue may hold new requests as described in [R03](../requirements/Cluster_Requirements.md#53-r03--approved-network-validation-and-recovery-contract). Polling leaves a race, so host policy must restrict unintended paths between checks.

The pinned backend lets one engine use multiple remote servers. The engine owns device discovery, graph scheduling, buffer allocation and connection reuse. The application cannot assume one TCP connection per worker, direct remote-to-remote forwarding or hot swapping. Measure per-link traffic and topology during qualification. Pin both endpoints, verify compatible operations and actual execution, and record any fallback. The RPC server can expose several devices by default. Explicitly select approved devices. [Pinned RPC guide and upstream security warning](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/tools/rpc/README.md) · [Backend source](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/ggml/src/ggml-rpc/ggml-rpc.cpp)

Control authentication protects management operations only. Direct RPC trusts every process that can reach the socket. Restrict it to the isolated trusted lab. Shared or untrusted networks require a separately reviewed authenticated data transport and local endpoint isolation. A persistent tunnel can amortize connection setup, but adds copying and encryption work and leaves backend parser risks. Compare latency, CPU and throughput against the direct baseline before adopting one.

## Network learning experiments

| Lab | Evidence to collect | What it teaches |
|---|---|---|
| Remove the cable while Wi-Fi stays up | Route, interface, source and readiness before and after | Longest prefix selection, route metrics and asymmetric paths |
| Compare manual join with multicast blocked | Discovery events, peer identity and control connection | Scope, multicast filtering and the difference between discovery and authentication |
| Replay an approved START after a lost acknowledgement in a fixture | One child PID and cached result | Idempotency and ambiguity after TCP loss |
| Delay heartbeats, then kill a worker | Suspect and expiry timestamps, listener cleanup, stream outcome | Failure detection versus confirmed process death |
| Compare grouped and upstream writes | Calls, bytes, retransmissions, waits, hashes and tokens | Framing, syscall overhead, flow control and tail latency |
| Pause the telemetry sink | Local queue depth, missed samples, lease and inference latency | Backpressure, independent streams and observer overhead |
| Compare prefill and decode on the same model | Bytes by phase, first text, per-step latency and GPU waits | Bandwidth versus sequential latency and compute limits |

For the reference 14B decode, each 20 KiB boundary payload takes about 0.174 ms at 940 Mbit/s. Two directions give roughly 0.35 ms of idealized serialization per step. At 32 steps/s this is about 5.24 Mbit/s of payload in each direction. The calculation excludes protocol traffic, copies, synchronization, return latency and startup. Compare it to measured intervals before attributing a stall to link capacity. [Lab measurements](../article/Distributed_Inference_Network_Study.md)
