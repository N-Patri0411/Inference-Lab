# STATUS.md — current operational handoff

> Historical record. See [integrated status](../../STATUS.md) and [current workflow](../handoffs/README.md) for the latest decisions.

> Template populated from conversation; all IPs and service state are historical until rechecked. PC lead is the single integrator. This file is not the Notion journal.

## Mission and fixed decisions
- Build a distributed inference system using llama.cpp with inference-driven observability.
- Unmodified distributed llama.cpp is a prerequisite and comparator. Our custom TCP component must carry verified actual intermediate model data during inference.
- Prioritize WSL mirrored networking; the existing NAT/Windows port-proxy path is a baseline. Windows remains involved. A standalone TCP test is not the final milestone.
- PC agent leads coordination and integration; laptop agent owns significant laptop-side work. No automatic cross-chat state sharing assumed.

## Last verified historical observations
- Ethernet: 1 Gbit/s physical link negotiated on both hosts. Windows Ethernet PC 169.254.136.77; laptop 169.254.77.253. WSL PC 172.25.24.172; laptop 172.25.126.92. All may change.
- Port 8765 scoped firewall and port-proxy rules were configured in both directions; PC-initiated HTTP/heartbeat reached laptop WSL; laptop-initiated iperf reached PC WSL. Mirrored mode has not been validated.
- Proxy iperf receiver: PC→laptop 488, 451, 507 Mbit/s; laptop→PC 845 Mbit/s once. Cause unknown. Two more reverse runs were planned, not recorded as done.
- Engine pin, model, GPU VRAM/driver compatibility, secure RPC isolation, and custom transfer boundary: NOT VERIFIED. No distributed inference or engine modification has been demonstrated.

## Current next action
PC lead: read HLD/LLD and handoffs, inspect live PC state, coordinate laptop inventory and preserve existing proxy baseline. Before changing WSL mode, identify all running distributions/Docker workloads, back up the existing .wslconfig and document rollback. Validate mirrored mode and scoped firewall on both hosts. Retest both directions and perform the throughput study.

## Blockers / decisions
- PC lead: choose an exact upstream commit and model after evidence from both hosts.
- Laptop agent: report WSL GPU visibility, VRAM, compatible toolchain and node-specific constraints.
- Both: establish actual secure RPC isolation; upstream warns against open-network RPC.
- Lead: identify a pinned RPC operation carrying intermediate runtime model data and demonstrate real integration, not weights or synthetic data alone.

## Session update template
- Date/time and time zone:
- Machine / agent:
- Observed state and relevant addresses:
- Work completed and verification:
- Source commit / branch / dirty state:
- Configuration changes and rollback:
- Evidence paths / result manifest:
- Blockers / uncertainties:
- Next action and owner:
