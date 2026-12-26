# STATUS.md — current operational handoff

> Current operational summary followed by dated history. IPs and service state are snapshots and must be rechecked. PC lead is the single integrator. This file is not the Notion journal.

## Mission and fixed decisions
- Build a distributed inference system using llama.cpp with inference-driven observability.
- Unmodified distributed llama.cpp is a prerequisite and comparator. Our custom TCP component must carry verified actual intermediate model data during inference.
- Prioritize WSL mirrored networking; the existing NAT/Windows port-proxy path is a baseline. Windows remains involved. A standalone TCP test is not the final milestone.
- PC agent leads coordination and integration; laptop agent owns significant laptop-side work. No automatic cross-chat state sharing assumed.

## Last verified historical observations
- Ethernet: 1 Gbit/s physical link negotiated on both hosts. Windows Ethernet PC 169.254.136.77; laptop 169.254.77.253. WSL PC 172.25.24.172; laptop 172.25.126.92. All may change.
- Port 8765 scoped firewall and port-proxy rules were configured in both directions; PC-initiated HTTP/heartbeat reached laptop WSL; laptop-initiated iperf reached PC WSL. This describes the historical proxy configuration; mirrored mode was subsequently validated bidirectionally.
- Proxy iperf receiver: PC→laptop 488, 451, 507 Mbit/s; laptop→PC 845 Mbit/s once. Cause unknown. Two more reverse runs were planned, not recorded as done.
- Engine pin, model, GPU VRAM/driver compatibility, secure RPC isolation, and custom transfer boundary: NOT VERIFIED. No distributed inference or engine modification has been demonstrated.

## Current next action
PC lead: proceed to llama.cpp and GPU/model feasibility using the mirrored network. Both mirrored directions passed a single 30-second TCP test near 1 Gbit/s. Proxy slowdown investigation closed by user; exact cause and reverse receiver timing discrepancy remain historical limitations. Assess temporary test-rule cleanup and establish RPC isolation before starting RPC.

## Blockers / decisions
- PC lead: choose an exact upstream commit and model after evidence from both hosts.
- Laptop agent: GTX 1650 Ti with 4096 MiB is visible in WSL; verify CUDA toolchain, actual engine execution and node-specific constraints.
- Both: establish actual secure RPC isolation; upstream warns against open-network RPC.
- Lead: identify a pinned RPC operation carrying intermediate runtime model data and demonstrate real integration, not weights or synthetic data alone.

## Session update template
- Date/time and time zone:
- Machine / agent:
- Observed state and relevant addresses:
- Work completed and verification:
- Source commit / branch / dirty state:
- Configuration changes and rollback:
- Evidence paths / result manifest:
- Blockers / uncertainties:
- Next action and owner:

## PC session update - 2026-12-24 23:53 America/New_York
- Read Library HLD version 1 and local LLD, both agent handoffs, workflow guide and original status. Documents copied into this workspace; originals remain at the OneDrive source. HLD remains in Library; no synchronization is implied.
- Workspace was empty and is not a Git repository. No remote, source code, or Git repository created. Original status preserved under docs/reference/STATUS.md.
- Windows host NishanthsPC: Ethernet IPv4 169.254.136.77/16, Realtek PCIe GbE; route to 169.254.0.0/16 is on-link via Ethernet. Wi-Fi active, default IPv4 route via Wi-Fi. WSL virtual adapter Windows address 172.25.16.1/20. These do not establish the current WSL guest address, mode or peer reachability.
- Windows nvidia-smi reports RTX 5070, driver 617.14, 12227 MiB total; this does not establish WSL GPU access or engine compatibility.
- Current process is not elevated. WSL list/status returned Wsl/E_ACCESSDENIED. Get-NetAdapter failed with CIM access error; netsh portproxy and advfirewall contexts were unavailable. Firewall rules, port proxies, running distributions and Docker workloads could not be verified. No .wslconfig was found at the current user profile path; confirm from an ordinary user session because this environment is restricted. Process listing returned no matching Docker/WSL names, but that does not prove no workloads are running.
- Historical proxy results remain unchanged above. No networking, firewall, WSL, Docker, GPU or proxy changes made; no restart or new benchmark. No current tests claim connectivity.
- Blocker: obtain read-only inventory from a normal PC Windows/WSL session with sufficient access, and laptop handoff. Confirm active work before any WSL restart. Do not start RPC until actual isolation and upstream warning are addressed.
- Next: PC lead integrates current PC and laptop inventory; coordinate repeat proxy baseline, then mirrored-mode plan with rollback. Exchange handoffs through the user; no shared remote assumed.

## Follow-up - 2026-12-25 America/New_York
- User ran WSL commands in their own PowerShell: no running distributions; default Ubuntu-24.04, default WSL version 2. This is a point-in-time observation; recheck before any shutdown.
- Agent PowerShell 7.7.0 works as nishanthspc\geniu; WSL list/status return Wsl/E_ACCESSDENIED through both PowerShell and cmd. WSL --version does work: WSL 3.0.5.0, kernel 6.18.58.1-1. The UI tool blocked launching PowerShell by product policy. Cause of the WSL denial is not established.
- Agent session still cannot inspect netsh portproxy context or Get-NetAdapter CIM; no configuration changes made.

