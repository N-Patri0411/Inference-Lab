# Client 008 worker evidence request

The PC gateway and coordinator have stopped. Stop the existing laptop worker with Ctrl+C and verify cleanup. Preserve the local worker log. Run the following from the repository root in Ubuntu.

```bash
D="$HOME/inference-lab-results/client-008/laptop"
python3 tools/experiments/closeout-007/worker-evidence.py "$D/worker.log" > "$D/worker-evidence.json"
cat "$D/worker-evidence.json"
ss -Hltp 'sport = :50052'
nvidia-smi --query-gpu=name,memory.used,memory.free --format=csv
```

Compare the ordered worker events with the PC sequence below. The PC used the clean 14B Q5 server, 36/12 placement and PC output. The laptop used the timing build. The server may create several TCP connections per load. Verify the sequence against graph events, copy sizes and allocation boundaries. Report any uncertainty in matching individual requests.

| PC load suffix | Context | Successful requests in order | Prompt positions evaluated / generation tokens |
|---|---:|---|---|
| 7bbf1ad1 | 512 | None | — |
| eb752ddc | 512 | None | — |
| 0c3e4079 | 512 | PC TCP, third-device TCP, third-device OSI | 37/45, 1/47, 13/64 |
| 83a502d3 | 512 | PC OSI | 44/286 |
| 9b677683 | 16,384 | PC repeated filler, PC ledger | 16,063/321, 15,670/8 |
| cc820525 | 16,384 | PC two-turn chat | 40/2, 23/4 |

One initial attempt failed at argument parsing before model load. The 19,614-token ledger was rejected before inference. The 900-second samplers may have ended before the final requests. Report the actual coverage. The worker trace should be checked separately. A 20,480-byte transfer alone can also be a weight. Look for named l_out-35 and norm copies around graph execution. The reader pairs events by order and is a diagnostic aid. Do not infer individual kernel timings or subtract timestamps across hosts.

Push only a sanitized summary on laptop/handoff. Keep raw logs, credentials, request contents and model files local.
