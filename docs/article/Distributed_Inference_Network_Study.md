# What crossed the cable when I split a 14B model across two GPUs?

I connected a desktop RTX 5070 and a laptop GTX 1650 Ti over a single gigabit Ethernet cable. Both machines ran Ubuntu under WSL 2. I wanted to know how much data crossed the cable during inference and whether I could reduce the cost of sending it.

The two main tensors used a small fraction of the link during generation. I also found a slow step where the desktop spent most of its time waiting for its own GPU before it sent anything to the laptop.

## Establishing the network baseline

I started with Windows port forwarding into WSL. The two 30-second warmups gave sender rates of 389 Mbit/s from desktop to laptop and 734 Mbit/s in reverse. A separate desktop-to-laptop diagnostic reached 409 Mbit/s. After switching both machines to mirrored networking, a single 30-second TCP stream reached 942 and 938 Mbit/s respectively. Both mirrored senders reported zero retransmissions.

Those are individual observations. The comparison changed the network configuration and the forwarding path together. I could establish that mirrored networking worked well on this pair, but I couldn't isolate the mechanism behind the original slowdown.

One receiver reported 1.02 Gbit/s over 27.54 seconds for the reverse test. The sender reported 938 Mbit/s over 30 seconds. I used the sender interval for the comparison and kept the disagreement in my notes.

## Watching one decode step

I used Qwen2.5-14B-Instruct Q5_K_M with llama.cpp. The desktop ran blocks 0–35. The laptop ran blocks 36–47. I explicitly placed the output projection and its normalization weights on the desktop.

```text
Desktop GPU                 Laptop GPU                Desktop GPU
blocks 0–35   ── 20 KiB ──► blocks 36–47 ── 20 KiB ──► output projection
               l_out-35                    norm
```

The two boundaries each carried 5,120 float32 values. The laptop's trace showed the corresponding GPU copies. At roughly 32 decode steps per second, the two tensors account for about 5.24 Mbit/s in each direction. That figure excludes RPC control data, TCP overhead, startup and model loading. It describes the payload I identified, not the total traffic on the interface.

At 940 Mbit/s, serializing those two payloads would take roughly 0.35 ms in total. A typical measured step took about 31 ms. A sequential dependency can make a small transfer important even when the link has spare capacity. The desktop needs the laptop's result before it can finish the step.

## Changing the sender

The RPC sender originally wrote separate buffers for the command, length, metadata and payload. I used Linux sendmsg with a vector of buffers to submit those pieces together. The receiver still read the same TCP byte stream. My sender also advanced through the buffers when a call accepted only part of the data.

In a private loopback test I forced an interrupted system call and limited each successful write to 257 bytes. A test peer received the expected 20,824 bytes across three frames. A second run closed the connection before acknowledging the frames. The client detected the missing acknowledgement. These checks cover the sender and test peer. They leave production worker recovery as a separate question.

For the 14B experiment I used four fresh benchmark processes, each with 12 repetitions of 64 synthetic decode steps. Both modes used the same instrumented worker. The median number of sender calls per step fell from 30 to 8, a 73% reduction. I didn't count individual packets.

| Trial | Sender | Steps/s | Median step | Maximum step | Steps above 100 ms |
|---|---|---:|---:|---:|---:|
| 1 | Separate | 31.75 | 30.93 ms | 224.95 ms | 2 |
| 2 | Grouped | 32.28 | 30.83 ms | 53.07 ms | 0 |
| 3 | Grouped | 32.05 | 30.73 ms | 200.54 ms | 1 |
| 4 | Separate | 35.33 | 28.23 ms | 36.49 ms | 0 |

The fastest trial used separate writes. The small sample of long waits leaves the effect on tail latency unresolved.

## Two kinds of long wait

In trial 1, the desktop waited for a reply while the laptop spent roughly 190 ms waiting for the request descriptor. Both slow steps coincided with a retransmission and duplicate SACK in the desktop socket counters. Those observations are consistent with TCP recovery. They don't identify which packet was delayed or why.

In trial 3, the desktop spent 182 ms in CUDA synchronization before sending the next activation. The laptop saw a gap between requests. The corresponding GET window showed no retransmission. The trace identifies the wait location, but it doesn't identify the GPU operation that caused it.

