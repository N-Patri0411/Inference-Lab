# Centralized observability for a trusted inference cluster

Proposed expansion design for R11 and R12. The operator selects one coordinator per cluster. That coordinator owns the run manifest, receives observations from enrolled nodes and serves a local operator view. The operator can follow a run without logging into each host. A third-device chat credential grants only inference access.

## Starting point

The [current logger](../../server/lab_logging.py) records rotating JSONL, UTC and monotonic time, HTTP request summaries, five-second host and NVIDIA samples and optional engine events. During [Client 008](../handoffs/LAPTOP_CLIENT_008.md), a previous timed collector stopped after 900 samples. Later context and chat requests survived only in other traces. Continuous capture and a visible coverage timeline are acceptance requirements. Existing historical logs remain readable through a local importer. Label missing fields as unknown and assign an import ID and file digest for repeat imports.

## Operator features

| View | Questions it must answer | Requirement |
| --- | --- | --- |
| Setup report | Which host, interface, GPU, runtime and permissions did the probe find? How fresh is each observation? Which action requires approval and what failed? | R01, R03, R04, R12 |
| Cluster status | Which peers are approved, reachable, stale, draining or disconnected? When did each last send a heartbeat and a separate observation? Are there gaps? | R02, R10 |
| Placement | What did the planner budget for weights, cache, scratch and reserve? What actually loaded? Show device IDs, layer ranges, output placement, measured peaks and mismatch reasons. | R05, R06 |
| Run timeline | What happened between preparation, model load, ready, request, first text, completion and cleanup? Which listeners closed and which resources remain allocated? | R07, R08 |
| Link detail | Which route carried RPC? Show directional throughput, available RTT and loss indicators, retransmission deltas, transport mode, socket waits and sampler scope. | R03, R09 |
| Compare and export | Which runs used comparable inputs, builds and instruments? Where did step latency change? Can another operator reproduce the fixture? | R09, R11 |

Deliver a local CLI with live refresh and equivalent versioned JSON for every view. A future dashboard can consume that same query layer. Default to the selected cluster. Carry cluster ID through all keys and filters so separately imported clusters with matching run labels stay distinct. Keep the ingestion endpoint inaccessible to chat clients.

## Collection and transport

1. **Before enrollment.** A local inventory command prints observations and reasons for unavailable fields. The operator can save a sanitized snapshot explicitly. Discovery grants no right to upload. Once enrolled, a node can publish its approved inventory and status.
2. **At launch.** The coordinator creates a globally unique run ID and records the intended plan. Every supervisor records the observed plan and an independent session ID. Keep a human-readable label such as `LAB_RUN_ID` for search. Restarting a process creates a fresh session, including after a failure.
3. **On each host.** A local writer assigns increasing sequence numbers and persists events in JSONL. A background sender tails complete records. Each enrolled node opens one separate, bounded, mutually authenticated TLS connection to the coordinator for ingestion. Reuse the enrollment trust roots and keep this connection on the approved cluster network. A low-priority queue keeps heartbeats and cancellation responsive during backlog replay. No additional incoming worker port is required. Never issue telemetry requests through llama.cpp RPC.
4. **At ingestion.** Validate the peer identity against the cluster and claimed node. Limit event types, field sizes, nesting and batch size. Reject unauthorized submissions and conflicting duplicates. Append a durable batch under the coordinator's runtime log root. Acknowledge the highest contiguous committed sequence per session. Deduplicate by cluster, node, session and sequence. Rebuild the in-memory index from complete batches after restart. An interrupted write cannot become an acknowledged partial batch.
5. **On disconnect.** Keep local capture active within the storage budget. Replay from the last acknowledged sequence with bounded exponential backoff and jitter. If rotation has discarded unacknowledged records, send an explicit missing-range marker and display incomplete evidence. Report the last observed sequence and expected final sequence at shutdown. A missing final marker leaves the stream incomplete. Worker eligibility follows the control lease policy independently of telemetry freshness.

Proposed defaults for the pilot are one flush every five seconds or 64 KiB, whichever comes first, and a stale indicator after three missed sample intervals. Bound the queue to references into the local log. Reject oversized single records with a diagnostic. Measure wire bytes sent by monitoring itself. During benchmarks use identical collection profiles on both sides and record whether export ran live or after the measured interval.

## Data contract

| Group | Required information |
| --- | --- |
| Envelope | Schema version, cluster, node, session, sequence, role, event kind, UTC, host monotonic nanoseconds, collector version, optional run and request IDs |
| Provenance | Measurement source, scope, unit, collection interval, validity, unavailable reason and coordinator receipt time |
| Manifest | Host profiles, artifact and model hashes, revision, backend and transport, context, batch, warmup, seed, fixture ID, sampler settings, concurrency, observer profile, intended and actual device order |
| Completion | Run outcome, failure stage, cleanup evidence, sequence ranges, gaps, observer errors, dropped counts and excluded samples |

