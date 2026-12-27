#!/usr/bin/env bash
set -euo pipefail
tools=$(cd "$(dirname "$0")" && pwd)
run=${1:?Pass a fresh run ID}
[[ "$run" =~ ^[A-Za-z0-9_-]+$ ]]
dir="$HOME/inference-lab-results/$run/pc"
bin="$HOME/inference-lab-deps/llama-timing-003/build/bin/llama-bench"
model="$HOME/inference-lab-models/qwen2.5-0.5b-instruct-q4_k_m.gguf"
split=35/15
activation=3584
if [[ ${2:-} == 14b ]]; then
  model="$HOME/inference-lab-models/qwen2.5-14b-instruct-q5_k_m-00001-of-00003.gguf"
  split=71/27
  activation=20480
elif [[ -n ${2:-} ]]; then
  echo "Expected 14b or no model argument" >&2
  exit 2
fi
route=$(ip -4 route get 169.254.77.253)
echo "$route"
[[ "$route" == *"src 169.254.136.77 "* ]]
iface=$(awk '{print $3}' <<<"$route")
test -x "$bin"
if [[ $activation == 20480 ]]; then
  (cd "$(dirname "$model")" && sha256sum -c "$tools/qwen14.sha256")
else
  printf '%s  %s\n' 74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db "$model" | sha256sum -c
fi
mkdir -p "$HOME/inference-lab-results/$run"
mkdir "$dir"
cd "$dir"
export LC_ALL=C
unset GGML_RPC_DEBUG
python3 "$tools/../capture-inference-metrics.py" --run-id "$run" --host-label pc --interface "$iface" --peer 169.254.77.253 --output-dir "$dir/metrics" --duration 180 >collector.log 2>&1 &
collector=$!
trap 'kill -TERM "$collector" 2>/dev/null || true; wait "$collector" || true' EXIT
sleep 2
test -s "metrics/$run/pc/samples.jsonl"
date -u --iso-8601=ns >start.utc
LAB_TIMING=1 "$bin" -m "$model" --rpc 169.254.77.253:50052 -dev CUDA0/RPC0 -sm layer -ts "$split" -ot '^output(_norm)?[.]weight$=CUDA0' -ngl 99 -p 0 -n 64 -r 12 -v -o json --offline >bench.json 2>client.log &
bench=$!
python3 "$tools/pressure.py" pressure.jsonl "$bench" --seconds 120 &
pressure=$!
result=0
wait "$bench" || result=$?
date -u --iso-8601=ns >stop.utc
kill -TERM "$pressure" 2>/dev/null || true
wait "$pressure" || true
sleep 2
test "$result" = 0
python3 "$tools/summarize.py" client.log --activation-bytes "$activation" >timing.json
if [[ $activation == 20480 ]]; then
  python3 "$tools/verify14.py" client.log bench.json
fi
cat timing.json
