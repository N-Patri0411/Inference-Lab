# Following a token through llama.cpp and our TCP sender

The source paths below refer to [the pinned upstream revision](https://github.com/ggml-org/llama.cpp/tree/5595b906da7fe0e9b60bdfa70ad657db6ca9e230). The lab uses Linux TCP, CUDA and RPC with optional RDMA disabled. The timing-003 archive adds host timers. The tcp-004 library adds a selectable sender and socket observations. Correctness-005 adds bounded capture at the two ends of one tensor transfer. Each lives outside the upstream checkout.

## 1. The front end and model

[generate.cpp](generate.cpp) uses the public llama API. It calls llama_backend_init, looks up CUDA0, and in distributed mode calls ggml_backend_rpc_add_server and ggml_backend_register. The resulting device list is CUDA0 then RPC0. It loads the first GGUF shard with llama_model_load_from_file. The [loader](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/src/llama-model-loader.cpp) resolves the other shards and reads tensor descriptors. The laptop receives the relevant weights through remote buffer writes.

[llama-model.cpp](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/src/llama-model.cpp#L1973-L1998) divides the 49 placement slots by normalized split fractions. 71/98 × 49 = 35.5, so indices 0–35 go to the PC. The remaining blocks 36–47 go to the laptop. Slot 48 initially follows the last device. The loader's weight overrides explicitly select CUDA0 for output.weight and output_norm.weight. Check the override messages in addition to the slot listing.

## 2. From token IDs to the graph

The tokenizer returns integer IDs. llama_batch_ext holds IDs, positions, sequence IDs and output selection. llama_process calls into [llama-context.cpp](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/src/llama-context.cpp#L2528) to process a batch. Prefill supplies the whole prompt. Subsequent passes add one token. The context maintains KV state so attention can reuse prior keys and values.

[Qwen2 graph construction](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/src/models/qwen2.cpp#L50-L143) builds attention, feed-forward and residual operations. It labels the block output l_out and passes it as inpL to the next block. The layer 35 output therefore feeds block 36. After block 47 the graph applies RMS normalization and the vocabulary projection. The output is a vector of logits used by the sampler.

## 3. Device scheduling and copies

The [ggml scheduler](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/ggml/src/ggml-backend.cpp#L2252-L2314) partitions the graph and handles inputs to each split. The RPC backend lacks an asynchronous cross-device copy callback. The fallback synchronizes and calls ggml_backend_tensor_copy. When neither side is a host buffer and direct copying is unavailable, [that function](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/ggml/src/ggml-backend.cpp#L848-L869) stages through temporary host memory. Our trace saw the PC GPU-to-host copy of l_out-35 followed by the remote SET. The return path reads norm from RPC and copies it into CUDA0.

The [CUDA backend](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/ggml/src/ggml-cuda/ggml-cuda.cu#L1233-L1255) issues cudaMemcpyAsync and synchronizes for its synchronous buffer operations. The timing-003 cuda_sync span also includes internal asynchronous service. Host elapsed time can include waiting for queued GPU work or scheduling. It cannot identify individual kernels.

## 4. RPC connection and dispatch

[The server entry point](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/tools/rpc/rpc-server.cpp) selects CUDA0 and binds the laptop Ethernet address. The [transport](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/ggml/src/ggml-rpc/transport.cpp#L996-L1070) creates IPv4 sockets, enables TCP_NODELAY and connects or accepts. The RPC HELLO exchange checks protocol version and negotiates transport capabilities. The upstream worker has no client authentication. Use the scoped trusted setup.

[The dispatcher](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/ggml/src/ggml-rpc/ggml-rpc.cpp#L755-L891) queues messages on a worker thread. Synchronous send waits on a completion future. The asynchronous variant queues work and returns. A barrier waits until earlier queue items have been processed. A SET completion means the sender finished its local work. There is no separate application acknowledgement for each SET. The synchronous sender can borrow the payload while its caller waits. The asynchronous variant copies data that the caller might reuse.

## 5. What a request looks like

[RPC framing](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/ggml/src/ggml-rpc/ggml-rpc.cpp#L531-L570) writes a command byte, an eight-byte length, the request structure and optional payload. The length covers the structure and payload. In this Linux build the length uses native representation. The receiver reads exact byte counts from the TCP stream. An application request can span multiple segments.

For l_out-35, the 305-byte descriptor identifies the tensor, cache flag and offset. The data is 5,120 float32 values per position. During one decode step the request is 1 + 8 + 305 + 20,480 = 20,794 bytes. A 17-token prefill has 348,160 bytes of activation data. The [tensor operations](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/ggml/src/ggml-rpc/ggml-rpc.cpp#L1051-L1110) handle serialization and remote reads. The [socket loops](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/ggml/src/ggml-rpc/transport.cpp#L804-L855) repeat short sends and receives. TCP flush is a no-op.

## 6. Our sender

[build.py](../tcp-004/build.py) creates a separate RPC library and inserts the LAB_RPC_SEND check in send_rpc_cmd_payload. The grouped mode calls [send_grouped](../tcp-004/request.inc). Four iovec entries point to the existing buffers. sendmsg submits them together. The loop skips empty entries, retries EINTR, advances across fully consumed buffers and adjusts the first partially consumed buffer. It returns failure on other errors or zero progress. The existing dispatcher and receiver still define ordering, response handling and ownership.

The grouped implementation avoids a concatenation copy and reduces system calls. TCP can still segment or combine bytes. The [loopback check](../tcp-004/check.py) verifies the stream with an injected interruption and short writes. Diagnostic 004 measured 30 versus eight client writes per step. The RPC body and header totals stayed at 23,242 outbound and 20,488 inbound bytes.

## 7. Laptop execution and return

[The server command loop](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/ggml/src/ggml-rpc/ggml-rpc.cpp#L2782-L2880) dispatches commands. [SET_TENSOR](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/ggml/src/ggml-rpc/ggml-rpc.cpp#L2091-L2142) synchronizes, validates the region, reads into staging memory and copies to the backend. The six writes carry activation, position, two cache indices, attention mask and output index in the previous 64-step decode workload.

[Graph dispatch](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/ggml/src/ggml-rpc/ggml-rpc.cpp#L1358-L1385) serializes a graph on first use. GRAPH_RECOMPUTE can reuse a cached graph by device and ID. The [worker](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/ggml/src/ggml-rpc/ggml-rpc.cpp#L2379-L2402) submits it to CUDA. The [GET handler](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/ggml/src/ggml-rpc/ggml-rpc.cpp#L2247-L2261) synchronizes before reading the result and returns a length followed by bytes. The PC receives norm and computes the vocabulary projection locally. The context copies selected logits into the output buffer. The sampler selects the next token.

## 8. Observability and correctness

The [timing hooks](../timing-003/instrument.py) capture local monotonic intervals. The [TCP snapshot](../tcp-004/request.inc) samples Linux TCP_INFO around a GET. The elapsed read includes remote execution. A retransmission counter change indicates activity on the socket within that interval. It cannot identify an individual lost packet.

[Correctness build](build.py) inserts [capture_activation](capture.inc) before PC dispatch and after laptop receipt. The PC-only callback obtains the same named graph output directly. [compare.py](compare.py) checks prompt and generated token IDs, reports numerical differences and hashes each full activation file. [receiver-hashes.py](receiver-hashes.py) verifies the per-request lengths and hashes the two received streams separately. Compare the hashes across hosts before interpreting model differences.

[Context benchmarking](context.sh) changes the occupied prefix using llama-bench -d. The [benchmark loop](https://github.com/ggml-org/llama.cpp/blob/5595b906da7fe0e9b60bdfa70ad657db6ca9e230/tools/llama-bench/llama-bench.cpp#L2430-L2505) prepares or restores the prefix before the timed section. At longer depths, KV storage and attention work grow. The current model may also change mask sizes and graph reuse. Measure the actual allocations and timings for each depth.
