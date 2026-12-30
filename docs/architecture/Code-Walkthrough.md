# Inference Lab source guide

## Current serving path

Read in execution order. The [LLD](../lld/Low_Level_Design.md) gives the wire limits and placement decisions.

1. [lab.py](../../server/lab.py) reads JSON and dispatches the check, worker or gateway role. Follow `route` and `check` before `child`. The parent reads native output for placement evidence and structured telemetry. The worker exposes RPC. On the PC, `start_command` constructs the engine flags and `wait_ready` gates access.
2. [chat.py](../../client/chat.py) loads a private profile, validates TLS, sends the conversation with a request ID and streams text deltas. Client timings include LAN delay. The [older ask scripts](../../client/ask) document the progression from probes to chat.
3. [gateway.py](../../server/gateway.py) admits the subnet, checks the bearer token, validates messages and forwards to a loopback backend using a separate key. Follow `Handler.forward` through the stream and `do_POST` for final metrics. First text here is observed at the gateway.
4. [lab_logging.py](../../server/lab_logging.py) writes structured events and periodic counters per role. Use [the evidence guide](../../Logging/evidence.md) to distinguish sampled resource use from per-operation tracing.
5. [Integration test](../../tests/test_chat_flow.py) substitutes a fixture backend. Read it alongside the client and server unit tests to see what is covered without a live GPU.

## Historical experiment source snapshot

Snapshot 8ff8f0c. Each section reproduces the source statements with their original line numbers. Blank lines are omitted. Read the explanations underneath each block.

## audit-decode-traffic.py

```
  1  """Account for the steady-state 18/6 RPC trace using diagnostic 002 PC files."""
  2  import argparse
  3  import json
  4  import re
  5  from pathlib import Path
  7  parser = argparse.ArgumentParser(description=__doc__)
  8  parser.add_argument("directory", type=Path, help="PC distributed-diagnostic-002 directory")
  9  root = parser.parse_args().directory
 10  trace = (root / "pc18.log").read_text()
 11  timing = next(row for row in json.loads((root / "clean18.json").read_text()) if row["n_gen"])
 12  debug = json.loads((root / "pc18.json").read_text())[0]
```

Locate the original 18/6 trace and corresponding timed and debug records.

```
 13  for field in ("build_commit", "model_filename", "devices", "tensor_split", "tensor_buft_overrides",
 14                "n_prompt", "n_gen", "n_depth", "n_batch", "n_ubatch", "type_k", "type_v"):
 15      if timing[field] != debug[field]:
 16          raise ValueError(f"Different settings for {field}")
 17  steps = timing["n_gen"]
 18  expected_inputs = {
 19      "l_out-17": 3584, "inp_pos": 4, "attn_inp_k_idxs": 8, "attn_inp_v_idxs": 8,
 20      "attn_inp_kq_mask": 512, "out_ids": 4,
 21  }
```

Require equal workload and placement settings. Define the six input tensor sizes in bytes.

```
 22  # One warmup graph is followed by one cached graph request per measured step.
 23  blocks = re.split(r"(?=\[ggml_backend_rpc_buffer_set_tensor\] tensor: RPC0\[[^]]+\]#l_out-17#0)", trace)
 24  if len(blocks) != steps + 2:
 25      raise ValueError("Unexpected number of activation writes")
 26  for index, block in enumerate(blocks[1:]):
 27      inputs = re.findall(r"tensor: RPC0\[.*?\]#([^#]+)#0 .*?size: ([\d.]+) (KiB|B)", block)
 28      sizes = [(name, int(float(value) * (1024 if unit == "KiB" else 1))) for name, value, unit in inputs]
 29      if sizes != list(expected_inputs.items()):
 30          raise ValueError(f"Unexpected inputs at step {index}")
```

Split the trace at each boundary activation. Expect a preamble, warmup and measured steps. Convert KiB to bytes and verify the input order.

```
 31      commands = re.findall(r"\[work\] (\w+) \(in: ([^,]+), out: ([^)]+)\)", block)
 32      graph = ("GRAPH_COMPUTE", "87.49 KiB", "0 B") if index == 0 else ("GRAPH_RECOMPUTE", "12 B", "0 B")
 33      expected = [("SET_TENSOR", "305 B", "0 B")] * 6 + [graph, ("GET_TENSOR", "312 B", "3.50 KiB")]
 34      if commands[:8] != expected or block.count("tensor: norm [RMS_NORM, f32, [896, 1, 1, 1]]") != 1:
 35          raise ValueError(f"Unexpected RPC sequence at step {index}")
```

Require six SETs, a first graph build or later graph reuse, a GET and a normalized 896-value return.

```
 37  # Each request has a command byte and uint64 length. Only GET has a response.
 38  tx = sum(expected_inputs.values()) + 6 * (9 + 305) + 9 + 12 + 9 + 312
 39  rx = 8 + 3584
 40  print(f"Verified {steps} steps plus one warmup. RPC bytes/step TX={tx} RX={rx}")
 41  print(f"Payload serialization at 1 Gbit/s: {(tx + rx) * 8 / 1000:.3f} us/step")
```

Add data, descriptors and nine-byte request headers. Include the eight-byte response length. Estimate ideal serialization at one gigabit per second.

```
 42  for label, row in [("debug", debug), ("debug-off estimate", timing)]:
 43      seconds = row["avg_ns"] / 1e9
 44      print(f"{label}: {seconds * 1000 / steps:.3f} ms/step, "
 45            f"TX {tx * steps * 8 / seconds / 1e6:.2f} Mbit/s, RX {rx * steps * 8 / seconds / 1e6:.2f} Mbit/s")
```

Divide the estimated traffic by each measured duration. The debug-off estimate assumes the same byte counts.

## capacity-006/budget.py

```
  1  """Estimate per-GPU weights and KV for the Qwen2.5-14B lab fixture."""
  2  import argparse
  3  from pathlib import Path
  4  import subprocess
  5  import sys
  7  parser = argparse.ArgumentParser(description=__doc__)
  8  parser.add_argument("library", type=Path)
  9  parser.add_argument("shards", nargs="+", type=Path)
 10  parser.add_argument("--context", type=int, default=16384)
 11  parser.add_argument("--pc-blocks", type=int, choices=range(1, 48), default=37)
 12  parser.add_argument("--pc-free", type=float, required=True, help="Free CUDA MiB")
 13  parser.add_argument("--laptop-free", type=float, required=True, help="Free CUDA MiB")
 14  args = parser.parse_args()
 15  if args.context <= 0 or args.context % 256:
 16      parser.error("Use a positive allocated context divisible by 256")
```

Accept weights, context, PC block count and free CUDA memory on both devices. Require a positive context divisible by 256.

```
 18  reader = Path(__file__).resolve().parents[1] / "timing-003" / "qwen14-budget.py"
 19  report = subprocess.check_output(
 20      [sys.executable, str(reader), str(args.library), *map(str, args.shards),
 21       "--pc-blocks", str(args.pc_blocks)], text=True
 22  )
 23  weights = {}
 24  for line in report.splitlines():
 25      if " bytes (" in line:
 26          name, value = line.split(": ")
 27          weights[name] = int(value.split()[0].replace(",", "")) / 2**20
```

Invoke the metadata reader with the same Python interpreter and convert its reported byte totals to MiB.

```
 29  # Qwen2.5-14B has 8 KV heads of width 128. F16 K and V each use 2 bytes.
 30  kv_per_block = args.context * 8 * 128 * 2 * 2 / 2**20
 31  print(f"Context {args.context}, input embedding on host {weights['input embedding']:.2f} MiB")
 32  print("All values in MiB. Remainder must cover compute, allocator and runtime overhead.")
```

Multiply the context by eight heads, 128 values, two arrays and two bytes per value. Convert each block’s KV requirement to MiB.

```
 33  for name, blocks, weight, free in (
 34      ("PC alone", 48, weights["pc"] + weights["laptop"], args.pc_free),
 35      ("PC", args.pc_blocks, weights["pc"], args.pc_free),
 36      ("Laptop", 48 - args.pc_blocks, weights["laptop"], args.laptop_free),
 37  ):
 38      kv = blocks * kv_per_block
 39      total = weight + kv
 40      print(f"{name} ({blocks} blocks) weights {weight:.2f}, KV {kv:.2f}, "
 41            f"minimum {total:.2f}, remaining {free - total:.2f}")
 42      if total > free:
 43          print("  Reject full offload at this free-memory reading.")
```

Compare the single-PC and distributed allocations. Add weights and KV and report the remaining space for other allocations. A negative remainder rules out the proposed placement at that reading.

## capacity-006/client.sh

```
  1  #!/usr/bin/env bash
  2  # Run only after the two-host isolation and free-memory checks in Lab_Closeout.md.
  3  set -euo pipefail
  4  umask 077
  5  export LC_ALL=C
  6  tools=$(cd "$(dirname "$0")" && pwd)
  7  timing="$tools/../timing-003"
  8  build="$HOME/inference-lab-deps/llama-timing-003"
  9  bin="$build/build/bin/llama-bench"
 10  run=${1:?Provide a fresh run ID}
 11  blocks=${2:?Provide the approved PC block count}
 12  depth=${3:?Provide prefix depth}
 13  [[ "$run" =~ ^[a-zA-Z0-9_-]+$ ]]
```

Require a fresh ID, PC block count and prefix depth. Set private files and predictable locale.

```
 14  case "$blocks" in
 15    36) split=71/27 ;;
 16    37) split=73/25 ;;
 17    38) split=75/23 ;;
 18    *) echo "Expected 36, 37 or 38 PC blocks" >&2; exit 2 ;;
 19  esac
 20  case "$depth" in
 21    0|8128|16320) ;;
 22    *) echo "Expected prefix 0, 8128 or 16320" >&2; exit 2 ;;
 23  esac
```

Map the three permitted block counts to split ratios and constrain prefix sizes.

```
 24  if [[ ${4:-} != --confirmed-isolation ]]; then
 25    echo "Blocked. Confirm both hosts, free VRAM, listener isolation and worker readiness first." >&2
 26    exit 1
 27  fi
 28  peer=169.254.77.253
 29  route=$(ip -4 route get "$peer")
 30  echo "$route"
 31  if [[ "$route" != "$peer dev "* || "$route" != *"src 169.254.136.77 "* ]]; then
 32    echo "Blocked. Expected direct Ethernet and the verified PC source address." >&2
 33    exit 1
 34  fi
 35  iface=$(awk '{print $3}' <<<"$route")
 36  [[ $(id -u) != 0 && -x "$bin" ]]
 37  [[ $(cat "$build/source-revision.txt") == 5595b906da7fe0e9b60bdfa70ad657db6ca9e230 ]]
```

Require an explicit isolation confirmation, direct route, ordinary user, executable and pinned revision.

```
 38  case "${5:-q5}" in
 39    q5)
 40      model="$HOME/inference-lab-models/qwen2.5-14b-instruct-q5_k_m-00001-of-00003.gguf"
 41      manifest="$timing/qwen14.sha256"
 42      ;;
 43    q6)
 44      model="$HOME/inference-lab-models/Qwen2.5-14B-Instruct-Q6_K.gguf"
 45      manifest="$tools/qwen14-q6.sha256"
 46      ;;
 47    *) exit 2 ;;
 48  esac
```

Select Q5 or Q6 and its corresponding hash manifest.

```
 49  dir="$HOME/inference-lab-results/$run/pc"
 50  mkdir -p "$HOME/inference-lab-results/$run"
 51  mkdir "$dir"
 52  cd "$dir"
 53  unset GGML_RPC_DEBUG LAB_TCP_INFO LAB_RPC_SEND LAB_ACTIVATION_FILE
 54  export LD_LIBRARY_PATH="$build/build/bin"
 55  printf '%s\n' "$route" >route.txt
 56  sha256sum "$bin" "$build"/build/bin/libggml-{cuda,rpc}.so.1 >build.sha256
 57  (cd "$(dirname "$model")" && sha256sum -c "$manifest") >model-check.txt
 58  nvidia-smi --query-gpu=name,driver_version,memory.total,memory.free --format=csv >gpu-before.csv
```

Create the run directory, clear diagnostic overrides, select libraries, record route and hashes and sample GPU memory.

```
 59  python3 "$timing/../capture-inference-metrics.py" --run-id "$run" --host-label pc \
 60    --interface "$iface" --peer "$peer" --output-dir "$dir/metrics" --duration 900 >collector.log 2>&1 &
 61  collector=$!
 62  cleanup() {
 63    for pid in "${pressure:-}" "${watchdog:-}" "$collector"; do
 64      if [[ -n "$pid" ]]; then kill -TERM "$pid" 2>/dev/null || true; fi
 65    done
 66    wait || true
 67    date -u --iso-8601=ns >stop.utc
 68  }
 69  trap cleanup EXIT
```

Start metrics and register cleanup for the collector, pressure sampler and watchdog.

```
 70  sleep 2
 71  test -s "metrics/$run/pc/samples.jsonl"
 72  [[ $(ip -4 route get "$peer" | head -n1) == "${route%%$'\n'*}" ]]
 73  args=(-m "$model" --rpc "$peer:50052" -dev CUDA0/RPC0 -sm layer -ts "$split"
 74        -ot '^output(_norm)?[.]weight$=CUDA0' -ngl 99 -p 0 -n 64 -d "$depth"
 75        -b 128 -ub 128 -r 3 -v --progress -o json --offline)
 76  printf '%q ' "$bin" "${args[@]}" >command.txt
 77  date -u --iso-8601=ns >start.utc
```

Confirm samples and the original route. Prepare a 64-step generation workload with three repetitions and save the exact command.

```
 78  LAB_TIMING=1 timeout -k 5s 600s "$bin" "${args[@]}" >bench.json 2>client.log &
 79  watchdog=$!
 80  # GNU timeout owns the child. Sample the benchmark process, not its supervisor.
 81  bench=
 82  for attempt in {1..50}; do
 83    children=$(cat "/proc/$watchdog/task/$watchdog/children")
 84    bench=${children%% *}
 85    if [[ -n "$bench" && $(cat "/proc/$bench/comm") == llama-bench ]]; then break; fi
 86    sleep 0.1
 87  done
 88  [[ -n "$bench" && $(cat "/proc/$bench/comm") == llama-bench ]]
 89  printf '%s\n' "$bench" >benchmark.pid
```

Start the timed benchmark under a ten-minute watchdog. Locate the actual benchmark child via procfs so pressure monitoring follows the right PID.

```
 90  python3 "$timing/pressure.py" pressure.jsonl "$bench" >pressure.log 2>&1 &
 91  pressure=$!
 92  wait "$watchdog"
 93  watchdog=
 94  date -u --iso-8601=ns >bench-stop.utc
 95  python3 "$timing/summarize.py" client.log --activation-bytes 20480 --repetitions 3 >timing.json
```

Start pressure sampling, wait for successful completion and summarize decode events.

```
 96  python3 - "$blocks" "$depth" <<'PY'
 97  import json
 98  from pathlib import Path
 99  import re
100  import sys
102  blocks, depth = map(int, sys.argv[1:])
103  log = Path("client.log").read_text(errors="replace")
104  row, = json.loads(Path("bench.json").read_text())
105  if (row["n_depth"], row["n_gen"], len(row["samples_ns"])) != (depth, 64, 3):
106      raise SystemExit("Unexpected workload")
```

Pass the requested split and depth into embedded Python. Check the recorded workload.

```
107  devices = {int(i): dev for i, dev in re.findall(r"layer\s+(\d+) assigned to device (\w+)", log)}
108  if any(devices.get(i) != ("CUDA0" if i < blocks else "RPC0") for i in range(48)):
109      raise SystemExit("Unexpected placement")
110  for name in ("output.weight", "output_norm.weight"):
111      if not re.search(rf"tensor {re.escape(name)} .*buffer type overridden to CUDA0", log):
112          raise SystemExit(f"Missing override for {name}")
113  contexts = re.findall(r"llama_context: n_ctx\s+=\s*(\d+)", log)
114  if not contexts or int(contexts[-1]) != max(256, depth + 64):
115      raise SystemExit("Unexpected allocated context")
```

Verify every layer, both output overrides and the actual context allocation.

```
116  spans = [line.split() for line in log.splitlines() if line.startswith("LAB ") and " repetition " in line]
117  if len(spans) != 3:
118      raise SystemExit("Missing monotonic decode spans")
119  elapsed = [int(span[2]) - int(span[1]) for span in spans]
120  summary = {"context": int(contexts[-1]), "pc_blocks": blocks, "laptop_blocks": 48 - blocks,
121             "monotonic_ns": elapsed, "benchmark_ns": row["samples_ns"],
122             "monotonic_steps_per_s": 192e9 / sum(elapsed)}
123  Path("decode.json").write_text(json.dumps(summary, indent=2) + "\n")
124  print(f"Verified {blocks}/{48-blocks}, PC output, context {contexts[-1]}, {summary['monotonic_steps_per_s']:.2f} monotonic steps/s")
125  PY
```

Require three repetition spans. Compute 192 steps divided by the summed monotonic duration in seconds. Save both clocks and report the result.

## capture-inference-metrics.py

```
  1  #!/usr/bin/env python3
  2  """Capture host-level inference telemetry without modifying the inference engine."""
  3  import argparse
  4  import datetime
  5  import json
  6  import pathlib
  7  import signal
  8  import subprocess
  9  import time
```

Select Python 3 and import argument parsing, UTC timestamps, JSON, filesystem operations, signals, subprocess execution and monotonic timing.

```
 11  parser = argparse.ArgumentParser(description=__doc__)
 12  parser.add_argument('--run-id', required=True)
 13  parser.add_argument('--host-label', required=True)
 14  parser.add_argument('--interface', required=True)
 15  parser.add_argument('--output-dir', required=True)
 16  parser.add_argument('--peer', required=True, help='Peer IPv4 address for socket filtering')
 17  parser.add_argument('--port', type=int, default=50052)
 18  parser.add_argument('--interval', type=float, default=1.0)
 19  parser.add_argument('--duration', type=float, default=300.0)
 20  args = parser.parse_args()
```

Require run ID, host label, interface, output directory and peer. Default to RPC port 50052, one-second samples and a five-minute window. The socket filter uses the peer alone.

```
 21  if args.interval <= 0 or args.duration <= 0 or any('/' in s or s in ('.', '..', '') for s in (args.run_id, args.host_label, args.interface)):
 22      parser.error('interval and duration must be positive and names must be simple')
 23  out = pathlib.Path(args.output_dir) / args.run_id / args.host_label
 24  out.mkdir(parents=True, exist_ok=False)
```

Reject invalid timing and unsafe path components. Create a new per-run host folder and refuse to reuse an existing one.

```
 25  running = True
 26  def stop(_sig, _frame):
 27      global running
 28      running = False
 29  signal.signal(signal.SIGINT, stop)
 30  signal.signal(signal.SIGTERM, stop)
```

Set a running flag. Interrupt and termination signals flip it so the loop can finish and write a stop record.

```
 31  def command(argv):
 32      try:
 33          result = subprocess.run(argv, text=True, capture_output=True, timeout=min(args.interval, 5))
 34          return {'exit_code': result.returncode, 'stdout': result.stdout, 'stderr': result.stderr}
 35      except (OSError, subprocess.TimeoutExpired) as exc:
 36          return {'error': str(exc)}
```

Run a command directly with separate captured output streams. Limit its runtime to the smaller of the sample interval and five seconds. Record exit codes or the error instead of losing the whole sample.

```
 37  def read(path):
 38      try:
 39          return pathlib.Path(path).read_text().strip()
 40      except OSError as exc:
 41          return {'error': str(exc)}
```

Read a virtual kernel file and strip surrounding whitespace. Preserve read failures in the sample.

```
 42  metadata = vars(args) | {'started_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
 43                           'clock_note': 'monotonic_ns is comparable only within this host'}
 44  (out / 'metadata.json').write_text(json.dumps(metadata, indent=2) + '\n')
```

Save arguments and UTC start time. Monotonic values are meaningful for local differences only.

```
 45  with (out / 'samples.jsonl').open('x', encoding='utf-8') as f:
 46      start = time.monotonic()
 47      sequence = 0
 48      while running and time.monotonic() - start < args.duration:
 49          tick = time.monotonic()
 50          sample = {'sequence': sequence, 'utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
 51                    'monotonic_ns': time.monotonic_ns(),
```

Create a new JSON-lines file. Start at sample zero and continue until stopped or the duration expires. Record UTC for correlation and monotonic nanoseconds for intervals.

```
 52                    'gpu': command(['nvidia-smi', '--query-gpu=index,name,utilization.gpu,utilization.memory,memory.used,memory.total,power.draw', '--format=csv,noheader,nounits']),
```

Ask nvidia-smi for device identity, GPU and memory activity, VRAM occupancy and power. Memory activity measures time spent accessing device memory. Occupancy measures allocated capacity.

```
 53                    'cpu_stat': read('/proc/stat'), 'memory_info': read('/proc/meminfo'),
```

Read cumulative CPU time counters and Linux memory statistics. The readings describe the WSL guest.

```
 54                    'network': {name: read('/sys/class/net/' + args.interface + '/statistics/' + name)
 55                                for name in ('rx_bytes', 'tx_bytes', 'rx_packets', 'tx_packets', 'rx_errors', 'tx_errors', 'rx_dropped', 'tx_dropped')},
```

Read eight cumulative network counters from the selected interface. Rates require differences between successive readings divided by elapsed time.

```
 56                    'sockets': command(['ss', '-tin', 'dst', args.peer, 'or', 'src', args.peer]),
```

Ask ss for TCP socket details involving the peer in either direction. The filter can include other traffic to that address.

```
 57                    'processes': command(['ps', '-eo', 'pid,ppid,comm,pcpu,rss'])}
```

Collect process IDs, parent IDs, command names, CPU percentage and resident memory. The ps percentage reflects process lifetime.