I matched events by trial, repetition and step. Each host measured elapsed time against its own monotonic clock. The two machines' timestamps were unsuitable for direct subtraction.

## Checking the data

For a fixed 17-token prompt I captured the activation after block 35. The prompt and the following 31 input positions produced 48 vectors, totaling 983,040 bytes. The laptop's SHA-256 matched the desktop's for both sender modes.

The two distributed runs matched exactly across 4,866,048 logits. The desktop-only run produced different logits, with a mean absolute difference of 0.04046 and a maximum of 0.31692. All three runs selected the same 32 greedy output tokens. One prompt is a useful regression test with limited coverage.

I then repeated the fixture on a clean distributed build. The prompt IDs, greedy output IDs and all 4,866,048 logits matched the grouped run byte for byte. The clean build ran without an activation capture. Three fresh benchmark processes averaged 32.24, 32.49 and 31.35 steps per second. Across 576 measured steps, the pooled rate was 31.99 steps per second. The clean runs used batch and microbatch sizes of 128 and three repetitions per process. The earlier grouped runs used 2,048 and 512 with twelve repetitions. The similar rates are useful context. A matched comparison is needed to estimate the sender effect.

## Measuring the cost of observation

I ran three rounds of four conditions on the same 36/12 layout, with the same laptop worker and its timing hooks disabled. Each PC process ran three measured repetitions of 64 synthetic decode steps. Batch and microbatch were both 128, with zero prefix and a 256-token context. Each condition covered 576 measured steps. Loading and warmup were outside the decode intervals.

| PC condition | Round 1 ms/step | Round 2 ms/step | Round 3 ms/step | Pooled steps/s |
|---|---:|---:|---:|---:|
| Separate writes, timing and TCP snapshots | 30.924 | 30.375 | 32.007 | 32.15 |
| Same, plus one-second host sampling | 31.156 | 28.947 | 29.272 | 33.57 |
| Grouped writes, timing and TCP snapshots | 31.338 | 30.878 | 28.135 | 33.20 |

The table uses monotonic repetition spans, with total steps divided by total elapsed time. All three observed runs together had 88 samples, 18 starting inside measured decode, and no command errors. The collector sampled GPU, CPU, memory, interfaces, sockets and processes. Adding it increased latency by 0.75% in the first round and reduced it by 4.70% and 8.54% in the others. The 4.40% higher pooled rate gives no reliable estimate of a causal speedup or a fixed overhead.

For tracing itself, the first untraced trial took 30.892 ms per step. Enabling both timing and TCP snapshots gave 30.924 ms, an observed 0.10% increase. A launcher error left TCP snapshots enabled in the next two nominal controls. Their 386 snapshot lines per trial confirmed the configuration leak. I excluded those controls from the overhead estimate and corrected the launcher. A single valid pair leaves the full tracing overhead unresolved.

Grouping reduced median write calls from 30 to 8 again. It increased latency by 1.34% and 1.66% in the first two rounds and reduced it by 12.10% in the third. The pooled rate was 3.27% higher. The median trial changed from 30.924 to 30.878 ms per step. The small and inconsistent trial differences limit the performance claim. The separate traced runs had 13 retransmissions during GET windows and two steps above 100 ms. The grouped runs had 15 retransmissions and no steps above 100 ms. Both long waits occurred in the same separate trial.

One grouped repetition took 3.340 seconds according to llama-bench and 1.819 seconds according to the monotonic trace covering the same work. The benchmark uses high_resolution_clock, which aliases system_clock in this build. The trace uses steady_clock. A smaller 5.34 ms disagreement appeared in another grouped repetition. The exact cause is unresolved. Using the original benchmark samples would give 30.53 steps/s for grouped and 32.15 for separate, reversing the apparent effect. The clock disagreement is a reason to keep both records and avoid a speedup claim.

[Comparison script](../../tools/experiments/closeout-007/compare.py) · [PC launcher](../../tools/experiments/closeout-007/client.sh) · [Clean worker record](../handoffs/LAPTOP_CLOSEOUT_007_CLEAN.md)

## When does the extra GPU help?

