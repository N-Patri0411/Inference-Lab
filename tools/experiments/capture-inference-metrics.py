#!/usr/bin/env python3
"""Capture host-level inference telemetry without modifying the inference engine."""
import argparse
import datetime
import json
import pathlib
import signal
import subprocess
import time

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--run-id', required=True)
parser.add_argument('--host-label', required=True)
parser.add_argument('--interface', required=True)
parser.add_argument('--output-dir', required=True)
parser.add_argument('--peer', required=True, help='Peer IPv4 address for socket filtering')
parser.add_argument('--port', type=int, default=50052)
parser.add_argument('--interval', type=float, default=1.0)
parser.add_argument('--duration', type=float, default=300.0)
args = parser.parse_args()
if args.interval <= 0 or args.duration <= 0 or any('/' in s or s in ('.', '..', '') for s in (args.run_id, args.host_label, args.interface)):
    parser.error('interval and duration must be positive and names must be simple')
out = pathlib.Path(args.output_dir) / args.run_id / args.host_label
out.mkdir(parents=True, exist_ok=False)
running = True
def stop(_sig, _frame):
    global running
    running = False
signal.signal(signal.SIGINT, stop)
signal.signal(signal.SIGTERM, stop)
def command(argv):
    try:
        result = subprocess.run(argv, text=True, capture_output=True, timeout=min(args.interval, 5))
        return {'exit_code': result.returncode, 'stdout': result.stdout, 'stderr': result.stderr}
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {'error': str(exc)}
def read(path):
    try:
        return pathlib.Path(path).read_text().strip()
    except OSError as exc:
        return {'error': str(exc)}
metadata = vars(args) | {'started_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
                         'clock_note': 'monotonic_ns is comparable only within this host'}
(out / 'metadata.json').write_text(json.dumps(metadata, indent=2) + '\n')
with (out / 'samples.jsonl').open('x', encoding='utf-8') as f:
    start = time.monotonic()
    sequence = 0
    while running and time.monotonic() - start < args.duration:
        tick = time.monotonic()
        sample = {'sequence': sequence, 'utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  'monotonic_ns': time.monotonic_ns(),
                  'gpu': command(['nvidia-smi', '--query-gpu=index,name,utilization.gpu,utilization.memory,memory.used,memory.total,power.draw', '--format=csv,noheader,nounits']),
                  'cpu_stat': read('/proc/stat'), 'memory_info': read('/proc/meminfo'),
                  'network': {name: read('/sys/class/net/' + args.interface + '/statistics/' + name)
                              for name in ('rx_bytes', 'tx_bytes', 'rx_packets', 'tx_packets', 'rx_errors', 'tx_errors', 'rx_dropped', 'tx_dropped')},
                  'sockets': command(['ss', '-tin', 'dst', args.peer, 'or', 'src', args.peer]),
                  'processes': command(['ps', '-eo', 'pid,ppid,comm,pcpu,rss'])}
        f.write(json.dumps(sample, separators=(',', ':')) + '\n')
        f.flush()
        sequence += 1
        delay = args.interval - (time.monotonic() - tick)
        if delay > 0:
            time.sleep(delay)
    f.write(json.dumps({'event': 'collector_stopped', 'utc': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'samples': sequence}) + '\n')
print(out)