```
 58          f.write(json.dumps(sample, separators=(',', ':')) + '\n')
 59          f.flush()
```

Serialize one compact JSON record per line and flush the Python buffer.

```
 60          sequence += 1
 61          delay = args.interval - (time.monotonic() - tick)
 62          if delay > 0:
 63              time.sleep(delay)
```

Increment the sequence. Subtract collection time from the interval and sleep only for the remainder. A slow sample can shift the next sample.

```
 64      f.write(json.dumps({'event': 'collector_stopped', 'utc': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'samples': sequence}) + '\n')
 65  print(out)
```

Append a stop event with the number of samples and print the output directory.

## capture-windows-counters.ps1

```
  1  param(
  2      [Parameter(Mandatory=$true)][string]$OutputPath,
  3      [int]$Samples = 40
  4  )
  5  # Samples host-wide and per-core CPU alongside memory and paging.
  6  # Start immediately before the coordinated iperf run.
```

Accept a destination and default to 40 samples for the network test.

```
  7  $counters = @('\Processor Information(*)\% Processor Time', '\Memory\Available MBytes', '\Memory\Pages Input/sec')
  8  Get-Counter -Counter $counters -SampleInterval 1 -MaxSamples $Samples -ErrorAction Continue |
  9      ForEach-Object { $_.CounterSamples | Select-Object @{Name='Timestamp';Expression={$_.Timestamp.ToString('o')}},Path,InstanceName,CookedValue,Status } |
 10      Export-Csv -LiteralPath $OutputPath -NoTypeInformation -Encoding UTF8
```

Sample CPU, available memory and page input every second. Expand each counter record and export time, path, instance, cooked value and status as CSV.

## closeout-007/access.ps1

```
  1  param([Parameter(Mandatory)][ValidateSet('Open','Close')]$Action)
```

Require an action and restrict it to Open or Close.

```
  2  $ErrorActionPreference = 'Stop'
```

Turn PowerShell errors into terminating exceptions so the rollback branch can run.

```
  3  $rule = 'InferenceLab-Client-008'
  4  $vm = '{40E0AC32-46A5-438A-A0B2-2B479E8F2E90}'
```

Set the Windows rule name and the WSL virtual machine creator identifier.

```
  5  if ($Action -eq 'Close') {
  6      Remove-NetFirewallHyperVRule -Name "$rule-WSL"
  7      Remove-NetFirewallRule -Name $rule
  8      return
  9  }
```

Close removes the named Hyper-V and Windows rules and exits the script.

```
 10  $wifi = Get-NetIPAddress -InterfaceAlias Wi-Fi -AddressFamily IPv4 -IPAddress 192.168.1.39
 11  if ($wifi.PrefixLength -ne 24 -or $wifi.AddressState -ne 'Preferred') { throw 'Check Wi-Fi address' }
```

Require the PC’s Wi-Fi address to be preferred with a 24-bit prefix.

```
 12  if (Get-NetFirewallRule -Name $rule -ErrorAction SilentlyContinue) { throw 'Existing rule' }
 13  if (Get-NetFirewallHyperVRule -Name "$rule-WSL" -ErrorAction SilentlyContinue) { throw 'Existing rule' }
```

Refuse to overwrite a rule with either name.

```
 14  New-NetFirewallRule -Name $rule -DisplayName $rule -Direction Inbound -Action Allow -Protocol TCP -InterfaceAlias Wi-Fi -LocalAddress 192.168.1.39 -RemoteAddress 192.168.1.0/24 -LocalPort 18443 -Profile Public | Out-Null
```

Create a Windows inbound allow for Wi-Fi on the Public profile. The local endpoint is 192.168.1.39 TCP 18443. The remote addresses cover the home subnet. Out-Null suppresses the returned rule object.

```
 15  try {
 16      New-NetFirewallHyperVRule -Name "$rule-WSL" -DisplayName "$rule-WSL" -VMCreatorId $vm -Direction Inbound -Action Allow -Protocol TCP -LocalAddresses 192.168.1.39 -RemoteAddresses 192.168.1.0/24 -LocalPorts 18443 | Out-Null
```

Create the equivalent WSL Hyper-V exception, scoped to its creator ID.

```
 17  } catch {
 18      Remove-NetFirewallRule -Name $rule
 19      throw
 20  }
```

If the second operation fails, remove the first rule and rethrow the exception. The two interactive commands used in this session required a separate verification.

```
 21  Get-NetFirewallHyperVRule -Name "$rule-WSL" | Select-Object Name,LocalAddresses,RemoteAddresses,LocalPorts
```

Display the Hyper-V rule name, destination, permitted sources and port.

## closeout-007/ask.py

```
  1  """Send the public test question to the approved PC endpoint using a pinned certificate."""
```

Documents the client’s purpose. Python exposes this string through __doc__.

```
  2  import argparse
  3  from getpass import getpass
  4  import hashlib
  5  from http.client import HTTPSConnection
  6  import ipaddress
  7  import json
  8  from pathlib import Path
  9  import ssl
 10  import sys
 11  import time
```

Imports the command-line parser, hidden input, SHA-256 hashing, HTTPS client, IP validation, JSON encoder, filesystem paths, TLS, command arguments and clocks in that order.

```
 13  parser = argparse.ArgumentParser(description=__doc__)
 14  parser.add_argument("--local-test", action="store_true")
 15  parser.add_argument("address", type=ipaddress.IPv4Address)
 16  parser.add_argument("port", type=int)
 17  parser.add_argument("certificate", type=Path)
 18  parser.add_argument("fingerprint", help="Expected SHA-256 of the PC certificate in DER form")
```

Builds a command-line interface. The optional switch chooses a local test. The four positional inputs become an IPv4 address, integer port, certificate path and fingerprint.

```
 19  settings = globals().get("client_settings")
 20  if settings:
 21      address, port, certificate, fingerprint = settings
 22      args = parser.parse_args([address, str(port), "embedded", fingerprint])
```

Looks for settings inserted above the script by the gateway. When present, unpack the address, port, PEM text and fingerprint. Feed the parser a placeholder path because the certificate is already in memory.

```
 23  else:
 24      args = parser.parse_args()
 25      certificate = args.certificate.read_text()
```

In the standalone version, parse the actual arguments and read the supplied certificate file.

```
 26  if args.local_test and str(args.address) != "127.0.0.1":
 27      parser.error("Use 127.0.0.1 for a local test")
 28  if not args.local_test and (not args.address.is_private or args.address.is_link_local or args.address.is_loopback):
 29      parser.error("Use the approved private LAN address")
```

Require exactly 127.0.0.1 for a local test. In LAN mode reject public, link-local and loopback destinations.

```
 30  if args.port not in range(1024, 65536) or args.port == 50052:
 31      parser.error("Use the approved inference API port")
```

Keep the client away from privileged ports and the RPC worker on 50052. The generated script supplies 18443.

```
 32  context = ssl.create_default_context(cadata=certificate)
```

Load the public certificate as a TLS trust anchor. The default context also checks the identity of the endpoint.

```
 33  body = json.dumps({"messages": [{"role": "user", "content": "What does TCP do? Answer briefly."}],
 34                     "temperature": 0, "stream": True, "max_tokens": 64})
```

Serialize a single user message. Request streaming, greedy sampling and a maximum of 64 generated tokens. The probe sends this body too.

```
 37  def connect():
 38      conn = HTTPSConnection(str(args.address), args.port, context=context, timeout=60)
 39      conn.connect()
```

Define a reusable connection function. Constructing the object configures it. Calling connect establishes TCP and performs the TLS handshake.

```
 40      if conn.sock.getpeercert(binary_form=True) != expected:
 41          conn.close()
 42          raise RuntimeError("Unexpected certificate")
 43      return conn
```

Compare the certificate bytes returned by the peer against the expected certificate. Close and raise on mismatch. Return the verified connection otherwise.

```
 46  expected = ssl.PEM_cert_to_DER_cert(certificate)
 47  if hashlib.sha256(expected).hexdigest() != args.fingerprint.lower().replace(":", ""):
 48      raise SystemExit("Certificate fingerprint mismatch")
```

Convert printable PEM to binary DER. Hash those bytes and compare the hexadecimal digest with the supplied fingerprint, ignoring case and colon separators. The generated script carries both values together, so verify the file independently during transfer.

```
 49  conn = connect()
 50  conn.request("POST", "/v1/chat/completions", body, {"Content-Type": "application/json"})
 51  status = conn.getresponse().status
 52  conn.close()
```

Open the first connection. POST the JSON with no authorization header. Read the HTTP status and close this connection.

```
 53  if status not in (401, 403):
 54      raise SystemExit(f"Anonymous request returned {status}. Stop the test.")
 55  print(f"Anonymous HTTPS request returned {status}.")
```

Expect rejection. A 401 indicates missing credentials. A 403 can also indicate a source or path rejection, so check the gateway log before treating it as an authentication success.

```
 56  if settings and sys.argv[1:] == ["--probe"]:
 57      raise SystemExit(0)
```

End the generated probe successfully here. This branch never asks for a key or sends an authenticated request.

```
 58  key = getpass("Temporary API key: ")
 59  start = time.monotonic_ns()
 60  conn = connect()
 61  connected = time.monotonic_ns()
```

Read the key without echo. Start the clock after typing. Open a fresh HTTPS connection and mark handshake completion.

```
 62  conn.request("POST", "/v1/chat/completions", body,
 63               {"Content-Type": "application/json", "Authorization": "Bearer " + key})
 64  response = conn.getresponse()
 65  if response.status != 200:
 66      raise SystemExit(f"HTTP {response.status}")
```

Send the same question with a Bearer header. Read response headers and require HTTP 200 before parsing the stream.

```
 67  first = None
 68  answer = []
 69  for line in response:
 70      if not line.startswith(b"data: "):
 71          continue
```

Start with no first-text timestamp and an empty list. Iterate through response lines, skipping anything outside the expected server-sent event data format.

```
 72      if line.strip() == b"data: [DONE]":
 73          break
```

Stop when the server sends its completion marker.

```
 74      choices = json.loads(line[6:]).get("choices")
 75      if choices and (text := choices[0]["delta"].get("content")):
```

Strip the six-byte prefix, decode JSON and look for the first choice’s text fragment. The assignment expression stores the fragment while testing whether it contains text.

```
 76          if first is None:
 77              first = time.monotonic_ns()
 78          answer.append(text)
```

Timestamp the first nonempty fragment once. Append every fragment in order. One fragment may represent several tokens.

```
 79  else:
 80      raise SystemExit("Incomplete stream")
```

Python’s loop else executes if the iterator ends without break. Treat a dropped stream as an error.

```
 81  end = time.monotonic_ns()
 82  conn.close()
 83  if first is None:
 84      raise SystemExit("No text received")
```

Mark completion, close the connection and reject an empty answer.

```
 85  print(json.dumps({"anonymous_status": status, "authenticated_status": response.status,
 86                    "connection_ms": (connected-start)/1e6, "first_text_ms": (first-start)/1e6,
 87                    "complete_ms": (end-start)/1e6, "answer": "".join(answer)}))
```

Print JSON with both statuses, connection duration, time to first text, total duration and joined answer. Dividing nanoseconds by a million produces milliseconds. All durations start before the second connection.

## closeout-007/client.sh

```
  1  #!/usr/bin/env bash
  2  # One fresh worker per mode. Run after checking both endpoints and free CUDA memory.
  3  set -euo pipefail
  4  umask 077
  5  mode=${1:?Choose clean or timing}
  6  [[ ${2:-} == --confirmed-isolation && $(id -u) != 0 ]]
  7  tools=$(cd "$(dirname "$0")/.." && pwd)
  8  deps="$HOME/inference-lab-deps"
  9  clean="$deps/llama.cpp"
 10  timing="$deps/llama-timing-003"
 11  rpc="$deps/llama-tcp-004"
 12  model="$HOME/inference-lab-models/qwen2.5-14b-instruct-q5_k_m-00001-of-00003.gguf"
 13  peer=169.254.77.253
 14  route=$(ip -4 route get "$peer")
 15  [[ "$route" == "$peer dev "* && "$route" == *"src 169.254.136.77 "* ]]
 16  iface=$(awk '{print $3}' <<<"$route")
 17  unset GGML_RPC_DEBUG LAB_ACTIVATION_FILE LAB_TCP_INFO LAB_RPC_SEND LAB_TIMING
 18  export LC_ALL=C
```

Require confirmed isolation and normal user privileges. Locate the builds, model and peer. Check the Ethernet source and clear inherited diagnostics.

```
 19  case "$mode" in
 20    clean)
 21      [[ $(git -C "$clean" rev-parse HEAD) == 5595b906da7fe0e9b60bdfa70ad657db6ca9e230 ]]
 22      git -C "$clean" diff --quiet HEAD
 23      root="$clean/build-cuda"
 24      export LD_LIBRARY_PATH="$root/bin"
 25      trials=(upstream upstream upstream)
 26      ;;
 27    timing)
 28      (cd "$timing" && sha256sum -c binaries.sha256)
 29      root="$timing/build"
 30      export LD_LIBRARY_PATH="$rpc:$root/bin"
 31      trials=(plain traced observed grouped grouped observed traced plain traced grouped plain observed)
 32      ;;
 33    *) exit 2 ;;
 34  esac
```

Choose three clean upstream trials or the twelve ordered timing trials. Verify the appropriate source or binary identity.

```
 35  dir="$HOME/inference-lab-results/closeout-007-$mode/pc"
 36  mkdir -p "$(dirname "$dir")"
 37  mkdir "$dir"
 38  cd "$dir"
 39  bin="$root/bin/llama-bench"
 40  test -x "$bin"
 41  ldd "$bin" >libraries.txt
 42  if [[ "$mode" == timing ]]; then grep -F "$rpc/libggml-rpc.so.1" libraries.txt; fi
 43  sha256sum "$bin" "$root"/bin/libggml-{cuda,rpc}.so >build.sha256
 44  if [[ "$mode" == timing ]]; then sha256sum "$rpc/libggml-rpc.so.1" >>build.sha256; fi
 45  (cd "$(dirname "$model")" && sha256sum -c "$tools/timing-003/qwen14.sha256") >model-check.txt
 46  printf '%s\n' "$route" >route.txt
```

Create a fresh directory and verify library resolution, build hashes, model hashes and route.

```
 47  collector=
 48  stop_collector() {
 49    if [[ -n "$collector" ]]; then
 50      kill -TERM "$collector" 2>/dev/null || true
 51      wait "$collector"
 52      collector=
 53    fi
 54  }
 55  trap stop_collector EXIT
```

Define collector cleanup and register it on shell exit.

```
 56  for i in "${!trials[@]}"; do
 57    name=${trials[$i]}
 58    trial="$dir/$name-$i"
 59    mkdir "$trial"
 60    unset LAB_TCP_INFO
 61    export LAB_TIMING=0 LAB_RPC_SEND=separate
 62    if [[ "$name" == traced || "$name" == observed || "$name" == grouped ]]; then
 63      export LAB_TIMING=1 LAB_TCP_INFO=1
 64    fi
 65    if [[ "$name" == grouped ]]; then export LAB_RPC_SEND=grouped; fi
```

Set the trial directory and reset diagnostics. Enable timing and snapshots in traced modes and grouped writes only in grouped mode. Line 60 fixes the inherited snapshot setting.

```
 66    if [[ "$name" == observed ]]; then
 67      python3 "$tools/capture-inference-metrics.py" --run-id "closeout-007-$i" --host-label pc \
 68        --interface "$iface" --peer "$peer" --output-dir "$trial/metrics" --duration 180 >"$trial/collector.log" 2>&1 &
 69      collector=$!
 70      sleep 2
 71      test -s "$trial/metrics/closeout-007-$i/pc/samples.jsonl"
 72    fi
 73    [[ $(ip -4 route get "$peer" | head -n1) == "${route%%$'\n'*}" ]]
```

Start the collector for observed trials and require data. Recheck the route.

```
 74    args=(-m "$model" --rpc "$peer:50052" -dev CUDA0/RPC0 -sm layer -ts 71/27
 75          -ot '^output(_norm)?[.]weight$=CUDA0' -ngl 99 -p 0 -n 64 -b 128 -ub 128 -r 3 -v -o json --offline)
 76    printf '%q ' "$bin" "${args[@]}" >"$trial/command.txt"
 77    printf '%s %s %s\n' "$LAB_TIMING" "$LAB_RPC_SEND" "${LAB_TCP_INFO:-0}" >"$trial/settings.txt"
 78    date -u --iso-8601=ns >"$trial/start.utc"
 79    timeout -k 5s 180s "$bin" "${args[@]}" >"$trial/bench.json" 2>"$trial/client.log"
 80    date -u --iso-8601=ns >"$trial/stop.utc"
 81    stop_collector
```

Save the workload, settings and timestamps. Run three 64-step repetitions under a timeout and stop collection.

```
 82    python3 - "$trial" <<'PY'
 83  import json, pathlib, re, sys
 84  trial = pathlib.Path(sys.argv[1])
 85  row, = json.loads((trial / "bench.json").read_text())
 86  log = (trial / "client.log").read_text(errors="replace")
 87  devices = dict(re.findall(r"layer\s+(\d+) assigned to device (\w+)", log))
 88  if any(devices.get(str(i)) != ("CUDA0" if i < 36 else "RPC0") for i in range(48)):
 89      raise SystemExit("Placement failed")
 90  for name in ("output.weight", "output_norm.weight"):
 91      if not re.search(rf"tensor {re.escape(name)} .*buffer type overridden to CUDA0", log):
 92          raise SystemExit("Output override failed")
 93  if len(row["samples_ns"]) != 3 or row["n_gen"] != 64:
 94      raise SystemExit("Unexpected benchmark")
 95  print(trial.name, row["avg_ts"], row["samples_ns"])
 96  PY
```

Validate all block assignments, output overrides and sample counts using embedded Python.

```
 97    if [[ "$LAB_TIMING" == 1 ]]; then
 98      python3 "$tools/timing-003/verify14.py" "$trial/client.log" "$trial/bench.json"
 99      python3 "$tools/tcp-004/analyze.py" "$trial" >"$trial/tcp.json"
100    fi
101  done
```

Verify and analyze the traced trials.

```
102  if [[ "$mode" == clean ]]; then
103    mkdir "$dir/fixture"
104    cd "$dir/fixture"
105    c++ -std=c++17 -O2 -I"$clean/include" -I"$clean/ggml/include" "$tools/correctness-005/generate.cpp" \
106      -L"$root/bin" -Wl,-rpath,"$root/bin" -lllama -lggml-rpc -lggml -lggml-base -o generate
107    [[ $(ip -4 route get "$peer" | head -n1) == "${route%%$'\n'*}" ]]
108    timeout -k 5s 180s ./generate "$model" remote >stdout.log 2>engine.log
109    for file in tokens.ids prompt.ids logits.f32; do
110      sha256sum "$file"
111      cmp "$file" "$HOME/inference-lab-results/correctness-005/grouped/$file"
112    done
113  fi
```

Compile the clean correctness fixture, run it remotely and compare token IDs, prompt IDs and logits byte for byte against the grouped run.

## closeout-007/compare.py

```
  1  """Compare matched PC conditions by trial and by round, using measured decode time."""
  2  import argparse
  3  import json
  4  import sys
  5  from pathlib import Path
  6  from statistics import mean, median
  8  parser = argparse.ArgumentParser(description=__doc__)
  9  parser.add_argument("pc", type=Path, help="closeout-007-timing/pc")
 10  args = parser.parse_args()
 11  modes = ("plain", "traced", "observed", "grouped")
 12  settings = {"plain": "0 separate 0", "traced": "1 separate 1",
 13              "observed": "1 separate 1", "grouped": "1 grouped 1"}
 14  results = {mode: [] for mode in modes}
 15  trials = sorted((p for p in args.pc.iterdir() if p.is_dir()), key=lambda p: int(p.name.split("-")[1]))
 16  if len(trials) != 12:
 17      parser.error("Need all 12 trials")
 18  reference = None
 19  mixed_controls = False
```

Set the expected settings for four conditions and require twelve numbered trials.

```
 20  for index, path in enumerate(trials):
 21      mode, number = path.name.split("-")
 22      actual = (path / "settings.txt").read_text().strip()
 23      if mode == "plain" and actual == "0 separate 1":
 24          mixed_controls = True
 25      elif actual != settings[mode]:
 26          parser.error(f"Unexpected settings in {path}")
 27      if int(number) != index:
 28          parser.error(f"Unexpected order or settings in {path}")
```

Detect mixed plain controls and reject other settings or ordering mistakes.

```
 29      row, = json.loads((path / "bench.json").read_text())
 30      config = {k: v for k, v in row.items() if k not in {
 31          "samples_ns", "samples_ts", "test_time", "avg_ns", "avg_ts", "stddev_ns", "stddev_ts"
 32      }}
 33      if reference is None:
 34          reference = config
 35      if config != reference or (row["n_gen"], row["n_prompt"], row["n_depth"]) != (64, 0, 0):
 36          parser.error(f"Workload changed in {path}")
 37      samples = row["samples_ns"]
 38      if len(samples) != 3 or min(samples) <= 0:
 39          parser.error(f"Bad samples in {path}")
```

Compare constant benchmark fields and require three positive timing samples for the intended workload.

```
 40      trial = {"trial": index + 1, "ms_per_step": mean(samples) / 64e6,
 41               "steps_per_s": 64e9 / mean(samples)}
 42      trial["settings"] = actual
 43      log = (path / "client.log").read_text().splitlines()
 44      if any(line.startswith("TCP ") for line in log) != actual.endswith(" 1"):
 45          parser.error(f"TCP snapshot mismatch in {path}")
 46      if any(line.startswith("LAB ") for line in log) != actual.startswith("1 "):
 47          parser.error(f"Timing mismatch in {path}")
```

