#!/usr/bin/env bash
# One fresh worker per mode. Run after checking both endpoints and free CUDA memory.
set -euo pipefail
umask 077
mode=${1:?Choose clean or timing}
[[ ${2:-} == --confirmed-isolation && $(id -u) != 0 ]]
tools=$(cd "$(dirname "$0")/.." && pwd)
deps="$HOME/inference-lab-deps"
clean="$deps/llama.cpp"
timing="$deps/llama-timing-003"
rpc="$deps/llama-tcp-004"
model="$HOME/inference-lab-models/qwen2.5-14b-instruct-q5_k_m-00001-of-00003.gguf"
peer=169.254.77.253
route=$(ip -4 route get "$peer")
[[ "$route" == "$peer dev "* && "$route" == *"src 169.254.136.77 "* ]]
iface=$(awk '{print $3}' <<<"$route")
unset GGML_RPC_DEBUG LAB_ACTIVATION_FILE LAB_TCP_INFO LAB_RPC_SEND LAB_TIMING
export LC_ALL=C
case "$mode" in
  clean)
    [[ $(git -C "$clean" rev-parse HEAD) == 5595b906da7fe0e9b60bdfa70ad657db6ca9e230 ]]
    git -C "$clean" diff --quiet HEAD
    root="$clean/build-cuda"
    export LD_LIBRARY_PATH="$root/bin"
    trials=(upstream upstream upstream)
    ;;
  timing)
    (cd "$timing" && sha256sum -c binaries.sha256)
    root="$timing/build"
    export LD_LIBRARY_PATH="$rpc:$root/bin"
    trials=(plain traced observed grouped grouped observed traced plain traced grouped plain observed)
    ;;
  *) exit 2 ;;
esac
dir="$HOME/inference-lab-results/closeout-007-$mode/pc"
mkdir -p "$(dirname "$dir")"
mkdir "$dir"
cd "$dir"
bin="$root/bin/llama-bench"
test -x "$bin"
ldd "$bin" >libraries.txt
if [[ "$mode" == timing ]]; then grep -F "$rpc/libggml-rpc.so.1" libraries.txt; fi
sha256sum "$bin" "$root"/bin/libggml-{cuda,rpc}.so >build.sha256
if [[ "$mode" == timing ]]; then sha256sum "$rpc/libggml-rpc.so.1" >>build.sha256; fi
(cd "$(dirname "$model")" && sha256sum -c "$tools/timing-003/qwen14.sha256") >model-check.txt
printf '%s\n' "$route" >route.txt
collector=
stop_collector() {
  if [[ -n "$collector" ]]; then
    kill -TERM "$collector" 2>/dev/null || true
    wait "$collector"
    collector=
  fi
}
trap stop_collector EXIT
for i in "${!trials[@]}"; do
  name=${trials[$i]}
  trial="$dir/$name-$i"
  mkdir "$trial"
  unset LAB_TCP_INFO
  export LAB_TIMING=0 LAB_RPC_SEND=separate
  if [[ "$name" == traced || "$name" == observed || "$name" == grouped ]]; then
    export LAB_TIMING=1 LAB_TCP_INFO=1
  fi
  if [[ "$name" == grouped ]]; then export LAB_RPC_SEND=grouped; fi
  if [[ "$name" == observed ]]; then
    python3 "$tools/capture-inference-metrics.py" --run-id "closeout-007-$i" --host-label pc \
      --interface "$iface" --peer "$peer" --output-dir "$trial/metrics" --duration 180 >"$trial/collector.log" 2>&1 &
    collector=$!
    sleep 2
    test -s "$trial/metrics/closeout-007-$i/pc/samples.jsonl"
  fi
  [[ $(ip -4 route get "$peer" | head -n1) == "${route%%$'\n'*}" ]]
  args=(-m "$model" --rpc "$peer:50052" -dev CUDA0/RPC0 -sm layer -ts 71/27
        -ot '^output(_norm)?[.]weight$=CUDA0' -ngl 99 -p 0 -n 64 -b 128 -ub 128 -r 3 -v -o json --offline)
  printf '%q ' "$bin" "${args[@]}" >"$trial/command.txt"
  printf '%s %s %s\n' "$LAB_TIMING" "$LAB_RPC_SEND" "${LAB_TCP_INFO:-0}" >"$trial/settings.txt"
  date -u --iso-8601=ns >"$trial/start.utc"
  timeout -k 5s 180s "$bin" "${args[@]}" >"$trial/bench.json" 2>"$trial/client.log"
  date -u --iso-8601=ns >"$trial/stop.utc"
  stop_collector
  python3 - "$trial" <<'PY'
import json, pathlib, re, sys
trial = pathlib.Path(sys.argv[1])
row, = json.loads((trial / "bench.json").read_text())
log = (trial / "client.log").read_text(errors="replace")
devices = dict(re.findall(r"layer\s+(\d+) assigned to device (\w+)", log))
if any(devices.get(str(i)) != ("CUDA0" if i < 36 else "RPC0") for i in range(48)):
    raise SystemExit("Placement failed")
for name in ("output.weight", "output_norm.weight"):
    if not re.search(rf"tensor {re.escape(name)} .*buffer type overridden to CUDA0", log):
        raise SystemExit("Output override failed")
if len(row["samples_ns"]) != 3 or row["n_gen"] != 64:
    raise SystemExit("Unexpected benchmark")
print(trial.name, row["avg_ts"], row["samples_ns"])
PY
  if [[ "$LAB_TIMING" == 1 ]]; then
    python3 "$tools/timing-003/verify14.py" "$trial/client.log" "$trial/bench.json"
    python3 "$tools/tcp-004/analyze.py" "$trial" >"$trial/tcp.json"
  fi
done
if [[ "$mode" == clean ]]; then
  mkdir "$dir/fixture"
  cd "$dir/fixture"
  c++ -std=c++17 -O2 -I"$clean/include" -I"$clean/ggml/include" "$tools/correctness-005/generate.cpp" \
    -L"$root/bin" -Wl,-rpath,"$root/bin" -lllama -lggml-rpc -lggml -lggml-base -o generate
  [[ $(ip -4 route get "$peer" | head -n1) == "${route%%$'\n'*}" ]]
  timeout -k 5s 180s ./generate "$model" remote >stdout.log 2>engine.log
  for file in tokens.ids prompt.ids logits.f32; do
    sha256sum "$file"
    cmp "$file" "$HOME/inference-lab-results/correctness-005/grouped/$file"
  done
fi
