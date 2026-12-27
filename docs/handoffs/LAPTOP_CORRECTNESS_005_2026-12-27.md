# Laptop correctness-005 and context sweep

2026-12-27 EST (UTC−05:00). Qwen2.5-14B-Instruct Q5_K_M, 36 PC blocks and 12 laptop blocks, PC output. The PC ran inference. The laptop served CUDA0 on the GTX 1650 Ti. Runbook at `42f6b11`. PC results in `STATUS.md` at `55526df`.

## Preparation and build

Before both launches, Windows Ethernet and mirrored Ubuntu eth0 used 169.254.77.253. The route to 169.254.136.77 used eth0 directly. Both active Public inbound allow rules (`InferenceLab-RPC-50052-PC-20261226` and its `-WSL` Hyper-V counterpart) scoped TCP 50052 to those local and remote addresses. Wi-Fi stayed active. Windows and Ubuntu showed a free port. Both workers ran as the normal Ubuntu user, bound only to 169.254.77.253:50052 over TCP.

AC power, Balanced plan. Ubuntu reported NTP synchronization while Windows reported an unsynchronized local CMOS clock. CUDA reported 3290 MiB free of 4095 MiB at both launches. The preflight NVIDIA sampler reported 3935 MiB free. These are separate readings from different interfaces. The launch decision used the lower CUDA reading.

The timing-003 source revision was `5595b906da7fe0e9b60bdfa70ad657db6ca9e230`. From the Ubuntu repository root, `python3 tools/experiments/correctness-005/build.py laptop` built the separate receiver. All four entries in `~/inference-lab-deps/llama-correctness-005/receiver/sha256.txt` and all three in `~/inference-lab-deps/llama-timing-003/binaries.sha256` passed independent checks. The worker resolved the CUDA and RPC libraries. Loaded library paths confirmed the receiver override for capture and the stock timing-003 RPC library for the sweep.

| Artifact | SHA-256 |
| --- | --- |
| Timing worker | `08005925bd83dc4dca207a57f68f7e78bc02e966050c82dd43b6f58471872721` |
| CUDA library | `95ac45190c466ecdd2926a7f2ee55a28cbd43485949db25f98f85cd46b8cd3e0` |
| Timing RPC library | `97314876f1222012447c5e663a1e77b206f8f55af7af74179b986bdc64bca9c3` |
| Capture receiver | `00656d1a14f75b3e80c6c1faa2ee86c5c657ce2768931948d844459da2b9ecec` |

## Activation verification

`bash tools/experiments/correctness-005/worker.sh` set `LAB_ACTIVATION_FILE` to the private capture file. The layer 35 hook recorded bytes after socket receipt and before the CUDA copy. After Ctrl+C and port closure, `python3 tools/experiments/correctness-005/receiver-hashes.py` validated the sequence and length. A second check after the sweep returned the same hashes.

| Sender mode | Transfers | Bytes | Receiver SHA-256 |
| --- | ---: | ---: | --- |
| Separate | 32 | 983040 | `aecc4db3ccaff082731170ad0d091d6c051fe4ecf7670e1cab656254f6594ee1` |
| Grouped | 32 | 983040 | `aecc4db3ccaff082731170ad0d091d6c051fe4ecf7670e1cab656254f6594ee1` |

Each run had one 348160-byte transfer for 17 tokens and 31 transfers of 20480 bytes each. The PC reported both sender hashes matched. This establishes byte agreement at the capture points for the fixed fixture. The PC comparison covers generated outputs separately.

## Context sweep

The timing-003 worker used `--host 169.254.77.253 --port 50052 --device CUDA0`. The worker environment lacked `LAB_ACTIVATION_FILE`, `LAB_TIMING`, `GGML_RPC_DEBUG`, `LAB_RPC_SEND` and `LD_LIBRARY_PATH`. The PC used grouped sends for three repetitions of 64 decode steps per depth. PC-reported laptop KV allocations were 12, 36, 60, 108 and 204 MiB at depths 0, 512, 1024, 2048 and 4096 respectively. The laptop log recorded 15 accepted connections and 15 closures, with zero activation records.

The one-second `nvidia-smi` sampler recorded 1006 complete rows from 15:00:33.826 to 15:18:53.399 EST. Peak device memory used was 2609 MiB, with 1327 MiB free at the first peak at 15:08:23.456. Peak SM clock was 1950 MHz, power 44.57 W and temperature 51 °C. Utilization peaked at 100%. The mean was 5.05% across the whole recording including idle time and 50.83% across the 100 nonzero samples. These are unweighted device-wide sample means.

There were 32 intervals longer than 1.5 seconds, with a maximum of 3.943 seconds. Brief peaks may have fallen between samples. The laptop log lacks depth markers, so the sampled peak cannot be assigned reliably to a specific depth.

## Shutdown and evidence

Both workers and the GPU sampler stopped with Ctrl+C. After each worker exit, Windows `Get-NetTCPConnection` and Ubuntu `ss` showed zero TCP listeners on port 50052. Final process checks found zero workers and zero matching samplers. Both logs contained the expected non-loopback warning and peer closures. No RPC, CUDA, capture or checker errors were found. Initial shell quoting and line-ending issues were resolved before launch. The first sampler command failed before opening the output file, then the corrected command started before the context worker.

Private evidence under `~/inference-lab-results/correctness-005/laptop/` includes `activation.f32`, `worker.log`, `context-worker.log` and `context-gpu.csv`.