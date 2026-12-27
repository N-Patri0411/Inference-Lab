#!/usr/bin/env bash
set -euo pipefail
tools=$(cd "$(dirname "$0")" && pwd)
run="${1:?Pass a fresh run ID}"
[[ "$run" =~ ^[A-Za-z0-9_-]+$ ]]
dir="$HOME/inference-lab-results/$run/laptop"
bin="$HOME/inference-lab-deps/llama-timing-003/build/bin/ggml-rpc-server"
route=$(ip -4 route get 169.254.136.77)
echo "$route"
[[ "$route" == *"src 169.254.77.253 "* ]]
[[ $(id -u) != 0 ]]
iface=$(awk '{print $3}' <<<"$route")
test -x "$bin"
test -z "$(ss -Hlt 'sport = :50052')"
mkdir -p "$HOME/inference-lab-results/$run"
mkdir "$dir"
cd "$dir"
export LC_ALL=C
unset GGML_RPC_DEBUG
date -u --iso-8601=ns >start.utc
pids=()
cleanup() {
  for pid in "${pids[@]}"; do
    kill -TERM "$pid" 2>/dev/null || true
  done
  wait || true
  date -u --iso-8601=ns >stop.utc
  ss -ltnp 'sport = :50052'
}
trap cleanup EXIT
trap 'exit 0' INT TERM
python3 "$tools/../capture-inference-metrics.py" --run-id "$run" --host-label laptop --interface "$iface" --peer 169.254.136.77 --output-dir "$dir/metrics" --duration 900 >collector.log 2>&1 &
pids+=("$!")
LAB_TIMING=1 "$bin" --host 169.254.77.253 --port 50052 --device CUDA0 >worker.log 2>&1 &
worker=$!
pids+=("$worker")
python3 "$tools/pressure.py" pressure.jsonl "$worker" >pressure.log 2>&1 &
pids+=("$!")
pidstat -u -r -d -w -t -p "$worker" 1 900 >pidstat.log &
pids+=("$!")
mpstat -P ALL 1 900 >mpstat.log &
pids+=("$!")
vmstat -t 1 900 >vmstat.log &
pids+=("$!")
nvidia-smi --query-gpu=timestamp,temperature.gpu,clocks.sm,clocks.mem,power.draw,utilization.gpu,utilization.memory,memory.used --format=csv -l 1 >gpu.csv &
pids+=("$!")
printf '%s\n' "${pids[@]}" >pids.txt
sleep 3
for pid in "${pids[@]}"; do kill -0 "$pid"; done
test -s pressure.jsonl
test -s "metrics/$run/laptop/samples.jsonl"
ss -ltnp 'sport = :50052' | grep -F '169.254.77.253:50052'
tr '\0' '\n' </proc/"$worker"/environ | grep -x 'LAB_TIMING=1'
grep -E 'CUDA0|endpoint|TCP' worker.log | head -6
echo "Ready. Worker PID $worker. Results $dir. Stop with Ctrl+C."
wait "$worker"