Calculate latency and rate. Check that the actual logs agree with the diagnostic settings.

```
 48      if mode != "plain":
 49          spans = [line.split() for line in log if " repetition " in line and line.startswith("LAB ")]
 50          if len(spans) != 3:
 51              parser.error(f"Missing repetition spans in {path}")
 52          mono = [int(s[2]) - int(s[1]) for s in spans]
 53          trial["monotonic_ms_per_step"] = mean(mono) / 64e6
 54          trial["wall_minus_monotonic_ms"] = [(a-b)/1e6 for a, b in zip(samples, mono)]
 55          trace = json.loads((path / "tcp.json").read_text())
 56          if trace["steps"] != 192 or trace["mode"] != mode:
 57              parser.error(f"Bad trace in {path}")
 58          for key in ("median_write_calls", "retrans_during_get", "slow_steps", "max_ms"):
 59              trial[key] = trace[key]
```

For instrumented trials compare three monotonic spans with the benchmark clock. Import write counts, retransmissions and tail measurements.

```
 60      if mode == "observed":
 61          capture, = (path / "metrics").glob("*/pc/samples.jsonl")
 62          events = [json.loads(line) for line in capture.read_text().splitlines()]
 63          stop = events.pop()
 64          if stop["event"] != "collector_stopped" or stop["samples"] != len(events):
 65              parser.error(f"Collector did not stop cleanly in {path}")
 66          trial["samples"] = len(events)
 67          trial["command_errors"] = sum(event[k].get("exit_code") != 0
 68                                        for event in events for k in ("gpu", "sockets", "processes"))
 69          trial["decode_samples"] = 0
```

Verify sampler shutdown and count command errors.

```
 70          windows = []
 71          for line in (path / "client.log").read_text().splitlines():
 72              if line.startswith("LAB ") and " repetition " in line:
 73                  fields = line.split()
 74                  windows.append((int(fields[1]), int(fields[2])))
 75          for event in events:
 76              tick = event["monotonic_ns"]
 77              if any(start <= tick <= end for start, end in windows):
 78                  trial["decode_samples"] += 1
 79      results[mode].append(trial)
```

Count samples inside measured decode windows and retain the trial.

```
 81  summary = {}
 82  for mode, rows in results.items():
 83      if [(r["trial"]-1)//4 for r in rows] != [0, 1, 2]:
 84          parser.error(f"Expected one {mode} trial per round")
 85      if mode == "plain" and mixed_controls:
 86          continue
 87      ms = mean(r["ms_per_step"] for r in rows)
 88      summary[mode] = {"steps": 576, "ms_per_step": ms, "steps_per_s": 1000 / ms,
 89                       "median_trial_ms": median(r["ms_per_step"] for r in rows)}
```

Require one trial per condition in each round. Skip pooled plain results when controls are mixed. Summarize 576 measured steps per valid condition.

```
 90      if mode != "plain":
 91          mono = [r["monotonic_ms_per_step"] for r in rows]
 92          summary[mode]["monotonic_ms_per_step"] = mean(mono)
 93          summary[mode]["monotonic_steps_per_s"] = 1000 / mean(mono)
 94          summary[mode]["monotonic_median_trial_ms"] = median(mono)
```

Calculate monotonic rates and median trial times for traced conditions.

```
 95  effects = {}
 96  for name, base, changed in (("trace", "plain", "traced"), ("collector", "traced", "observed"),
 97                              ("grouping", "traced", "grouped"), ("combined", "plain", "observed")):
 98      if mixed_controls and base == "plain":
 99          continue
100      metric = "ms_per_step" if base == "plain" else "monotonic_ms_per_step"
101      a, b = summary[base][metric], summary[changed][metric]
102      effects[name] = {"metric": metric, "delta_ms": b - a, "latency_pct": 100 * (b / a - 1),
103                       "rate_pct": 100 * (a / b - 1),
104                       "round_latency_pct": [100 * (y[metric] / x[metric] - 1)
105                                            for x, y in zip(results[base], results[changed])]}
106  if mixed_controls:
107      print("Mixed controls. Excluding pooled plain comparisons.", file=sys.stderr)
108  print(json.dumps({"mixed_controls": mixed_controls, "trials": results, "summary": summary, "effects": effects}, indent=2))
```

Compare tracing, collection, grouping and combined effects. Exclude contaminated controls. Compute latency and rate changes separately and report each round.

## closeout-007/gateway.py

```
  1  """One authenticated streaming request through a source-restricted HTTPS gateway."""
  2  import argparse
  3  import hashlib
  4  import ipaddress
  5  from http.client import HTTPConnection
  6  from http.server import BaseHTTPRequestHandler, HTTPServer
```

Describe the service and import command-line handling, hashing, IP networks, the outgoing HTTP client and the incoming request handler and server.

```
  7  import json
  8  import os
  9  from pathlib import Path
 10  import re
 11  import secrets
 12  import signal
 13  import socket
 14  import ssl
 15  import subprocess
 16  import time
```

Import JSON, operating system functions, filesystem paths, regular expressions, secure randomness, signals, sockets, TLS, child processes and clocks.

```
 18  home = Path.home()
 19  root = home / "inference-lab-deps/llama.cpp/build-cuda/bin"
 20  models = home / "inference-lab-models"
 21  base = home / "inference-lab-results/client-008/pc"
 22  path = "/v1/chat/completions"
 23  peer = "169.254.77.253"
```

Resolve the Ubuntu home directory and locate the clean build, model files and run records. Define the only supported endpoint and the worker Ethernet address.

```
 24  parser = argparse.ArgumentParser(description=__doc__)
 25  parser.add_argument("mode", choices=["local", "probe", "distributed"])
 26  args = parser.parse_args()
 27  local = args.mode == "local"
 28  host = "127.0.0.1" if local else "192.168.1.39"
 29  clients = ipaddress.ip_network("127.0.0.1/32" if local else "192.168.1.0/24")
```

Choose local inference, a harmless probe or distributed inference. Local uses loopback. The other two bind the PC Wi-Fi address and allow the home subnet.

```
 30  os.umask(0o077)
 31  folder = base / (args.mode + "-" + secrets.token_hex(4))
 32  folder.mkdir()
 33  identity = folder if local else base / "wifi"
 34  identity.mkdir(exist_ok=True)
```

Mask group and other permissions on new files. Make a fresh run directory. Keep a shared Wi-Fi certificate directory so the client can use the same public certificate after the probe.

```
 35  cert = identity / "cert.pem"
 36  private = identity / "private.pem"
 37  token = secrets.token_hex(32)
 38  (folder / "key").write_text(token)
```

Name the certificate and private key files. Generate 32 random bytes as 64 hexadecimal characters for the public-facing key. Save it in the private run directory.

```
 39  if not cert.exists():
 40      subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
 41                  "-subj", "/CN=InferenceLab", "-addext", f"subjectAltName=IP:{host}",
 42                  "-keyout", private, "-out", cert], stderr=subprocess.DEVNULL, check=True)
```

If there is no certificate yet, ask OpenSSL for a one-day self-signed RSA certificate with an IP subject alternative name. Store the key separately. The key is unencrypted on disk and relies on file permissions. A failed command raises.

```
 43  fingerprint = hashlib.sha256(ssl.PEM_cert_to_DER_cert(cert.read_text())).hexdigest()
 44  print("Certificate", cert, fingerprint, flush=True)
 45  if not local:
 46      script = Path(__file__).with_name("ask.py").read_text()
 47      settings = f'\nclient_settings = ("{host}", 18443, {cert.read_text()!r}, "{fingerprint}")\n'
 48      (identity / "ask-windows.py").write_text(settings + script)
```

Fingerprint the certificate and print its public identity. For Wi-Fi, prepend connection settings and the public certificate to ask.py to create the Windows script. The private key stays on the PC.

```
 49  backend_key = secrets.token_hex(32)
 50  (folder / "backend.key").write_text(backend_key)
 51  with socket.socket() as sock:
 52      sock.bind(("127.0.0.1", 0))
 53      port = sock.getsockname()[1]
```

Create an independent server credential. Ask the OS for a free local port by binding to port zero. The temporary socket closes on exit, leaving a small race before the backend binds.

```
 56  def check_route():
 57      route = subprocess.check_output(["ip", "-4", "route", "get", peer], text=True)
 58      if not route.startswith(peer + " dev ") or "src 169.254.136.77 " not in route or " via " in route:
 59          raise RuntimeError("Direct Ethernet unavailable")
 60      return route
```

Query the Linux route to the worker. Require a direct route with the expected PC Ethernet source and no gateway. Return the route for the run record.

```
 63  class Gateway(BaseHTTPRequestHandler):
 64      def setup(self):
 65          super().setup()
 66          self.connection.settimeout(15)
 67          self.connection.do_handshake()
```

Subclass the HTTP handler. Set up the request streams, apply a 15-second socket timeout and complete the TLS handshake before processing HTTP.

```
 69      def do_POST(self):
 70          if ipaddress.ip_address(self.client_address[0]) not in clients or self.path != path:
 71              self.send_error(403)
 72              return
```

Handle POST. Reject clients outside the configured network or requests for a different path with 403.

```
 73          if not secrets.compare_digest(self.headers.get("Authorization", "").encode(),
 74                                        ("Bearer " + token).encode()):
 75              self.send_error(401)
 76              return
```

Compare the provided Authorization header against the expected Bearer value using a timing-resistant equality check. A missing or incorrect key returns 401.

```
 77          if args.mode == "probe":
 78              self.send_error(503)
 79              return
```

A valid key in probe mode still returns 503 because no inference process is running.

```
 80          length = self.headers.get("Content-Length", "")
 81          if not length.isdecimal() or len(length) > 4 or not 0 < int(length) <= 4096:
 82              self.send_error(400)
 83              return
```

Require a decimal content length between 1 and 4096 bytes. Reject missing, malformed or oversized lengths with 400.

```
 84          try:
 85              question = json.loads(self.rfile.read(int(length)))["messages"][0]["content"]
 86          except (ValueError, TypeError, IndexError, KeyError):
 87              self.send_error(400)
 88              return
```

Read that many bytes, decode JSON and extract the first message’s content. Catch malformed structures and reject them.

```
 89          if not isinstance(question, str) or not 0 < len(question) <= 256:
 90              self.send_error(400)
 91              return
```

Accept only a string containing 1 to 256 characters.

```
 92          body = json.dumps({"messages": [{"role": "user", "content": question}],
 93                             "max_tokens": 64, "temperature": 0, "stream": True})
 94          upstream = HTTPConnection("127.0.0.1", port, timeout=45)
```

Build a fresh single-user request with fixed generation limits. Create a separate loopback HTTP connection to the inference process.

```
 95          try:
 96              if not local:
 97                  try:
 98                      check_route()
 99                  except (RuntimeError, subprocess.CalledProcessError):
100                      self.send_error(503, "Direct Ethernet unavailable")
101                      return
```

Recheck Ethernet before forwarding a distributed request. A failed route check returns 503. The check applies at request start.

```
102              start = time.monotonic()
103              upstream.request("POST", path, body, {"Content-Type": "application/json",
104                               "Authorization": "Bearer " + backend_key})
105              reply = upstream.getresponse()
106              if reply.status != 200:
107                  self.send_error(502)
108                  return
```

Start the server-side clock. Forward the request with the internal credential. Convert a backend error status to 502.

```
109              self.send_response(200)
110              self.send_header("Content-Type", "text/event-stream")
111              self.end_headers()
112              for line in reply:
113                  self.wfile.write(line)
114                  if line.strip() == b"data: [DONE]":
115                      self.server.done = True
116                      print("Stream complete", time.monotonic()-start, "s", flush=True)
117                      break
```

Send success headers and relay the event stream line by line. A completion marker ends the one-request session and logs elapsed time.

```
118          finally:
119              upstream.close()
```

Close the backend connection even on exceptions or early return.

```
122  def start_backend(log):
123      model = "qwen2.5-0.5b-instruct-q4_k_m.gguf" if local else "qwen2.5-14b-instruct-q5_k_m-00001-of-00003.gguf"
124      command = [str(root / "llama-server"), "--host", "127.0.0.1", "--port", str(port),
125                 "--api-key-file", str(folder / "backend.key"), "--no-slots", "--no-webui",
126                 "--no-agent", "--no-webui-mcp-proxy", "--offline", "-m", str(models / model),
127                 "-ngl", "99", "-np", "1", "-c", "512", "-b", "128", "-ub", "128"]
```

Choose the small local model or first shard of the 14B model. Configure loopback, the internal key, disabled auxiliary interfaces, offline mode, GPU offload, one slot, 512 context positions and 128-token batch limits.

```
128      if local:
129          command += ["-dev", "CUDA0"]
130      else:
131          (folder / "route.txt").write_text(check_route())
132          command += ["--rpc", peer + ":50052", "-dev", "CUDA0/RPC0", "-sm", "layer",
133                      "-ts", "71/27", "-ot", "^output(_norm)?[.]weight$=CUDA0"]
```

Local mode uses CUDA0. Distributed mode saves the checked route, adds RPC0, selects layer splitting and overrides the output projection and normalization weights to CUDA0. The 71/27 ratio is applied to 49 placement slots.

```
134      return subprocess.Popen(command, stdout=log, stderr=log, env=dict(os.environ, LD_LIBRARY_PATH=str(root)))
```

Start the server as a child process. Redirect both output streams to the run log and select libraries from the pinned build.

```
137  def ready(process):
138      deadline = time.monotonic() + 150
139      while time.monotonic() < deadline and process.poll() is None:
140          conn = HTTPConnection("127.0.0.1", port, timeout=3)
141          try:
142              conn.request("GET", "/health")
143              if conn.getresponse().status == 200:
144                  break
```

Poll the health endpoint until ready, process exit or the 150-second deadline. Each connection uses a three-second timeout.

```
145          except OSError:
146              pass
147          finally:
148              conn.close()
149          time.sleep(0.25)
150      else:
151          raise RuntimeError("Backend failed to start")
```

Retry connection failures, close each attempt and wait a quarter second. A loop exit without a successful break raises.

```
152      if not local:
153          log = (folder / "server.log").read_text(errors="replace")
154          layers = dict(re.findall(r"layer\s+(\d+) assigned to device (\w+)", log))
155          if any(layers.get(str(i)) != ("CUDA0" if i < 36 else "RPC0") for i in range(48)):
156              raise RuntimeError("Check layer placement")
```

Parse actual layer assignments from the server log. Require blocks 0 through 35 on CUDA0 and 36 through 47 on RPC0.

```
157          for name in ("output.weight", "output_norm.weight"):
158              if not re.search(rf"tensor {re.escape(name)} .*buffer type overridden to CUDA0", log):
159                  raise RuntimeError("Check output placement")
```

Require both output weight overrides in the log. This checks planned placement. The worker’s own GPU events establish execution.

```
162  process = None
165  def exit_cleanly(*_):
166      raise SystemExit(0)
169  signal.signal(signal.SIGTERM, exit_cleanly)
```

Initialize the child process handle. Convert termination signals into a normal Python exit so the cleanup block runs.

```
170  try:
171      if args.mode != "probe":
172          with (folder / "server.log").open("x") as log:
173              process = start_backend(log)
174              ready(process)
```

Skip backend launch in probe mode. Otherwise create a fresh log, launch the server and wait until all readiness checks pass.

```
175      with HTTPServer((host, 18443), Gateway) as server:
176          context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
177          context.load_cert_chain(cert, private)
178          server.socket = context.wrap_socket(server.socket, server_side=True, do_handshake_on_connect=False)
```

Bind the gateway to port 18443 and wrap its listening socket in a server TLS context. The handler performs the individual handshakes.

```
179          server.done = False
180          server.timeout = 1
181          deadline = time.monotonic() + 240
182          print("Ready", host, "18443", flush=True)
183          while not server.done and time.monotonic() < deadline:
184              server.handle_request()
```

Start with no completed response. Poll the listener each second until a stream completes or the four-minute window expires. A request already in progress can extend the elapsed time.

```
185  finally:
186      if process:
187          process.terminate()
188          try:
189              process.wait(10)
190          except subprocess.TimeoutExpired:
191              process.kill()
192              process.wait()
```

On exit, terminate the child and wait up to ten seconds. Force termination if it fails to exit.

```
193      if args.mode != "probe":
194          private.unlink()
195      (folder / "key").unlink()
196      (folder / "backend.key").unlink()
197      print("Stopped", flush=True)
```

Keep the private TLS key between probe and distributed mode. Remove it after the other modes. Delete both temporary API keys and announce shutdown. The firewall rules require separate cleanup.

## closeout-007/loopback.py

```
  1  """Run one authenticated streaming fixture on PC loopback. No remote worker."""
  2  from http.client import HTTPSConnection
  3  import json
  4  from pathlib import Path
  5  import secrets
  6  import socket
  7  import ssl
  8  import subprocess
  9  import tempfile
 10  import time
 12  home = Path.home()
 13  server = home / "inference-lab-deps/llama.cpp/build-cuda/bin/llama-server"
 14  model = home / "inference-lab-models/qwen2.5-0.5b-instruct-q4_k_m.gguf"
 15  with socket.socket() as probe:
 16      probe.bind(("127.0.0.1", 0))
 17      port = probe.getsockname()[1]
```

Import the local HTTPS test tools, identify the small model and select a temporary loopback port.

```
 18  with tempfile.TemporaryDirectory() as private:
 19      key = secrets.token_hex(32)
 20      key_path = Path(private) / "key"
 21      key_path.write_text(key + "\n")
 22      key_path.chmod(0o600)
 23      cert = Path(private) / "cert.pem"
 24      private_key = Path(private) / "private.pem"
 25      subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
 26                      "-subj", "/CN=localhost", "-addext", "subjectAltName=IP:127.0.0.1",
 27                      "-keyout", private_key, "-out", cert], check=True, stderr=subprocess.DEVNULL)
 28      context = ssl.create_default_context(cafile=str(cert))
```

Generate a private temporary credential and a one-day local certificate. Trust its public half in the test client.

```
 29      args = [str(server), "--ssl-cert-file", str(cert), "--ssl-key-file", str(private_key), "--no-slots", "--host", "127.0.0.1", "--port", str(port), "--api-key-file", str(key_path),
 30              "--no-webui", "--no-agent", "--no-webui-mcp-proxy", "--offline", "-m", str(model),
 31              "-dev", "CUDA0", "-ngl", "99", "-c", "512", "-np", "1"]
 32      start = time.monotonic()
 33      with open("server.log", "x") as log, subprocess.Popen(args, stdout=log, stderr=log) as process:
```

Configure the server itself to provide TLS. Launch it with one slot and save its log.

```
 34          try:
 35              deadline = start + 90
 36              while time.monotonic() < deadline:
 37                  if process.poll() is not None:
 38                      raise RuntimeError("Server exited. See server.log")
 39                  conn = HTTPSConnection("127.0.0.1", port, context=context, timeout=5)
 40                  try:
 41                      conn.request("GET", "/health")
 42                      response = conn.getresponse()
 43                      if response.status == 200:
 44                          break
 45                  except ConnectionRefusedError:
 46                      pass
 47                  finally:
 48                      conn.close()
 49                  time.sleep(0.2)
 50              else:
 51                  raise TimeoutError("Server not ready")
 52              ready = time.monotonic()
```

Poll health for up to 90 seconds, retrying connection refusals and checking child status. Mark readiness.

```
 53              body = json.dumps({"messages": [{"role": "user", "content": "What does TCP do? Answer briefly."}],
 54                                 "stream": True, "temperature": 0, "max_tokens": 32})
 55              conn = HTTPSConnection("127.0.0.1", port, context=context, timeout=60)
 56              conn.request("POST", "/v1/chat/completions", body, {"Content-Type": "application/json"})
 57              denied = conn.getresponse().status
 58              conn.close()
 59              if denied not in (401, 403):
 60                  raise RuntimeError(f"Unexpected anonymous status {denied}")
```

Send a 32-token streaming fixture without credentials and require rejection.

```
 61              conn = HTTPSConnection("127.0.0.1", port, context=context, timeout=60)
 62              begin = time.monotonic()
 63              conn.request("POST", "/v1/chat/completions", body,
 64                           {"Content-Type": "application/json", "Authorization": "Bearer " + key})
 65              response = conn.getresponse()
 66              if response.status != 200:
 67                  raise RuntimeError(f"Request failed with HTTP {response.status}")
 68              first = None
 69              chunks = []
```

Send the authenticated request, time it and require HTTP 200.

```
 70              for line in response:
 71                  if not line.startswith(b"data: "):
 72                      continue
 73                  if line.strip() == b"data: [DONE]":
 74                      break
 75                  choices = json.loads(line[6:]).get("choices")
 76                  if choices and (content := choices[0]["delta"].get("content")):
 77                      if first is None:
 78                          first = time.monotonic()
 79                      chunks.append(content)
 80              else:
 81                  raise RuntimeError("Stream ended without completion")
 82              conn.close()
 83              if first is None:
 84                  raise RuntimeError("Empty answer")
```

Read event lines until completion. Timestamp the first text and reject incomplete or empty responses.

```
 85              print(json.dumps({"scope": "PC loopback HTTPS", "anonymous_http": denied, "authenticated_http": 200,
 86                                "ready_s": ready-start, "first_text_ms": (first-begin)*1000,
 87                                "complete_ms": (time.monotonic()-begin)*1000, "answer": "".join(chunks)}))
```

Report startup, first text and completion durations with the answer.

```
 88          finally:
 89              process.terminate()
 90              try:
 91                  process.wait(10)
 92              except subprocess.TimeoutExpired:
 93                  process.kill()
 94                  process.wait()
 95      with socket.socket() as probe:
 96          if probe.connect_ex(("127.0.0.1", port)) == 0:
 97              raise RuntimeError("Listener remains open")
```

Stop the process, escalating if necessary. Verify the local port is closed.

## closeout-007/worker.sh