Use allowlisted typed fields. Exclude credentials, raw model data, private prompts, answers, headers, absolute paths and unrestricted stderr. A startup action can expose a redacted argument vector. Export pseudonymous node and link labels, fixture hashes and summary data by default. Apply the same redaction to failures and imports. Locally display the selected interface and address to the operator. Require explicit selection before sharing network identifiers.

### Measuring the right interval

- **Client and gateway.** Match a client request UUID to a gateway request and assign an independent internal ID for retries. Distinguish connection time, queue wait, time to first visible text, time to final byte and completion status. Client timings require a client report or explicit import. A successful HTTP header followed by a broken stream counts as incomplete.
- **Engine.** Record model load, cache reuse, prompt positions evaluated, prompt time, generated tokens, decode time and finish reason. Divide counts by the matching engine interval. Distinguish synthetic benchmark steps/s from text-generation tokens/s. Include sample count, median and p95 when enough samples exist. Keep cold and warm results separate.
- **Worker.** Record allocating and releasing buffers, RPC sessions, accelerator activity, graph and transfer aggregates when the backend exposes them. The existing clean RPC stream has no HTTP ID. Label inference from sequence and timing as correlated. Exact per-request attribution needs validated ID propagation or a dedicated instrumented fixture. Concurrent overlapping requests cannot be assigned by order alone.
- **Network.** Compute directional bit rate as eight times the counter delta divided by elapsed monotonic seconds. Reset the baseline on counter rollback, device changes or restart. Distinguish interface, host TCP, socket, RPC frame and tensor bytes. System traffic can include control messages and unrelated applications. A 20 KiB activation is a measured property of one model and placement. Never infer packet count from write calls or label all interface bytes as activations.
- **Time and causality.** Subtract monotonic times only within one clock domain. Overlay cross-host UTC timelines with an estimate of offset and uncertainty when available. Mark ambiguous order and missing coverage. A four-timestamp control exchange can estimate RTT and clock offset. Path asymmetry limits precision. Avoid claiming one-way latency from unrelated clocks or summing overlapping GPU, CPU and network waits.

## Platform and storage boundaries

The Linux collector reads Linux process, interface and socket data. It has no Windows or WSL detection path. A Windows operator can independently attach a PowerShell host report linked to the run. Native Windows uses its own counter, locking and permission adapters. macOS reports unified memory and pressure separately from discrete GPU memory. Record accelerator-specific counters only where supported. Use ordinary user permissions by default. Denied tracing and missing vendor tools produce explicit availability records. Privileged packet capture and kernel tracing require separate authorization.

Extend the [temporary 5 GB policy](../../Logging/README.md) from one checkout to one shared private root per host. The pilot reserves 2 GB for local logs and 3 GB for central ingestion on the coordinator. A worker can use the full 5 GB locally. Use decimal units. Count central copies, rotated segments and pending writes together under one synchronized quota. Count the coordinator's own local data once. Prefer private local storage outside synced shares. Display usage, projected time to full and warnings at 80% and 95% per partition. When central ingestion fills, pause acknowledgments and show the backlog. On local or total exhaustion reject new runs, report the cause to the terminal, stop the affected supervisor according to the existing policy and surface peer loss. Archive outside the root before retrying. Older sessions require operator cleanup. A later retention policy needs explicit approval. The coordinator is a single point of failure for live views. Local evidence remains available for reconciliation.

## Acceptance and failure exercises

| Exercise | Evidence required |
| --- | --- |
| Run a fixed question on two hosts for a session longer than 15 minutes | Third-device receipt, actual placement, both timelines, samples before and after minute 15, explicit coverage gaps and clean termination |
| Pause telemetry while heartbeats continue, then lose an acknowledgment | Operator sees stale telemetry while control remains healthy. Replay produces one event per identity. Heartbeats and stop commands meet their normal deadlines. |
| Kill the coordinator during batch persistence and restart | Only committed records survive as complete. Replay fills the tail. A revoked peer, a forged node ID and an oversized batch are rejected. |
| Force worker loss and a replacement session | Failed request remains incomplete, lease expiry is visible, session IDs differ and counters restart without negative throughput. |
| Inject clock skew, unavailable GPU fields and unrelated LAN traffic | Views distinguish uncertainty, missing values and interface background traffic from application work. |
| Reduce test quota, rotate while offline and fill the disk budget | Startup refusal and live stop are visible, old sessions survive, lost ranges are marked and retry succeeds after operator archival. |
| Compare matched traces against a clean fixture | Record actual flags, sample gaps, transport mode and overhead for local-only logging and live export. Repeat in alternating order. Exclude controls containing unintended trace events. |
| Export and import on another machine | A second operator reconstructs the setup, matches comparable runs and finds no planted secrets or prompt text. Reimport leaves the same counts. |

## Later work

Once observed cluster size and retention demand justify it, add indexed storage, fleet-wide dashboards and an optional metrics exporter. Keep node and event class as bounded dimensions. Retain individual request IDs in event records to control metric cardinality. Evaluate engine-neutral trace spans for model load, prefill, decode and transfer. Engine-specific CUDA, Metal and RPC details stay in capability-aware adapters.
