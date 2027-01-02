# Expansion delivery plan

[Design](Design.md) · [Features and requirement mapping](Features.md) · [Network labs](Networking.md) · [Platform matrix](Platforms.md) · [Telemetry](Observability.md)

## Planning assumptions

Each numbered phase is one sprint. Budget ten working days for one lead developer with agent assistance, including two days for failure testing, documentation and a recorded demo. Eighteen sequential sprints imply 36 working weeks of capacity. This is an initial sizing model. Re-estimate after the first two sprints using actual time, access to devices and review pace. A part-time schedule changes calendar time. Treat hardware-dependent qualification as a separate queue. Do not spend an entire sprint waiting for a machine.

Advance all OS providers against shared fixtures. Implement the Windows PowerShell entry first and keep the Linux archive free of Windows dependencies. Use the current pair for integration, one compute role per physical machine. In parallel, run macOS and Linux contract tests on available runners. Require actual hardware before advertising GPU support. A release may ship fewer certified combinations than its development targets.

**First decision point** after sprint 3. Can a contributor identify the right GPU and explain the selected route on every supported inventory platform? **First managed inference** after sprint 13. **Reviewable cluster pilot** after sprint 16. Discovery and clean-room reproduction follow in sprints 17–18.

## Sprint backlog

Each row specifies one demonstration. The requirement IDs and acceptance details live in the linked feature specification. Start a sprint only after its listed inputs are available.

| Sprint | Inputs | Build and demonstrate | Evidence at review |
|---|---|---|---|
| 1. Freeze the reference | Existing launchers | Complete one live supervised chat on the current pair, save the shutdown record, define the versioned inventory, error and event envelopes and a fixture runner. F01 F03 F17 | Third-client timings, actual placement, scrubbed example records and a schema rejection. If hardware is blocked, record the failure and keep the live gate open. |
| 2. Windows inventory | 1 schema | Native PowerShell read-only command, CUDA and storage probes, route/source resolution and external host-policy report. F01–03 | Compare Ethernet up/down and a missing-tool fixture. Inventory of a stopped guest leaves it stopped. |
| 3. Portable inventory | 1 schema, 2 examples | Linux and macOS adapters, JSON parity checks, unified-memory model and deduplication of physical devices. F01–03 | Run the identical Linux artifact on both guests. Replay macOS fixtures and record native verification status. |
| 4. Runtime selection | 3 | Define the release manifest and trust roots. Resolve a pinned engine from profile inputs and verify a local bundle. F04 | Correct package for each fixture, bad signature and wrong GPU architecture rejected. |
| 5. Prepare and cache | 4 | Stage, verify, activate and roll back user-local bundles. Import a model manifest separately. F05–06 | Interrupt a transfer, run offline, retry, simulate full disk, corrupt one shard and count repeat-download bytes. |
| 6. Supervise local GPU execution | 5 | Extract the engine adapter and process ownership checks. Exercise a small fixture on available devices. F07 | Executable identity, GPU allocation, output, wrong-backend rejection and cleanup after child failure. |
| 7. Discover and pair peers | 3, 6 | Create cluster, discover using mDNS, exchange verified identities, apply default resource budgets, open a persistent control session and revoke a peer. F08 F16 | Automatic join, manual fallback with multicast blocked, rejected impostor, rotated credential and refused old session. |
| 8. Membership under failure | 7 | Heartbeats, leases, reconnect, state persistence and command deduplication. F09 | Simulate delayed acknowledgments, partition, same-ID impersonation and restart. Check a duplicate start produces one child. |
| 9. Prove the data path | 8 | Automatic path selection, endpoint policy, route freshness, challenge listener, negative check when available and rollback. F10 | Record successful cable path, denied Wi-Fi access or documented policy-and-topology-only exception, occupied port and cable-loss refusal. Close every test listener. |
| 10. Explain a placement | 5, 6, 9 | Single-model estimator, contiguous cuts, per-device budget and operator plan approval. F11–12 | Show local versus 36/12 at short and 16K context, impossible budget, invalidated approval and past peak comparison. |
| 11. Launch a distributed run | 8–10 | Reserve devices, start one worker, load the model, verify assignment and coordinate rollback. F13 | Success plus deliberate output-device mismatch, busy GPU and worker-start failure. Inspect ports and allocations after cleanup. |
| 12. Stop and recover | 11 | Drain, peer loss, stale lease, bounded recovery queue, explicit client retry, restart reconciliation and fresh attempts. F14 | Interrupt generation, test queue expiry, cancellation and full capacity, kill a coordinator in a controlled fixture, join a late peer and prove bounded cleanup. |
| 13. Serve a third device | 11–12 | Integrate existing CLI and HTTPS service with managed placement, client credentials, one-slot admission and cancellation. F15 | Two-turn authenticated chat, rejected anonymous request, bounded recovery queue, interrupted stream with explicit retry and credential rotation. |
| 14. Central collection | 8, 13 | Export bounded batches over separate mTLS, commit and acknowledge, replay gaps and share quota. F17–18 | Pause the sink, recover, inject duplicate batches, simulate quota exhaustion and verify heartbeats continue. |
| 15. Operator console | 14 | CLI/JSON views for membership, placement, resource timeline, links and comparisons. Add historical import and redacted export. F19 F21 | Reconstruct a warm request, show an ambiguous trace, import twice and scan export for sensitive fields. |
| 16. Verify transport and overhead | 15 | Run controlled upstream and grouped fixtures, validate hashes and outputs, vary instrumentation independently. F20–21 | Matched run bundle, collector overhead distribution and explicit limits on causal claims. |
| 17. Discovery hardening | 7–9, 15 | Expand discovery tests across interfaces and platforms, investigate qualified short-code pairing and refine diagnostics. F16 | Compare a working LAN, blocked multicast and spoofed advertisements. Capture discovery latency and bytes. Record short-code feasibility. |
| 18. Release rehearsal | 1–17 | Second operator installs from approved bundles, runs a fixture and ordinary chat, exports and cleans up. F22 | Setup transcript, intervention count, supported role matrix, failed combinations, rollback, versioned guide and issue list. |

