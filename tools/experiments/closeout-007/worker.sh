#!/usr/bin/env bash
# Foreground worker. Run only after both hosts have verified isolation.
set -euo pipefail
umask 077
mode=${1:?Choose clean or timing}
[[ ${2:-} == --confirmed-isolation && $(id -u) != 0 ]]
case "$mode" in
  clean)
    checkout="$HOME/inference-lab-deps/llama-feasibility"
    [[ $(git -C "$checkout" rev-parse HEAD) == 5595b906da7fe0e9b60bdfa70ad657db6ca9e230 ]]
    [[ -z $(git -C "$checkout" status --porcelain) ]]
    root="$checkout/build-cuda-clean"
    ;;
  timing) root="$HOME/inference-lab-deps/llama-timing-003/build" ;;
  *) exit 2 ;;
esac
bin="$root/bin/ggml-rpc-server"
route=$(ip -4 route get 169.254.136.77)
[[ "$route" == "169.254.136.77 dev "* && "$route" == *"src 169.254.77.253 "* ]]
test -z "$(ss -Hlt 'sport = :50052')"
test -x "$bin"
dir="$HOME/inference-lab-results/closeout-007-$mode/laptop"
mkdir -p "$(dirname "$dir")"
mkdir "$dir"
cd "$dir"
unset GGML_RPC_DEBUG LAB_TCP_INFO LAB_RPC_SEND LAB_ACTIVATION_FILE
export LD_LIBRARY_PATH="$root/bin" LAB_TIMING=0
sha256sum "$bin" "$root"/bin/libggml-{cuda,rpc}.so >build.sha256
printf '%s\n' "$route" >route.txt
date -u --iso-8601=ns >start.utc
"$bin" --host 169.254.77.253 --port 50052 --device CUDA0 >worker.log 2>&1 &
pid=$!
cleanup() {
  kill -TERM "$pid" 2>/dev/null || true
  wait "$pid" || true
  date -u --iso-8601=ns >stop.utc
  ss -Hlt 'sport = :50052'
}
trap cleanup EXIT
trap 'exit 0' INT TERM
sleep 2
kill -0 "$pid"
ss -Hltp 'sport = :50052' | grep -F '169.254.77.253:50052'
grep -E 'CUDA0|endpoint|TCP' worker.log | head -6
echo "Ready for $mode. Stop with Ctrl+C after the PC confirms completion."
wait "$pid"
