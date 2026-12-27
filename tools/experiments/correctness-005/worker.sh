#!/usr/bin/env bash
set -euo pipefail
umask 077
tools=$(cd "$(dirname "$0")" && pwd)
base="$HOME/inference-lab-deps/llama-timing-003"
lib="$HOME/inference-lab-deps/llama-correctness-005/receiver"
dir="$HOME/inference-lab-results/correctness-005/laptop"
bin="$base/build/bin/ggml-rpc-server"
[[ $(id -u) != 0 ]]
route=$(ip -4 route get 169.254.136.77)
echo "$route"
[[ "$route" == *"src 169.254.77.253 "* ]]
test -z "$(ss -Hlt 'sport = :50052')"
(cd "$lib" && sha256sum -c sha256.txt)
export LD_LIBRARY_PATH="$lib:$base/build/bin"
ldd "$bin" | grep -F "$lib/libggml-rpc.so.1"
unset GGML_RPC_DEBUG LAB_TIMING LAB_RPC_SEND LAB_TCP_INFO
mkdir -p "$(dirname "$dir")"
mkdir "$dir"
cd "$dir"
export LAB_ACTIVATION_FILE="$dir/activation.f32"
echo "Capture worker directory $dir"
exec "$bin" --host 169.254.77.253 --port 50052 --device CUDA0 >worker.log 2>&1