```
  1  #!/usr/bin/env bash
  2  # Foreground worker. Run only after both hosts have verified isolation.
  3  set -euo pipefail
  4  umask 077
  5  mode=${1:?Choose clean or timing}
  6  [[ ${2:-} == --confirmed-isolation && $(id -u) != 0 ]]
  7  case "$mode" in
  8    clean)
  9      checkout="$HOME/inference-lab-deps/llama-feasibility"
 10      [[ $(git -C "$checkout" rev-parse HEAD) == 5595b906da7fe0e9b60bdfa70ad657db6ca9e230 ]]
 11      [[ -z $(git -C "$checkout" status --porcelain) ]]
 12      root="$checkout/build-cuda-clean"
 13      ;;
 14    timing) root="$HOME/inference-lab-deps/llama-timing-003/build" ;;
 15    *) exit 2 ;;
 16  esac
```

Require a confirmed ordinary-user session. Select the clean pinned checkout or the timing build.

```
 17  bin="$root/bin/ggml-rpc-server"
 18  route=$(ip -4 route get 169.254.136.77)
 19  [[ "$route" == "169.254.136.77 dev "* && "$route" == *"src 169.254.77.253 "* ]]
 20  test -z "$(ss -Hlt 'sport = :50052')"
 21  test -x "$bin"
 22  dir="$HOME/inference-lab-results/closeout-007-$mode/laptop"
 23  mkdir -p "$(dirname "$dir")"
 24  mkdir "$dir"
 25  cd "$dir"
 26  unset GGML_RPC_DEBUG LAB_TCP_INFO LAB_RPC_SEND LAB_ACTIVATION_FILE
 27  export LD_LIBRARY_PATH="$root/bin" LAB_TIMING=0
 28  sha256sum "$bin" "$root"/bin/libggml-{cuda,rpc}.so >build.sha256
 29  printf '%s\n' "$route" >route.txt
 30  date -u --iso-8601=ns >start.utc
```

Check the Ethernet route and unused port. Create a private directory, disable instrumentation and record build hashes, route and start time.

```
 31  "$bin" --host 169.254.77.253 --port 50052 --device CUDA0 >worker.log 2>&1 &
 32  pid=$!
 33  cleanup() {
 34    kill -TERM "$pid" 2>/dev/null || true
 35    wait "$pid" || true
 36    date -u --iso-8601=ns >stop.utc
 37    ss -Hlt 'sport = :50052'
 38  }
 39  trap cleanup EXIT
 40  trap 'exit 0' INT TERM
```

Start the CUDA worker in the background. Register cleanup that stops it, records shutdown and checks the port.

```
 41  sleep 2
 42  kill -0 "$pid"
 43  ss -Hltp 'sport = :50052' | grep -F '169.254.77.253:50052'
 44  grep -E 'CUDA0|endpoint|TCP' worker.log | head -6
 45  echo "Ready for $mode. Stop with Ctrl+C after the PC confirms completion."
 46  wait "$pid"
```

Verify the process, exact listener and GPU log and wait for the worker.

## configure-laptop-mirrored-test-firewall.ps1

```
  1  # Run in elevated Windows PowerShell after rechecking both Ethernet addresses.
  2  # Creates a narrow inbound test exception on the laptop. No server is started.
  3  $ErrorActionPreference = 'Stop'
  4  $windowsName = 'InferenceLab-Mirrored-Test-18765-PC-20261225'
  5  $hyperVName = 'InferenceLab-Mirrored-Test-18765-PC-20261225-WSL'
  6  $creator = '{40E0AC32-46A5-438A-A0B2-2B479E8F2E90}'
```

Define the laptop mirrored test port 18765 rule names and WSL identity. Stop on errors.

```
  7  if (-not ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw 'Run this script in an elevated PowerShell.' }
  8  if (-not (Get-NetIPAddress -InterfaceAlias Ethernet -AddressFamily IPv4 | Where-Object { $_.IPAddress -eq '169.254.77.253' -and $_.AddressState -eq 'Preferred' })) { throw 'Laptop Ethernet address changed; stop and review scopes.' }
  9  if (Get-NetFirewallRule -Name $windowsName -ErrorAction SilentlyContinue) { throw 'Windows rule name already exists; inspect it before proceeding.' }
 10  if (Get-NetFirewallHyperVRule -Name $hyperVName -ErrorAction SilentlyContinue) { throw 'Hyper-V rule name already exists; inspect it before proceeding.' }
```

Require administrator privileges, the expected laptop address and unused rule names.

```
 11  New-NetFirewallRule -Name $windowsName -DisplayName 'Inference Lab mirrored TCP 18765 from PC' -Direction Inbound -Action Allow -Enabled True -Profile Public -Protocol TCP -LocalAddress 169.254.77.253 -RemoteAddress 169.254.136.77 -LocalPort 18765 | Out-Null
 12  try {
 13      New-NetFirewallHyperVRule -Name $hyperVName -DisplayName 'Inference Lab mirrored WSL TCP 18765 from PC' -Direction Inbound -Action Allow -Enabled True -Profiles Public -VMCreatorId $creator -Protocol TCP -LocalAddresses 169.254.77.253 -RemoteAddresses 169.254.136.77 -LocalPorts 18765 | Out-Null
```

Allow inbound TCP from the PC Ethernet address in Windows and Hyper-V on the Public profile.

```
 14  } catch {
 15      Write-Warning "Windows rule $windowsName was created, but Hyper-V rule creation failed. It remains present; inspect and remove it if appropriate."
 16      throw
 17  }
```

Warn and rethrow if the Hyper-V rule fails. The Windows rule remains for manual review.

```
 18  Write-Host 'Created both scoped rules. Inspect the returned filters and do not assume connectivity until tested.'
 19  Get-NetFirewallRule -Name $windowsName | Format-List Name,DisplayName,Enabled,Direction,Action,Profile
 20  Get-NetFirewallRule -Name $windowsName | Get-NetFirewallAddressFilter | Format-List
 21  Get-NetFirewallRule -Name $windowsName | Get-NetFirewallPortFilter | Format-List
 22  Get-NetFirewallHyperVRule -Name $hyperVName | Format-List Name,DisplayName,Enabled,Direction,Action,Profiles,VMCreatorId,Protocol,LocalAddresses,LocalPorts,RemoteAddresses
```

Display the rule details and address and port filters for inspection.

## configure-laptop-rpc-firewall.ps1

```
  1  # Run in elevated Windows PowerShell after rechecking both Ethernet addresses.
  2  # Creates a narrow inbound RPC-port exception on the laptop. No server is started.
  3  $ErrorActionPreference = 'Stop'
  4  $windowsName = 'InferenceLab-RPC-50052-PC-20261226'
  5  $hyperVName = 'InferenceLab-RPC-50052-PC-20261226-WSL'
  6  $creator = '{40E0AC32-46A5-438A-A0B2-2B479E8F2E90}'
```

Define the laptop RPC port 50052 rule names and WSL identity. Stop on errors.

```
  7  if (-not ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw 'Run this script in an elevated PowerShell.' }
  8  if (-not (Get-NetIPAddress -InterfaceAlias Ethernet -AddressFamily IPv4 | Where-Object { $_.IPAddress -eq '169.254.77.253' -and $_.AddressState -eq 'Preferred' })) { throw 'Laptop Ethernet address changed; stop and review scopes.' }
  9  if (Get-NetFirewallRule -Name $windowsName -ErrorAction SilentlyContinue) { throw 'Windows rule name already exists; inspect it before proceeding.' }
 10  if (Get-NetFirewallHyperVRule -Name $hyperVName -ErrorAction SilentlyContinue) { throw 'Hyper-V rule name already exists; inspect it before proceeding.' }
```

Require administrator privileges, the expected laptop address and unused rule names.

```
 11  New-NetFirewallRule -Name $windowsName -DisplayName 'Inference Lab RPC TCP 50052 from PC' -Direction Inbound -Action Allow -Enabled True -Profile Public -Protocol TCP -LocalAddress 169.254.77.253 -RemoteAddress 169.254.136.77 -LocalPort 50052 | Out-Null
 12  try {
 13      New-NetFirewallHyperVRule -Name $hyperVName -DisplayName 'Inference Lab RPC WSL TCP 50052 from PC' -Direction Inbound -Action Allow -Enabled True -Profiles Public -VMCreatorId $creator -Protocol TCP -LocalAddresses 169.254.77.253 -RemoteAddresses 169.254.136.77 -LocalPorts 50052 | Out-Null
```

Allow inbound TCP from the PC Ethernet address in Windows and Hyper-V on the Public profile.

```
 14  } catch {
 15      Write-Warning "Windows rule $windowsName was created, but Hyper-V rule creation failed. It remains present; inspect and remove it if appropriate."
 16      throw
 17  }
```

Warn and rethrow if the Hyper-V rule fails. The Windows rule remains for manual review.

```
 18  Write-Host 'Created both scoped rules. Inspect the returned filters and do not assume connectivity until tested.'
 19  Get-NetFirewallRule -Name $windowsName | Format-List Name,DisplayName,Enabled,Direction,Action,Profile
 20  Get-NetFirewallRule -Name $windowsName | Get-NetFirewallAddressFilter | Format-List
 21  Get-NetFirewallRule -Name $windowsName | Get-NetFirewallPortFilter | Format-List
 22  Get-NetFirewallHyperVRule -Name $hyperVName | Format-List Name,DisplayName,Enabled,Direction,Action,Profiles,VMCreatorId,Protocol,LocalAddresses,LocalPorts,RemoteAddresses
```

Display the rule details and address and port filters for inspection.

## configure-pc-mirrored-test-firewall.ps1

```
  1  # Run elevated after verifying the Ethernet addresses on both hosts.
  2  $ErrorActionPreference = 'Stop'
  3  $windowsName = 'InferenceLab-Mirrored-Test-18765-Laptop-20261225'
  4  $hyperVName = 'InferenceLab-Mirrored-Test-18765-Laptop-20261225-WSL'
  5  $creator = '{40E0AC32-46A5-438A-A0B2-2B479E8F2E90}'
```

Define the PC test exceptions and WSL identity.

```
  6  if (-not ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw 'Run this script in elevated PowerShell.' }
  7  if (-not (Get-NetIPAddress -InterfaceAlias Ethernet -AddressFamily IPv4 | Where-Object { $_.IPAddress -eq '169.254.136.77' -and $_.AddressState -eq 'Preferred' })) { throw 'PC Ethernet address changed; review the scopes.' }
  8  if (Get-NetFirewallRule -Name $windowsName -ErrorAction SilentlyContinue) { throw 'Windows test rule exists; inspect it before proceeding.' }
  9  if (Get-NetFirewallHyperVRule -Name $hyperVName -ErrorAction SilentlyContinue) { throw 'Hyper-V test rule exists; inspect it before proceeding.' }
```

Require elevation, the expected PC address and unused rule names.

```
 10  New-NetFirewallRule -Name $windowsName -DisplayName 'Inference Lab mirrored TCP 18765 from laptop' -Direction Inbound -Action Allow -Enabled True -Profile Public -Protocol TCP -LocalAddress 169.254.136.77 -RemoteAddress 169.254.77.253 -LocalPort 18765 | Out-Null
 11  try { New-NetFirewallHyperVRule -Name $hyperVName -DisplayName 'Inference Lab mirrored WSL TCP 18765 from laptop' -Direction Inbound -Action Allow -Enabled True -Profiles Public -VMCreatorId $creator -Protocol TCP -LocalAddresses 169.254.136.77 -RemoteAddresses 169.254.77.253 -LocalPorts 18765 | Out-Null } catch { Write-Warning "Windows rule $windowsName was created. Hyper-V rule failed; inspect and remove the Windows rule if appropriate."; throw }
```

Allow the laptop Ethernet peer on TCP 18765 in Windows and Hyper-V. A failure of the second rule leaves the first in place.

```
 12  Get-NetFirewallRule -Name $windowsName | Format-List Name,Enabled,Direction,Action,Profile
 13  Get-NetFirewallRule -Name $windowsName | Get-NetFirewallAddressFilter | Format-List
 14  Get-NetFirewallRule -Name $windowsName | Get-NetFirewallPortFilter | Format-List
 15  Get-NetFirewallHyperVRule -Name $hyperVName | Format-List Name,Enabled,Direction,Action,Profiles,VMCreatorId,Protocol,LocalAddresses,LocalPorts,RemoteAddresses
```

Show the active settings and filters.

## correctness-005/build.py

```
  1  """Compile isolated capture libraries from the verified timing and grouped builds."""
  2  from pathlib import Path
  3  import hashlib
  4  import shlex
  5  import subprocess
  6  import sys
  8  root = Path.home() / "inference-lab-deps"
  9  base = root / "llama-timing-003"
 10  tools = Path(__file__).resolve().parent
 11  role = sys.argv[1]
 12  if role not in ("pc", "laptop"):
 13      raise SystemExit("Pass pc or laptop")
```

Import build utilities, locate dependencies and accept only PC or laptop roles.

```
 14  revision = "5595b906da7fe0e9b60bdfa70ad657db6ca9e230"
 15  if (base / "source-revision.txt").read_text().strip() != revision:
 16      raise SystemExit("Unexpected source revision")
 17  subprocess.run(["sha256sum", "-c", "instrument.sha256"], cwd=base, check=True)
 18  src = base / "ggml/src/ggml-rpc"
 19  flags = base / "build/ggml/src/ggml-rpc/CMakeFiles/ggml-rpc.dir/flags.make"
 20  opts = [line.split(" = ", 1)[1] for line in flags.read_text().splitlines() if line.startswith("CXX_") and " = " in line]
 21  compiler = ["c++", *shlex.split(" ".join(opts)), "-I", str(src)]
```

Check revision and instrumentation hash. Recover the CMake compiler flags and include directory.

```
 22  out = root / "llama-correctness-005"
 23  out.mkdir()
 24  for mode in (("separate", "grouped") if role == "pc" else ("receiver",)):
 25      folder = out / mode
 26      folder.mkdir()
 27      origin = root / "llama-tcp-004" if mode == "grouped" else src
 28      rpc = (origin / "ggml-rpc.cpp").read_text()
 29      if mode == "grouped" and "sock->send_grouped(" not in rpc:
 30          raise SystemExit("Missing grouped sender")
```

Create fresh build folders. Select two sender variants on the PC or a receiver on the laptop. Require the grouped implementation in its variant.

```
 31      if role == "pc":
 32          anchor = "    ctx->dispatcher->send(RPC_CMD_SET_TENSOR, request, sizeof(*request), data, size, nullptr, 0);"
 33          hook = "    capture_activation(tensor, data, size);"
 34      else:
 35          anchor = "        ggml_backend_tensor_set(tensor, set_tensor_buf.data(), offset + done, n);"
 36          hook = "        capture_activation(tensor, set_tensor_buf.data(), n);"
 37      if rpc.count(anchor) != 1:
 38          raise SystemExit("Unexpected tensor transfer path")
 39      rpc = rpc.replace(anchor, hook + "\n" + anchor)
 40      rpc = (tools / "capture.inc").read_text() + "\n" + rpc
```

Choose a unique injection point. Record the PC buffer before SET_TENSOR dispatch or the laptop buffer before the backend write. Prepend the capture function.

```
 41      (folder / "ggml-rpc.cpp").write_text(rpc)
 42      (folder / "transport.h").write_bytes((origin / "transport.h").read_bytes())
 43      (folder / "transport.cpp").write_bytes((origin / "transport.cpp").read_bytes())
 44      subprocess.run([*compiler, "-shared", "-Wl,-soname,libggml-rpc.so.1", "-o", "libggml-rpc.so.1",
 45                      "ggml-rpc.cpp", "transport.cpp", str(src / "log.cpp"), "-L", str(base / "build/bin"),
 46                      "-lggml-base"], cwd=folder, check=True)
```

Write the modified RPC source, copy transport files and compile the shared library.

```
 47      with (folder / "sha256.txt").open("w") as hashes:
 48          subprocess.run(["sha256sum", "libggml-rpc.so.1", "ggml-rpc.cpp", "transport.cpp", "transport.h"],
 49                         cwd=folder, stdout=hashes, check=True)
 50      print(mode, hashlib.sha256((folder / "libggml-rpc.so.1").read_bytes()).hexdigest())
```

Save source and binary hashes and display the library digest.

## correctness-005/capture.inc

```
  1  #include "ggml.h"
  2  #include <cstdio>
  3  #include <cstdlib>
  4  #include <cstring>
```

Import tensor definitions, file operations, environment access and string functions.

```
  6  // Only capture the known synthetic fixture's boundary, when explicitly enabled.
  7  // Limit the file to two 48-vector runs, including the 17-position prompt.
  8  static void capture_activation(const ggml_tensor * tensor, const void * data, size_t size) {
  9      const char * path = std::getenv("LAB_ACTIVATION_FILE");
 10      if (!path || !std::strstr(tensor->name, "l_out-35")) return;
```

Define a bounded sender-side capture. Require an explicit output path and a tensor name containing l_out-35.

```
 11      if (tensor->type != GGML_TYPE_F32 || tensor->ne[0] != 5120 ||
 12          (size != 20480 && size != 17 * 20480)) std::abort();
 13      static size_t written = 0;
 14      if (written + size > 96 * 20480) std::abort();
```

Require 5,120 FP32 elements per position. Accept either one position or the 17-position prompt. Limit each process to 96 such vectors.

```
 15      FILE * file = std::fopen(path, "ab");
 16      if (!file || std::fwrite(data, 1, size, file) != size || std::fclose(file)) std::abort();
```

Append raw bytes to the capture file. Abort if opening, writing or closing fails.

```
 17      written += size;
 18      std::fprintf(stderr, "LAB_ACTIVATION %zu\n", size);
 19  }
```

Update the cumulative byte count and log the capture size to stderr.

## correctness-005/client.sh

```
  1  #!/usr/bin/env bash
  2  set -euo pipefail
  3  umask 077
  4  T=$(cd "$(dirname "$0")" && pwd)
  5  B="$HOME/inference-lab-deps/llama-timing-003"
  6  D="$HOME/inference-lab-results/correctness-005"
  7  mkdir -p "$D"
  8  c++ -std=c++17 -O2 -I"$B/include" -I"$B/ggml/include" "$T/generate.cpp" -L"$B/build/bin" -Wl,-rpath,"$B/build/bin" -lllama -lggml-rpc -lggml -lggml-base -o "$D/generate"
```

Use strict Bash error handling and private files. Resolve directories and compile the fixture with the engine headers and libraries.

```
  9  unset LAB_TIMING GGML_RPC_DEBUG LAB_TCP_INFO
 10  model="$HOME/inference-lab-models/qwen2.5-14b-instruct-q5_k_m-00001-of-00003.gguf"
 11  (cd "$(dirname "$model")" && sha256sum -c "$T/../timing-003/qwen14.sha256")
 12  route=$(ip -4 route get 169.254.77.253)
 13  echo "$route"
 14  [[ "$route" == *"src 169.254.136.77 "* ]]
 15  test -s "$D/local/logits.f32"
```

Disable diagnostic tracing, verify the Q5 shards and Ethernet source and require a local baseline.

```
 16  for mode in separate grouped; do
 17      lib="$HOME/inference-lab-deps/llama-correctness-005/$mode"
 18      (cd "$lib" && sha256sum -c sha256.txt)
 19      export LD_LIBRARY_PATH="$lib:$B/build/bin" LAB_RPC_SEND="$mode"
 20      ldd "$D/generate" | grep -F "$lib/libggml-rpc.so.1"
```

Select each sender library, verify hashes, export the mode and confirm dynamic linking.

```
 21      mkdir "$D/$mode"
 22      cd "$D/$mode"
 23      LAB_ACTIVATION_FILE="$PWD/activation.f32" "$D/generate" "$model" remote >stdout.log 2>engine.log
```

Create a new run directory and capture the remote activation with separate output and log files.

```
 24      grep -E 'layer +3[56] assigned|layer +47 assigned|buffer type overridden|offloaded' engine.log
 25      grep -q 'layer  35 assigned to device CUDA0' engine.log
 26      grep -q 'layer  36 assigned to device RPC0' engine.log
 27      grep -q 'tensor output.weight .*overridden to CUDA0' engine.log
 28      grep -q 'tensor output_norm.weight .*overridden to CUDA0' engine.log
 29  done
```

Show placement and require the split boundary and both output overrides.

```
 30  python3 "$T/compare.py" "$D" | tee "$D/comparison.json"
```

Compare all three runs and save the printed report.

## correctness-005/compare.py

```
  1  """Compare the fixed fixture. Numerical comparisons stop after the first divergent token."""
  2  from array import array
  3  import hashlib
  4  import json
  5  import math
  6  from pathlib import Path
  7  import sys
  9  root = Path(sys.argv[1])
 10  names = ("local", "separate", "grouped")
```

Import binary arrays, hashing and numerical tools. Select the three runs.

```
 11  def read_run(name):
 12      path = root / name
 13      prompt = (path / "prompt.ids").read_text().splitlines()
 14      tokens = (path / "tokens.ids").read_text().splitlines()
 15      if len(prompt) != 17 or len(tokens) != 32:
 16          raise ValueError(f"Unexpected fixture length for {name}")
 17      data = {}
```

Read prompt and output IDs. Require 17 inputs and 32 decisions.

```
 18      for key, elements in (("activation", 48 * 5120), ("logits", 32 * 152064)):
 19          values = array("f")
 20          with (path / (key + ".f32")).open("rb") as source:
 21              values.fromfile(source, elements)
 22              if source.read(1) or not all(map(math.isfinite, values)):
 23                  raise ValueError(f"Invalid {key} for {name}")
 24          data[key] = values
 25      digest = hashlib.sha256((path / "activation.f32").read_bytes()).hexdigest()
 26      return prompt, tokens, data, digest
```