## PC session update - 2026-12-25 00:07 America/New_York
- User confirmed the revised local HLD is authoritative. Copied it to docs/hld/Distributed_Inference_Lab_High_Level_Design_Revised.docx; original retained in OneDrive. No automatic Library synchronization assumed.
- Workspace is not a Git repository. No remote or code created. Existing document copies match OneDrive originals by SHA-256.
- Current session is not elevated. WSL 3.0.5.0, kernel 6.18.58.1-1; Ubuntu-24.04 and docker-desktop distributions stopped at inspection. Docker engine API unavailable. This is point-in-time state and must be rechecked before shutdown. No .wslconfig at the user profile path.
- Ethernet up at 1 Gbps, PC IPv4 169.254.136.77/16; Wi-Fi active and carries the default route. RTX 5070 driver 617.14, 12227 MiB total Windows-visible GPU memory. WSL GPU visibility remains unverified.
- Port proxy listens at 169.254.136.77:8765 and targets 172.25.24.172:8765. IP Helper owns listener. Ubuntu was stopped, so listener does not establish guest availability; revalidate target on startup. TCP firewall rule enabled for Public profile, scoped to local 169.254.136.77 and remote 169.254.77.253. Hyper-V firewall enabled, default inbound block. No networking changes made.
- Blockers: laptop inventory and actual isolated RPC security boundary remain unverified. Do not start RPC until isolation and upstream warning are addressed.
- Next: integrate laptop inventory, inspect PC Ubuntu when appropriate, then repeat proxy baseline and validate mirrored networking with recorded rollback.

## PC Ubuntu inventory - 2026-12-25 00:12 America/New_York
- Started Ubuntu-24.04 for requested inventory. It was stopped beforehand; no WSL shutdown or Docker start was performed. Ubuntu is now running.
- Ubuntu 24.04.5 LTS, kernel 6.18.58.1-microsoft-standard-WSL2; eth0 172.25.24.172/20, default route via 172.25.16.1. Route to historical laptop Ethernet address goes through that gateway. Proxy destination currently matches guest address; peer address and connectivity remain unverified.
- WSL nvidia-smi sees RTX 5070, driver 617.14, 12227 MiB total and 10093 MiB free at inspection. GPU execution by llama.cpp is not established.
- iperf3 3.16, Python 3.12.3, GCC 13.3.0, CMake 3.28.3, Git 2.43.0 and ss available; nvcc unavailable in PATH. BTF file readable. WSL memory 15 GiB total, 14 GiB available and 4 GiB swap; root filesystem 951 GiB free at inspection.
- Prepared docs/reference/Proxy_Baseline_Procedure.md. No benchmark run yet; laptop state and coordination required. No configuration changed.

## Repository coordination - 2026-12-25 America/New_York
- User supplied and authorized use of GitHub repository https://github.com/N-Patri0411/Inference-Lab.git, including pushes. Initial remote main was 622da1aa7aa47c160b119f023a7ec1cf52685e78 and contained README.md only.
- Cloned to C:\Users\Geniu\Desktop\MS\High Performance Networks\InferenceLab-repository. Existing InferenceLab folder retained; project documents and status copied into the clone. The clone is the working project folder going forward.
- Agents are triggered separately by the user. Laptop agent should use a separate branch and handoff file in docs/handoffs, provide its commit SHA, and avoid editing root STATUS.md. PC agent reviews and integrates laptop work. Check git status and fetch before integrating; do not overwrite uncommitted work.

## Laptop inventory review - 2026-12-25 America/New_York
- Reviewed laptop handoff from commit 7e9cfb9822be6f40125bbe4336ba774e11b2da2e, integrated in docs/handoffs/LAPTOP_INVENTORY_2026-12-25.md. Laptop Ethernet 169.254.77.253/16 at 1 Gbps, proxy 169.254.77.253:8765 to historical 172.25.126.92:8765; guest was stopped and target not verified. GTX 1650 Ti has 4096 MiB total according to Windows, with 829 MiB used at inspection. WSL GPU execution remains unverified.
- Laptop Ubuntu and Docker distributions were stopped at laptop inventory. Firewall rules were scoped to PC historical Ethernet address; effective Hyper-V behavior not yet established. No laptop test performed.
- At PC recheck around 00:23 EST, Ubuntu and docker-desktop were stopped; PC proxy remains 169.254.136.77:8765 to 172.25.24.172:8765. Recheck both guest addresses and listener state on starting, rather than assuming previous values.
- Next: laptop agent starts Ubuntu for inventory and confirms current IP, iperf3 and proxy reachability. Coordinate one TCP smoke test then the matched proxy series. Root STATUS is maintained by PC integrator.

## Laptop Ubuntu inventory review - 2026-12-25 America/New_York
- Integrated laptop handoff commit b7a288be3f66f81d5d9cdbea079e4db65cd37154. Laptop guest eth0 172.25.126.92 matched its configured proxy target, Ethernet 169.254.77.253, iperf3 3.16, and GTX 1650 Ti visible in WSL at snapshot. Guest port 8765 was free. Laptop Windows proxy listener was not observed despite configured mapping; investigate if the connection fails.
- PC Ubuntu started for preflight at 00:27 EST. eth0 172.25.24.172 matches PC proxy destination, iperf3 3.16, guest port 8765 free. Route to laptop Ethernet goes via WSL gateway. PC Windows proxy listener present at 169.254.136.77:8765. All observations are point-in-time.
- Next: laptop agent rechecks its live address and starts one-shot iperf3 server on guest port 8765, then signals readiness. PC runs a short single-stream test and records output. No test executed yet.

## Proxy smoke test - 2026-12-25 00:31 America/New_York
- User reported laptop server running. PC Ubuntu `iperf3 -c 169.254.77.253 -p 8765 -t 10 --connect-timeout 5000` failed with connection timeout; no throughput result. Two ICMP echo requests from PC Ubuntu to laptop Ethernet succeeded, 1.344-1.584 ms. PC Ethernet 169.254.136.77, guest 172.25.24.172, route via 172.25.16.1. PC proxy remains configured. Ping does not establish TCP reachability or server health.
- Laptop inventory previously reported no Windows listener despite configured port proxy. Ask laptop agent to inspect live server, listener, proxy service and local guest connectivity before changing settings. Cause remains unknown.

