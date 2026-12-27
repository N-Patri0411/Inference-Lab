# Diagnostic 003 — CPU, memory and GPU waits

This run measures the 18/6 split of Qwen2.5-0.5B-Instruct Q4_K_M. The PC holds blocks 0–17 and the output weights. The laptop holds blocks 18–23. The PC runs 12 repetitions of 64 synthetic generation steps after one warmup. The longer capture helps the operating system samplers see sustained work. The 768 steps share a process and should be treated as repeated observations within that process.

## Setup

Use the existing laptop/handoff branch on the laptop. Pull main into it and preserve local work. Use Ubuntu for the build and worker. Run the following from the repository root.

```bash
T=tools/experiments/timing-003
bash "$T/build.sh" "$HOME/inference-lab-deps/llama-feasibility" 75 4
```

The PC uses the same script with the PC checkout, architecture 120 and six jobs. The script exports the exact source revision into a new directory, applies instrument.py and compiles CUDA and RPC with RDMA off. The output directory must be fresh. Save build.log, configure.log, the revision and hashes locally. Allow time for CUDA compilation. Confirm the binary dependencies resolve and the original checkout is clean.

Recheck the trusted-host boundary, current Ethernet addresses, Windows and Hyper-V rule scope and free port 50052 before starting a worker. The RPC service is unauthenticated. If an address, route or rule differs, stop for review. Use the existing non-root account. Record laptop power source and power mode, GPU memory, clock status and UTC. Collect non-sensitive test data only.

## Laptop capture

In Windows PowerShell from the repository root, start the host collector in a separate terminal. Choose a fresh results directory.

```powershell
$out = Join-Path $env:USERPROFILE 'inference-lab-results\distributed-diagnostic-003-windows'
.\tools\experiments\timing-003\windows.ps1 -OutputDirectory $out -Samples 900
```

Check windows.csv for advancing timestamps and status codes. Status 0 and 1 are valid. Retain any errors. In Ubuntu from the repository root start the worker and its samplers.

```bash
bash tools/experiments/timing-003/worker.sh distributed-diagnostic-003
```

Confirm the worker PID, GPU, specific Ethernet bind, LAB_TIMING=1, GGML_RPC_DEBUG absent, and the files growing. Tell the PC lead the run ID and readiness. Keep the laptop worker and Windows collector running until the PC reports completion. The PC starts its own collectors with the client script.

```bash
bash tools/experiments/timing-003/client.sh distributed-diagnostic-003
```

The PC checks the model hash, then records a benchmark JSON file and per-step intervals in client.log. Both sides record the run ID in the directory and the Python collector metadata. Use Ctrl+C in the worker terminal to stop its children, then Ctrl+C in the Windows terminal. Verify that the worker and recorded PIDs have exited and that TCP 50052 is closed in Windows and Ubuntu. Keep the raw files local.

## Summaries

From the laptop repository root in Ubuntu, substitute the actual Windows path.

```bash
T=tools/experiments/timing-003
D="$HOME/inference-lab-results/distributed-diagnostic-003/laptop"
python3 "$T/summarize.py" "$D/worker.log" > "$D/timing.json"
python3 "$T/host-summary.py" /mnt/c/Users/Geniu/inference-lab-results/distributed-diagnostic-003-windows/windows.csv "$D/pressure.jsonl" > "$D/host.json"
python3 tools/experiments/summarize-inference-metrics.py "$D/metrics/distributed-diagnostic-003/laptop" > "$D/metrics-summary.json"
```

If the command pattern differs or the number of steps differs, preserve the trace and report the mismatch. Share the sanitized summary and evidence paths on laptop/handoff. Include process and per-core peaks, GPU readings, memory and paging, capture coverage and shutdown. Use the local Windows timestamps to inspect which processes were active near the workload. Keep unrelated names private.

## Measurement definitions

- Windows samples every second. Processor time by logical CPU, queue length and context switches show host activity. Available MBytes measures headroom. Committed Bytes and Commit Limit measure committed virtual memory. Page Reads/sec counts read operations for hard faults. Pages Input/sec and Pages Output/sec count pages. File-backed reads can contribute to hard faults. Per-process ID, CPU, private working set and private bytes show resident and committed memory separately. Match by instance and PID, and ignore invalid rows.
- WSL samples at a target of 100 ms. Pressure totals are cumulative stall microseconds for CPU, memory and I/O. Compare deltas across the activity window. The raw files include meminfo, CPU time, VM counters for paging, faults and reclaim, process status, execution and scheduler counters. Check whether scheduler wait accounting is supported. The main collector also samples GPU, interface, TCP, processes and CPU. Laptop mpstat, pidstat, vmstat and GPU samples provide per-core, per-thread, paging, power, temperature and clocks.
- Timing lines contain LAB, local steady-clock start and end in nanoseconds, thread identifier, event, byte count and label. For step and repetition the byte field is an index. The PC step spans token preparation through synchronization. The laptop window spans the first SET handler through the GET response send. The summarizer checks the six writes, graph reuse and result read for each step, then computes per-step sums and reports medians and 95th percentiles. Different event types overlap. Do not add them or subtract clocks across hosts.
- cuda_sync is host time inside the backend synchronization function. copy_submit and copy_sync time the synchronous buffer path's CUDA API call and its stream wait. h2d and d2h include both. Async variants measure host submission. cuda_submit measures graph submission. These intervals can include waiting for prior work and cannot establish standalone GPU kernel or DMA duration. A receive can include time spent waiting for remote execution.
- Compare worker and PC by ordered steps and command counts. Check coverage locally because the laptop clock has jumped in prior runs. For publication, repeat the same workload with LAB_TIMING unset on both hosts to quantify observer cost. Record independent process trials and preserve the original unmodified comparison.
