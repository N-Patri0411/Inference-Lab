#!/usr/bin/env python3
"""Summarize one collector host directory without merging unrelated clocks."""
import argparse
import json
import pathlib
import statistics

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('directory', type=pathlib.Path)
args = parser.parse_args()
metadata = json.loads((args.directory / 'metadata.json').read_text())
records = [json.loads(line) for line in (args.directory / 'samples.jsonl').read_text().splitlines()]
samples = [r for r in records if 'sequence' in r]
if not samples:
    parser.error('no samples found')
def numeric(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
def gpu_values(index):
    values = []
    for sample in samples:
        gpu = sample.get('gpu', {})
        if gpu.get('exit_code') != 0:
            continue
        for line in gpu.get('stdout', '').splitlines():
            fields = [field.strip() for field in line.split(',')]
            if len(fields) > index:
                value = numeric(fields[index])
                if value is not None:
                    values.append(value)
    return {'count': len(values), 'mean': statistics.mean(values) if values else None,
            'max': max(values) if values else None}
def cpu_line(sample):
    try:
        line = sample['cpu_stat'].splitlines()[0].split()
        assert line[0] == 'cpu'
        return [int(v) for v in line[1:9]]
    except (KeyError, AttributeError, ValueError, AssertionError, IndexError):
        return None
first_cpu, last_cpu = cpu_line(samples[0]), cpu_line(samples[-1])
cpu_busy = None
if first_cpu and last_cpu:
    delta = [b-a for a, b in zip(first_cpu, last_cpu)]
    total = sum(delta)
    if total > 0 and all(v >= 0 for v in delta):
        cpu_busy = 100 * (total - delta[3] - delta[4]) / total
def net_delta(key):
    first = numeric(samples[0].get('network', {}).get(key))
    last = numeric(samples[-1].get('network', {}).get(key))
    if first is None or last is None or last < first:
        return None
    return int(last-first)
duration = (samples[-1]['monotonic_ns'] - samples[0]['monotonic_ns']) / 1e9
summary = {'metadata': metadata, 'samples': len(samples), 'sample_span_seconds': duration,
           'clean_stop': bool(records and records[-1].get('event') == 'collector_stopped'),
           'gpu_utilization_pct': gpu_values(2), 'gpu_memory_activity_pct': gpu_values(3),
           'gpu_memory_used_mib': gpu_values(4), 'gpu_power_w': gpu_values(6),
           'cpu_busy_pct_excluding_iowait': cpu_busy,
           'network_delta': {key: net_delta(key) for key in ('rx_bytes','tx_bytes','rx_packets','tx_packets','rx_errors','tx_errors','rx_dropped','tx_dropped')},
           'socket_snapshots_with_connections': sum(1 for s in samples if len(s.get('sockets', {}).get('stdout', '').splitlines()) > 1),
           'command_errors': {key: sum(1 for s in samples if s.get(key, {}).get('error') or s.get(key, {}).get('exit_code') not in (None, 0)) for key in ('gpu','sockets','processes')},
           'limitations': ['GPU statistics are device-wide and aggregate all listed GPUs.', 'Interface counters include unrelated traffic and model loading.', 'CPU is aggregate across CPUs; iowait is excluded from busy.', 'Process snapshots and detailed TCP fields remain in raw JSONL.', 'Sample timestamps bracket intervals and may miss short events.']}
print(json.dumps(summary, indent=2))