## Proxy smoke test retry - 2026-12-25 America/New_York
- User reported laptop IP Helper service restarted to restore the Windows proxy listener, and laptop iperf server restarted. PC ran `wsl -d Ubuntu-24.04 -- iperf3 -c 169.254.77.253 -p 8765 -t 10 --connect-timeout 5000`. Connection succeeded, PC guest source 172.25.24.172. Sender reported 440 MiB at 369 Mbit/s over 10.00 s and one retransmission. Reported receiver summary 438 MiB at 399 Mbit/s over 9.20 s. Different reporting intervals make the two rates unsuitable for direct comparison; investigate with receiver output and repeated runs. This is one smoke test, not a controlled baseline.
- Listener restoration and successful retry are consistent with the listener issue contributing to the earlier timeout, but do not prove its underlying cause. Laptop-side service action reported by user; obtain laptop handoff for exact details.

## Laptop proxy smoke-test confirmation - 2026-12-25 America/New_York
- At 00:35 EST laptop Ethernet was connected at 1 Gbps, 169.254.77.253/16; three Windows pings to PC Ethernet 169.254.136.77 succeeded. Before recovery the laptop port proxy rule existed but no Windows Ethernet listener was present. IP Helper was running; exact cause of the missing listener remains unknown. The agent's non-elevated restart attempt failed without stopping the service. At the user's direction, the user restarted IP Helper in elevated PowerShell. At 00:38 EST the service was running (PID 13588), and a listener on 169.254.77.253:8765 was owned by that process. Proxy mapping remained 169.254.77.253:8765 to 172.25.126.92:8765; laptop Ubuntu eth0 matched 172.25.126.92/20. No firewall or proxy changes were made.
- The initial one-use server was consumed by the requested Windows Test-NetConnection directly to the guest; TCP succeeded but the server exited reporting an absent iperf cookie. A fresh server `iperf3 -s -1 -p 8765` was started for the coordinated PC retry. Laptop receiver output: accepted control connection from 172.25.112.1, data connection from 172.25.112.1:60486 to 172.25.126.92:8765; receiver summary 438 MBytes at 399 Mbits/sec over 0.00-9.20 s. The proxy creates separate TCP legs, so the guest saw the Windows WSL gateway as its peer, not the original PC address.
- This independently confirms the receiver summary reported by the PC. The PC sender reported 440 MBytes at 369 Mbits/sec over 10.00 s and one retransmission; the differing summary intervals preclude a direct rate comparison. The one-use server exited after the test. This is one smoke test; no conclusion about historical asymmetry or its cause follows. Before the next test, coordinate endpoints, timing and commands, and recheck addresses and listeners.

## Laptop-to-PC proxy smoke test - 2026-12-25 00:43 America/New_York
- PC agent reported its iperf3 server ready; laptop Ubuntu ran `iperf3 -c 169.254.136.77 -p 8765 -t 10 --connect-timeout 5000`. Laptop client source was 172.25.126.92; route to the PC Ethernet address went through 172.25.112.1 on eth0. One TCP stream, data direction laptop to PC. Connection succeeded.
- Laptop client output: sender 904 MBytes at 758 Mbit/s over 0.00–10.00 s, 1 retransmission; receiver summary reported to client 900 MBytes at 752 Mbit/s over 0.00–10.04 s. Receiver's independent server output should be confirmed by PC agent. Per-second sender rates ranged from 720 to 790 Mbit/s.
- This is one reverse-direction smoke test. Its result and the earlier PC-to-laptop run are not sufficient to explain directional differences; endpoint and proxy roles changed, and the prior receiver interval differed. Coordinate repeated controlled runs before attributing a cause.

## PC review of reverse proxy smoke test - 2026-12-25 America/New_York
- PC server independently reported 900 MBytes received in 10.04 s at 752 Mbit/s, matching the laptop client's receiver summary. PC server observed peer 172.25.16.1, the Windows WSL gateway on the receiving host; this reflects the proxy leg, not the original laptop endpoint.
- Laptop handoff arrived as direct additions to STATUS.md on main. Integrated those observations; future laptop reports should use separate handoff files/branches so PC remains status integrator and concurrent edits do not conflict.
- Both directions have now passed a single 10-second smoke test. Collect receiver-side output and repeat controlled matched tests before attributing the apparent asymmetry. No changes to proxy/firewall made by PC agent.

## Proxy controlled series warmup - 2026-12-25 00:50 EST
- PC to laptop warmup, one TCP stream, `iperf3 -c 169.254.77.253 -p 8765 -t 30 -J --connect-timeout 5000`, client started 00:50:07 EST, PC guest 172.25.24.172, iperf3 3.16. Exit 0. Sender 1,458,569,216 bytes in 30.001299 s, 388.935 Mbit/s, 5 sender-reported retransmissions. Client-reported receiver 1,455,030,272 bytes in 27.527218 s, 422.863 Mbit/s. Different intervals need investigation against laptop server output; do not directly compare rates. Warmup excluded from measured series.
- PC Ethernet errors/discards were zero before and after. Full client JSON kept locally at results/raw/proxy-2026-12-25/pc-to-laptop-warmup-client.json (ignored by Git). Laptop server output and current preflight handoff pending. PC CPU figures from iperf are process-level measurements, not system-wide CPU.