## Qualification queue

Schedule each available item as one extra sprint when its hardware and prerequisite builds exist. A failed capability probe produces a documented boundary and a separately sized remediation task. The 18-sprint pilot estimate covers the reference pair. It excludes this physical qualification queue.

| Sprint unit | Entry condition | Exit evidence |
|---|---|---|
| Native Windows CUDA | Windows packages available on two PCs | User-local install, Windows process cleanup, listener checks, GPU fixture and native pair. |
| Native Linux CUDA | Borrowed or contributed native host | Same Linux artifact as the guests, driver compatibility and directed native/guest results. A native pair requires a second Linux host. |
| Apple silicon | Access to a Mac with supported build | Metal fixture, memory pressure and permission tests, signed distribution feasibility and first mixed peer handshake. |
| Cross-platform pair | Two locally qualified devices | Repeat once per pair and backend. Exercise each role direction independently with the platform matrix. Split a blocked direction into its own follow-up. |
| Three compute hosts | Two qualified workers plus a coordinator on a private fabric | Test a two-worker plan, enumerate actual socket peers, compare worker order, remove one worker and inspect cleanup. Repeat per topology. |
| Multi-cluster view | Two independent coordinators with exported runs | Query both clusters by ID, distinguish duplicate node labels and demonstrate access scoping before enabling live federation. |

## Evidence standard

- Before work, publish the objective, decisions under review, affected interfaces and expected side effects. Keep a written baseline and a failure fixture. Obtain approval for individual privileged changes.
- Close each sprint with an executable demo, regression results, versioned schema or migration notes where needed, sanitized run evidence, operator explanation and unresolved risks. Record unsupported cases separately from failures. Keep the integrated record on main and optional laptop reports in the established handoff directory.
- For timing comparisons, fix builds, model shards, seed, prompt, context, batch, devices, warmup and network path. Counterbalance order. Start with three paired runs for exploration, publish individual results and add repetitions based on observed variation. Log the actual settings and exclude contaminated controls with reasons. Distinguish cold start, prefill, warm first text, decode and end-to-end time.
- Record setup duration, download volume, manual interventions, command retries, observed cleanup time, missing observations and storage growth. Set performance budgets after collecting this baseline. Correctness, isolation and repeatable recovery gate the release.
- When scope grows, split a sprint at a demonstrable boundary. Revisit the forecast instead of dropping failure tests.

## After the pilot

Prioritize a second engine adapter or verified peer distribution according to measured portability and package-transfer costs. For a networking study, compare single-source, cached and multi-source chunk transfer under controlled loss and churn. Then investigate contention-aware placement, multiple replicas, request queueing, secure relays and coordinator recovery. Require separate design reviews for shared internet operation, fault-tolerant KV migration and multi-tenant scheduling.
