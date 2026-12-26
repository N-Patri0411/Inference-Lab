# Laptop local GPU reference and RPC build — 2026-12-26

Ubuntu-24.04 WSL; date/time of local model run 2026-12-26 00:57:04 EST (UTC-05:00). Pulled main `d5047e0` and read the laptop baseline preparation and RPC observability guide. No RPC server was started; no network or firewall changes were made.

## Local model and reference command

Source revision `5595b906da7fe0e9b60bdfa70ad657db6ca9e230`, clean detached checkout `/home/genius/inference-lab-deps/llama-feasibility`. Built `llama-simple` in existing CUDA build. Downloaded publisher `Qwen/Qwen2.5-0.5B-Instruct-GGUF` revision `9217f5db79a29953eb74d5343926648285ec7e67`, file `qwen2.5-0.5b-instruct-q4_k_m.gguf`, 491400032 bytes, to `/home/genius/inference-lab-models/`. Publisher revision API LFS SHA-256 and independently computed local digest both `74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db`.

After explaining the steps and offering a hands-on choice, user selected agent execution. Ran the PC's matching settings locally:

```bash
/home/genius/inference-lab-deps/llama-feasibility/build-cuda-clean/bin/llama-simple \
  -m /home/genius/inference-lab-models/qwen2.5-0.5b-instruct-q4_k_m.gguf \
  -ngl 99 -n 16 'The capital of France is'
```

Exit 0. stdout:

```text
The capital of France is Paris. It is the largest city in Europe and the second largest in the world
```

The continuation includes false claims; this is an execution and comparison fixture, not a claim about factual quality or correctness. The PC handoff does not provide its exact raw continuation; token-by-token comparison has not been performed. Greedy settings are matched but different GPU architectures can produce numerical differences; compare raw tokens/logits or suitable tolerances before claiming equivalence.

Engine logs: CUDA0 NVIDIA GeForce GTX 1650 Ti, 3290 MiB free at initialization; runtime 12.8; `offloaded 25/25 layers to GPU`; CUDA model buffer 373.73 MiB, CPU-mapped model buffer 89.26 MiB, CUDA KV buffer 3.00 MiB and CUDA compute buffer 2.95 MiB. This is a successful local model run with GPU offload; allocation alone does not prove distributed participation. One smoke run reported prompt eval 184.49 ms for 5 tokens, eval 104.50 ms for 15 runs, total 696.94 ms for 20 tokens; it is not a controlled benchmark. Logs are on laptop at `/home/genius/inference-lab-models/laptop-local-reference.stdout` and `.stderr`; model and local logs are not in the repository.

## Matching RPC server build, not started

Reconfigured the existing CUDA feasibility build directory after the local reference run, reusing cached objects. Source is unchanged, but build directory was reconfigured from CUDA-only to CUDA+RPC; local reference ran before reconfiguration. Exact commands:

```bash
cd /home/genius/inference-lab-deps/llama-feasibility
env PATH=/usr/local/cuda-12.8/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
  cmake -S . -B build-cuda-clean -DGGML_CUDA=ON -DGGML_RPC=ON \
  -DGGML_RPC_RDMA=OFF -DLLAMA_CURL=OFF -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_CUDA_COMPILER=/usr/local/cuda-12.8/bin/nvcc -DCMAKE_CUDA_ARCHITECTURES=75
env PATH=/usr/local/cuda-12.8/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
  cmake --build build-cuda-clean --target ggml-rpc-server -j 4
```

CUDA enables GPU backend, RPC enables upstream backend/server, RDMA OFF excludes optional RDMA transport for initial TCP, architecture 75 targets Turing, and `LLAMA_CURL=OFF` avoids curl dependency. CMake reported `Using RPC backend`, `RDMA transport disabled` and `Including CUDA backend`. The first attempted build target `rpc-server` failed because it does not exist in this revision; inspecting target help identified `ggml-rpc-server`, which built successfully and exited 0. Executable `/home/genius/inference-lab-deps/llama-feasibility/build-cuda-clean/bin/ggml-rpc-server`, SHA-256 `96fcc4cf879a3efe2f4ee9448745384d26f55d349b4eee20cb9bc92a6d063c23`; `ldd` resolves ggml CUDA and RPC libraries. This confirms build/linkage, not server execution or communication. CMake warned NCCL unavailable and OpenSSL unavailable; HTTPS support disabled. Build pulled UI assets labelled latest, so source revision alone does not make this fully reproducible.

## Network and isolation observations

At inspection Ubuntu Ethernet `169.254.77.253/16`, Wi-Fi `192.168.1.68/24`, default via Wi-Fi `192.168.1.1`, PC route on Ethernet. Windows Ethernet and Wi-Fi profiles Public; Windows firewall and WSL Hyper-V firewall active, inbound default Block/outbound Allow; host policy merge enabled. The scoped test rule on port 18765 and historical port proxy on 8765 remain; no rule was changed. Ubuntu also had an existing `iperf3` service listening `*:5201` (PID 174, different user `iperf3`), not started or changed here; listener visibility does not establish outside reachability. Wi-Fi plus address-scoped rules do not prove isolation or authenticate clients. Upstream revision's RPC README warns that the proof-of-concept is fragile/insecure on open or sensitive networks; the isolation gate remains open. No network-accessible RPC process was started.

Next: PC lead reviews model reference and chooses a defensible isolated trust boundary and eventual model/split; collect PC raw reference for output comparison. Demonstrate both devices computing in unmodified distributed inference only after the security gate, then trace actual runtime intermediate data before custom TCP integration.
