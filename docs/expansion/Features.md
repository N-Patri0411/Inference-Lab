# Expansion feature specification

Proposed operator experience. Command names below describe the intended CLI. For the runnable application use the [current launcher instructions](../../server/README.md). Every row maps to the [requirements draft](../requirements/Cluster_Requirements.md) and a [delivery sprint](Sprints.md).

## A first session

1. Install the agent locally on both machines. Run `lab inspect --peer ADDRESS --json` on each. Review available devices, selected routes, missing dependencies and permission evidence. Inventory works before pairing.
2. Create a cluster on the desktop. Automatically discover it from the worker, verify both fingerprints through an independent trusted channel and approve the machine. Its detected GPUs become eligible under a conservative budget. Use an explicitly selected interface. Keep the client network separate.
3. Run a network check with a disposable listener. Select a verified runtime and import the coordinator's model manifest. Review the proposed downloads, local paths and any operator actions.
4. Ask for a 16,384-position plan with one inference slot. Compare a local option with a split option. Inspect the budget and exact traffic path. Approve a plan by ID and launch it.
5. Watch the placement and resource readings in one console. Transfer the generated chat profile privately. Ask two questions from a third device and correlate both responses with worker activity.
6. Drain, export a sanitized report, stop and verify resource release. Repeat from the same manifests and measure how much setup work was reused.

## Setup and installation

| Feature and owner action | Required behavior and evidence | Requirements | Sprint |
|---|---|---|---|
| F01 Inspect a host | Report schema version, timestamp, OS, CPU architecture, GPU IDs, backend/driver, total and free memory, disk, tools, permissions, interfaces and selected source/route. Every field carries source, unit and availability. Missing tools and denied access yield partial reports. | R01 D01 | 1–3 |
| F02 Explain host boundaries | Separate Windows report for stopped guests, host GPU and network policy. Identify duplicate GPU ownership. Exercise Linux in a clean environment without Windows executables. Support unified-memory reporting on macOS. | R01 R12 D01 | 2–3 |
| F03 Preview and approve | All mutations display target, reason, command or operation, privilege, expected effect, rollback and postcheck. Mark unknown policy as blocked. Operator may skip an optional capability. | R12 D01 | 1 onward |
| F04 Resolve a runtime | Select OS, ISA, acceleration backend, device architecture, runtime libraries, RPC revision and transport. Show unsupported combinations. Verify a trusted release manifest and artifact digest before execution. | R04 D02 D05 | 4 |
| F05 Prepare and recover | Support local bundle and approved online source, private cache, size checks, staging, interrupted download retry, atomic activation and rollback. A repeat install transfers zero unchanged bytes. | R04 D02 D03 | 5 |
| F06 Register model | Import license, source revision, shard order, sizes, hashes and tensor metadata. Verify complete set. Show coordinator disk cost and estimated worker load traffic. Refuse corrupt or unapproved inputs. | D04 R05 | 5 |
| F07 Prove local execution | Local fixture on each host with a fitting model. Check actual GPU placement, runtime dependencies and cleanup. Label fallback and disqualify an unintended CPU path. | R04 D05 | 6 |

## Membership and run management

| Feature | Acceptance condition | Requirements | Sprint |
|---|---|---|---|
| F08 Create, join, list, revoke | Operator owns a cluster ID. Enroll by mutual certificate pins, approve a machine once, apply safe resource budgets and reject replay, wrong cluster and changed keys. Revoke, rotate and re-pair under explicit approval. | R02 R12 | 7 |
| F09 Monitor peers | Show last contact, boot ID, endpoint, lease, capabilities and readiness separately. Revalidate after address changes. Exclude stale nodes and fence superseded commands. | R02 R10 | 8 |
| F10 Validate network | Select a verified Ethernet path when available, validate Wi-Fi fallback, endpoint, policy and harmless listener. Test an independent rejected path when available; allow documented policy-and-topology evidence when unavailable. | R03 R12 | 9 |
| F11 Calculate fit | Show model, cache, scratch, reserve and observed free bytes per device. Enforce prompt plus generation limits. Reject impossible budgets, stale readings and duplicated GPUs. | R05 | 10 |
| F12 Preview plan | List feasible cuts, device order, backend, expected links, output location, uncertainties and rejection reasons. Capture immutable plan ID. Reproduce 36/12 where feasible. | R06 R12 | 10 |
| F13 Reserve and launch | Limit operations to approved artifacts. Reserve devices, start workers and coordinator, verify GPU and context, compare actual placement, expose chat last. Release everything after a partial failure. | R06 R07 D05 | 11 |
| F14 Drain, stop, recover | Keep late arrivals out of current placement. Pause dispatch during recovery and hold new requests in a bounded cancellable queue. Expire lost workers, mark interrupted streams, reconcile after restart, require fresh planning before retry. | R03 R07 R10 | 12 |
| F15 Serve a question | Authenticated streaming CLI, private profile generation and rotation, history reset, first text, completion reason, timeouts, one slot and explicit busy response. Verify isolation from a third device, unauthorized rejection and worker participation. | R08 | 13 |
| F16 Discover nearby peers | Automatically discover local service advertisements on selected interfaces from the first paired release. Verify an impostor never enrolls and direct addressing works with multicast disabled. | R02 R03 | 7, 17 |