Read exactly 48 activation vectors and 32 logit rows. Reject trailing or nonfinite values. Hash the activation bytes.

```
 28  runs = {name: read_run(name) for name in names}
 29  def compare(left, right):
 30      prompt, tokens, data, _ = runs[left]
 31      other_prompt, other_tokens, other_data, _ = runs[right]
 32      if prompt != other_prompt:
 33          raise ValueError("Input tokens differ")
 34      first = next((i for i, pair in enumerate(zip(tokens, other_tokens)) if pair[0] != pair[1]), None)
 35      steps = 32 if first is None else first + 1
 36      result = {"first_token_difference_zero_based": first, "shared_input_steps": steps}
```

Load each run, require identical inputs and find the first differing output. Include the decision that diverged because its inputs still match.

```
 37      for key, count in (("activation", (16 + steps) * 5120), ("logits", steps * 152064)):
 38          a, b = data[key][:count], other_data[key][:count]
 39          diffs = [abs(x-y) for x,y in zip(a,b)]
 40          result[key] = {"values": count, "exact_bytes": a.tobytes() == b.tobytes(),
 41                         "max_abs": max(diffs), "mean_abs": math.fsum(diffs)/count,
 42                         "outside_tolerance": sum(d > 1e-4 + 1e-4*abs(x) for x,d in zip(a,diffs))}
 43      return result
```

Compare the shared prefix of activations and logits. Report exact bytes, maximum and mean absolute differences and a combined absolute and relative tolerance count.

```
 45  print(json.dumps({"activation_sha256": {k: v[3] for k,v in runs.items()},
 46                    "comparisons": {a+" vs "+b: compare(a,b) for a,b in
 47                                    (("local","separate"),("local","grouped"),("separate","grouped"))}}, indent=2))
```

Print the three hashes and all three pairwise comparisons.

## correctness-005/context.sh

```
  1  #!/usr/bin/env bash
  2  set -euo pipefail
  3  umask 077
  4  T=$(cd "$(dirname "$0")" && pwd)
  5  B="$HOME/inference-lab-deps/llama-timing-003"
  6  D="$HOME/inference-lab-results/correctness-005"
  7  model="$HOME/inference-lab-models/qwen2.5-14b-instruct-q5_k_m-00001-of-00003.gguf"
  8  route=$(ip -4 route get 169.254.77.253)
  9  echo "$route"
 10  [[ "$route" == *"src 169.254.136.77 "* ]]
 11  (cd "$(dirname "$model")" && sha256sum -c "$T/../timing-003/qwen14.sha256")
```

Set private output paths, check Ethernet and verify weights.

```
 12  unset LAB_TIMING GGML_RPC_DEBUG LAB_TCP_INFO LAB_ACTIVATION_FILE
 13  export LAB_RPC_SEND=grouped
 14  export LD_LIBRARY_PATH="$HOME/inference-lab-deps/llama-tcp-004:$B/build/bin"
 15  bin="$B/build/bin/llama-bench"
 16  ldd "$bin" | grep -F "$HOME/inference-lab-deps/llama-tcp-004/libggml-rpc.so.1"
 17  mkdir "$D/context"
 18  cd "$D/context"
```

Disable diagnostics, select the grouped library, verify it and create a fresh directory.

```
 19  "$bin" -m "$model" --rpc 169.254.77.253:50052 -dev CUDA0/RPC0 -sm layer -ts 71/27 \
 20    -ot '^output(_norm)?[.]weight$=CUDA0' -ngl 99 -p 0 -n 64 -d 0,512,1024,2048,4096 \
 21    -b 512 -ub 512 -r 3 -v --progress -o json --offline >bench.json 2>engine.log
 22  grep -E 'offloaded|n_ctx + =|KV buffer size|compute buffer size' engine.log
```

Benchmark five prefix depths with 64 generated steps, three repetitions and batch limits of 512. Save outputs and show memory allocation logs.

```
 23  python3 - <<'PY'
 24  import json
 25  rows = json.load(open("bench.json"))
 26  assert [r["n_depth"] for r in rows] == [0, 512, 1024, 2048, 4096]
 27  for r in rows:
 28      assert r["n_gen"] == 64 and r["n_prompt"] == 0 and len(r["samples_ns"]) == 3
 29      print(r["n_depth"], "prefix tokens", round(r["avg_ts"], 2), "steps/s", r["samples_ns"])
 30  PY
```

Check the depth order and trial sizes in the JSON and print each rate and raw sample times.

## correctness-005/generate.cpp

```
  1  // A single fixed, non-sensitive prompt. Record logits before greedy sampling.
  2  #include "llama.h"
  3  #include "ggml-rpc.h"
  4  #include <cstdio>
  5  #include <cstring>
  6  #include <fstream>
  7  #include <stdexcept>
  8  #include <string>
  9  #include <vector>
```

State the fixture purpose and import llama, RPC, C functions, binary streams, exceptions, strings and vectors.

```
 11  static bool capture(ggml_tensor * tensor, bool ask, void * user) {
 12      if (ask) return std::strcmp(tensor->name, "l_out-35") == 0;
 13      if (tensor->type != GGML_TYPE_F32 || !ggml_is_contiguous(tensor)) std::abort();
```

The callback first asks whether to inspect this tensor. Select l_out-35. Require contiguous 32-bit floats before copying.

```
 14      std::vector<float> data(ggml_nelements(tensor));
 15      ggml_backend_tensor_get(tensor, data.data(), 0, ggml_nbytes(tensor));
 16      auto & stream = *static_cast<std::ofstream *>(user);
 17      stream.write(reinterpret_cast<const char *>(data.data()), ggml_nbytes(tensor));
 18      return bool(stream);
 19  }
```

Allocate one float per element, copy the tensor into host memory and recover the output stream from the callback pointer. Write raw bytes and return the stream status.

```
 21  int main(int argc, char ** argv) {
 22      if (argc != 3) return 2;
 23      const bool remote = std::strcmp(argv[2], "remote") == 0;
 24      if (!remote && std::strcmp(argv[2], "local") != 0) return 2;
```

Require a model path and a mode. Accept local or remote only.

```
 25      llama_backend_init();
 26      auto gpu = ggml_backend_dev_by_name("CUDA0");
 27      if (!gpu) throw std::runtime_error("Missing CUDA0");
 28      ggml_backend_dev_t devices[] = {gpu, nullptr, nullptr};
```

Initialize backends, find CUDA0 and construct a null-terminated device list.

```
 29      if (remote) {
 30          auto reg = ggml_backend_rpc_add_server("169.254.77.253:50052");
 31          if (!reg || ggml_backend_reg_dev_count(reg) != 1) throw std::runtime_error("Expected one worker GPU");
 32          ggml_backend_register(reg);
 33          devices[1] = ggml_backend_reg_dev_get(reg, 0);
 34      }
```

In remote mode register the laptop RPC backend, require exactly one remote device and place it after the PC GPU.

```
 35      std::vector<float> split(llama_max_devices(), 0);
 36      split[0] = 71;
 37      split[1] = 27;
 38      llama_model_tensor_buft_override overrides[] = {
 39          {"^output(_norm)?[.]weight$", ggml_backend_dev_buffer_type(gpu)}, {nullptr, nullptr}
 40      };
```

Prepare the 71/27 split and a regular expression that places the output and output normalization weights on the PC.

```
 41      auto mp = llama_model_default_params();
 42      mp.devices = devices;
 43      mp.n_gpu_layers = 99;
 44      mp.split_mode = LLAMA_SPLIT_MODE_LAYER;
 45      mp.tensor_split = remote ? split.data() : nullptr;
 46      mp.tensor_buft_overrides = overrides;
 47      auto model = llama_model_load_from_file(argv[1], mp);
 48      if (!model) throw std::runtime_error("Model load failed");
```

Start from model defaults, choose devices, ask for full GPU offload, split by layer, apply the overrides and load the model.

```
 49      auto vocab = llama_model_get_vocab(model);
 50      const int nv = llama_vocab_n_tokens(vocab);
 51      if (nv != 152064) throw std::runtime_error("Unexpected vocabulary size");
```

Get the vocabulary and require 152,064 entries so each saved logit row has a known shape.

```
 52      const std::string prompt = "Explain how a computer sends a message over Ethernet in three simple sentences.\nAnswer:";
 53      std::vector<llama_token> tokens(128);
 54      int count = llama_tokenize(vocab, prompt.data(), prompt.size(), tokens.data(), tokens.size(), true, false);
 55      if (count <= 0) throw std::runtime_error("Tokenization failed");
 56      tokens.resize(count);
```

Tokenize a fixed Ethernet prompt into a temporary 128-entry buffer. Request special-token insertion without parsing special text. Keep only the populated entries.

```
 57      std::ofstream prompt_ids("prompt.ids"), output("tokens.ids"), text("answer.txt");
 58      std::ofstream scores("logits.f32", std::ios::binary);
 59      std::ofstream activation;
```

Open text files for prompt IDs, output IDs and answer text. Open a binary file for scores. Declare a separate activation stream.

```
 60      auto cp = llama_context_default_params();
 61      cp.n_ctx = 256;
 62      cp.n_batch = cp.n_ubatch = 128;
 63      cp.n_threads = cp.n_threads_batch = 6;
 64      if (!remote) {
 65          activation.open("activation.f32", std::ios::binary);
 66          cp.cb_eval = capture;
 67          cp.cb_eval_user_data = &activation;
 68      }
```

Configure a 256-position context, batch and microbatch limits of 128 and six CPU threads. In local mode attach the activation callback.

```
 69      auto ctx = llama_init_from_model(model, cp);
 70      if (!ctx) throw std::runtime_error("Context allocation failed");
 71      auto batch = llama_batch_ext_init(ctx);
 72      auto sampler = llama_sampler_init_greedy();
 73      for (auto id : tokens) prompt_ids << id << '\n';
```

Allocate the context, reusable batch and greedy sampler. Write each prompt token ID.

```
 74      int pos = 0;
 75      for (int step = 0; step < 32; ++step) {
 76          llama_batch_ext_clear(batch);
 77          for (auto id : tokens) {
 78              int idx = llama_batch_ext_add_token(batch, 0, id);
 79              llama_pos position = pos++;
 80              llama_batch_ext_set_pos(batch, idx, &position);
 81          }
```

Start at position zero and make up to 32 decisions. Clear the batch, add input tokens to sequence zero and set positions in increasing order.

```
 82          llama_batch_ext_set_output_logits(batch, int(tokens.size())-1, true);
 83          if (llama_process(ctx, LLAMA_PROCESS_TYPE_DECODE, batch)) throw std::runtime_error("Inference failed");
 84          llama_synchronize(ctx);
 85          auto logits = llama_get_logits_ith(ctx, -1);
 86          if (!logits) throw std::runtime_error("Missing logits");
```

Request scores for the final input position. Run the graph, synchronize and retrieve the last available logit row.

```
 87          scores.write(reinterpret_cast<const char *>(logits), nv * sizeof(float));
 88          auto id = llama_sampler_sample(sampler, ctx, -1);
 89          output << id << '\n';
 90          if (llama_vocab_is_eog(vocab, id)) break;
```

Save all vocabulary scores before selecting the maximum-scoring token. Write its ID and stop on an end-of-generation token.

```
 91          char piece[512];
 92          int bytes = llama_token_to_piece(vocab, id, piece, sizeof(piece), 0, false);
 93          if (bytes < 0) throw std::runtime_error("Token conversion failed");
 94          text.write(piece, bytes);
 95          tokens.assign(1, id);
 96      }
```

Convert the selected ID into text bytes. Write those bytes and replace the input vector with that one ID. The first iteration processes the full prompt. The others use the cached history.

```
 97      llama_sampler_free(sampler);
 98      llama_batch_ext_free(batch);
 99      llama_free(ctx);
100      llama_model_free(model);
101      llama_backend_free();
102      return scores && output && text && prompt_ids && (remote || activation) ? 0 : 1;
103  }
```

Free sampler, batch, context, model and backends in order. Return success only if the required output streams are healthy.

## correctness-005/receiver-hashes.py

```
  1  """Report only hashes for the two bounded synthetic activation captures."""
  2  from pathlib import Path
  3  import hashlib
  5  path = Path.home() / "inference-lab-results/correctness-005/laptop"
  6  sizes = [int(line.split()[1]) for line in (path / "worker.log").read_text().splitlines()
  7           if line.startswith("LAB_ACTIVATION ")]
  8  if sizes != ([17 * 20480] + [20480] * 31) * 2:
  9      raise SystemExit(f"Unexpected capture sequence: {sizes}")
```

Read worker capture sizes. Require two complete sequences of one 17-position prompt and 31 individual inputs.

```
 10  data = (path / "activation.f32").read_bytes()
 11  width = 48 * 20480
 12  if len(data) != width * 2:
 13      raise SystemExit("Incomplete activation file")
 14  for i, mode in enumerate(("separate", "grouped")):
 15      print(mode, hashlib.sha256(data[i * width:(i + 1) * width]).hexdigest())
```

Check the file length and hash each 983,040-byte half in run order.

## correctness-005/worker.sh

```
  1  #!/usr/bin/env bash
  2  set -euo pipefail
  3  umask 077
  4  tools=$(cd "$(dirname "$0")" && pwd)
  5  base="$HOME/inference-lab-deps/llama-timing-003"
  6  lib="$HOME/inference-lab-deps/llama-correctness-005/receiver"
  7  dir="$HOME/inference-lab-results/correctness-005/laptop"
  8  bin="$base/build/bin/ggml-rpc-server"
```

Configure strict execution, private output, receiver library and worker paths.

```
  9  [[ $(id -u) != 0 ]]
 10  route=$(ip -4 route get 169.254.136.77)
 11  echo "$route"
 12  [[ "$route" == *"src 169.254.77.253 "* ]]
 13  test -z "$(ss -Hlt 'sport = :50052')"
 14  (cd "$lib" && sha256sum -c sha256.txt)
 15  export LD_LIBRARY_PATH="$lib:$base/build/bin"
 16  ldd "$bin" | grep -F "$lib/libggml-rpc.so.1"
```

Require ordinary user privileges, the laptop Ethernet source, an unused port and verified receiver library.

```
 17  unset GGML_RPC_DEBUG LAB_TIMING LAB_RPC_SEND LAB_TCP_INFO
 18  mkdir -p "$(dirname "$dir")"
 19  mkdir "$dir"
 20  cd "$dir"
 21  export LAB_ACTIVATION_FILE="$dir/activation.f32"
 22  echo "Capture worker directory $dir"
 23  exec "$bin" --host 169.254.77.253 --port 50052 --device CUDA0 >worker.log 2>&1
```

Disable other traces, create a fresh directory, enable capture and replace the shell with the laptop GPU server.

## rpc-preflight-listener.py

```
  1  #!/usr/bin/env python3
  2  """Temporary harmless two-address firewall check; never start an RPC worker."""
  3  import argparse
  4  import datetime
  5  import selectors
  6  import socket
  7  import sys
  8  import time
 10  parser = argparse.ArgumentParser()
 11  parser.add_argument('--ethernet', required=True)
 12  parser.add_argument('--wifi', required=True)
 13  parser.add_argument('--allowed-peer', required=True)
 14  parser.add_argument('--port', type=int, default=50052)
 15  parser.add_argument('--timeout', type=float, default=180.0)
 16  args = parser.parse_args()
```

Select Python and parse both local addresses, the authorized peer, port and timeout.

```
 18  def log(*values):
 19      print(datetime.datetime.now().astimezone().isoformat(timespec='seconds'), *values, flush=True)
 21  sel = selectors.DefaultSelector()
 22  listeners = []
```

Define a timestamped logger and create a selector for multiple listeners.

```
 23  try:
 24      for label, addr in [('ETHERNET', args.ethernet), ('WIFI', args.wifi)]:
 25          sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
 26          sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
 27          sock.bind((addr, args.port))
 28          sock.listen(1)
 29          sock.setblocking(False)
 30          listeners.append(sock)
 31          sel.register(sock, selectors.EVENT_READ, label)
 32          log('READY', label, repr(sock.getsockname()))
```

Bind one TCP socket per address, enable local address reuse and register both for readiness notifications.

```
 33      deadline = time.monotonic() + args.timeout
 34      while time.monotonic() < deadline:
 35          events = sel.select(max(0, deadline - time.monotonic()))
 36          for key, _ in events:
 37              conn, peer = key.fileobj.accept()
 38              with conn:
 39                  conn.settimeout(5)
 40                  local = conn.getsockname()
 41                  log('ACCEPT', key.data, 'local', repr(local), 'peer', repr(peer))
```

Wait until the deadline, accept on the ready socket and record both endpoints.

```
 42                  if key.data != 'ETHERNET' or peer[0] != args.allowed_peer:
 43                      log('UNEXPECTED_ACCEPT: stopping; no application data read')
 44                      sys.exit(2)
```

Reject an unexpected peer or Wi-Fi connection before reading application data.

```
 45                  data = conn.recv(64)
 46                  log('RECEIVED', repr(data))
 47                  if data != b'rpc-preflight-ethernet':
 48                      log('UNEXPECTED_PAYLOAD: stopping')
 49                      sys.exit(3)
```

Read up to 64 bytes once and require the test payload. A fragmented read can fail this simple check.

```
 50                  conn.sendall(b'rpc-preflight-ack')
 51                  log('ACK_SENT; STOPPING')
 52                  sys.exit(0)
 53      log('TIMEOUT: no permitted Ethernet connection')
 54      sys.exit(4)
```

Send the acknowledgement and exit successfully or report timeout.

```
 55  finally:
 56      for sock in listeners:
 57          sock.close()
 58      sel.close()
```

Close both sockets and release the selector on all exit paths.

## simulate-layer-splits.py

```
  1  """Replay Qwen2.5-0.5B transfer sizes from diagnostic 001, without starting RPC."""
  2  import argparse
  3  import math
  4  import re
  5  from pathlib import Path
  7  parser = argparse.ArgumentParser(description=__doc__)
  8  parser.add_argument("trace", type=Path, help="PC generation.log from distributed-diagnostic-001")
  9  args = parser.parse_args()
 10  trace = args.trace.read_text()
 11  weights = {}
 12  for name, size, unit in re.findall(
 13      r"buffer_set_tensor\] tensor: (\S+\.weight) .*?size: ([\d.]+) (B|KiB|MiB)", trace
 14  ):
 15      if name in weights:
 16          raise ValueError(f"Repeated weight transfer: {name}")
 17      weights[name] = float(size) * {"B": 1, "KiB": 1024, "MiB": 1024**2}[unit]
```

Read the original 0.5B trace, extract unique weight transfers and convert units into bytes.

```
 18  if {int(n.split(".")[1]) for n in weights if n.startswith("blk.")} != set(range(13, 24)):
 19      raise ValueError("Expected the recorded 13/11 split")
 20  if not {"output.weight", "output_norm.weight"} <= weights.keys():
 21      raise ValueError("Missing output weights")
 22  if trace.count("#l_out-12#0 [NONE, f32, [896, 1, 1, 1]]") != 65 or trace.count(
 23      "get_tensor_async] tensor: result_output [MUL_MAT, f32, [151936, 1, 1, 1]]"
 24  ) != 65:
 25      raise ValueError("Expected one warmup and 64 measured steps")
```

Require the observed 13/11 layout, output weights and 65 boundary and return events.

```
 27  print("PC blocks | laptop blocks | output | -ts | upload MiB/load | return KiB/step | link ms/64 | link ms/prompt")
 28  for remote in (11, 8, 6, 3, 1):
 29      local = 24 - remote
 30      # The loader divides 25 slots, including the output. Use the midpoint
 31      # of the interval that assigns exactly local blocks to the PC.
 32      ratio = (2 * local - 1, 51 - 2 * local)
 33      assert math.ceil(25 * ratio[0] / sum(ratio)) == local
```

Evaluate several remote block counts. Pick the midpoint ratio that places the desired number of 25 slots locally.

```
 34      blocks = sum(size for name, size in weights.items()
 35                   if name.startswith("blk.") and int(name.split(".")[1]) >= local)
 36      for output in ("laptop", "PC"):
 37          upload = blocks
 38          if output == "laptop":
 39              upload += weights["output.weight"] + weights["output_norm.weight"]
 40          outbound = 896 * 4
 41          returned = 151936 * 4 if output == "laptop" else outbound
```

Sum the selected weights. Compare remote output projection with local projection. The returned vector contains either 151,936 logits or 896 hidden values.

```
 42          # Payload serialization only. The return depends on the input.
 43          decode_ms = 64 * (outbound + returned) * 8 / 1e6
 44          prompt_ms = (256 * outbound + returned) * 8 / 1e6
 45          print(f"{local} | {remote} | {output} | {ratio[0]}/{ratio[1]} | "
 46                f"{upload/1024**2:.2f} | {returned/1024:.1f} | {decode_ms:.2f} | {prompt_ms:.2f}")
```

Calculate ideal serialization for 64 decode steps and a 256-position prompt. Print estimates without timing a real inference run.

## summarize-inference-metrics.py

```
  1  #!/usr/bin/env python3
  2  """Summarize one collector host directory without merging unrelated clocks."""
  3  import argparse
  4  import json
  5  import pathlib
  6  import statistics
  8  parser = argparse.ArgumentParser(description=__doc__)
  9  parser.add_argument('directory', type=pathlib.Path)
 10  args = parser.parse_args()
 11  metadata = json.loads((args.directory / 'metadata.json').read_text())
 12  records = [json.loads(line) for line in (args.directory / 'samples.jsonl').read_text().splitlines()]
 13  samples = [r for r in records if 'sequence' in r]
 14  if not samples:
 15      parser.error('no samples found')
```

Read one host’s metadata and sample stream. Exclude the stop record and require actual samples.

```
 16  def numeric(value):
 17      try:
 18          return float(value)
 19      except (TypeError, ValueError):
 20          return None
```

Convert numeric fields and preserve missing or invalid values as None.

