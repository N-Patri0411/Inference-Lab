# Observability evidence index

| Question | Evidence | Scope |
|---|---|---|
| Was the link usable? | [Mirrored network](../docs/handoffs/LAPTOP_MIRRORED_NETWORKING_2026-12-25.md) and [study](../docs/article/Distributed_Inference_Network_Study.md) | Sender measurements of 941.754 and 938 Mbit/s. Reverse receiver interval was short. |
| Did activations cross? | [14B trace](../docs/handoffs/LAPTOP_DISTRIBUTED_DIAGNOSTIC_003_14B_2026-12-27.md) | 768 measured steps and warmup. Named 20,480-byte transfers each way. |
| What caused stalls? | [Diagnostic 004](../docs/handoffs/LAPTOP_DIAGNOSTIC_004_2026-12-27.md) | Two GET windows coincided with retransmissions. Another delay included 182 ms in PC synchronization. |
| Did grouping preserve data? | [Correctness](../docs/handoffs/LAPTOP_CORRECTNESS_005_2026-12-27.md) | Sender and receiver activation hashes matched on the fixed fixture. |
| What was the tracing cost? | [Matched study](../docs/article/Distributed_Inference_Network_Study.md) | One valid pair measured +0.10%. Two other controls retained snapshots. Collector effects varied. No zero-overhead conclusion. |
| Did the model fit? | [Q5 long](../docs/handoffs/LAPTOP_CAPACITY_006_Q5_LONG.md) | 16,384 positions, 12,679.63 MiB GPU allocations including compute. |
| Did the worker execute the live request? | [Worker evidence](../docs/handoffs/LAPTOP_CLIENT_008.md) | 47 matched transfer pairs. Timed collectors ended after 900 samples. Standalone GPU capture reached 3,153 MiB. |

The [runbook](../docs/plans/Lab_Closeout.md) records artifact locations. Sanitized results are published here. Historical raw captures remain on their respective machines.
