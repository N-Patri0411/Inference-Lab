#!/usr/bin/env bash
set -euo pipefail
tools=$(cd "$(dirname "$0")" && pwd)
source_repo=${1:?Pass the local upstream llama.cpp checkout}
architecture=${2:?Pass 75 for laptop or 120 for PC}
jobs=${3:-4}
revision=5595b906da7fe0e9b60bdfa70ad657db6ca9e230
dst="$HOME/inference-lab-deps/llama-timing-003"
export PATH=/usr/local/cuda-12.8/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
git -C "$source_repo" cat-file -e "$revision^{commit}"
if [[ ${4:-} == --resume ]]; then
  [[ $(cat "$dst/source-revision.txt") == "$revision" ]]
  [[ -f "$dst/instrument.sha256" ]]
  git -C "$source_repo" archive "$revision" ggml/src/ggml-rpc/ggml-rpc.cpp ggml/src/ggml-cuda/ggml-cuda.cu | tar -x -C "$dst"
else
  mkdir "$dst"
  git -C "$source_repo" archive "$revision" | tar -x -C "$dst"
fi
cd "$dst"
python3 "$tools/instrument.py" "$dst" "${4:-}"
sha256sum "$tools/instrument.py" >instrument.sha256
printf '%s\n' "$revision" >source-revision.txt
cmake -S . -B build -DGGML_CUDA=ON -DGGML_RPC=ON -DGGML_RPC_RDMA=OFF -DLLAMA_CURL=OFF -DCMAKE_BUILD_TYPE=Release -DCMAKE_CUDA_COMPILER=/usr/local/cuda-12.8/bin/nvcc -DCMAKE_CUDA_ARCHITECTURES="$architecture" >configure.log 2>&1
cmake --build build --target llama-bench ggml-rpc-server -j "$jobs" >build.log 2>&1
sha256sum build/bin/llama-bench build/bin/ggml-rpc-server build/bin/libggml-{cuda,rpc}.so >binaries.sha256
cat binaries.sha256