## Observability and reproducibility

| Feature | Acceptance condition | Requirements | Sprint |
|---|---|---|---|
| F17 Emit consistent events | Versioned run, attempt, cluster, node, connection, request and sequence identifiers where available. Sample through shutdown. Capture placement, engine, CPU, GPU, memory, interface and socket coverage. Record gaps. | R11 R12 | 1, 14 |
| F18 Collect centrally | Authenticate source, isolate telemetry traffic, bound queues, replay after disconnect, deduplicate, handle partial writes and enforce private storage quotas. | R10 R11 | 14 |
| F19 Inspect and compare | Live CLI and JSON views for setup, membership, plan versus actual, link direction, run timeline and comparable trials. Show missing data, clock uncertainty and observer mode. | R11 R12 | 15 |
| F20 Verify transport | Clean and grouped variants with matched builds, inputs, context and observer controls. Compare boundary hashes in instrumented runs, output IDs and logits. Fail when required evidence is missing. | R09 D05 | 16 |
| F21 Export a run | Redacted manifest, provenance, public fixture, observer settings, operating limits, findings, failures and reproduction instructions. Import historic logs with missing fields labeled. | R11 R12 | 15–16 |
| F22 Publish compatibility | Clean-install replay by a second operator. Record setup time, manual steps, download bytes, role pair, transport and limitations. Classify each combination as passed, failed or awaiting hardware. | R01–R12 D01–D05 | 18 |

## Decisions to review before implementation

- Initial operator owns both hosts. Each agent is launched locally. System service installation and unattended enrollment require separate decisions.
- First pilot serves one active chat sequence. Busy behavior outside recovery remains for the serving review. During path recovery, hold new requests in a bounded, cancellable queue with a deadline. Return a retryable error on exhaustion or expiry. After streaming begins, an interrupted response is marked incomplete and the client offers an explicit new attempt.
- Proposed product defaults include a five-second heartbeat, a 30-second lease, a five-second sampler and a shared 5 GB private log root per host. Test these defaults under contention before promoting them.
- Record exact token equality for deterministic reference runs. For a new backend or quantization, document fixture-specific numerical bounds before grading. Retain the original measurements for comparison.
- A release can advertise only combinations with physical qualification evidence. A platform with passing simulated fixtures remains a development target.

## R01 output example

Example output fragment for an unplugged cable, using illustrative values.

```json
{
  "schema": 1,
  "observed_at": "2026-12-30T12:00:00Z",
  "route": {"peer": "169.254.77.253", "source": "192.168.1.39", "interface": "Wi-Fi", "method": "Find-NetRoute"},
  "gpu": {"free_bytes": null, "status": "denied", "method": "CUDA"},
  "rpc_readiness": "blocked",
  "reasons": ["unexpected_interface", "memory_unknown"],
  "next_action": "Reconnect Ethernet and recheck device access."
}
```

An unreachable peer may instead produce no route. Capture the actual result. R01 stays read-only and performs no active network connection. A passing inventory allows the next checks. Only R03 can validate listener scope. The owner approved the [R01 contract](../requirements/Cluster_Requirements.md#51-r01--approved-inventory-contract), including local identifiers, opt-in redacted exports and report age. A placement-specific freshness threshold remains to be decided.