## Reverse warmup and revised investigation - 2026-12-25 America/New_York
- PC independent receiver: 2.56 GBytes, 732 Mbit/s over 30.05 s. Laptop sender 734 Mbit/s over 30 s, zero reported retransmissions. PC server saw 172.25.16.1 as peer. Server output stored locally at results/raw/proxy-2026-12-25/laptop-to-pc-warmup-server.txt; laptop client output in laptop handoff.
- User asked to prioritize diagnostic progress and inference. Five further uninstrumented repetitions are deferred. Existing results support a recurring directional difference but do not establish a cause. No simultaneous per-core, per-process, paging or thermal telemetry was collected during the warmups; CPU and RAM bottlenecks remain unconfirmed. Existing memory and CPU snapshots are not proof about load during traffic.
- Prepared tools/experiments/capture-windows-counters.ps1 for timestamped host, per-core, memory and paging counter collection during a coordinated diagnostic run. Counter availability and actual output require validation on each host; this is not yet diagnostic evidence. Next compare one run per direction with simultaneous host/guest observations, then prioritize mirrored-network feasibility and llama.cpp source/GPU feasibility.


## Diagnostic redesign - 2026-12-25 America/New_York
- User requested cause-driven, comprehensive observation and timely inference progress. Added docs/reference/Proxy_Asymmetry_Diagnostic_Plan.md with competing hypotheses, discriminating evidence, and two fixed-initiator tests with telemetry. Further repetitions depend on a specific unresolved question.
- PC idle inspection: Ethernet 1 Gbps, zero cumulative errors/discards, Realtek PCIe GbE driver 1168.26.50.2025 dated 2025-07-09, C: about 600 GiB free; WSL root 951 GiB free, 14 GiB available memory and zero swap used at snapshot. Values are idle snapshots, not evidence from transfer. PC advanced adapter properties recorded in session; no settings changed.
- Windows counter script produced per-core CPU and memory values in a two-sample idle preflight; concurrent run and laptop support remain unverified. Linux mpstat, pidstat, vmstat, ss, ethtool, tcpdump available on PC; privileges and laptop availability still need checking. IP Helper process and DPC capture require additional coordination.

## First instrumented proxy test - 2026-12-25 01:13 EST
- PC client `iperf3 -c 169.254.77.253 -p 8765 -t 30 -J --connect-timeout 5000`, started 01:13:48 EST. Sender 1,532,493,824 bytes over 30.001653 s, 408.643 Mbit/s and 7 reported retransmissions. Receiver summary 1,528,823,808 bytes over 28.538829 s, 428.560 Mbit/s; differing intervals persist. Laptop receiver output pending.
- PC guest data socket ss snapshot 01:14:02 EST: busy 13956 ms, rwnd_limited 13232 ms (94.8%), snd_wnd 201216 bytes, cwnd 363 MSS, RTT 2.801 ms, delivery rate 424.3 Mbit/s. This indicates the PC sender was receive-window-limited for much of the observed socket busy time. Its TCP peer is the laptop Windows proxy, so this does not distinguish proxy buffering, receiver consumption, laptop scheduling or other downstream causes. Single snapshot, not whole-run attribution.
- PC Ethernet SentBytes increased by about 1.53 GB from preflight to post-run, consistent with Ethernet usage; errors/discards remained zero. Full local output under ignored results/raw/diagnostic-normal-01. Host and guest collectors were started before traffic and are configured for up to 600 samples; outputs were buffered and unavailable for review immediately afterward. Some Windows performance-counter samples flagged invalid status. Laptop collectors and server output pending. Do not infer CPU, memory, driver or disk cause yet.

## Laptop first diagnostic handoff - 2026-12-25
- Laptop sysstat 12.6.1 installed at user request. Laptop server confirmed 429 Mbit/s over 28.54 s. Laptop Windows collector covered the transfer, with 640 main counter records valid and 62 invalid extra-counter records. Laptop Ubuntu capture began 01:14:05 EST after the 01:13:48 transfer start, so covers only the latter portion. Full raw laptop artifacts remain on laptop; requested per-run summary and overlap analysis. This is a partial diagnostic capture, not a complete instrumented run.

## Diagnostic run 1 telemetry review - 2026-12-25
- Integrated laptop analysis docs/handoffs/LAPTOP_DIAGNOSTIC_RUN1_ANALYSIS_2026-12-25.md. Laptop Windows 31 valid samples during 01:13:48–01:14:18: logical CPUs 6 and 7 averaged 69.22% and 69.77%; none sustained 100%. IP Helper svchost PID 13588 averaged 64.86% and peaked 97.97% of one logical CPU, based on 28 valid matched process samples. vmmemWSL averaged 73.62%; SearchProtocolHost 59.32%, SearchFilterHost 40.77%, AppHelperCap 44.18%. These are process counter units and not additive to host/guest CPU. Driver attribution unproven.
- Laptop available memory 4116–4210 MiB; disk queue mean 0.036, disk transfer latency mean 1.326 ms, peak 4.141 ms. Guest observed no swap activity during partial coverage from 01:14:06. Windows paging input nonzero (mean 35.55/s) includes file-backed reads; no clear evidence of severe memory/disk pressure. Windows Ethernet errors/discards unchanged. Laptop guest first 17 seconds missing.
- PC Windows collector 31 valid transfer-window samples: overall CPU mean 6.16%, peak 19.30%; busiest logical CPU by mean 18.91%, peak 48.61%; available memory 15971–16310 MiB; paging input mean 0.29/s, peak 1.97/s. PC Linux mpstat 28 matching samples average 99.86% guest idle, and vmstat showed no swap movement in inspected interval. These observations do not establish a laptop-side cause or guarantee short peaks were captured. Raw Windows extra samples may include invalid status, filter applied.
- The PC TCP snapshot was receive-window limited 94.8% of observed busy time towards laptop Windows proxy. Combined findings point to flow control/downstream processing as a lead and show activity around laptop proxy and background processes, but do not distinguish causes. Fixed-proxy -R test with full overlapping telemetry is the next discriminating comparison. Avoid assuming receiver TCP window pressure proves a CPU bottleneck.

