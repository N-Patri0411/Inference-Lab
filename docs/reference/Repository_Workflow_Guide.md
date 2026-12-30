# Repository and two-agent workflow guide

> Historical record. See [integrated status](../../STATUS.md) and [current workflow](../handoffs/README.md) for the latest decisions.

## Purpose
This is an implementation guide, not an already-created or synced repository. The PC is the primary coordinating node; both PC and laptop agents do substantial work. Choose repository location and remote only after verifying access and user preference; do not invent a GitHub URL or assume git/SSH authentication.

## Suggested repository layout
```
inference-observability-lab/
  README.md                     # purpose, prerequisites, runbook
  STATUS.md                     # current operational state; lead-owned
  docs/
    hld/                        # approved HLD, source/version reference
    lld/                        # LLD and versioned decisions
    architecture/               # actual topology and boundary diagrams
    adr/                        # decisions with evidence and alternatives
    runbooks/                   # setup, rollback, experiment instructions
    handoffs/                   # per-node handoff templates and updates
  config/
    example.yaml                # placeholders, no credentials or host IP assumptions
  tools/
    preflight/                  # environment and connectivity checks
    experiments/                # run orchestration, result manifests
    collectors/                 # Linux/Windows/GPU observers
    analysis/                   # analysis of recorded data
  transport/                    # project TCP component and tests
  engine/
    README.md                   # upstream source commit and build instructions
    patches/                    # only if chosen integration uses a patch set
  tests/
    unit/ integration/ inference/
  results/
    README.md                   # manifest convention; large results external/ignored
```
This layout is provisional: lead agent adapts after inspecting upstream and records decisions. Don't place a nested clone/submodule or copy upstream source until ownership, license, remote and sync approach are chosen. Don't assume a folder exists.

## Source and version strategy
Pin the exact upstream llama.cpp commit and compatible build flags on both machines. Choose a fork, patch series, or submodule only after verifying reproducibility and source/remote access. PC lead records the decision and tests checkout/build. Preserve licenses and attribution. Keep model binaries, logs with sensitive data, credentials, local environments, build outputs and large packet captures out of Git. Store allowed raw results in per-host/per-run external artifacts with digest and sanitized manifest as appropriate.

## Shared status versus journal
STATUS.md is current operational state: next action, actual tested configuration, known blockers, evidence, latest commit, relevant service state and rollback. PC agent is its single writer/integrator. The Notion Network Journal is a dated learning record: question, observations, interpretation, limitations, surprise and next question. A later configuration change should update STATUS while leaving earlier journal observations intact.

## Coordination without assumed live agent connection
Each local chat is bound to its own machine and permissions. Shared context comes from synchronized commits/files and the Notion page if accessible, not a promise that sessions see each other's conversation. Laptop agent works on an agreed branch or separate handoff file; it reports commit hash, exact paths, environment, results and dirty state to the PC agent via the user or a genuinely available shared channel. PC lead reviews, integrates and updates STATUS. Do not edit the same working tree from two sessions without explicit coordination.

## Suggested task sequence
1. PC lead inspects actual repo and host state; laptop agent inventories its host. Capture current WSL/Docker processes and the existing proxy baseline.
2. Agree on how to synchronize files and choose a safe remote. Don't push, publish, create an external repository or change access unless authorized.
3. Prioritize mirrored networking with scoped firewall and Hyper-V rules, preserving .wslconfig and rollback; avoid interrupting active WSL/Docker work unannounced.
4. Repeat throughput runs, capture per-node observations and distinguish old proxy baseline from mirrored results.
5. Verify both GPUs and a secure RPC isolation plan. Pin upstream llama.cpp and one compatible model; run an unmodified, correct multi-node baseline.
6. Inspect the pinned RPC path and prove runtime intermediate-data transfer before designing integration. Implement/test custom framed TCP separately, then integrate and validate real model-data traffic.
7. Add question-driven observability and evaluate the modified path against the baseline. Record measured limitations and observer overhead.

## Git and artifact handoff
Before switching branches or pulling, inspect status and protect uncommitted edits. Use separate feature branches or clearly partitioned paths; record commit SHAs. Do not commit credentials, model weights, environment files or sensitive traces. Integrate via reviewed changes, not force pushes. Record command, current mode, selected IP and results per run; no assumed shared clocks. If shared storage is unavailable, exchange a concise handoff and exact files through a user-approved route.

## Open implementation decisions
PC lead owns upstream pin, model/quantization selection, actual RPC/tensor boundary, custom protocol framing details and comparison harness. Laptop agent owns laptop build/device capability and per-node collection. Both own mirrored networking/security verification; unresolved blockers are documented. Escalate to the user if an evidence-based solution would change llama.cpp, required real intermediate data, materially broaden exposure, cause irreversible risk or require unavailable authorization.
