#!/usr/bin/env bash
set -euo pipefail
tools=$(cd "$(dirname "$0")" && pwd)
timing="$tools/../timing-003"
run=$1
[[ "$run" =~ ^[a-zA-Z0-9_-]+$ ]]
base="$HOME/inference-lab-deps/llama-timing-003"
lib="$HOME/inference-lab-deps/llama-tcp-004"
dir="$HOME/inference-lab-results/$run/pc"
bin="$base/build/bin/llama-bench"
model="$HOME/inference-lab-models/qwen2.5-14b-instruct-q5_k_m-00001-of-00003.gguf"
export LD_LIBRARY_PATH="$lib:$base/build/bin" LAB_TIMING=1 LAB_TCP_INFO=1 LC_ALL=C
unset GGML_RPC_DEBUG
route=$(ip -4 route get 169.254.77.253)
echo "$route"
[[ "$route" == *"src 169.254.136.77 "* ]] || { echo "Direct Ethernet route missing" >&2; exit 1; }
ldd "$bin" | grep -F "$lib/libggml-rpc.so.1"
(cd "$base" && sha256sum -c binaries.sha256)
(cd "$(dirname "$model")" && sha256sum -c "$timing/qwen14.sha256")
mkdir -p "$HOME/inference-lab-results/$run"
mkdir "$dir"
cd "$dir"
sha256sum "$lib/libggml-rpc.so.1" >client.sha256
for mode in separate grouped grouped separate; do
  trial=$(mktemp -d "$dir/$mode-XXXXXX")
  echo "$trial" >>order.txt
  date -u --iso-8601=ns >"$trial/start.utc"
  LAB_RPC_SEND="$mode" "$bin" -m "$model" --rpc 169.254.77.253:50052 -dev CUDA0/RPC0 \
    -sm layer -ts 71/27 -ot '^output(_norm)?[.]weight$=CUDA0' -ngl 99 -p 0 -n 64 -r 12 \
    -v -o json --offline >"$trial/bench.json" 2>"$trial/client.log"
  date -u --iso-8601=ns >"$trial/stop.utc"
  python3 "$timing/verify14.py" "$trial/client.log" "$trial/bench.json"
  python3 "$timing/summarize.py" "$trial/client.log" --activation-bytes 20480 >"$trial/timing.json"
  python3 "$tools/analyze.py" "$trial" >"$trial/tcp.json"
  head -13 "$trial/tcp.json"
done