## Phase 1 direction - 2026-12-25 America/New_York
- User chose to stop the proxy asymmetry investigation for now and proceed with the rest of Phase 1. Open issue: directional throughput difference and potential effect on intermediate inference transfers remain unexplained; revisit if inference measurements show a relevant impact. Existing proxy data and partial diagnostic evidence remain the comparison baseline.
- Mirrored networking is prioritized for validation; it can remove the explicit inbound Windows port-proxy hop but retains Windows and WSL virtualization. Custom TCP integration is possible in either mode if connectivity and security permit. No network mode change or shutdown has yet occurred.
- PC precheck: Ubuntu-24.04 and docker-desktop stopped, .wslconfig absent at profile path as checked. This is a point-in-time snapshot; recheck active WSL and Docker workloads immediately before any restart, explain interruption and preserve exact prior configuration.

## PC mirrored-mode setup - 2026-12-25 America/New_York
- User requested proceeding with Phase 1 and deferring asymmetry root-cause work until relevant to inference. Immediately before change, `wsl -l -v` showed Ubuntu-24.04 and docker-desktop stopped and no Docker/vmmem processes were listed. No .wslconfig existed in the user profile.
- Created %USERPROFILE%\.wslconfig containing [wsl2] and networkingMode=mirrored, ran wsl --shutdown, then started Ubuntu. Ubuntu reports eth0 169.254.136.77/16 and eth1 192.168.1.39/24, consistent with mirrored interfaces. This does not establish peer connectivity, correct firewall behavior, or actual path. Docker distribution remained stopped. Existing firewall and port proxies were not changed; old proxy target is stale for mirrored mode and must not be used to infer path.
- Rollback: after checking active WSL/Docker workloads and their interruption, remove only the newly created .wslconfig if unchanged, run wsl --shutdown, restart Ubuntu, and recheck addresses/proxy targets and connectivity. If config has since been edited, preserve later edits and remove only the recorded networkingMode entry as appropriate. Laptop mirrored-mode configuration, scoped firewall and bidirectional tests remain pending.

## Mirrored connectivity preparation - 2026-12-25 01:36 EST
- Integrated laptop mirrored setup and firewall handoffs through commit b7d18e2. Laptop Ubuntu mirrors Ethernet 169.254.77.253; user applied narrow Windows and Hyper-V TCP 18765 allow rules, scoped to PC 169.254.136.77 and laptop 169.254.77.253. Laptop agent verified rules. No listener or test reported yet.
- PC Ubuntu current route to 169.254.77.253 selects mirrored Ethernet interface eth1 with source 169.254.136.77; Windows Ethernet matches, PC port 18765 has no listener. Interface numbering can change. Ethernet counters before test: sent 9078756496, received 7214477905 bytes, errors zero. Need a one-use listener bound to laptop Ethernet, then exchange harmless bytes and record actual accepted peer, path and exit status. Existing proxy remains configured only on 8765; do not use it for this test.

## Mirrored PC-to-laptop TCP check - 2026-12-25 01:40 EST
- User reported laptop one-use listener ready on 169.254.77.253:18765. PC Ubuntu connected using Python TCP socket: local 169.254.136.77:38681, peer 169.254.77.253:18765; sent `mirrored-test-pc`, received `mirrored-test-ack`. Exit successful. This validates one initiated connection and acknowledgement on non-proxy port 18765; laptop accepted peer and payload evidence pending. Existing 8765 port proxy was not used. Ethernet byte counters increased since preflight, consistent with traffic but not proof for this small exchange due to other traffic. Reverse initiation and firewall rules on PC remain pending.

## Mirrored PC-to-laptop iperf test - 2026-12-25 01:44 EST
- One 30-second, single-stream iperf3 run from PC Ubuntu 169.254.136.77 to laptop 169.254.77.253:18765, separate from existing 8765 proxy. Sender 3,531,735,040 bytes in 30.001327 s, 941.754 Mbit/s, zero sender-reported retransmissions. Client-reported receiver 3,531,735,040 bytes in 30.029471 s, 940.872 Mbit/s. Laptop server output and independently observed peer pending. Raw JSON local at results/raw/mirrored-2026-12-25/pc-to-laptop-client.json.
- PC Ethernet sent bytes rose from 9,078,756,496 at preflight to 12,614,376,249 after test; received and outbound packet errors remained zero. A single run strongly suggests this configuration avoids the earlier observed throughput limitation, but changed network mode and other conditions prevent a definitive root-cause attribution. Reverse initiation and peer/firewall validation still pending.

## Reverse mirrored test preparation - 2026-12-25
- PC Ethernet and Ubuntu mirrored address 169.254.136.77; route to laptop 169.254.77.253 uses mirrored Ethernet. Port 18765 has no PC listener. PC Ethernet profile Public; WSL Hyper-V default inbound Block, host policy merge enabled. Existing project firewall rules cover 8765, not the proposed port 18765.
- Session not elevated. Prepared syntax-checked tools/experiments/configure-pc-mirrored-test-firewall.ps1 with narrowly scoped Windows and Hyper-V inbound rules for TCP 18765 from laptop address. Not executed, no firewall changes made. User must run elevated script and rules must be verified before server/client test. Rollback removes only named test rules; recheck addresses before applying.

## PC mirrored reverse listener - 2026-12-25 01:47 EST
- User applied the prepared temporary firewall rules. Verified active Windows and Hyper-V rules enabled, inbound TCP 18765, Public profile, local 169.254.136.77 and remote 169.254.77.253. No global firewall change.
- PC Ubuntu one-use iperf3 server started, bound to 169.254.136.77:18765 and verified listening. Server output captures to results/raw/mirrored-2026-12-25/laptop-to-pc-server.txt. Await laptop client, no separate TCP probe. Remove only named temporary rules after tests when no longer needed.