At zero prefix depth, the desktop averaged 56.67 synthetic decode steps per second and the distributed pair averaged 32.63. At a 4,096-token prefix the pair averaged 28.57, about 12.4% below its zero-depth result. These are three repetitions per depth with prefix preparation outside the timed interval. The desktop-only sweep ended at 1,024 tokens.

I also reran the zero-depth desktop control on a clean build with batch and microbatch sizes of 128. It averaged 61.05 steps per second over three repetitions. That is a separate control. The earlier context sweep used 512 for both settings.

The more interesting question is capacity. The desktop has 12,227 MiB of reported GPU memory. The 14B model used 9,505.88 MiB for GPU weights. With 16,384 allocated positions, the F16 key and value cache alone would add 3,072 MiB. That makes the minimum 12,577.88 MiB before compute buffers. The two GPUs completed the test. The desktop allocated 7,262.43 MiB of weights, 2,304 MiB of KV and 76.75 MiB of compute buffers. The laptop allocated 2,243.45, 768 and 25 MiB respectively. Together these GPU buffers totaled 12,679.63 MiB. The desktop sampled peak was 11,701 MiB. The laptop sampled peak was 3,151 MiB, up from 2,331 MiB in the short control. These are device-wide readings. The laptop GPU sampler had gaps, so a brief peak could have been missed. The host retained the input embedding.

| Same Q5_K_M model and 36/12 placement | Short control | Long context |
|---|---:|---:|
| Allocated positions | 256 | 16,384 |
| Prefix tokens | 0 | 16,320 |
| Measured decode steps | 192 | 192 |
| Monotonic steps/s | 31.59 | 20.41 |
| Median step | 31.41 ms | 41.58 ms |
| p95 step | 33.15 ms | 47.60 ms |
| Process duration | 28.29 s | 208.09 s |

The synthetic decode rate fell by 35.4%. The first steps of the three long repetitions took 729, 459 and 264 ms. Excluding the first step from every repetition in both conditions still gave 23.75 versus 31.70 steps/s. The per-step activation and return stayed at 20 KiB each. The median RPC result interval grew from 16.10 to 24.11 ms. The interval includes time waiting for the remote computation.

The long run sent 318.75 MiB of prefix activations in 128 batches. The benchmark also saved the remote KV state once and restored it twice, reading 765 MiB from the laptop and sending 1,530 MiB back. That traffic belongs to this benchmark's repeated context setup. A live request that keeps its cache in place need not perform those restores.

In the third repetition the benchmark clock reported 7.313 s while the monotonic trace measured 2.910 s. The sum of the individual step spans agreed with the monotonic trace. I used the monotonic rate above and retained the benchmark's 16.08 steps/s result in the evidence. The cause of the clock disagreement remains unresolved.

I also verified a Q6_K version of the model. Its 12.12 GB file includes a host-side embedding. Reading the tensor metadata gave 10,948.23 MiB of GPU weights. At 8,192 positions, the F16 cache adds 1,536 MiB, bringing the projected GPU minimum to 12,484.23 MiB. That is a second way to cross the desktop capacity limit. The Q6_K short control used the same 36/12 split and 256-token context as the Q5_K_M short control. In three repetitions of 64 synthetic steps, Q6_K averaged 27.98 steps/s versus 31.59 for Q5_K_M. Both transferred 20 KiB in each direction per step. The 11.4% rate difference comes from one session per quantization. The 8,192-token run remains pending.

## Testing the client path

On the desktop I tested the HTTPS endpoint on loopback with the smaller Qwen2.5-0.5B model. The server rejected the anonymous request with HTTP 401. With a temporary key, the client received its first nonempty text after 111 ms and the stream finished after 190 ms. Both times came from one request on an already loaded model. The measurement starts before the client sends the request and includes connection setup. This is a local check of authentication and streaming. It gives no estimate of the latency from another device or the 14B distributed model.

### A question from a third device

I sent the same question about TCP twice through the desktop HTTPS gateway. The first request came from the desktop. The second came from a Windows laptop on Wi-Fi. The gateway checked a bearer key, forwarded the question to a loopback inference server and streamed the response. The 14B Q5_K_M model had blocks 0–35 on the desktop and 36–47 on the GPU laptop. Both output weights were on the desktop. The RPC connection used the direct Ethernet cable.

