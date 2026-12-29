#!/usr/bin/env bash
# Run only after the two-host isolation and free-memory checks in Lab_Closeout.md.
set -euo pipefail
umask 077
export LC_ALL=C
tools=$(cd "$(dirname "$0")" && pwd)
timing="$tools/../timing-003"
build="$HOME/inference-lab-deps/llama-timing-003"
bin="$build/build/bin/llama-bench"
run=${1:?Provide a fresh run ID}
blocks=${2:?Provide the approved PC block count}
depth=${3:?Provide prefix depth}
[[ "$run" =~ ^[a-zA-Z0-9_-]+$ ]]
case "$blocks" in
  36) split=71/27 ;;
  37) split=73/25 ;;
  38) split=75/23 ;;
  *) echo "Expected 36, 37 or 38 PC blocks" >&2; exit 2 ;;
esac
case "$depth" in
  0|8128|16320) ;;
  *) echo "Expected prefix 0, 8128 or 16320" >&2; exit 2 ;;
esac
if [[ ${4:-} != --confirmed-isolation ]]; then
  echo "Blocked. Confirm both hosts, free VRAM, listener isolation and worker readiness first." >&2
  exit 1
fi
peer=169.254.77.253
route=$(ip -4 route get "$peer")
echo "$route"
if [[ "$route" != "$peer dev "* || "$route" != *"src 169.254.136.77 "* ]]; then
  echo "Blocked. Expected direct Ethernet and the verified PC source address." >&2
  exit 1
fi
iface=$(awk '{print $3}' <<<"$route")
[[ $(id -u) != 0 && -x "$bin" ]]
[[ $(cat "$build/source-revision.txt") == 5595b906da7fe0e9b60bdfa70ad657db6ca9e230 ]]
case "${5:-q5}" in
  q5)
    model="$HOME/inference-lab-models/qwen2.5-14b-instruct-q5_k_m-00001-of-00003.gguf"
    manifest="$timing/qwen14.sha256"
    ;;
  q6)
    model="$HOME/inference-lab-models/Qwen2.5-14B-Instruct-Q6_K.gguf"
    manifest="$tools/qwen14-q6.sha256"
    ;;
  *) exit 2 ;;
esac
dir="$HOME/inference-lab-results/$run/pc"
mkdir -p "$HOME/inference-lab-results/$run"
mkdir "$dir"
cd "$dir"
unset GGML_RPC_DEBUG LAB_TCP_INFO LAB_RPC_SEND LAB_ACTIVATION_FILE
export LD_LIBRARY_PATH="$build/build/bin"
printf '%s\n' "$route" >route.txt
sha256sum "$bin" "$build"/build/bin/libggml-{cuda,rpc}.so.1 >build.sha256
(cd "$(dirname "$model")" && sha256sum -c "$manifest") >model-check.txt
nvidia-smi --query-gpu=name,driver_version,memory.total,memory.free --format=csv >gpu-before.csv
python3 "$timing/../capture-inference-metrics.py" --run-id "$run" --host-label pc \
  --interface "$iface" --peer "$peer" --output-dir "$dir/metrics" --duration 900 >collector.log 2>&1 &
collector=$!
cleanup() {
  for pid in "${pressure:-}" "${watchdog:-}" "$collector"; do
    if [[ -n "$pid" ]]; then kill -TERM "$pid" 2>/dev/null || true; fi
  done
  wait || true
  date -u --iso-8601=ns >stop.utc
}
trap cleanup EXIT
sleep 2
test -s "metrics/$run/pc/samples.jsonl"
[[ $(ip -4 route get "$peer" | head -n1) == "${route%%$'\n'*}" ]]
args=(-m "$model" --rpc "$peer:50052" -dev CUDA0/RPC0 -sm layer -ts "$split"
      -ot '^output(_norm)?[.]weight$=CUDA0' -ngl 99 -p 0 -n 64 -d "$depth"
      -b 128 -ub 128 -r 3 -v --progress -o json --offline)
printf '%q ' "$bin" "${args[@]}" >command.txt
date -u --iso-8601=ns >start.utc
LAB_TIMING=1 timeout -k 5s 600s "$bin" "${args[@]}" >bench.json 2>client.log &
watchdog=$!
# GNU timeout owns the child. Sample the benchmark process, not its supervisor.
bench=
for attempt in {1..50}; do
  children=$(cat "/proc/$watchdog/task/$watchdog/children")
  bench=${children%% *}
  if [[ -n "$bench" && $(cat "/proc/$bench/comm") == llama-bench ]]; then break; fi
  sleep 0.1
done
[[ -n "$bench" && $(cat "/proc/$bench/comm") == llama-bench ]]
printf '%s\n' "$bench" >benchmark.pid
python3 "$timing/pressure.py" pressure.jsonl "$bench" >pressure.log 2>&1 &
pressure=$!
wait "$watchdog"
watchdog=
date -u --iso-8601=ns >bench-stop.utc
python3 "$timing/summarize.py" client.log --activation-bytes 20480 --repetitions 3 >timing.json
python3 - "$blocks" "$depth" <<'PY'
import json
from pathlib import Path
import re
import sys

blocks, depth = map(int, sys.argv[1:])
log = Path("client.log").read_text(errors="replace")
row, = json.loads(Path("bench.json").read_text())
if (row["n_depth"], row["n_gen"], len(row["samples_ns"])) != (depth, 64, 3):
    raise SystemExit("Unexpected workload")
devices = {int(i): dev for i, dev in re.findall(r"layer\s+(\d+) assigned to device (\w+)", log)}
if any(devices.get(i) != ("CUDA0" if i < blocks else "RPC0") for i in range(48)):
    raise SystemExit("Unexpected placement")
for name in ("output.weight", "output_norm.weight"):
    if not re.search(rf"tensor {re.escape(name)} .*buffer type overridden to CUDA0", log):
        raise SystemExit(f"Missing override for {name}")
contexts = re.findall(r"llama_context: n_ctx\s+=\s*(\d+)", log)
if not contexts or int(contexts[-1]) != max(256, depth + 64):
    raise SystemExit("Unexpected allocated context")
spans = [line.split() for line in log.splitlines() if line.startswith("LAB ") and " repetition " in line]
if len(spans) != 3:
    raise SystemExit("Missing monotonic decode spans")
elapsed = [int(span[2]) - int(span[1]) for span in spans]
summary = {"context": int(contexts[-1]), "pc_blocks": blocks, "laptop_blocks": 48 - blocks,
           "monotonic_ns": elapsed, "benchmark_ns": row["samples_ns"],
           "monotonic_steps_per_s": 192e9 / sum(elapsed)}
Path("decode.json").write_text(json.dumps(summary, indent=2) + "\n")
print(f"Verified {blocks}/{48-blocks}, PC output, context {contexts[-1]}, {summary['monotonic_steps_per_s']:.2f} monotonic steps/s")
PY