## Mirrored bidirectional iperf review - 2026-12-25 01:49 EST
- Laptop handoff and saved output integrated. PC-to-laptop sender 941.754 Mbit/s over 30.00 s, receiver 940.872 Mbit/s over 30.03 s, zero sender retransmissions. Laptop-to-PC sender 938 Mbit/s over 30 s, zero sender retransmissions; independent PC server confirms 1.02 Gbit/s over 27.54 s. The reverse receiver interval is shorter than sender interval, leading to an implausible above-1-Gbit/s rate for the reported physical link; do not interpret it as physical throughput. Cause of timing discrepancy unresolved. Both guest server logs report remote Ethernet addresses rather than the proxy gateway.
- PC listener was one-use and has exited, confirmed no guest listener on 18765. Both hosts retain temporary scoped Windows and Hyper-V firewall rules on 18765; arrange removal when testing is finished. Existing 8765 proxies remain unchanged. One run per direction demonstrates mirrored connectivity and high sender rates, not a statistical comparison or definitive cause of proxy asymmetry. Actual inference performance and RPC security remain unverified.

## Proxy slowdown issue closure - 2026-12-25
- User closed the operational proxy slowdown investigation: mirrored networking is now the selected path and achieved approximately 942 Mbit/s PC-to-laptop and 938 Mbit/s laptop-to-PC in one 30-second sender run each. This supersedes earlier open-issue and revisit instructions for the proxy slowdown.
- Historical qualification: the underlying mechanism in the old proxy configuration was not isolated, and the reverse receiver timing discrepancy is unexplained. These are recorded limitations, not active blockers or an obligation to pursue further investigation. Actual inference network impact remains to be measured as part of normal inference experiments.

## Future parallelism interests
- User wants to investigate tensor parallelism and mixture-of-experts expert parallelism after the initial layer-based distributed inference milestone. Recorded in LLD section 15. These are follow-on investigations, not current acceptance gates.

## llama.cpp feasibility start - 2026-12-25 America/New_York
- PC Ubuntu sees RTX 5070, NVIDIA driver 617.14, 12227 MiB total and 10340 MiB free at inspection. nvcc was not found in PATH; GCC 13.3.0, CMake 3.28.3 and Git 2.43.0 are available. No driver or toolkit was installed.
- Cloned official upstream shallow checkout to /home/nishanth/inference-lab-deps/llama.cpp at 5595b906da7fe0e9b60bdfa70ad657db6ca9e230. This is a provisional investigation snapshot, not a final two-host pin. Build products remain outside the shared repository.
- CPU-only feasibility build succeeded: cmake -S ~/inference-lab-deps/llama.cpp -B ~/inference-lab-deps/llama.cpp/build-cpu -DGGML_CUDA=OFF -DLLAMA_CURL=OFF -DCMAKE_BUILD_TYPE=Release, then cmake --build ~/inference-lab-deps/llama.cpp/build-cpu --target llama-cli -j 4. `llama-cli --version` succeeded and reported commit 5595b90. Build downloaded upstream UI assets marked latest; the resulting build is not fully reproducibly pinned. No model was loaded or inference performed; CUDA and RPC remain unverified. No RPC service was started.
- Next: check laptop CUDA/compiler/device constraints and choose compatible toolkit and model with evidence. Verify GPU execution locally on both nodes. Before any network-accessible RPC, review the selected source's warning and establish actual isolation. The split model need not fit entirely on the laptop; budget its assigned portion plus cache and runtime buffers.

## PC CUDA toolkit preparation - 2026-12-25 America/New_York
- User installed NVIDIA cuda-keyring in Ubuntu and refreshed apt metadata. User ran `sudo apt-get install -s cuda-toolkit-12-8`; simulation reported 93 new packages, one ca-certificates upgrade, no removals, and no Linux NVIDIA display/kernel driver package in the listed transaction. cuda-driver-dev-12-8 is a development package, not by itself a Linux display/kernel driver. CUDA toolkit installation was simulated only and is not yet confirmed installed. Package resolution can change; inspect actual apt plan before confirmation.

## CUDA feasibility and local smoke model - 2026-12-25 America/New_York
- Integrated laptop handoff commit 2f9438f. Laptop installed CUDA compiler/runtime/cuBLAS development dependencies and cuda-nvml-dev-12-8 rather than the full toolkit, using the existing Windows driver. A compiled sm_75 CUDA kernel executed on its GTX 1650 Ti and verified 256 results. CUDA llama.cpp build was still in progress in the handoff; no model run or RPC.
- PC full cuda-toolkit-12-8 and nvcc 12.8.93 installed. RTX 5070 compute capability 12.0. Configured provisional upstream 5595b906da7fe0e9b60bdfa70ad657db6ca9e230 with GGML_CUDA=ON, LLAMA_CURL=OFF, CMAKE_CUDA_COMPILER=/usr/local/cuda-12.8/bin/nvcc, CMAKE_CUDA_ARCHITECTURES=120 (CMake selected 120a) and Release. GPU build started, outcome pending. NCCL missing is a warning; no claim of multi-GPU support. The build downloads unpinned latest UI assets.
- PC compiled and executed a CUDA sm_120 kernel, verified 256 results. Local kernel code is under ignored results/raw/cuda-preflight-pc/. This verifies execution, not inference.
- Downloaded Qwen2.5-0.5B-Instruct Q4_K_M from official Qwen GGUF repo revision 9217f5db79a29953eb74d5343926648285ec7e67, Apache-2.0 model card. Local file /home/nishanth/inference-lab-models/qwen2.5-0.5b-instruct-q4_k_m.gguf, SHA-256 74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db. Intended solely as a small local GPU smoke model, not a restriction on the eventual distributed model size. No model inference or RPC run yet.

