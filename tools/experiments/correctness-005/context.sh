#!/usr/bin/env bash
set -euo pipefail
umask 077
T=$(cd "$(dirname "$0")" && pwd)
B="$HOME/inference-lab-deps/llama-timing-003"
D="$HOME/inference-lab-results/correctness-005"
model="$HOME/inference-lab-models/qwen2.5-14b-instruct-q5_k_m-00001-of-00003.gguf"
route=$(ip -4 route get 169.254.77.253)
echo "$route"
[[ "$route" == *"src 169.254.136.77 "* ]]
(cd "$(dirname "$model")" && sha256sum -c "$T/../timing-003/qwen14.sha256")
unset LAB_TIMING GGML_RPC_DEBUG LAB_TCP_INFO LAB_ACTIVATION_FILE
export LAB_RPC_SEND=grouped
export LD_LIBRARY_PATH="$HOME/inference-lab-deps/llama-tcp-004:$B/build/bin"
bin="$B/build/bin/llama-bench"
ldd "$bin" | grep -F "$HOME/inference-lab-deps/llama-tcp-004/libggml-rpc.so.1"
mkdir "$D/context"
cd "$D/context"
"$bin" -m "$model" --rpc 169.254.77.253:50052 -dev CUDA0/RPC0 -sm layer -ts 71/27 \
  -ot '^output(_norm)?[.]weight$=CUDA0' -ngl 99 -p 0 -n 64 -d 0,512,1024,2048,4096 \
  -b 512 -ub 512 -r 3 -v --progress -o json --offline >bench.json 2>engine.log
grep -E 'offloaded|n_ctx + =|KV buffer size|compute buffer size' engine.log
python3 - <<'PY'
import json
rows = json.load(open("bench.json"))
assert [r["n_depth"] for r in rows] == [0, 512, 1024, 2048, 4096]
for r in rows:
    assert r["n_gen"] == 64 and r["n_prompt"] == 0 and len(r["samples_ns"]) == 3
    print(r["n_depth"], "prefix tokens", round(r["avg_ts"], 2), "steps/s", r["samples_ns"])
PY