```
 21  def gpu_values(index):
 22      values = []
 23      for sample in samples:
 24          gpu = sample.get('gpu', {})
 25          if gpu.get('exit_code') != 0:
 26              continue
 27          for line in gpu.get('stdout', '').splitlines():
 28              fields = [field.strip() for field in line.split(',')]
 29              if len(fields) > index:
 30                  value = numeric(fields[index])
 31                  if value is not None:
 32                      values.append(value)
 33      return {'count': len(values), 'mean': statistics.mean(values) if values else None,
 34              'max': max(values) if values else None}
```

Extract the requested GPU column from successful command outputs. Report count, mean and maximum.

```
 35  def cpu_line(sample):
 36      try:
 37          line = sample['cpu_stat'].splitlines()[0].split()
 38          assert line[0] == 'cpu'
 39          return [int(v) for v in line[1:9]]
 40      except (KeyError, AttributeError, ValueError, AssertionError, IndexError):
 41          return None
```

Parse the aggregate CPU line and return the first eight counters or a missing value.

```
 42  first_cpu, last_cpu = cpu_line(samples[0]), cpu_line(samples[-1])
 43  cpu_busy = None
 44  if first_cpu and last_cpu:
 45      delta = [b-a for a, b in zip(first_cpu, last_cpu)]
 46      total = sum(delta)
 47      if total > 0 and all(v >= 0 for v in delta):
 48          cpu_busy = 100 * (total - delta[3] - delta[4]) / total
```

Subtract the first reading from the last and compute the busy fraction excluding idle and I/O wait.

```
 49  def net_delta(key):
 50      first = numeric(samples[0].get('network', {}).get(key))
 51      last = numeric(samples[-1].get('network', {}).get(key))
 52      if first is None or last is None or last < first:
 53          return None
 54      return int(last-first)
 55  duration = (samples[-1]['monotonic_ns'] - samples[0]['monotonic_ns']) / 1e9
```

Compute valid counter differences and the monotonic sample span.

```
 56  summary = {'metadata': metadata, 'samples': len(samples), 'sample_span_seconds': duration,
 57             'clean_stop': bool(records and records[-1].get('event') == 'collector_stopped'),
 58             'gpu_utilization_pct': gpu_values(2), 'gpu_memory_activity_pct': gpu_values(3),
 59             'gpu_memory_used_mib': gpu_values(4), 'gpu_power_w': gpu_values(6),
 60             'cpu_busy_pct_excluding_iowait': cpu_busy,
 61             'network_delta': {key: net_delta(key) for key in ('rx_bytes','tx_bytes','rx_packets','tx_packets','rx_errors','tx_errors','rx_dropped','tx_dropped')},
 62             'socket_snapshots_with_connections': sum(1 for s in samples if len(s.get('sockets', {}).get('stdout', '').splitlines()) > 1),
 63             'command_errors': {key: sum(1 for s in samples if s.get(key, {}).get('error') or s.get(key, {}).get('exit_code') not in (None, 0)) for key in ('gpu','sockets','processes')},
 64             'limitations': ['GPU statistics are device-wide and aggregate all listed GPUs.', 'Interface counters include unrelated traffic and model loading.', 'CPU is aggregate across CPUs; iowait is excluded from busy.', 'Process snapshots and detailed TCP fields remain in raw JSONL.', 'Sample timestamps bracket intervals and may miss short events.']}
 65  print(json.dumps(summary, indent=2))
```

Report sampler coverage, GPU statistics, CPU busy time, network deltas, socket presence and command errors. Preserve attribution and sampling limitations.

## tcp-004/analyze.py

```
  1  """Match consecutive result requests with their PC-local TCP_INFO snapshots."""
  2  import json
  3  from pathlib import Path
  4  from statistics import median
  5  import sys
  7  trial = Path(sys.argv[1])
  8  bench, = json.loads((trial / "bench.json").read_text())
  9  rows = [line.split() for line in (trial / "client.log").open() if line.startswith(("LAB ", "TCP "))]
 10  steps = [row for row in rows if row[0] == "LAB" and row[4] == "step" and row[-1] == "decode"]
 11  tcp = [row for row in rows if row[0] == "TCP"]
 12  writes = [row for row in rows if row[0] == "LAB" and row[4] in ("send", "sendmsg")]
```

Load a single benchmark result. Separate measured decode steps, TCP snapshots and sender calls.

```
 13  if len(steps) != bench["n_gen"] * len(bench["samples_ns"]):
 14      raise SystemExit("Incomplete step trace")
 15  windows = []
 16  calls = []
 17  for index, step in enumerate(steps):
 18      start, end = int(step[1]), int(step[2])
 19      snapshots = [row for row in tcp if start <= int(row[1]) <= end]
 20      if [s[2] for s in snapshots] != ["before", "after"]:
 21          raise SystemExit("Missing or ambiguous TCP_INFO samples")
```

Require full step coverage and exactly one before and after snapshot inside each step.

```
 22      before, after = snapshots
 23      delta = int(after[5]) - int(before[5])
 24      if delta < 0:
 25          raise SystemExit("TCP counter reset")
 26      calls.append(sum(1 for row in writes if start <= int(row[1]) and int(row[2]) <= end))
 27      windows.append({"repetition": index // bench["n_gen"] + 1, "step": int(step[5]),
 28                      "ms": (end-start)/1e6, "retrans": delta, "rto_us": int(before[3]),
 29                      "dsack_delta": int(after[7]) - int(before[7])})
```

Subtract retransmission and duplicate-SACK counters. Reject resets. Count contained sends and save step identity, latency and timeout.

```
 30  durations = sorted(w["ms"] for w in windows)
 31  slow = [w for w in windows if w["ms"] > 100]
 32  print(json.dumps({"mode": trial.name.split("-")[0], "steps": len(steps), "mean_steps_per_s": bench["avg_ts"],
 33                    "median_ms": median(durations), "p95_ms": durations[(95*len(steps)-1)//100],
 34                    "p99_ms": durations[(99*len(steps)-1)//100], "max_ms": max(durations),
 35                    "slow_steps": len(slow), "slow_with_retrans": sum(w["retrans"] > 0 for w in slow),
 36                    "retrans_during_get": sum(w["retrans"] for w in windows),
 37                    "dsack_during_get": sum(w["dsack_delta"] for w in windows),
 38                    "median_write_calls": median(calls), "slow_details": slow,
 39                    "step_details": windows}, indent=2))
```

Sort durations and flag steps above 100 ms. Report nearest-rank tails, retransmission totals, median calls and individual windows.

## tcp-004/build.py

```
  1  """Build an isolated Linux RPC client library against the verified timing-003 build."""
  2  from pathlib import Path
  3  import hashlib
  4  import shlex
  5  import subprocess
  7  tools = Path(__file__).resolve().parent
  8  base = Path.home() / "inference-lab-deps/llama-timing-003"
  9  out = base.parent / "llama-tcp-004"
```

Import filesystem, hashing, shell-token parsing and subprocess tools. Locate the verified timing build and choose a separate RPC output folder.

```
 10  subprocess.run(["sha256sum", "-c", "binaries.sha256"], cwd=base, check=True)
 11  instrument = tools.parent / "timing-003/instrument.py"
 12  if hashlib.sha256(instrument.read_bytes()).hexdigest() != (base / "instrument.sha256").read_text().split()[0]:
 13      raise SystemExit("Timing source differs from the verified build")
 14  out.mkdir()
 15  src = base / "ggml/src/ggml-rpc"
```

Check binary hashes and the timing source hash before creating the new directory. Locate upstream RPC files in the timing archive.

```
 17  def change(text, old, new):
 18      if text.count(old) != 1:
 19          raise ValueError(f"Unexpected source around {old}")
 20      return text.replace(old, new)
```

Require a unique match for every textual patch. This catches unexpected source changes.

```
 22  header = (src / "transport.h").read_text()
 23  anchor = "    bool send_data(const void * data, size_t size);"
 24  header = change(header, anchor, anchor + """
 25      bool send_grouped(uint8_t cmd, const void * input, size_t input_size,
 26                        const void * payload, size_t payload_size);
 27      void tcp_snapshot(const char * phase);""")
 28  (out / "transport.h").write_text(header)
```

Read the transport header, insert declarations for grouped sends and socket snapshots and write a separate header.

```
 29  transport = (src / "transport.cpp").read_text()
 30  transport = change(transport, "#  include <netinet/tcp.h>", """#  include <linux/tcp.h>
 31  #  include <sys/uio.h>
 32  #  include <cerrno>""")
 33  (out / "transport.cpp").write_text(transport + "\n" + (tools / "request.inc").read_text())
```

Select Linux TCP definitions, scatter/gather structures and errno. Append the method implementations from request.inc.

```
 34  rpc = (src / "ggml-rpc.cpp").read_text()
 35  anchor = "    uint8_t cmd_byte = cmd;"
 36  rpc = change(rpc, anchor, """    const char * mode = std::getenv("LAB_RPC_SEND");
 37      if (mode && std::strcmp(mode, "grouped") == 0) {
 38          return sock->send_grouped(cmd, input, input_size, payload, payload_size);
 39      }
 40  """ + anchor)
```

Insert a runtime switch before the existing sender. Only LAB_RPC_SEND=grouped selects the new method.

```
 41  anchor = "            const bool trace = rpc_log_debug_level() >= 3;"
 42  rpc = change(rpc, anchor, """            if (msg_ptr->cmd == RPC_CMD_GET_TENSOR) sock->tcp_snapshot("before");
 43  """ + anchor)
 44  anchor = "            if (trace) {"
 45  rpc = change(rpc, anchor, """            if (msg_ptr->cmd == RPC_CMD_GET_TENSOR) sock->tcp_snapshot("after");
 46  """ + anchor)
```

Add snapshots around GET_TENSOR dispatch. The before and after values describe a window that includes waiting for the worker.

```
 47  (out / "ggml-rpc.cpp").write_text(rpc)
 48  flags_file = base / "build/ggml/src/ggml-rpc/CMakeFiles/ggml-rpc.dir/flags.make"
 49  flags = [line.split(" = ", 1)[1] for line in flags_file.read_text().splitlines() if line.startswith("CXX_") and " = " in line]
 50  compiler = ["c++", *shlex.split(" ".join(flags)), "-I", str(src)]
```

Save the patched source and recover C++ flags from the original CMake build. Split them into compiler arguments.

```
 51  subprocess.run([*compiler, "-shared", "-Wl,-soname,libggml-rpc.so.1", "-o", "libggml-rpc.so.1",
 52                  "ggml-rpc.cpp", "transport.cpp", str(src / "log.cpp"), "-L", str(base / "build/bin"),
 53                  "-lggml-base"], cwd=out, check=True)
```

Compile the RPC client as a shared library with the expected loader name. Link to the verified base library.

```
 54  subprocess.run(["sha256sum", "libggml-rpc.so.1", "transport.cpp", "ggml-rpc.cpp", "transport.h"], cwd=out, check=True)
 55  print(out)
```

Hash the new binary and its sources and print the output directory.

## tcp-004/check.cpp

```
  1  // Test framing with a private loopback peer, using synthetic bytes only.
  2  #include "transport.h"
  3  #include <algorithm>
  4  #include <cerrno>
  5  #include <cstdio>
  6  #include <cstdlib>
  7  #include <sys/socket.h>
  8  #include <sys/uio.h>
  9  #include <vector>
```

Import the actual transport and the test utilities.

```
 11  // Force an interruption and short writes through the actual scatter/gather loop.
 12  extern "C" ssize_t sendmsg(int fd, const msghdr * message, int flags) {
 13      static bool interrupted = false;
 14      if (!interrupted) {
 15          interrupted = true;
 16          errno = EINTR;
 17          return -1;
 18      }
```

Override sendmsg in the test executable. Force the first call to report interruption.

```
 19      iovec parts[4];
 20      size_t available = 257;
 21      size_t n = 0;
 22      for (size_t i = 0; i < message->msg_iovlen && available; ++i) {
 23          parts[n] = message->msg_iov[i];
 24          parts[n].iov_len = std::min(available, parts[n].iov_len);
 25          available -= parts[n].iov_len;
 26          ++n;
 27      }
```

Copy at most 257 bytes of scatter/gather entries, truncating the last entry as necessary.

```
 28      msghdr limited = *message;
 29      limited.msg_iov = parts;
 30      limited.msg_iovlen = n;
 31      (void)flags;
 32      return ::writev(fd, limited.msg_iov, limited.msg_iovlen);
 33  }
```

Replace the list in a local header and use writev to send the shortened list. This test ignores sendmsg flags.

```
 35  int main(int argc, char ** argv) {
 36      if (argc != 2) return 1;
 37      auto socket = socket_t::connect("127.0.0.1", std::atoi(argv[1]));
 38      if (!socket) return 2;
 39      const std::vector<uint8_t> meta(305, 0x41);
 40      const std::vector<uint8_t> payload(20480, 0x42);
 41      socket->tcp_snapshot("before");
```

Connect to the supplied loopback port and prepare repeated A and B bytes. Record an initial snapshot.

```
 42      if (!socket->send_grouped(1, meta.data(), meta.size(), payload.data(), payload.size())) return 3;
 43      if (!socket->send_grouped(2, meta.data(), 12, nullptr, 0)) return 4;
 44      if (!socket->send_grouped(3, nullptr, 0, nullptr, 0)) return 5;
 45      uint8_t ack = 0;
 46      if (!socket->recv_data(&ack, 1) || ack != 42) return 6;
 47      socket->tcp_snapshot("after");
 48  }
```

Send a full frame, a descriptor-only frame and an empty frame. Require the test peer’s byte 42 acknowledgement and take the closing snapshot.

## tcp-004/check.py

```
  1  """Verify the full byte stream and TCP_INFO on a short-lived loopback socket."""
  2  from pathlib import Path
  3  import os
  4  import socket
  5  import struct
  6  import subprocess
  7  import tempfile
  9  tools = Path(__file__).resolve().parent
 10  lib = Path.home() / "inference-lab-deps/llama-tcp-004"
 11  base = lib.parent / "llama-timing-003/build/bin"
 12  with tempfile.TemporaryDirectory() as temp, socket.socket() as listener:
 13      executable = Path(temp) / "check"
 14      subprocess.run(["c++", "-std=c++17", "-I", str(lib), str(tools / "check.cpp"),
 15                      str(lib / "libggml-rpc.so.1"), f"-Wl,-rpath-link,{base}", "-o", str(executable)], check=True)
```

Locate libraries and compile the C++ test in a temporary directory.

```
 16      listener.bind(("127.0.0.1", 0))
 17      listener.listen(1)
 18      listener.settimeout(5)
 19      with subprocess.Popen([executable, str(listener.getsockname()[1])],
 20                            env={**os.environ, "LD_LIBRARY_PATH": f"{lib}:{base}", "LAB_TCP_INFO": "1"},
 21                            stderr=subprocess.PIPE, text=True) as client:
 22          with listener.accept()[0] as peer:
 23              peer.settimeout(5)
```

Bind an ephemeral loopback listener and start the child with the correct libraries and TCP snapshots enabled.

```
 24              expected = b"".join(struct.pack("=BQ", command, len(data)) + data for command, data in
 25                                  [(1, b"A"*305 + b"B"*20480), (2, b"A"*12), (3, b"")])
 26              stream = bytearray()
 27              while len(stream) < len(expected):
 28                  received = peer.recv(4096)
 29                  if not received:
 30                      raise RuntimeError("Unexpected EOF")
 31                  stream.extend(received)
```

Independently construct the expected byte stream with a one-byte command and eight-byte length. Accumulate reads until complete or early EOF.

```
 32              if stream != expected:
 33                  raise RuntimeError("Incorrect request bytes")
 34              peer.sendall(b"\x2a")
 35              _, trace = client.communicate(timeout=5)
 36              if client.returncode or [line.split()[2] for line in trace.splitlines() if line.startswith("TCP ")] != ["before", "after"]:
 37                  raise RuntimeError(trace)
 38              print(f"Verified {len(stream)} bytes, three requests, EINTR, partial writes and TCP_INFO")
 39              print(trace)
```

Compare all bytes, send the test acknowledgement and require the expected snapshots and successful child exit.

## tcp-004/client.sh

```
  1  #!/usr/bin/env bash
  2  set -euo pipefail
  3  tools=$(cd "$(dirname "$0")" && pwd)
  4  timing="$tools/../timing-003"
  5  run=$1
  6  [[ "$run" =~ ^[a-zA-Z0-9_-]+$ ]]
  7  base="$HOME/inference-lab-deps/llama-timing-003"
  8  lib="$HOME/inference-lab-deps/llama-tcp-004"
  9  dir="$HOME/inference-lab-results/$run/pc"
 10  bin="$base/build/bin/llama-bench"
 11  model="$HOME/inference-lab-models/qwen2.5-14b-instruct-q5_k_m-00001-of-00003.gguf"
 12  export LD_LIBRARY_PATH="$lib:$base/build/bin" LAB_TIMING=1 LAB_TCP_INFO=1 LC_ALL=C
 13  unset GGML_RPC_DEBUG
```

Validate the run name, select the Q5 model, enable timing and snapshots and disable verbose RPC debugging.

```
 14  route=$(ip -4 route get 169.254.77.253)
 15  echo "$route"
 16  [[ "$route" == *"src 169.254.136.77 "* ]] || { echo "Direct Ethernet route missing" >&2; exit 1; }
 17  ldd "$bin" | grep -F "$lib/libggml-rpc.so.1"
 18  (cd "$base" && sha256sum -c binaries.sha256)
 19  (cd "$(dirname "$model")" && sha256sum -c "$timing/qwen14.sha256")
 20  mkdir -p "$HOME/inference-lab-results/$run"
 21  mkdir "$dir"
 22  cd "$dir"
 23  sha256sum "$lib/libggml-rpc.so.1" >client.sha256
```

Check route, library resolution, binary and model hashes. Create a fresh output directory and identify the sender binary.

```
 24  for mode in separate grouped grouped separate; do
 25    trial=$(mktemp -d "$dir/$mode-XXXXXX")
 26    echo "$trial" >>order.txt
 27    date -u --iso-8601=ns >"$trial/start.utc"
 28    LAB_RPC_SEND="$mode" "$bin" -m "$model" --rpc 169.254.77.253:50052 -dev CUDA0/RPC0 \
 29      -sm layer -ts 71/27 -ot '^output(_norm)?[.]weight$=CUDA0' -ngl 99 -p 0 -n 64 -r 12 \
 30      -v -o json --offline >"$trial/bench.json" 2>"$trial/client.log"
```

Alternate separate and grouped modes in ABBA order. Save the order and timestamps. Run twelve repetitions of 64 synthetic steps with PC output.

```
 31    date -u --iso-8601=ns >"$trial/stop.utc"
 32    python3 "$timing/verify14.py" "$trial/client.log" "$trial/bench.json"
 33    python3 "$timing/summarize.py" "$trial/client.log" --activation-bytes 20480 >"$trial/timing.json"
 34    python3 "$tools/analyze.py" "$trial" >"$trial/tcp.json"
 35    head -13 "$trial/tcp.json"
 36  done
```

Verify placement and transfers, summarize timings, calculate socket statistics and display the leading results.

## tcp-004/lifecycle.py

```
  1  """Exercise the grouped sender against a bounded, private test peer.
  3  The peer owns the length limit and deadline. Neither is an RPC server guarantee.
  4  """
  5  import json
  6  import os
  7  from pathlib import Path
  8  import socket
  9  import struct
 10  import subprocess
 11  import tempfile
 12  import time
 14  TOOLS = Path(__file__).resolve().parent
 15  LIB = Path.home() / "inference-lab-deps/llama-tcp-004"
 16  BASE = LIB.parent / "llama-timing-003/build/bin"
 17  HEADER = struct.Struct("=BQ")
 18  FRAMES = [(1, b"A" * 305 + b"B" * 20480), (2, b"A" * 12), (3, b"")]
```

Define the private test peer, library locations, nine-byte header and three synthetic requests.

```
 21  def read_exact(peer, count, deadline):
 22      data = bytearray()
 23      while len(data) < count:
 24          remaining = deadline - time.monotonic()
 25          if remaining <= 0:
 26              raise TimeoutError("Frame deadline")
 27          peer.settimeout(remaining)
 28          chunk = peer.recv(min(97, count - len(data)))
 29          if not chunk:
 30              raise EOFError("Truncated frame")
 31          data.extend(chunk)
 32      return bytes(data)
```

Read exactly the requested size in chunks capped at 97 bytes. Enforce a shared deadline and detect early EOF.

```
 35  def read_frame(peer, deadline):
 36      cmd, length = HEADER.unpack(read_exact(peer, HEADER.size, deadline))
 37      if length > 65536:
 38          raise ValueError("Test peer size limit")
 39      return cmd, read_exact(peer, length, deadline)
```

Parse the header and reject lengths above 65,536 bytes before reading the body.

```
 42  def check_invalid(data, error, close):
 43      sender, peer = socket.socketpair()
 44      with sender, peer:
 45          sender.sendall(data)
 46          if close:
 47              sender.shutdown(socket.SHUT_WR)
 48          try:
 49              read_frame(peer, time.monotonic() + 0.2)
 50          except error:
 51              return
 52          raise RuntimeError("Invalid stream accepted")
```

Use a local socket pair to send malformed bytes. Optionally close the sending direction. Require the expected exception within the test deadline.

```
 55  def check_sender(executable, disconnect):
 56      with socket.socket() as listener:
 57          listener.bind(("127.0.0.1", 0))
 58          listener.listen(1)
 59          listener.settimeout(5)
 60          env = {**os.environ, "LD_LIBRARY_PATH": f"{LIB}:{BASE}", "LAB_TCP_INFO": "1"}
 61          with subprocess.Popen([executable, str(listener.getsockname()[1])], env=env,
 62                                stderr=subprocess.PIPE, text=True) as client:
 63              try:
 64                  with listener.accept()[0] as peer:
 65                      start = time.monotonic_ns()
 66                      deadline = time.monotonic() + 5
```

