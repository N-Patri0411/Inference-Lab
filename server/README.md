# Two-host Qwen2.5-14B server

Run these commands from the repository root in Ubuntu 24.04 on WSL 2. Each machine runs one foreground supervisor. The PC launches llama-server on loopback, verifies the 36/12 layer split, the PC output projection and the configured context, then opens one HTTPS listener. The laptop runs ggml-rpc-server on its direct Ethernet address. Ctrl+C stops that supervisor, its own child and continuous logging.

## Build once on each host

Use the Windows NVIDIA driver with WSL CUDA support and NVIDIA CUDA Toolkit 12.8 inside Ubuntu. Check `nvidia-smi` and `/usr/local/cuda-12.8/bin/nvcc --version`. System prerequisites include git, build-essential, cmake, openssl, libssl-dev, iproute2, coreutils and Python 3.10+. The Python code uses the standard library.

For a **fresh** build, pick one role. Use `role=worker` on the laptop or `role=gateway` on the PC. The architecture numbers target the RTX 5070 and GTX 1650 Ti respectively. Use the default paths below for the example configuration. Existing verified builds can skip this section.

```bash
role=gateway
(
  set -eu
  case "$role" in
    gateway) src="$HOME/inference-lab-deps/llama.cpp"; build=build-cuda; arch=120; target=llama-server ;;
    worker) src="$HOME/inference-lab-deps/llama-feasibility"; build=build-cuda-clean; arch=75; target=ggml-rpc-server ;;
    *) exit 2 ;;
  esac
  git clone https://github.com/ggml-org/llama.cpp.git "$src"
  git -C "$src" checkout --detach 5595b906da7fe0e9b60bdfa70ad657db6ca9e230
  cmake -S "$src" -B "$src/$build" -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_CUDA_COMPILER=/usr/local/cuda-12.8/bin/nvcc -DCMAKE_CUDA_ARCHITECTURES="$arch" \
    -DGGML_CUDA=ON -DGGML_RPC=ON -DGGML_RPC_RDMA=OFF -DLLAMA_BUILD_SERVER=ON \
    -DLLAMA_BUILD_UI=OFF -DLLAMA_USE_PREBUILT_UI=OFF
  cmake --build "$src/$build" --target "$target" -j 2
)
```

On the PC obtain the three [Q5_K_M shards](https://huggingface.co/Qwen/Qwen2.5-14B-Instruct-GGUF/tree/b466e1f8c07172155743e8e1307507d8a4f91fbd) listed in [the manifest](../tools/experiments/timing-003/qwen14.sha256) under `~/inference-lab-models/`. Preflight verifies their hashes. The PC sends remote weights over Ethernet during model loading.

## Configure and check

On each host copy the example once and edit the copy with real addresses and paths. Keep the network settings identical. Set a common run label for correlation.

```bash
cp -n server/config.example.json server/config.json
export LAB_RUN_ID=local-chat-001
python3 server/lab.py check --config server/config.json --role gateway
```

Use `--role worker` for the laptop check. This checks files, free-port binding, route selection and GPU visibility. Review the reported free VRAM before starting. The 16K run required about 9,591 MiB on the PC and 3,036 MiB on the laptop for model, KV and compute buffers plus runtime overhead. Use context 512 for smaller tests. The current scope is the verified Q5 model, layer placement, CUDA and TCP.

For timing events, point `worker_bin` at `~/inference-lab-deps/llama-timing-003/build/bin/ggml-rpc-server` and set `worker_timing` to true on the laptop. See [timing build instructions](../tools/experiments/timing-003/README.md). The default clean build emits process and connection events plus host samples. Detailed CUDA transfer events require instrumentation.

## Trust boundary and startup

Read the [upstream RPC warning](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/tools/rpc/README.md). Only run RPC on an isolated direct Ethernet segment with two trusted machines and trusted local processes. Verify the Windows and Hyper-V firewall scope on each machine before starting. RPC TCP 50052 must be reachable only from the PC Ethernet address on the laptop Ethernet address. The PC Wi-Fi TCP 18443 rule permits the configured trusted client subnet. Verify no unintended forwarding and test the boundary with a harmless listener when configuring a new environment. The launcher never modifies the firewall. The confirmation flag records the operator decision. Route checks cannot establish network isolation on their own.

Start the worker first on the laptop and wait for RPC readiness.

```bash
python3 server/lab.py worker --config server/config.json --confirmed-isolation
```

Start the coordinator on the PC.

```bash
python3 server/lab.py gateway --config server/config.json --confirmed-isolation
```

Transfer only the printed `profile.json` to a trusted client over a private channel. The profile contains the session bearer key and pinned public certificate. Use `python3 client/chat.py --profile /path/to/profile.json --timings` on the client. A certificate lasts one day. Restarting the gateway rotates both keys and the certificate. Stop the gateway before stopping the worker. Session files under `~/.local/state/inference-lab/` are temporary. Remove outdated exported profiles on client machines. Logs live in `Logging/runs/`. The gateway serializes requests with one inference slot and checks the direct route at startup, between requests and before forwarding. If a peer fails, stop both supervisors and recheck readiness.

## Offline tests

```bash
python3 -m unittest discover -s server -p test_lab.py -v
python3 -m unittest discover -s tests -v
```

The first suite covers command construction, layer validation, routes and message filtering. The second exercises loopback HTTPS with a fixture backend. A successful distributed startup still requires both GPUs and the trusted link.
