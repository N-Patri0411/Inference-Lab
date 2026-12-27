#!/usr/bin/env bash
set -euo pipefail
umask 077
T=$(cd "$(dirname "$0")" && pwd)
B="$HOME/inference-lab-deps/llama-timing-003"
D="$HOME/inference-lab-results/correctness-005"
mkdir -p "$D"
c++ -std=c++17 -O2 -I"$B/include" -I"$B/ggml/include" "$T/generate.cpp" -L"$B/build/bin" -Wl,-rpath,"$B/build/bin" -lllama -lggml-rpc -lggml -lggml-base -o "$D/generate"
unset LAB_TIMING GGML_RPC_DEBUG LAB_TCP_INFO
model="$HOME/inference-lab-models/qwen2.5-14b-instruct-q5_k_m-00001-of-00003.gguf"
(cd "$(dirname "$model")" && sha256sum -c "$T/../timing-003/qwen14.sha256")
route=$(ip -4 route get 169.254.77.253)
echo "$route"
[[ "$route" == *"src 169.254.136.77 "* ]]
test -s "$D/local/logits.f32"
for mode in separate grouped; do
    lib="$HOME/inference-lab-deps/llama-correctness-005/$mode"
    (cd "$lib" && sha256sum -c sha256.txt)
    export LD_LIBRARY_PATH="$lib:$B/build/bin" LAB_RPC_SEND="$mode"
    ldd "$D/generate" | grep -F "$lib/libggml-rpc.so.1"
    mkdir "$D/$mode"
    cd "$D/$mode"
    LAB_ACTIVATION_FILE="$PWD/activation.f32" "$D/generate" "$model" remote >stdout.log 2>engine.log
    grep -E 'layer +3[56] assigned|layer +47 assigned|buffer type overridden|offloaded' engine.log
    grep -q 'layer  35 assigned to device CUDA0' engine.log
    grep -q 'layer  36 assigned to device RPC0' engine.log
    grep -q 'tensor output.weight .*overridden to CUDA0' engine.log
    grep -q 'tensor output_norm.weight .*overridden to CUDA0' engine.log
done
python3 "$T/compare.py" "$D" | tee "$D/comparison.json"