Bind a loopback socket, start the test sender and begin timing on acceptance.

```
 67                      for expected in FRAMES:
 68                          if read_frame(peer, deadline) != expected:
 69                              raise RuntimeError("Frame mismatch")
 70                      elapsed = time.monotonic_ns() - start
 71                      if not disconnect:
 72                          peer.sendall(b"\x2a")
 73                  _, trace = client.communicate(timeout=5)
 74                  if client.returncode != (6 if disconnect else 0):
 75                      raise RuntimeError(f"Unexpected sender status {client.returncode}: {trace}")
```

Check each frame. Reply with byte 42 unless testing disconnect. Verify the child’s expected status.

```
 76                  if not disconnect:
 77                      payload = sum(len(body) for _, body in FRAMES)
 78                      print(json.dumps({"payload_bytes": payload, "frame_bytes": payload + 3 * HEADER.size,
 79                                        "elapsed_ns": elapsed, "payload_Mbit_s": payload * 8000 / elapsed}))
 80              finally:
 81                  if client.poll() is None:
 82                      client.kill()
```

Report payload and framing sizes, elapsed nanoseconds and decimal Mbit/s. Kill a still-running test child during cleanup.

```
 85  if __name__ == "__main__":
 86      check_invalid(b"\x01", EOFError, True)
 87      check_invalid(HEADER.pack(1, 8) + b"123", EOFError, True)
 88      check_invalid(HEADER.pack(1, 2**64 - 1), ValueError, False)
 89      check_invalid(HEADER.pack(1, 8) + b"123", TimeoutError, False)
 90      with tempfile.TemporaryDirectory() as temp:
 91          executable = Path(temp) / "check"
 92          subprocess.run(["c++", "-std=c++17", "-I", str(LIB), str(TOOLS / "check.cpp"),
 93                          str(LIB / "libggml-rpc.so.1"), f"-Wl,-rpath-link,{BASE}", "-o", str(executable)],
 94                         check=True)
 95          check_sender(executable, False)
 96          check_sender(executable, True)
 97      print("Passed fragmented reads, forced EINTR and short writes, truncated header and body, "
 98            "oversized length, peer deadline and disconnect before acknowledgement.")
```

Exercise truncated header, truncated body, oversized length and stalled body. Compile the sender and run it with and without acknowledgement.

## tcp-004/request.inc

```
  1  // Linux TCP only. Preserve the existing command, length, metadata and payload layout.
```

Documents the compatibility requirement for the Linux implementation.

```
  2  bool socket_t::send_grouped(uint8_t cmd, const void * input, size_t input_size,
  3                              const void * payload, size_t payload_size) {
```

Define a socket method taking a command byte and two memory regions. Each pointer has an accompanying byte count.

```
  4      if (pimpl->use_rdma || input_size > SIZE_MAX - payload_size) return false;
```

Reject RDMA and check addition for overflow before computing the length.

```
  5      const size_t length = input_size + payload_size;
  6      static_assert(sizeof(length) == 8);
```

Count the descriptor and payload bytes. Require an eight-byte size field at compile time.

```
  7      iovec parts[] = {
  8          {&cmd, sizeof(cmd)}, {const_cast<size_t *>(&length), sizeof(length)},
  9          {const_cast<void *>(input), input_size}, {const_cast<void *>(payload), payload_size}
 10      };
```

Create four scatter/gather entries. Each pairs a memory address with a length. The kernel reads the command, length, descriptor and payload in order. The casts adapt read-only buffers to the socket API’s pointer type.

```
 11      msghdr message{};
 12      message.msg_iov = parts;
 13      message.msg_iovlen = 4;
```

Zero-initialize the message header and attach the four entries.

```
 14      while (message.msg_iovlen) {
 15          auto & first = *message.msg_iov;
 16          if (!first.iov_len) {
 17              ++message.msg_iov;
 18              --message.msg_iovlen;
 19              continue;
 20          }
```

While entries remain, skip any empty first buffer. Advancing the pointer and decrementing the count keep the remaining list consistent.

```
 21          ssize_t sent;
 22          {
 23              lab::Span call("sendmsg");
 24              sent = ::sendmsg(pimpl->fd, &message, MSG_NOSIGNAL);
 25          }
```

Store the signed return value. The scoped timer measures one sendmsg call. The file descriptor identifies the TCP socket. MSG_NOSIGNAL prevents a broken connection from delivering SIGPIPE.

```
 26          if (sent < 0 && errno == EINTR) continue;
 27          if (sent <= 0) return false;
 28          size_t consumed = static_cast<size_t>(sent);
```

Retry an interrupted call. Fail on other errors or zero progress. Convert the positive count into a byte budget.

```
 29          while (consumed) {
 30              auto & part = *message.msg_iov;
 31              if (consumed < part.iov_len) {
 32                  part.iov_base = static_cast<char *>(part.iov_base) + consumed;
 33                  part.iov_len -= consumed;
 34                  break;
 35              }
```

Walk the entries using that budget. If a send ended inside an entry, move its start forward and reduce its length. The next call resumes at the first unsent byte.

```
 36              consumed -= part.iov_len;
 37              ++message.msg_iov;
 38              --message.msg_iovlen;
 39          }
 40      }
```

For a fully consumed entry subtract its entire length and advance. Repeat until the count reaches zero. TCP may segment the bytes independently of these calls.

```
 41      return flush();
 42  }
```

Call the existing flush hook after the full frame has been accepted locally. In this TCP build the hook returns without an additional transmission.

```
 44  void socket_t::tcp_snapshot(const char * phase) {
 45      if (!std::getenv("LAB_TCP_INFO")) return;
 46      tcp_info info{};
 47      socklen_t size = sizeof(info);
```

Define a named socket snapshot. Skip it when LAB_TCP_INFO is absent. Zero the kernel data structure and supply its size.

```
 48      if (getsockopt(pimpl->fd, IPPROTO_TCP, TCP_INFO, &info, &size) != 0 ||
 49          size < offsetof(tcp_info, tcpi_dsack_dups) + sizeof(info.tcpi_dsack_dups)) {
 50          std::fprintf(stderr, "TCP_INFO unavailable\n");
 51          return;
 52      }
```

Ask Linux for TCP_INFO and verify the returned structure reaches the duplicate-SACK field. Log an unavailable sample on error or a short structure.

```
 53      std::fprintf(stderr, "TCP %lld %s %u %u %u %llu %u %u %u\n", lab::now(), phase,
 54                   info.tcpi_rto, info.tcpi_rtt, info.tcpi_total_retrans,
 55                   static_cast<unsigned long long>(info.tcpi_bytes_retrans), info.tcpi_dsack_dups,
 56                   info.tcpi_unacked, info.tcpi_snd_cwnd);
 57  }
```

Emit the monotonic timestamp, phase, retransmission timeout and RTT in microseconds, cumulative retransmissions and bytes, duplicate SACK count, unacknowledged segments and congestion window in segments. Compare cumulative counters across snapshots to see changes.

## timing-003/build.sh

```
  1  #!/usr/bin/env bash
  2  set -euo pipefail
  3  tools=$(cd "$(dirname "$0")" && pwd)
  4  source_repo=${1:?Pass the local upstream llama.cpp checkout}
  5  architecture=${2:?Pass 75 for laptop or 120 for PC}
  6  jobs=${3:-4}
  7  revision=5595b906da7fe0e9b60bdfa70ad657db6ca9e230
  8  dst="$HOME/inference-lab-deps/llama-timing-003"
  9  export PATH=/usr/local/cuda-12.8/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
 10  git -C "$source_repo" cat-file -e "$revision^{commit}"
```

Set strict Bash behavior, resolve the checkout, require an architecture, default to four jobs and verify the pinned commit exists. Select CUDA 12.8.

```
 11  if [[ ${4:-} == --resume ]]; then
 12    [[ $(cat "$dst/source-revision.txt") == "$revision" ]]
 13    [[ -f "$dst/instrument.sha256" ]]
 14    git -C "$source_repo" archive "$revision" ggml/src/ggml-rpc/ggml-rpc.cpp ggml/src/ggml-cuda/ggml-cuda.cu | tar -x -C "$dst"
 15  else
 16    mkdir "$dst"
 17    git -C "$source_repo" archive "$revision" | tar -x -C "$dst"
 18  fi
```

Restore two modified source files on resume or extract an entire fresh archive. The upstream checkout remains separate.

```
 19  cd "$dst"
 20  python3 "$tools/instrument.py" "$dst" "${4:-}"
 21  sha256sum "$tools/instrument.py" >instrument.sha256
 22  printf '%s\n' "$revision" >source-revision.txt
```

Inject the timers and record the instrumentation hash and source revision.

```
 23  cmake -S . -B build -DGGML_CUDA=ON -DGGML_RPC=ON -DGGML_RPC_RDMA=OFF -DLLAMA_CURL=OFF -DCMAKE_BUILD_TYPE=Release -DCMAKE_CUDA_COMPILER=/usr/local/cuda-12.8/bin/nvcc -DCMAKE_CUDA_ARCHITECTURES="$architecture" >configure.log 2>&1
 24  cmake --build build --target llama-bench ggml-rpc-server -j "$jobs" >build.log 2>&1
 25  sha256sum build/bin/llama-bench build/bin/ggml-rpc-server build/bin/libggml-{cuda,rpc}.so >binaries.sha256
 26  cat binaries.sha256
```

Configure a release build with CUDA and RPC, disabled RDMA and curl, and the specified GPU architecture. Build the benchmark and worker and hash the binaries.

## timing-003/client.sh

```
  1  #!/usr/bin/env bash
  2  set -euo pipefail
  3  tools=$(cd "$(dirname "$0")" && pwd)
  4  run=${1:?Pass a fresh run ID}
  5  [[ "$run" =~ ^[A-Za-z0-9_-]+$ ]]
  6  dir="$HOME/inference-lab-results/$run/pc"
  7  bin="$HOME/inference-lab-deps/llama-timing-003/build/bin/llama-bench"
  8  model="$HOME/inference-lab-models/qwen2.5-0.5b-instruct-q4_k_m.gguf"
  9  split=35/15
 10  activation=3584
 11  if [[ ${2:-} == 14b ]]; then
 12    model="$HOME/inference-lab-models/qwen2.5-14b-instruct-q5_k_m-00001-of-00003.gguf"
 13    split=71/27
 14    activation=20480
 15  elif [[ -n ${2:-} ]]; then
 16    echo "Expected 14b or no model argument" >&2
 17    exit 2
 18  fi
```

Require a simple run ID. Default to the small model or select the 14B model and its 20,480-byte activation.

```
 19  route=$(ip -4 route get 169.254.77.253)
 20  echo "$route"
 21  [[ "$route" == *"src 169.254.136.77 "* ]]
 22  iface=$(awk '{print $3}' <<<"$route")
 23  test -x "$bin"
 24  if [[ $activation == 20480 ]]; then
 25    (cd "$(dirname "$model")" && sha256sum -c "$tools/qwen14.sha256")
 26  else
 27    printf '%s  %s\n' 74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db "$model" | sha256sum -c
 28  fi
```

Check the direct route, extract the interface, verify the binary exists and check the model hashes.

```
 29  mkdir -p "$HOME/inference-lab-results/$run"
 30  mkdir "$dir"
 31  cd "$dir"
 32  export LC_ALL=C
 33  unset GGML_RPC_DEBUG
 34  python3 "$tools/../capture-inference-metrics.py" --run-id "$run" --host-label pc --interface "$iface" --peer 169.254.77.253 --output-dir "$dir/metrics" --duration 180 >collector.log 2>&1 &
 35  collector=$!
 36  trap 'kill -TERM "$collector" 2>/dev/null || true; wait "$collector" || true' EXIT
 37  sleep 2
 38  test -s "metrics/$run/pc/samples.jsonl"
```

Create the output directory and start the PC sampler. Register termination on exit and require a populated sample file.

```
 39  date -u --iso-8601=ns >start.utc
 40  LAB_TIMING=1 "$bin" -m "$model" --rpc 169.254.77.253:50052 -dev CUDA0/RPC0 -sm layer -ts "$split" -ot '^output(_norm)?[.]weight$=CUDA0' -ngl 99 -p 0 -n 64 -r 12 -v -o json --offline >bench.json 2>client.log &
 41  bench=$!
 42  python3 "$tools/pressure.py" pressure.jsonl "$bench" --seconds 120 &
 43  pressure=$!
 44  result=0
 45  wait "$bench" || result=$?
```

Record the start, run twelve 64-step repetitions and sample process pressure while waiting for the benchmark.

```
 46  date -u --iso-8601=ns >stop.utc
 47  kill -TERM "$pressure" 2>/dev/null || true
 48  wait "$pressure" || true
 49  sleep 2
 50  test "$result" = 0
 51  python3 "$tools/summarize.py" client.log --activation-bytes "$activation" >timing.json
 52  if [[ $activation == 20480 ]]; then
 53    python3 "$tools/verify14.py" client.log bench.json
 54  fi
 55  cat timing.json
```

Record completion, stop pressure sampling, check the exit status and summarize timings. Verify the 14B placement and transfers.

## timing-003/host-summary.py

```
  1  """Summarize Windows counters and WSL pressure without exporting process names."""
  2  import argparse
  3  import csv
  4  import json
  5  from pathlib import Path
  6  import statistics
  8  parser = argparse.ArgumentParser(description=__doc__)
  9  parser.add_argument("windows", type=Path, help="windows.csv copied locally to WSL")
 10  parser.add_argument("pressure", type=Path, help="pressure.jsonl")
 11  args = parser.parse_args()
 12  counters = {}
 13  invalid = 0
 14  stamps = set()
```

Select the Windows CSV and WSL JSON records. Initialize counter lists, invalid row count and unique timestamps.

```
 15  with args.windows.open(encoding="utf-8-sig", newline="") as source:
 16      for row in csv.DictReader(source):
 17          stamps.add(row["utc"])
 18          if row["Status"] not in ("0", "1"):
 19              invalid += 1
 20              continue
 21          path = row["Path"].lower()
 22          if "\\process(" in path:
 23              continue
 24          name = path.split("\\", 3)[-1]
 25          counters.setdefault(name, []).append(float(row["CookedValue"]))
```

Read Windows samples, skip invalid statuses and process-specific rows and collect converted counter values by name.

```
 26  samples = [json.loads(line) for line in args.pressure.open()]
 27  if len(samples) < 2 or not counters:
 28      parser.error("Insufficient host data")
 29  summary = {"windows_samples": len(stamps), "invalid_windows_rows": invalid,
 30             "windows_counters": {key: {"count": len(data), "min": min(data), "max": max(data),
 31                                        "median": statistics.median(data)} for key, data in counters.items()},
 32             "wsl_samples": len(samples), "wsl_span_s": (samples[-1]["monotonic_ns"] - samples[0]["monotonic_ns"]) / 1e9,
 33             "wsl_pressure_us": {}}
```

Require usable data. Summarize minimum, maximum, median and counts. Compute the WSL time span locally.

```
 34  for resource in ("memory", "cpu", "io"):
 35      key = "/proc/pressure/" + resource
 36      if any(not isinstance(s[key], str) for s in samples):
 37          summary["wsl_pressure_us"][resource] = None
 38          continue
 39      totals = [dict((line.split()[0], int(line.split("total=")[1])) for line in s[key].splitlines()) for s in samples]
 40      summary["wsl_pressure_us"][resource] = {k: totals[-1][k] - totals[0][k] for k in totals[0]}
```

For each pressure resource, report missing data or subtract the first cumulative stall times from the last.

```
 41  available = [int(line.split()[1]) for s in samples if isinstance(s["/proc/meminfo"], str)
 42               for line in s["/proc/meminfo"].splitlines() if line.startswith("MemAvailable:")]
 43  summary["wsl_min_available_kib"] = min(available, default=None)
 44  print(json.dumps(summary, indent=2))
```

Extract the minimum available guest memory in KiB and print the summary.

## timing-003/instrument.py

```
  1  """Add host-side intervals to an isolated archive of the pinned llama.cpp revision."""
  2  from pathlib import Path
  3  import sys
  5  root = Path(sys.argv[1])
  6  header = r'''
```

Read the isolated source root from the command line and begin a raw string containing a C++ header.

```
  7  #pragma once
  8  #include <chrono>
  9  #include <cstdio>
 10  #include <cstdlib>
 11  #include <cstring>
 12  #include <thread>
 13  #include <functional>
```

Prevent duplicate inclusion and import clock, logging, environment, string, thread and hashing support.

```
 15  namespace lab {
 16  inline long long now() {
 17      return std::chrono::duration_cast<std::chrono::nanoseconds>(
 18          std::chrono::steady_clock::now().time_since_epoch()).count();
 19  }
```

Define a monotonic nanosecond clock. Its origin is local to the host.

```
 20  struct Span {
 21      const char * event;
 22      const char * label;
 23      size_t bytes;
 24      long long start;
 25      Span(const char * event, const char * label = "-", size_t bytes = 0)
 26          : event(event), label(label), bytes(bytes), start(0) {
```

Define a span containing event, label, byte count and start time. Default the optional label and count and start with the timer disabled.

```
 27          static const bool enabled = [] {
 28              const char * setting = std::getenv("LAB_TIMING");
 29              return setting && std::strcmp(setting, "1") == 0;
 30          }();
 31          if (enabled) start = now();
 32      }
```

Read LAB_TIMING once per static initialization. Start timing only when the value equals 1.

```
 33      ~Span() {
 34          if (!start) return;
 35          const auto end = now();
 36          const auto thread = std::hash<std::thread::id>{}(std::this_thread::get_id());
 37          std::fprintf(stderr, "LAB %lld %lld %zu %s %zu %.64s\n",
 38                       start, end, thread, event, bytes, label);
 39      }
 40  };
 41  }
```

On scope exit skip disabled spans. Otherwise record the end time and thread identifier, then emit one LAB record with the label truncated to 64 characters.

```
 42  '''
 43  edits = {
 44      "ggml/src/ggml-cuda/ggml-cuda.cu": [
```

End the header string and start a file-to-function edit map.

```
 45          ("ggml_backend_cuda_buffer_set_tensor(", 'lab::Span copy("h2d", tensor->name, size);'),
 46          ("ggml_backend_cuda_buffer_get_tensor(", 'lab::Span copy("d2h", tensor->name, size);'),
 47          ("ggml_backend_cuda_set_tensor_async(", 'lab::Span copy("h2d_async", tensor->name, size);'),
 48          ("ggml_backend_cuda_get_tensor_async(", 'lab::Span copy("d2h_async", tensor->name, size);'),
 49          ("ggml_backend_cuda_synchronize(", 'lab::Span sync("cuda_sync");'),
 50          ("ggml_backend_cuda_graph_compute(", 'lab::Span graph_span("cuda_submit");'),
 51      ],
```

Time synchronous and asynchronous GPU buffer operations in both directions, CUDA synchronization and graph submission. Submission time can end before the GPU finishes.

```
 52      "ggml/src/ggml-backend.cpp": [
 53          ("ggml_backend_tensor_copy(", 'lab::Span transfer("backend_copy", src->name, ggml_nbytes(src));'),
 54          ("ggml_backend_sched_copy_input(", 'lab::Span transfer("scheduler_input", split->inputs[input_id].tensor->name);'),
 55      ],
```

Time backend tensor copies and scheduler input handling.

```
 56      "ggml/src/ggml-rpc/transport.cpp": [
 57          ("socket_t::impl::send_data(", 'lab::Span io("send", "-", size);'),
 58          ("socket_t::impl::recv_data(", 'lab::Span io("recv", "-", size);'),
 59      ],
```

Time socket send and receive calls, recording their requested sizes.

```
 60      "ggml/src/ggml-rpc/ggml-rpc.cpp": [
 61          ("rpc_server::set_tensor(", 'lab::Span set_span("server_set", "-", input_size);'),
 62          ("rpc_server::get_tensor(", 'lab::Span request_time("server_get", "-", request.size);'),
 63          ("rpc_server::sync_all_backends(", 'lab::Span sync("server_sync");'),
 64          ("rpc_server::graph_compute(", 'lab::Span graph_span("server_graph");'),
 65          ("rpc_server::graph_recompute(", 'lab::Span graph_span("server_recompute");'),
 66          ("rpc_dispatcher::send(", 'lab::Span wait("dispatch_wait", rpc_cmd_name(cmd), input_size + payload_size);'),
 67          ("rpc_dispatcher::synchronize(", 'lab::Span wait("dispatch_barrier");'),
 68          ("ggml_backend_rpc_buffer_set_tensor(", 'lab::Span transfer("rpc_set", tensor->name, size);'),
 69          ("ggml_backend_rpc_buffer_get_tensor(", 'lab::Span transfer("rpc_get", tensor->name, size);'),
 70      ],
 71  }
```

Instrument remote tensor handling, synchronization, graph execution and reuse, dispatch waits and barriers and client-side RPC tensor operations. These events can nest.

```
 72  def replace(text, old, new):
 73      if text.count(old) != 1:
 74          raise ValueError(f"Expected exactly one occurrence of {old}")
 75      return text.replace(old, new)
```

Require a unique source anchor before replacing text.

```
 77  for file, functions in edits.items():
 78      if sys.argv[2:] == ["--resume"] and not file.endswith(("ggml-rpc.cpp", "ggml-cuda.cu")):
 79          continue
 80      path = root / file
 81      source = path.read_text()
 82      for signature, insert in functions:
 83          line = next(line for line in source.splitlines() if signature in line and line.endswith("{"))
 84          source = replace(source, line, line + "\n    " + insert)
```

Walk each target file. Resume mode limits edits to CUDA and RPC. Find each function opening and insert its timer at the start.

