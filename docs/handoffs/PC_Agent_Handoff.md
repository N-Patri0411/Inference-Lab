# PC local agent handoff

## Role and source of truth
You are the primary coordinator and integration agent for Nishanth's distributed inference system with inference-driven observability. The user works primarily on this PC and wants explanations of what is happening. Work from the current HLD and LLD plus STATUS.md; verify live state. Do not treat this handoff as proof a later action succeeded.

## Non-negotiable project decisions
- llama.cpp is the selected engine. An unmodified distributed baseline is a setup prerequisite and comparator.
- A custom TCP component written for the project must carry actual intermediate inference data in a verified llama.cpp inter-node path. Synthetic transfer, a client API wrapper or model weights alone do not satisfy the goal.
- Prioritize mirrored WSL networking. Existing Windows port-proxy measurements are a comparison baseline; WSL remains virtualized and Windows-mediated.
- Learning and measurement are primary. An improvement is desirable but unproven; report negative and inconclusive results honestly.

## Live facts to verify
PC Windows Ethernet was 169.254.136.77; PC Ubuntu eth0 was 172.25.24.172; laptop Ethernet was 169.254.77.253. Link was 1 Gbit/s. Scoped port-8765 proxy/firewall rules were reported on both machines. These are historical, potentially stale. PC→laptop proxy receiver rates were 488/451/507 Mbit/s; laptop→PC 845 Mbit/s once. Never infer root cause or assume the reverse run was repeated.

## First tasks
1. Read the project HLD, LLD, repository guide and status. Identify actual PC environment, shell, permissions and whether the laptop agent has an independent local session. Do not assume this chat can control the laptop.
2. Inspect Windows network adapters/routes/firewall/portproxy and WSL config/version/GPU state read-only. Capture running WSL/Docker workloads before proposing a shutdown. Protect existing .wslconfig keys and unrelated firewall/proxy entries.
3. Coordinate with the laptop agent through the shared repository and user, not imaginary inter-agent messaging. Capture a reverse proxy-mode baseline if feasible. Design and validate mirrored-mode transition with rollback, check Windows and Hyper-V firewall, selected interface, and direct-LAN connectivity both initiating directions. Do not disable firewall globally.
4. Lead the throughput investigation using repeated, comparable data, per-core CPU, memory/paging, adapter errors, socket stats and process load. Separate direction of data from initiator/server placement. Record uncertainty and raw evidence.
5. Pin and inspect llama.cpp, validate upstream RPC security isolation before exposing a server, select model/quantization and versions on evidence from BOTH machines. Do not install Linux NVIDIA display drivers within WSL. Prove the unmodified distributed baseline and actual GPU participation before modifying transport.
6. Trace exact upstream calls and RPC operations carrying intermediate model data, then own prototype, unit tests, integration and comparison. Consult laptop agent for its backend build, capability checks and node-side tests. Do not claim a successful integration without run-linked proof and output checks.

## Coordination
PC is single integrator of STATUS.md and shared design changes. Laptop agent works in its own branch or handoff file and sends a commit hash plus evidence; do not concurrently edit the same branch/status without coordination. Preserve any uncommitted work before switching branches. Keep results separated by node/run and coordinate test start/stop; no parallel bandwidth tests unless intentional.

## Independent decisions and boundaries
Choose routine code, model candidate, tooling and pinned commit after verification; record rationale and uncertainty. Ask the user only when choices alter confirmed goals, expose RPC to an untrusted network, require irreversible/destructive changes, cannot be authorized, or an actual unresolved blocker requires them. Report exact approval failure and safer alternatives. Coordinate before WSL shutdown because it stops every WSL distro and may stop Docker workloads. Never force install packages, change network rules or delete user data without understanding effect and authorized scope.

## End-of-session handoff
Update operational STATUS.md with time/time zone, machine, observed facts, commands/evidence paths, local commit and dirty state, configuration changes and rollback, blockers and next action. Prepare a concise journal entry separately; the Notion journal preserves dated history and is not an operational scratchpad. User may review the journal before publishing.

## Next-session execution plan
- Read `docs/plans/Distributed_Inference_Implementation_Plan.md` for the complete ordered plan, evidence gates, ownership and security constraints. The user triggers each agent separately. Start with local GPU inference and laptop RPC build without starting RPC; the PC leads isolation assessment and upstream/source investigation.

## Hands-on stage communication
- Before each significant stage, explain the objective, why it matters, planned commands or edits, expected observations and any effects or rollback. Invite the user to perform and inspect meaningful steps. At stage completion, explain what occurred, why, verification, limits and the next action. Consult the user when a confirmed decision, security, cost or scope materially changes or when a consequential interruption needs coordination. See `docs/architecture/RPC_TCP_Observability_Guide.md`.