| Client | TLS connection including TCP | First text | Stream complete | Prompt positions evaluated | Generation tokens |
|---|---:|---:|---:|---:|---:|
| Desktop | 0.86 ms | 1,096 ms | 2,408 ms | 37 | 45 |
| Windows Wi-Fi client | 31 ms | 516 ms | 1,922 ms | 1 | 47 |

The client clock started just before the authenticated connection. The anonymous check returned HTTP 401 and the authenticated request returned HTTP 200. The gateway measured 1,744 ms from forwarding the Wi-Fi request to receiving the end marker. The server reported 292 ms for prompt evaluation and 1,354 ms for generation, at 33.98 tokens/s. The second request reused 36 of 37 prompt positions. The two requests therefore had different amounts of prefill work. A single pair with different cache states cannot isolate Wi-Fi overhead.

### How much of the 16K window could I use through HTTPS?

I restarted the desktop gateway with 16,384 positions and the same 36/12 split. The desktop and laptop allocated 2,304 and 768 MiB of KV cache respectively. The server reported roughly 996 MiB and 231 MiB free after loading. The desktop GPU monitor reported 571 MiB free at a separate sample. The two readings use different reporting paths. The laptop had the smaller margin in the server report.

From the desktop I sent a synthetic HTTPS question containing a reference at the beginning, 16,000 repetitions of the word “red” and a request for the reference at the end. Chat formatting brought the input to 16,063 tokens. First text arrived at 123.40 seconds. The model repeated the filler for 321 tokens and hit the context limit at 137.21 seconds. The generation rate was 23.18 tokens/s. This established that the serving path could fill the configured window. The model failed the retrieval task.

I then used a synthetic shipment ledger with the reference in the first record. The server rejected 850 records with HTTP 400 because the formatted prompt contained 19,614 tokens. With 680 records, the prompt contained 15,694 tokens. The server reused 24 positions and evaluated 15,670. First text arrived after 119.23 seconds. The model returned the correct reference, ORCHID-739, and stopped naturally after eight tokens at 119.55 seconds. These two retrieval tasks show how the input pattern can affect the result. They provide two observations of one model and configuration. The [fixture generator](../../tools/experiments/closeout-007/context_fixture.py) reproduces the inputs.

## Reproduction notes

The [network and inference evidence](../plans/Lab_Closeout.md) includes trial counts, raw artifact locations, model identity and limitations. The [sender procedure](../../tools/experiments/tcp-004/README.md) and [correctness fixture](../../tools/experiments/correctness-005/README.md) describe the comparison. The [pinned engine](https://github.com/ggml-org/llama.cpp/tree/5595b906da7fe0e9b60bdfa70ad657db6ca9e230) warns that RPC is insecure. I used a trusted pair with a dedicated cable and scoped firewall policy. The experimental worker requires an isolated environment.

I also exercised a separate HTTPS gateway on desktop loopback with the 0.5B model. It accepted a single chat request and forwarded it to a loopback-only inference server. Both rehearsals rejected anonymous requests with HTTP 401 and streamed an authenticated response with HTTP 200. First text arrived after 1,818 and 144 ms. Completion took 2,273 and 298 ms respectively. Both answers reached the 64-token cap. The variation across two requests limits the timing interpretation. Both listeners closed after each test.

### What the laptop independently recorded

For the Windows client’s TCP question, first text arrived after 516 ms and completion after 1,922 ms. The PC reused 36 of 37 prompt positions. This is a warm example. On [worker connection 61](../handoffs/LAPTOP_CLIENT_008.md), the corresponding 47 single-position steps showed 20 KiB layer inputs, CUDA submissions, graph reuse and normalized outputs. Order, gaps and counts support the match. RPC carried no client request ID.

Across six loads, 1,036 graph executions included initialization and batched prompts. The 900-sample collector covered the TCP question but ended before later chat and long prompts. The longer GPU sampler peaked at 3,153 MiB with 114 intervals above 1.5 seconds. Both services stopped and all 18 worker allocations were released. Only one tracing control pair was valid. The replacement logger needs its own overhead measurement.