```
 85      if file.endswith("ggml-rpc.cpp"):
 86          anchor = "        bool ok = false;\n        try {\n            switch (cmd) {"
 87          source = replace(source, anchor, '        lab::Span command("server_command", rpc_cmd_name((enum rpc_cmd)cmd));\n' + anchor)
 88          anchor = "            const bool trace = rpc_log_debug_level() >= 3;"
 89          source = replace(source, anchor, '            lab::Span request_time("dispatch_io", rpc_cmd_name(msg_ptr->cmd), msg_ptr->input_size + msg_ptr->payload_size);\n' + anchor)
```

Add a timer around worker commands and a separate timer on the client dispatch thread. These expose different portions of a request.

```
 90      if file.endswith(".cu"):
 91          for direction in ("HostToDevice", "DeviceToHost"):
 92              line = next(line for line in source.splitlines() if "cudaMemcpyAsync" in line and direction in line and "cudaStreamPerThread" in line)
 93              sync = "    CUDA_CHECK(cudaStreamSynchronize(cudaStreamPerThread));"
 94              source = replace(source, line + "\n" + sync, '    {\n        lab::Span submit("copy_submit", tensor->name, size);\n    ' + line + '\n    }\n    lab::Span wait("copy_sync", tensor->name, size);\n' + sync)
```

Locate the two directions of asynchronous CUDA copy and the following synchronization. Time submission separately from waiting for the stream.

```
 95      path.write_text('#include "lab_timing.h"\n' + source)
 96      (path.parent / "lab_timing.h").write_text(header)
 97  if sys.argv[2:] == ["--resume"]:
 98      sys.exit(0)
```

Save the modified source and matching header. Stop here in resume mode.

```
 99  bench = root / "tools/llama-bench/llama-bench.cpp"
100  source = bench.read_text()
101  anchor = "        batch.add(token, pos++, 0, true);"
102  source = replace(source, anchor, '        lab::Span step("step", n_gen == 1 ? "warmup" : "decode", i);\n' + anchor)
103  anchor = "                bool res = test_gen(ctx, t.n_gen, t.n_threads);"
104  source = replace(source, anchor, '                lab::Span repetition("repetition", "decode", i);\n' + anchor)
105  bench.write_text('#include "lab_timing.h"\n' + source)
106  (bench.parent / "lab_timing.h").write_text(header)
```

Patch the benchmark to time individual generation steps and whole repetitions. Mark the one-token warmup separately and save the header beside the benchmark.

## timing-003/pressure.py

```
  1  """Capture WSL pressure and process counters. Stop with Ctrl+C."""
  2  import argparse
  3  import datetime
  4  import json
  5  from pathlib import Path
  6  import time
  8  parser = argparse.ArgumentParser(description=__doc__)
  9  parser.add_argument("output", type=Path)
 10  parser.add_argument("pid", type=int)
 11  parser.add_argument("--seconds", type=int, default=900)
 12  args = parser.parse_args()
 13  sources = ["/proc/pressure/cpu", "/proc/pressure/memory", "/proc/pressure/io",
 14             "/proc/meminfo", "/proc/stat", "/proc/vmstat", f"/proc/{args.pid}/stat",
 15             f"/proc/{args.pid}/status", f"/proc/{args.pid}/schedstat"]
```

Parse output, PID and duration. Select Linux CPU, memory, I/O, VM and process counters.

```
 16  start = time.monotonic()
 17  with args.output.open("x") as out:
 18      try:
 19          while time.monotonic() - start < args.seconds:
 20              sample = {"utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
 21                        "monotonic_ns": time.monotonic_ns()}
```

Create a fresh file and timestamp each sample while within the duration.

```
 22              for path in sources:
 23                  try:
 24                      sample[path] = Path(path).read_text()
 25                  except OSError as exc:
 26                      sample[path] = {"error": str(exc)}
 27              sample["end_ns"] = time.monotonic_ns()
 28              print(json.dumps(sample), file=out, flush=True)
```

Read every kernel file, preserving errors. Timestamp the end and flush the sample.

```
 29              time.sleep(max(0, 0.1 - (sample["end_ns"] - sample["monotonic_ns"]) / 1e9))
 30      except KeyboardInterrupt:
 31          pass
```

Subtract capture time from the 100 ms target and handle an interrupt cleanly.

## timing-003/qwen14-budget.py

```
  1  """Read GGUF tensor metadata with the pinned GGML library, without allocating weights."""
  2  import argparse
  3  import ctypes as c
  4  from pathlib import Path
  6  parser = argparse.ArgumentParser(description=__doc__)
  7  parser.add_argument("library", type=Path)
  8  parser.add_argument("shards", type=Path, nargs="+")
  9  parser.add_argument("--pc-blocks", type=int, default=36)
 10  args = parser.parse_args()
 11  lib = c.CDLL(str(args.library.resolve()))
```

Load the GGML shared library and accept one or more GGUF shards and a block count.

```
 13  class Params(c.Structure):
 14      _fields_ = [("no_alloc", c.c_bool), ("ctx", c.c_void_p)]
 16  lib.gguf_init_from_file.argtypes = [c.c_char_p, Params]
 17  lib.gguf_init_from_file.restype = c.c_void_p
 18  lib.gguf_free.argtypes = [c.c_void_p]
 19  lib.gguf_free.restype = None
 20  lib.gguf_get_n_tensors.argtypes = [c.c_void_p]
 21  lib.gguf_get_n_tensors.restype = c.c_int64
 22  lib.gguf_get_tensor_name.argtypes = [c.c_void_p, c.c_int64]
 23  lib.gguf_get_tensor_name.restype = c.c_char_p
 24  lib.gguf_get_tensor_size.argtypes = [c.c_void_p, c.c_int64]
 25  lib.gguf_get_tensor_size.restype = c.c_size_t
```

Define the C structure layout and function signatures needed to pass pointers, integer indices and tensor sizes safely.

```
 27  weights = {}
 28  for path in args.shards:
 29      ctx = lib.gguf_init_from_file(bytes(path), Params(True, None))
 30      if not ctx:
 31          parser.error(f"Cannot read {path}")
 32      try:
 33          for i in range(lib.gguf_get_n_tensors(ctx)):
 34              name = lib.gguf_get_tensor_name(ctx, i).decode()
 35              if name in weights:
 36                  parser.error(f"Duplicate tensor {name}")
 37              weights[name] = lib.gguf_get_tensor_size(ctx, i)
 38      finally:
 39          lib.gguf_free(ctx)
```

Open each file with allocation disabled. Read unique tensor names and byte counts and release its metadata context.

```
 40  blocks = {int(name.split(".")[1]) for name in weights if name.startswith("blk.")}
 41  if blocks != set(range(48)) or not {"output.weight", "output_norm.weight", "token_embd.weight"} <= weights.keys():
 42      parser.error("Expected all 48 Qwen2.5-14B blocks and input/output weights")
 43  totals = {"pc": 0, "laptop": 0, "input embedding": 0}
```

Require 48 blocks and the expected input and output tensors.

```
 44  for name, size in weights.items():
 45      if name == "token_embd.weight":
 46          group = "input embedding"
 47      elif name in ("output.weight", "output_norm.weight"):
 48          group = "pc"
 49      elif name.startswith("blk."):
 50          group = "pc" if int(name.split(".")[1]) < args.pc_blocks else "laptop"
 51      else:
 52          parser.error(f"Review unexpected tensor {name}")
 53      totals[group] += size
```

Assign weights to the host embedding, PC output or corresponding GPU block group. Reject unknown categories.

```
 54  for group, size in totals.items():
 55      print(f"{group}: {size:,} bytes ({size / 2**20:.2f} MiB)")
 56  print(f"Total tensor data: {sum(totals.values()) / 2**30:.3f} GiB")
 57  print("Weight estimates exclude runtime buffers, alignment and KV cache.")
```

Report byte totals and binary units. Runtime allocations require a separate estimate.

## timing-003/summarize.py

```
  1  """Summarize non-additive host intervals from a timing-003 benchmark or worker."""
  2  import argparse
  3  from collections import defaultdict
  4  import json
  5  from pathlib import Path
  6  import statistics
  8  parser = argparse.ArgumentParser(description=__doc__)
  9  parser.add_argument("log", type=Path)
 10  parser.add_argument("--steps", type=int, default=64)
 11  parser.add_argument("--repetitions", type=int, default=12)
 12  parser.add_argument("--activation-bytes", type=int, default=3584)
 13  args = parser.parse_args()
 14  events = []
```

Define expected steps, repetitions and activation bytes.

```
 15  with args.log.open(errors="replace") as source:
 16      for line in source:
 17          if not line.startswith("LAB "):
 18              continue
 19          _, start, end, thread, event, size, name = line.strip().split(maxsplit=6)
 20          events.append((int(start), int(end), thread, event, int(size), name))
 21  if not events or any(end < start for start, end, *_ in events):
 22      parser.error("Missing or invalid timing records")
 23  events.sort()
 24  steps = [e for e in events if e[3] == "step" and e[5] == "decode"]
```

Parse valid LAB records, reject negative spans and select measured PC decode events.

```
 25  if steps:
 26      if [e[4] for e in steps] != list(range(args.steps)) * args.repetitions:
 27          parser.error("Unexpected decode sequence")
 28      windows = [(start, end) for start, end, *_ in steps]
 29      host = "pc"
 30  else:
```

Verify PC step order and extract windows.

```
 31      commands = [e for e in events if e[3] == "server_command"]
 32      windows = []
 33      for i, event in enumerate(commands):
 34          if event[5] != "GRAPH_RECOMPUTE":
 35              continue
 36          group = commands[i-6:i+2]
 37          if [e[5] for e in group] != ["SET_TENSOR"] * 6 + ["GRAPH_RECOMPUTE", "GET_TENSOR"]:
 38              parser.error("Worker sequence changed. Inspect the raw command log.")
 39          windows.append((group[0][0], group[-1][1]))
 40      host = "laptop"
```

For a worker trace, locate recomputation and require six SET commands followed by recompute and GET. Use those boundaries for the worker window.

```
 41  if len(windows) != args.steps * args.repetitions:
 42      parser.error(f"Expected {args.steps * args.repetitions} windows, found {len(windows)}")
 43  if any(a[1] > b[0] for a, b in zip(windows, windows[1:])):
 44      parser.error("Overlapping steps")
 45  metrics = defaultdict(dict)
 46  iterator = iter(events)
 47  event = next(iterator, None)
```

Check window count and overlap. Prepare an ordered event iterator.

```
 48  for number, (start, end) in enumerate(windows):
 49      metrics["window"][number] = end - start
 50      while event and event[0] < end:
 51          a, b, thread, kind, size, name = event
 52          if a >= start and b <= end and kind not in ("step", "repetition"):
 53              key = kind
 54              if kind in ("dispatch_io", "dispatch_wait", "server_command"):
 55                  key += "." + name
 56              if kind in ("rpc_set", "rpc_get", "h2d", "d2h", "backend_copy") and size == args.activation_bytes:
 57                  key += f".{size}B"
 58              metrics[key][number] = metrics[key].get(number, 0) + b - a
 59          event = next(iterator, None)
```

Accumulate intervals fully contained inside each window. Distinguish RPC command names and matching tensor sizes. Nested timings can overlap.

```
 61  def summary(values):
 62      samples = sorted(v / 1000 for v in values.values())
 63      return {"steps_present": len(samples), "median_us": round(statistics.median(samples), 3),
 64              "p95_us": round(samples[(95 * len(samples) - 1) // 100], 3)}
 66  print(json.dumps({"host": host, "steps": len(windows),
 67                    "scope": "PC decode step or worker first SET through GET response. Nested intervals overlap.",
 68                    "timings": {key: summary(values) for key, values in sorted(metrics.items())}}, indent=2))
```

Convert to microseconds and report median, nearest-rank p95 and coverage per event.

## timing-003/tail-latency.py

```
  1  """Inspect long PC decode steps and bracket them with local TCP snapshots."""
  2  import argparse
  3  import json
  4  from pathlib import Path
  5  import re
  6  from statistics import median
  8  parser = argparse.ArgumentParser(description=__doc__)
  9  parser.add_argument("directory", type=Path, help="PC results directory containing client.log")
 10  parser.add_argument("--threshold-ms", type=float, default=100)
 11  args = parser.parse_args()
 12  root = args.directory
 13  samples, = (root / "metrics").glob("*/pc/samples.jsonl")
 14  snapshots = [s for s in map(json.loads, samples.open()) if "sockets" in s]
```

Locate the PC samples and choose a slow-step threshold of 100 ms by default.

```
 15  events = []
 16  for line in (root / "client.log").open(errors="replace"):
 17      if line.startswith("LAB "):
 18          _, start, end, thread, kind, size, label = line.strip().split(maxsplit=6)
 19          events.append((int(start), int(end), kind, int(size), label))
 20  steps = sorted(e for e in events if e[2] == "step" and e[4] == "decode")
 21  benchmark, = json.loads((root / "bench.json").read_text())
 22  width = benchmark["n_gen"]
 23  if len(steps) != width * len(benchmark["samples_ns"]):
 24      parser.error("Incomplete timing log")
```

Parse timing records and require the expected number of decode events.

```
 25  def tcp(sample):
 26      lines = sample["sockets"]["stdout"].splitlines()
 27      matches = [line for i, line in enumerate(lines[1:], 1) if ":50052" in lines[i-1]]
 28      if len(matches) != 1:
 29          return {}
 30      return dict(re.findall(r"\b(rto|retrans|bytes_retrans|dsack_dups):([\d/]+)", matches[0]))
```

Find the TCP details following a single matching socket line and extract timeout and retransmission fields.

```
 32  durations = [(b-a)/1e6 for a, b, *_ in steps]
 33  print(f"{len(steps)} steps, median {median(durations):.3f} ms")
 34  for index, (a, b, _, step, _) in enumerate(steps):
 35      if durations[index] <= args.threshold_ms:
 36          continue
 37      reads = [(end-start)/1e6 for start, end, event, size, _ in events
 38               if event == "recv" and size == 8 and a <= start and end <= b]
```

Compute durations and find eight-byte reads inside slow steps.

```
 39      pair = next(((s, t) for s, t in zip(snapshots, snapshots[1:])
 40                   if s["monotonic_ns"] <= a < t["monotonic_ns"]), None)
 41      print(f"rep {index//width+1} step {step} (zero-based) {durations[index]:.2f} ms, "
 42            f"8-byte reads ms {reads}, TCP snapshots around step start "
 43            f"{[tcp(s) for s in pair] if pair else 'missing'}")
```

Find the two samples around each step’s start and print the associated TCP data. These samples bracket the start only.

## timing-003/verify14.py

```
  1  """Validate the measured Qwen2.5-14B placement and principal transfers."""
  2  import json
  3  from pathlib import Path
  4  import re
  5  import sys
  7  log = Path(sys.argv[1]).read_text(errors="replace")
  8  result, = json.loads(Path(sys.argv[2]).read_text())
  9  placement = {int(i): dev for i, dev in re.findall(r"layer\s+(\d+) assigned to device (\w+)", log)}
 10  if any(placement.get(i) != ("CUDA0" if i < 36 else "RPC0") for i in range(48)):
 11      raise SystemExit("Unexpected transformer block placement")
```

Load the engine log and single benchmark row. Require all 48 layer assignments.

```
 12  for name in ("output.weight", "output_norm.weight"):
 13      if not re.search(rf"tensor {re.escape(name)} .*buffer type overridden to CUDA0", log):
 14          raise SystemExit(f"Missing PC override for {name}")
```

Verify both output overrides.

```
 15  steps = result["n_gen"] * len(result["samples_ns"])
 16  for event, name in (("rpc_set", "l_out-35"), ("rpc_get", "norm")):
 17      count = sum(1 for line in log.splitlines()
 18                  if line.startswith("LAB ") and f" {event} 20480 " in line and name in line)
 19      if count != steps + 1:
 20          raise SystemExit(f"Expected {steps + 1} {event} transfers of {name}, saw {count}")
 21  print(f"Verified 36/12, PC output, and {steps} measured transfers each way plus warmup.")
```

Count 20,480-byte SET and GET events by tensor name. Require one per step plus one warmup.

## timing-003/windows.ps1

```
  1  param(
  2      [Parameter(Mandatory)][string]$OutputDirectory,
  3      [ValidateRange(2,3600)][int]$Samples = 900
  4  )
  5  $ErrorActionPreference = 'Stop'
  6  $directory = New-Item -ItemType Directory -Path $OutputDirectory
```

Require a destination and validate the sample count. Create the folder.

```
  7  $cpu = '\Processor Information(*)\% Processor Time'
  8  $memory = @('\Memory\Available MBytes','\Memory\Committed Bytes','\Memory\Commit Limit',
  9      '\Memory\Pages Input/sec','\Memory\Page Reads/sec','\Memory\Pages Output/sec')
 10  $processes = @('\Process(*)\ID Process','\Process(*)\% Processor Time',
 11      '\Process(*)\Working Set - Private','\Process(*)\Private Bytes')
 12  $system = @('\System\Processor Queue Length','\System\Context Switches/sec')
 13  $fields = @($cpu) + $memory + $processes + $system
```

Select CPU, memory, paging, process and system counters.

```
 14  $clock = [Diagnostics.Stopwatch]::StartNew()
 15  $path = Join-Path $directory.FullName 'windows.csv'
 16  Get-Counter -Counter $fields -SampleInterval 1 -MaxSamples $Samples -ErrorAction Continue | ForEach-Object {
 17      $elapsed = $clock.Elapsed.TotalMilliseconds
 18      $stamp = $_.Timestamp.ToUniversalTime().ToString('o')
 19      $_.CounterSamples | Select-Object @{n='utc';e={$stamp}},@{n='elapsed_ms';e={$elapsed}},
 20          Path,InstanceName,CookedValue,Status
 21  } | Export-Csv -LiteralPath $path -Encoding UTF8
```

Start a stopwatch and collect every second. Export UTC, elapsed time, instance, value and status to CSV.

```
 22  if (!(Test-Path $path) -or !(Get-Item $path).Length) { throw 'No counter samples written' }
```

Reject absent or empty output.

## timing-003/worker.sh

```
  1  #!/usr/bin/env bash
  2  set -euo pipefail
  3  tools=$(cd "$(dirname "$0")" && pwd)
  4  run="${1:?Pass a fresh run ID}"
  5  [[ "$run" =~ ^[A-Za-z0-9_-]+$ ]]
  6  dir="$HOME/inference-lab-results/$run/laptop"
  7  bin="$HOME/inference-lab-deps/llama-timing-003/build/bin/ggml-rpc-server"
  8  route=$(ip -4 route get 169.254.136.77)
  9  echo "$route"
 10  [[ "$route" == *"src 169.254.77.253 "* ]]
 11  [[ $(id -u) != 0 ]]
 12  iface=$(awk '{print $3}' <<<"$route")
 13  test -x "$bin"
 14  test -z "$(ss -Hlt 'sport = :50052')"
```

Validate the run ID, route, privileges, executable and unused port.

```
 15  mkdir -p "$HOME/inference-lab-results/$run"
 16  mkdir "$dir"
 17  cd "$dir"
 18  export LC_ALL=C
 19  unset GGML_RPC_DEBUG
 20  date -u --iso-8601=ns >start.utc
 21  pids=()
```

Create the output directory, disable verbose debugging and prepare to track child PIDs.

```
 22  cleanup() {
 23    for pid in "${pids[@]}"; do
 24      kill -TERM "$pid" 2>/dev/null || true
 25    done
 26    wait || true
 27    date -u --iso-8601=ns >stop.utc
 28    ss -ltnp 'sport = :50052'
 29  }
 30  trap cleanup EXIT
 31  trap 'exit 0' INT TERM
```

Terminate registered children on exit, wait for them, record shutdown and show any remaining listener.

```
 32  python3 "$tools/../capture-inference-metrics.py" --run-id "$run" --host-label laptop --interface "$iface" --peer 169.254.136.77 --output-dir "$dir/metrics" --duration 900 >collector.log 2>&1 &
 33  pids+=("$!")
 34  LAB_TIMING=1 "$bin" --host 169.254.77.253 --port 50052 --device CUDA0 >worker.log 2>&1 &
 35  worker=$!
 36  pids+=("$worker")
 37  python3 "$tools/pressure.py" pressure.jsonl "$worker" >pressure.log 2>&1 &
 38  pids+=("$!")
```

Start guest metrics, the CUDA RPC worker and process pressure capture. Save each background PID.

```
 39  pidstat -u -r -d -w -t -p "$worker" 1 900 >pidstat.log &
 40  pids+=("$!")
 41  mpstat -P ALL 1 900 >mpstat.log &
 42  pids+=("$!")
 43  vmstat -t 1 900 >vmstat.log &
 44  pids+=("$!")
 45  nvidia-smi --query-gpu=timestamp,temperature.gpu,clocks.sm,clocks.mem,power.draw,utilization.gpu,utilization.memory,memory.used --format=csv -l 1 >gpu.csv &
 46  pids+=("$!")
```

Collect process utilization, per-CPU activity, VM statistics and GPU telemetry.

```
 47  printf '%s\n' "${pids[@]}" >pids.txt
 48  sleep 3
 49  for pid in "${pids[@]}"; do kill -0 "$pid"; done
 50  test -s pressure.jsonl
 51  test -s "metrics/$run/laptop/samples.jsonl"
 52  ss -ltnp 'sport = :50052' | grep -F '169.254.77.253:50052'
 53  tr '\0' '\n' </proc/"$worker"/environ | grep -x 'LAB_TIMING=1'
 54  grep -E 'CUDA0|endpoint|TCP' worker.log | head -6
 55  echo "Ready. Worker PID $worker. Results $dir. Stop with Ctrl+C."
 56  wait "$worker"
```

Save PIDs, check the processes and files, verify the bind and timing flag, then wait for the worker.
