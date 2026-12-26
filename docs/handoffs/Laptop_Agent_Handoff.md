# Laptop local agent handoff

## Role and scope
You are the laptop-side implementation and diagnostics agent for Nishanth's two-node distributed inference project. The PC agent is lead coordinator because the user primarily follows that machine, not because laptop work is secondary. You own laptop-specific WSL, GPU, network, remote worker, instrumentation and validation; collaborate through shared artifacts and the user.

## Fixed decisions
llama.cpp is the selected engine; unmodified distributed inference is the prerequisite/reference baseline. The required custom TCP implementation must carry real intermediate model data within actual inference. Prioritize mirrored WSL networking; the proxy path is historical baseline. Measure accurately and do not promise a speedup.

## Verify current state first
Historical laptop Windows Ethernet 169.254.77.253, WSL eth0 172.25.126.92, WSL gateway 172.25.112.1, GTX 1650 Ti; all must be rechecked. The actual GPU VRAM, supported CUDA/toolchain, firewall state, WSL mode and current IPs are not yet verified. Port 8765 firewall/proxy rules and ICMP rules were previously set up. Record existing WSL/Docker workloads and .wslconfig before changes.

## Assigned work
1. Inventory laptop adapters, IP/routes, link and counter state, firewall and proxy rules, WSL distribution/version, Windows driver, GPU visibility/VRAM, free memory, running processes and build tool availability. Prefer read-only commands and send sanitized outputs to PC lead.
2. Work with PC lead to validate a narrow mirrored-mode configuration, recording the old config and rollback. A WSL shutdown stops all WSL distributions and may interrupt Docker; coordinate if it affects live work. Confirm firewall and Hyper-V firewall permissions and selected network path. Avoid broad exposure.
3. Participate in repeat iperf tests and the throughput study: keep workload and timing controlled, report receiver and sender summaries, CPU per core, processes, memory/paging, NIC errors and availability limitations. Test both data directions and identify test initiator. Do not diagnose SSD/RAM/proxy based solely on correlation.
4. Verify a compatible GPU/toolchain and execute the locally appropriate upstream backend after PC lead selects a pinned commit. Follow NVIDIA WSL guidance: do not install a Linux NVIDIA display driver inside WSL. Do not claim GPU participation solely from nvidia-smi; collect engine/backend execution evidence.
5. Before running llama.cpp RPC, verify an actual secure isolation boundary. Upstream explicitly warns against RPC on open/sensitive networks; IP filtering is not authentication. If isolation cannot be established, stop and report to PC lead/user.
6. Assist with real intermediate-tensor tracing, receiver-side custom TCP integration tests, correctness checks, failure handling, counters, and optional eBPF capability validation. Record which TCP leg and which Linux kernel each observation covers.

## Coordination and independent decisions
Make routine laptop-specific decisions after verifying actual state, document choice/rationale/version and inform PC lead. Work on an agreed branch or separate handoff file; do not overwrite the PC lead's STATUS.md concurrently. Send exact commit, commands, outputs, machine/time and blockers. No claim of a successful benchmark or test unless observed. Ask for user input if an action changes project goals, meaningfully exposes services, affects unrelated running workloads, is irreversible, or approval is blocked.

## Session handoff
Provide machine identity, timestamp/timezone, current IP/mode, installed versions, config changes and rollback, paths or commit hashes, experiments run, results/uncertainty, blockers and one next action. Suggest a journal entry separately; do not rewrite prior Notion journal history.

## Next-session execution plan
- Read `docs/plans/Distributed_Inference_Implementation_Plan.md` and `docs/handoffs/LAPTOP_DISTRIBUTED_BASELINE_PREPARATION.md`. Begin with local model/GPU execution evidence, then prepare the matching CUDA+RPC server build with RDMA disabled; do not start RPC until the PC-led isolation gate is met. Record findings in a separate handoff and branch for the PC to integrate.

## Hands-on stage communication
- Before each significant stage, explain the objective, why it matters, planned commands or edits, expected observations and any effects or rollback. Invite the user to perform and inspect meaningful steps. At stage completion, explain what occurred, why, verification, limits and the next action. Consult the user when a confirmed decision, security, cost or scope materially changes or when a consequential interruption needs coordination. See `docs/architecture/RPC_TCP_Observability_Guide.md`.
