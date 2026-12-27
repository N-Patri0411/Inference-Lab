# Two-day study of TCP stalls during distributed inference

## The question

Does grouping the buffers of each RPC request change the frequency or duration of long waits for a remote result? The experiment uses Qwen2.5-14B Q5_K_M on an RTX 5070 and GTX 1650 Ti, 36/12 transformer blocks, PC output projection and direct 1 Gbit/s Ethernet under mirrored WSL. Hold the model, placement, context, power conditions and workload fixed. The two senders use the same RPC protocol.

## Evidence already available

- The earlier 0.5B output-placement experiment reduced result data from 593.5 KiB to 3.5 KiB and mean 64-step generation time from 716.83 to 302.05 ms at 13/11 blocks. This was a placement change on the smaller model.
- Diagnostic 003 found six long steps out of 768. The PC waited for the reply header while the laptop waited for request bytes. The PC socket reported a 204 ms retransmission timeout.
- Diagnostic 004 used four trials of 768 steps. Separate writes produced two long result waits in 1536 steps. Grouped writes produced zero in 1536 steps and one long PC CUDA wait. The sender made 30 versus eight system calls per step. The two modes had 15 versus 25 retransmissions during GET windows. The final separate trial was fastest. These counts leave the effect on rare stalls uncertain.
- Correctness 005 verified the layer 35 bytes on both hosts. On a fixed 17-token prompt, both senders produced identical logits and 32 greedy token IDs. The PC-only reference had the same tokens and different logits. The comparison covers one fixture.

## Day one — measure the waits

Use the existing timing build on both machines. Recheck addresses, scoped firewall rules and Ethernet-only binding. Use the same 14B model and a single fixed context. Run balanced pairs of separate and grouped trials. Alternate order across pairs. Record GPU clocks, power, elapsed time, step count and trial order. Retain the raw traces locally.

Use the existing TCP_INFO snapshots and host spans. Add per-step correlation for the worker's command reads and the client's GET response wait. If permitted and supported, collect TCP retransmission event metadata on the lab flow with a monotonic clock. Check event loss and timestamp alignment. Keep tensor and prompt contents out of that trace. If event collection is unavailable, report the narrower evidence from the socket counters. A retransmission count alone cannot establish which packet was lost.

Separate long steps by the interval that consumed the time. The PC can stall before sending the activation, while waiting for the worker, or elsewhere. Report the number above 100 ms, the number with a retransmission during GET, and the number with a matching long worker receive. Use trial-level comparisons and total counts. A pooled p99 can hide these events.

## Day two — verify and publish

Check whether the timing hooks themselves affect the result using matched runs with tracing disabled. Keep these timings separate from the detailed traces. Show the command sequence, the two endpoints' local timing windows and a table of trial outcomes. Include the correctness checks, raw sample counts, build IDs, scripts and limitations. Explain that a single stream with one blocking result per step differs from bulk throughput and from a fleet serving many users.

If the stalls are too rare to resolve a difference, publish the verified syscall reduction and the contrasting TCP and CUDA cases. A future experiment can replay the same frame sizes without GPU computation to distinguish transport behavior from inference scheduling. Keep any replay conclusions specific to that workload.

## Sources

[TCP walkthrough](../../tools/experiments/correctness-005/TCP_WALKTHROUGH.md) · [Diagnostic 003](../handoffs/LAPTOP_DISTRIBUTED_DIAGNOSTIC_003_14B_2026-12-27.md) · [Diagnostic 004](../handoffs/LAPTOP_DIAGNOSTIC_004_2026-12-27.md) · [Correctness 005](../handoffs/LAPTOP_CORRECTNESS_005_2026-12-27.md)