## PC local CUDA inference smoke test - 2026-12-25 America/New_York
- PC CUDA `llama-cli` build succeeded from provisional commit 5595b906da7fe0e9b60bdfa70ad657db6ca9e230. `llama-cli --list-devices` reported CUDA0 RTX 5070; built llama-bench separately. CUDA compiler 12.8.93, CMake selected architecture 120a. Build fetched UI assets labelled latest, so artifact is not fully pinned.
- Verified model file SHA-256 against official model-revision LFS metadata (74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db). Ran offline local llama-bench on Qwen2.5-0.5B-Instruct Q4_K_M with `-ngl 99 -p 32 -n 16 -r 1 --offline -v`. Successful exit. Logs report CUDA backend, 25/25 layers offloaded to GPU, CUDA model and KV buffers. This is an execution smoke test, not an output-correctness check or meaningful performance baseline. Saved logs in /home/nishanth/inference-lab-models/pc-gpu-smoke.stdout and .stderr. No RPC server started.
- Laptop handoff has not yet confirmed its completed CUDA llama.cpp build or actual model inference. Distributed baseline also requires chosen model/split, matching version and security isolation assessment, node participation evidence and correctness comparisons. No requirement that the full eventual model fit on laptop.

## Distributed baseline preparation - 2026-12-25
- Reviewed and integrated laptop handoff f3d6f89. Laptop CUDA llama-cli build succeeded at provisional source 5595b906da7fe0e9b60bdfa70ad657db6ca9e230 and lists GTX 1650 Ti. Laptop CUDA kernel test succeeded. The handoff explicitly says no model inference or RPC run; laptop inference remains pending.
- PC configured and built CUDA+RPC llama-cli and llama-bench at the same provisional source revision. Initial CMake configuration failed because autodetected RDMA lacked librdmacm; explicitly set GGML_RPC_RDMA=OFF for initial TCP comparison and configuration/build succeeded. `llama-bench --help` lists RPC, CUDA0 remains visible, and repeated local offline smoke test offloaded 25/25 layers to GPU. No RPC server started. This build does not establish two-node participation or model correctness.
- Added docs/handoffs/LAPTOP_DISTRIBUTED_BASELINE_PREPARATION.md for local model test and RPC server build without starting it. Before RPC use, exact upstream README warns server is fragile and insecure on open/sensitive networks; Wi-Fi-active environment and scoped firewall alone have not established an isolated trust boundary.

## Coordinated next-session plan - 2026-12-25
- Added `docs/plans/Distributed_Inference_Implementation_Plan.md` and updated both agent handoffs. The plan covers verified starting state, local GPU inference, RPC isolation, unmodified distributed baseline, tracing actual intermediate data, custom TCP integration, correctness and measurement, plus later tensor/MoE work.
- TCP is the current comparison transport. PC's optional RPC RDMA build setting is OFF following missing librdmacm at configure; no hardware RDMA capability has been established and this does not remove mirrored networking, CUDA, or GPU functionality. Future RDMA investigation is separate and capability-dependent.
- Next session: laptop local model/GPU execution and matching RPC server build without starting it; PC source/reproducibility and concrete isolation assessment. User triggers agents independently. No RPC until the isolation gate is met.

## User involvement and RPC explanation
- User wants to be hands-on. Both agents must explain before and after each significant stage, including planned actions and rationale, user-run options, observed results, verification and limitations. Updated both handoffs.
- Added `docs/architecture/RPC_TCP_Observability_Guide.md` using the provisional pinned source. Upstream already has RPC commands, message framing and TCP send/receive loops. Exact project-owned transport boundary remains unverified; unmodified distributed RPC baseline precedes integration. No eBPF program or Prometheus setup has been established. Historic mpstat, pidstat, vmstat, ss, iperf3, Windows counters and nvidia-smi were used, with documented gaps.

## PC local generated-output reference - 2026-12-25 America/New_York
- Built upstream `llama-simple` from provisional commit 5595b906da7fe0e9b60bdfa70ad657db6ca9e230 in the existing CUDA+RPC build; no server started. Ran the verified Qwen2.5-0.5B-Instruct Q4_K_M model with `-ngl 99 -n 16` and untemplated prompt `The capital of France is`; upstream example uses greedy sampling. Local process succeeded and reported 25/25 layers offloaded to CUDA0. Raw stdout and stderr at /home/nishanth/inference-lab-models/pc-local-reference.stdout and .stderr. Model continuation included factual errors, illustrating that plausible output alone does not establish model quality or mathematical correctness.
- Added matching laptop local comparison instructions to docs/handoffs/LAPTOP_DISTRIBUTED_BASELINE_PREPARATION.md. Different GPU backends can produce numerical differences. Distributed baseline still blocked by unverified secure RPC isolation; no remote inference started.

## Laptop local GPU reference and RPC isolation review - 2026-12-26
- Integrated laptop handoff 6e28bf7. Laptop `llama-simple` succeeded with the same model revision, SHA-256, prompt and greedy settings as PC; both text outputs match exactly. Both report 25/25 layers offloaded to their GPU. This does not prove identical logits, numerical correctness, or two-node execution. Tiny model output contains factual errors.
- Laptop built matching CUDA+RPC server at source 5595b906da7fe0e9b60bdfa70ad657db6ca9e230, GGML_RPC_RDMA=OFF; server not started. PC matching CUDA+RPC build and local inference already passed.
- Current PC snapshot: Ethernet and Wi-Fi active, Public, Windows and Hyper-V firewalls enabled with inbound default block; mirrored Ubuntu route to laptop uses Ethernet. IPv4 forwarding reported disabled on Ethernet/Wi-Fi; Windows SharedAccess service running, which alone establishes neither enabled nor disabled connection sharing. Existing listener/policy/exposure paths require further inspection. Laptop handoff likewise reports Wi-Fi active and an unrelated existing iperf3 listener on 5201; do not disturb it.
- Added docs/runbooks/RPC_Isolation_Assessment.md. Potential temporary isolated two-host cable setup and its interruption risks are a proposal for user review, not verified isolation. No security/network changes or RPC listener started. Next discuss boundaries with user and laptop, then verify actual conditions before any RPC.

