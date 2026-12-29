# Laptop handoff for lab closeout

**First action is preparation only.** The owner triggers each agent separately. Read main and the [execution plan](../plans/Phase_0_to_7_Execution.md). Keep laptop notes on laptop/handoff. Report planned work, reason and results to the owner at each stage.

1. Check Windows and WSL versions, current Ethernet and Wi-Fi interfaces, direct route to the PC, both effective scoped firewall policies for TCP 50052 and absence of existing listeners or conflicting forwards. Review the pinned RPC warning. Verify both hosts remain trusted and the listener can be limited to the PC Ethernet peer. Check for any changed conditions since the previous preflight. If needed, repeat the harmless listener check with the PC lead. Stop for any uncertainty or changed addresses. Keep Wi-Fi active. No firewall changes or restarts.
2. Report laptop CUDA free memory from the worker's CUDA device query and NVIDIA sampler, driver, AC/power state and available storage. Check the timing build with sha256sum -c binaries.sha256 in ~/inference-lab-deps/llama-timing-003. Report the source revision and binary hashes. Check whether an authorized TCP retransmission tracepoint is available without escalation. Do not start tracing or install anything.
3. Prepare the clean upstream worker from the existing clean checkout at ~/inference-lab-deps/llama-feasibility. Verify HEAD is 5595b906da7fe0e9b60bdfa70ad657db6ca9e230 and the checkout is clean. Verify CUDA, RPC, TCP-only and the laptop architecture 75 in build-cuda-clean/CMakeCache.txt. If the build exists and matches, use cmake --build build-cuda-clean --target ggml-rpc-server -j 2. If missing, report the actual paths and options before proceeding. Record hashes for the executable and CUDA and RPC libraries. No model download on the laptop.
4. Push a sanitized readiness handoff. **Wait for PC confirmation before any worker starts.** The PC lead will check the route and report which session is needed. The clean and timing sessions must run separately. Each worker runs in the foreground as a normal user, with timing and debug disabled for the matched study.

```bash
# Only after the PC confirms the clean session and both hosts pass isolation checks
bash tools/experiments/closeout-007/worker.sh clean --confirmed-isolation
# For the later timing session, after clean shutdown and renewed checks
bash tools/experiments/closeout-007/worker.sh timing --confirmed-isolation
```

Confirm the exact listener, CUDA0 and transport. Notify the owner for PC coordination. Stop with Ctrl+C after the PC reports completion. Check Windows and Ubuntu listeners, record any errors, and push a separate handoff. No extra probe against the live RPC service. For the later capacity experiment, use the existing timing-003 worker and collectors per [capacity procedure](../plans/Lab_Closeout.md). Recheck memory and obtain the selected split before starting. Keep all raw logs private.
