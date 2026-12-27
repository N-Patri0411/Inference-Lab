# Correctness 005 and context depth

This experiment uses Qwen2.5-14B-Instruct Q5_K_M, the three verified model shards in timing-003/qwen14.sha256 and source revision 5595b906da7fe0e9b60bdfa70ad657db6ca9e230. The PC has the model files. The laptop only needs the existing timing-003 CUDA worker and the new receiver library. Use the same trusted hosts, Ethernet-only listener and scoped Windows and Hyper-V rules. Recheck addresses, port and free VRAM before each worker launch. Keep raw tensors local and use only the fixed public fixture. Capture files are private and bounded to the two expected runs. Use fresh directories.

## Compare the same inference three ways

The PC runs generate.cpp locally on CUDA0, then with 36 blocks on CUDA0 and 12 on RPC0 using separate and grouped sends. Output weights stay on CUDA0. One fixed prompt gives 17 input tokens. At each of 32 sampling decisions, the runner saves all 152,064 logits before selecting the highest-scoring token. The last generated token is an output, so the forward passes process 17 prompt positions and 31 further positions. Each position produces 5,120 float32 values at the block 35 boundary. The local reference uses the scheduler evaluation callback. The distributed runs capture the exact data given to the RPC dispatcher. The laptop records bytes after socket receive and before the GPU copy. The local callback can change graph scheduling, so use this run for correctness only.

PC preparation and execution from Ubuntu at the repository root

```bash
T=tools/experiments/correctness-005
python3 "$T/build.py" pc
# The PC reference is already saved in ~/inference-lab-results/correctness-005/local.
# Once the laptop capture worker is ready
bash "$T/client.sh"
```

The laptop agent builds the receiver once and starts it after checking the network. Use a foreground terminal so Ctrl+C stops the worker.

```bash
T=tools/experiments/correctness-005
python3 "$T/build.py" laptop
bash "$T/worker.sh"
```

After the PC finishes both runs, stop the worker, confirm both Windows and Ubuntu show no listener and run

```bash
python3 tools/experiments/correctness-005/receiver-hashes.py
```

Compare the two receiver hashes with the respective PC activation hashes in comparison.json. A mismatch fails the transport check. Each hash covers 983,040 bytes. Compare separate versus grouped for byte equality, token identity and numerical differences. Compare each with the PC reference using exact equality, maximum and mean absolute differences and the exploratory threshold abs(a-b) > 0.0001 + 0.0001 × abs(a). Report the first differing token and restrict numerical comparisons to positions with identical input history. A threshold alone cannot establish semantic correctness. Keep the raw activation, token and logit files outside Git.

## Measure context load

After the correctness worker stops, launch the existing timing-003 worker with capture and debug disabled. Confirm port 50052 and address scope again. Use a fresh directory for the log.

```bash
D="$HOME/inference-lab-results/correctness-005/laptop"
env -u LAB_ACTIVATION_FILE -u LAB_TIMING -u GGML_RPC_DEBUG -u LAB_RPC_SEND -u LD_LIBRARY_PATH \
  "$HOME/inference-lab-deps/llama-timing-003/build/bin/ggml-rpc-server" \
  --host 169.254.77.253 --port 50052 --device CUDA0 >"$D/context-worker.log" 2>&1
```

The PC runs `bash tools/experiments/correctness-005/context.sh` after readiness. The benchmark uses the original diagnostic-004 grouped sender, without tensor capture or timing hooks. It loads 0, 512, 1024, 2048 and 4096 prefix tokens, then times 64 synthetic generation steps with three repetitions per depth. The pinned benchmark fills or restores the KV state before the timer starts. Depth is occupied context, while capacity includes the next 64 steps and padding to 256. The 4096 case therefore reserves 4352 positions. With f16 K and V, eight KV heads and 128 values per head, this requires about 204 MiB of laptop KV storage for 12 blocks, plus weights, CUDA allocations and compute buffers. Report actual allocations and rates. The context sweep tests decode cost with an existing prefix. It does not measure prompt latency or text quality.

The PC-only comparison used depths 0, 512 and 1024, with the same 64 steps, three repetitions, batch and microbatch of 512. The PC-only model takes 9505.88 MiB of GPU weights. The shorter solo sweep leaves room for runtime allocation. Each set of repetitions shares one process. Record individual times and avoid extrapolating one sweep to all contexts.

During the context run sample laptop VRAM, GPU activity, clocks, power and temperatures. Keep raw outputs local. Stop the worker and confirm closure. Report both hash results, build identity, allocation and any errors to laptop/handoff.
