# Distributed inference lab • current high-level design

This revision updates the [original Word design](Distributed_Inference_Lab_High_Level_Design_Revised.docx) for the Phase 7 implementation. The research question is how model placement changes network traffic, latency and usable model capacity.

```mermaid
flowchart LR
  C[LAN chat clients] -->|Pinned HTTPS and bearer key| G[PC gateway]
  G -->|Private loopback HTTP| P[PC llama-server]
  P --> A[RTX 5070]
  P <-->|RPC over direct Ethernet| W[Laptop RPC worker]
  W --> B[GTX 1650 Ti]
  G -. events .-> L[PC logs]
  P -. timings .-> L
  W -. events .-> R[Worker logs]
```

## Boundaries and decisions

- The PC owns sampling, output projection and the public-facing lab endpoint. Clients need a profile and LAN reachability. Keeping a single inference slot makes cache use and trace matching easier to interpret.
- Each machine launches its own service. Startup verifies the expected network path. The operator establishes isolation separately. Both hosts and local processes must be trusted. No client should be able to reach RPC over Wi-Fi.
- Mirrored networking avoided the prior Windows proxy path and sustained about 940 Mbit/s in both directions. That bulk result sets a comparison point. It cannot predict token latency.
- Layer placement provides additional usable GPU capacity. Keeping the vocabulary projection on the PC reduces return traffic. A clean upstream build supplies the reference. A separate grouped sender experiment carries real model data using the same RPC framing.
- Each host owns its logs. Correlate by run, order and timing. Keep client text and credentials outside shared evidence. Compare instrumented and clean runs separately.

## Scope

The two-host experiment demonstrated distributed text generation and remote access. See the [study](../article/Distributed_Inference_Network_Study.md) for measured limits. The new launch workflow needs hardware acceptance. Dynamic discovery, scheduling, fault recovery, stronger worker authentication, tensor parallelism and expert routing remain future work. Start expansion with [inventory requirements](../requirements/Cluster_Requirements.md).