## RPC trust-boundary direction - 2026-12-26
- User requires a durable lab with Wi-Fi active and eventual third-device client access. Offline both-host isolation is not the long-term feasible design. Re-evaluate RPC as a private service plane separated from a future authenticated client-facing frontend.
- Added `docs/architecture/RPC_Network_Segmentation_Proposal.md`. Candidate for review: RPC bound to laptop loopback; a restricted, key-authenticated Ethernet-bound SSH tunnel from PC with narrow firewall policy. No tunnel, credential, firewall or service change made. Loopback and tunnel access can still be available to other local processes or Windows/WSL; strict process isolation and actual trusted boundary remain unverified. Tunnel changes measured transport and baseline must document overhead.
- PC has OpenSSH client; no usable sshd was found in PATH at inspection. This says nothing about laptop server availability. Upstream RPC remains blocked until the selected boundary, upstream advisories, effective policy, positive/negative checks and residual risks are reviewed. Future frontend to third clients requires its own security review, not raw RPC exposure.
# Current decision — direct RPC baseline

Observability preparation: `tools/experiments/capture-inference-metrics.py` captures timestamped GPU, process, CPU, memory, Ethernet and socket samples without modifying inference; a two-sample PC smoke check passed. See `docs/runbooks/Inference_Observability_Baseline.md` for every field and caveat. Pinned upstream RPC includes optional `GGML_RPC_DEBUG` command tracing, but its detailed output, stage correlation, total payload sizes, and overhead remain to be validated. No custom hook, Prometheus pipeline, eBPF program or per-token TTFT measurement is active. Next coordinate laptop collector preflight and an unmodified longer distributed run, then equivalent PC-only, then larger model; use separate diagnostic tracing when required.

Laptop follow-up integrated: RPC worker log recorded connection activity and worker reported laptop CUDA GPU. It was stopped and port 50052 verified closed. Combined with successful generation and PC logs assigning layers and GPU buffers to RPC0, this is strong practical evidence of the first distributed inference smoke run. The laptop log does not independently identify GPU kernels or individual RPC operations, and no per-run GPU utilization trace was captured. Source inspection identifies the RPC graph-compute dispatch and server backend execution path, but does not itself prove which messages occurred in this run. Next collect synchronized run identifiers, GPU and process resource samples, interface/socket counters and prompt/decode timings for a longer unmodified inference workload, alongside a matching PC-only comparison. Then evaluate a larger quantized model with VRAM budgets for both GPUs and runtime buffers. Preserve the unmodified baseline; instrumented custom TCP and activation identification require subsequent source tracing. Firewall rules remain in place.

Distributed RPC smoke run completed on 2026-12-26. PC discovered CUDA0 RTX 5070 and RPC0 at 169.254.77.253:50052. Unmodified llama.cpp revision 5595b906 used the shared Qwen2.5 0.5B Q4_K_M model, `--device CUDA0,RPC0 --split-mode layer --tensor-split 1,1 -ngl 99`. A verbose `llama-completion` run exited 0 and generated Paris in response to the test prompt. Logs assign layers 0–12 to CUDA0 and 13–24 to RPC0, with respective model buffers 129.39 MiB and 244.35 MiB and compute buffers 159.29 MiB and 433.55 MiB. This confirms configured distributed allocation and successful inference; request laptop server logs for corroborating remote execution. Performance from this short smoke is not a controlled benchmark or correctness proof. PC raw output is in `~/inference-lab-results/distributed-smoke/`. Laptop worker must be stopped after collecting its evidence.

Repository handoffs use two persistent branches: PC integrates on `main`, laptop commits on `laptop/handoff`. Laptop should fetch and incorporate current `main` while preserving local work, then push its updates to the same laptop branch. PC integrates those updates into `main`. Do not create a branch per handoff. Eight prior laptop branches were removed from the remote after confirming their commits were already in `main`.

Harmless preflight completed: PC Wi-Fi 192.168.1.39 to laptop Wi-Fi 192.168.1.68:50052 timed out after three seconds at 02:22:08 EST while both laptop listeners were active. PC Ethernet 169.254.136.77:41742 connected to laptop 169.254.77.253:50052 at 02:22:22 and received rpc-preflight-ack. Laptop log confirms the permitted payload and no other accepted peer before exit. A single timeout does not establish which control blocked it or cover all sources. Laptop firewall exceptions remain active. Pinned upstream documentation warns RPC is insecure, and the critical advisory's applicability to this newer source revision remains unverified. The direct test proceeds under the user's explicit trusted-host assumption, not as a claim of authentication or complete isolation. Use non-sensitive test data and stop the worker after the experiment.

The user selected a direct Ethernet RPC baseline with Wi-Fi active, trusting both hosts and their local processes. The laptop RPC listener must bind to its current Ethernet address, with verified Windows and Hyper-V firewall policy scoped to the PC source and RPC port. Check effective rules, routing, address changes and access from Wi-Fi before starting RPC. The upstream RPC security warning remains applicable, and an upstream critical advisory exists whose applicability to the pinned build has not been determined. A firewall provides no RPC authentication or per-process identity. Use a limited account and non-sensitive test data. Stop the worker after the run.

SSH tunneling and other stronger isolation methods are follow-on investigations, including for expansion or changed trust assumptions. A tunnel does not itself fix RPC bugs or prevent crashes. No distributed inference run has been completed under this decision yet. PC route checked to the laptop's previously recorded address via Ethernet, source 169.254.136.77, but laptop address and firewall effectiveness require fresh confirmation.

