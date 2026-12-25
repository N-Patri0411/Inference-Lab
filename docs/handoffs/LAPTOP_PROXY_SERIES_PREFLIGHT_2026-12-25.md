# Laptop proxy-series preflight — 2026-12-25

Snapshot 00:47–00:48 EST (UTC-05:00). Based on `origin/main` 80510537d1c0ff72362abb2a398741c23ad3d8d9. The working tree was clean before fast-forward. This is a preflight and warmup-server setup, not a measured run.

## Network and server

- Laptop Ethernet up, 1 Gbps, IPv4 `169.254.77.253/16` preferred. Ubuntu-24.04 eth0 `172.25.126.92/20`; default route via `172.25.112.1`.
- Windows TCP proxy `169.254.77.253:8765` to `172.25.126.92:8765`; target matches current eth0. Windows listener on `169.254.77.253:8765` owned by PID 13588, the running IP Helper service.
- Ubuntu TCP 8765 had no listening socket before server start. iperf3 version 3.16 (cJSON 1.7.15); kernel 6.18.58.1-microsoft-standard-WSL2.
- Warmup label `warmup-pc-to-laptop`: launched `iperf3 -s -1 -p 8765` with line-buffering and `tee`, observed `Server listening on 8765 (test #1)`. Server output is being captured in guest `/tmp/inference-lab-warmup-pc-to-laptop-server-20261225-0048.log`; copy it to durable storage after the run, before any WSL shutdown. A generic TCP probe may consume the one-use server, so none was run.
- Ubuntu and docker-desktop were stopped before preflight; inspecting Ubuntu started it. No services were restarted, and no proxy or firewall settings were changed.

## Before-series host counters and load

At 00:47:30 EST Windows Ethernet statistics: received bytes 496,203,775; sent bytes 992,983,538; received discards 0; received errors 0; outbound discards 0; outbound errors 0. Counters are cumulative snapshots; repeat after the series and check for resets. Windows reported 16,110,760 KiB visible memory and 5,734,968 KiB free. Three one-second total CPU samples: 32.03%, 25.92%, 24.84%. Windows process CPU ranking was cumulative CPU time, not instantaneous utilization: explorer, audiodg, ChatGPT, Discord and Notion appeared among the top entries. These values do not identify current per-process bottlenecks.

Ubuntu at 00:47:57 EST had just started: load averages 0.08, 0.02, 0.01; memory 7.4 GiB total, 6.8 GiB available; swap 2.0 GiB with 0 B used. Short-lived startup tasks included systemd, udev, unattended-upgrades and snapd. Linux `ps` CPU percentages reflect process-lifetime averages and are especially unstable immediately after boot. Startup work and active Windows applications may affect results; collect contemporaneous CPU/load readings during the series. Windows samples were taken before Ubuntu startup and are not a simultaneous idle baseline. No per-core, thermal or power telemetry was captured here. Counter zeroes do not exclude other forms of loss.

## Commands and coordination

Preflight commands: `git status --short --branch`, `git fetch origin main`, `git pull --ff-only origin main`, `wsl --list --verbose`, `Get-Date`, `Get-NetAdapter`, `Get-NetIPAddress`, `netsh interface portproxy show all`, `Get-NetTCPConnection -State Listen -LocalPort 8765`, `Get-CimInstance Win32_Service`, `Get-NetAdapterStatistics -Name Ethernet`, `Get-CimInstance Win32_OperatingSystem`, `Get-Counter '\Processor(_Total)\% Processor Time' -SampleInterval 1 -MaxSamples 3`, `Get-Process`, and inside Ubuntu `date -Is`, `ip -4 -br addr`, `ip -4 route`, `ss -ltn 'sport = :8765'`, `iperf3 --version`, `uptime`, `free -h`, and `ps -eo pcpu,pmem,comm --sort=-pcpu`.

PC agent: when ready for the explicitly coordinated first warmup, use the confirmed laptop Ethernet endpoint `169.254.77.253:8765`, one TCP stream for 30 seconds, and retain full client output with a unique run label. Capture laptop server output after the run. Do not interpret the warmup as one of the five measured runs. Subsequent runs require explicit coordination, alternating directions, one test at a time. Record after-series adapter counters and load, noting unavailable observations.

## First warmup receiver result and reverse readiness

The one-use server completed successfully; its output, including the initial listening banner and every interval, is preserved in `observations/warmup-pc-to-laptop-server-20261225.txt`. The guest `/tmp` log was missing when checked at 00:58 EST after the WSL instance stopped; the saved text was reconstructed from the captured process-session output, with trailing whitespace omitted. Exact test-start timestamp was not emitted by iperf; server was listening at approximately 00:48 EST and output was collected at 00:58 EST. Receiver summary was 1.36 GBytes at 423 Mbit/s over 27.53 s. Compare with the PC client output and timings; do not infer why the receiver interval differs from the requested 30 s. This is warmup, not a measured run.

At 00:58:13 EST Ubuntu eth0 was 172.25.126.92/20; route to PC 169.254.136.77 went via 172.25.112.1; iperf3 3.16 available. Laptop is ready as client for the reverse warmup once the PC agent explicitly confirms its one-use server, address and port. No client or network probe was run during readiness checks. Ubuntu was started by the readiness check after stopping; recheck background load before measured runs.

## Reverse warmup — laptop client

At 2026-12-25 01:00:22 EST (UTC-05:00), after PC server readiness confirmation, Ubuntu iperf3 3.16 ran `iperf3 -c 169.254.136.77 -p 8765 -t 30 --connect-timeout 5000`. Client source `172.25.126.92:33222`; route via `172.25.112.1`. Sender: 2.56 GBytes, 734 Mbit/s over 30.00 s, zero retransmissions; receiver summary reported to client: 2.56 GBytes, 732 Mbit/s over 30.05 s. Full client output reconstructed from the process session with trailing whitespace omitted: `observations/warmup-laptop-to-pc-client-20261225.txt`. PC agent should save the independent server output. This is a warmup, excluded from measured runs. No measured run was started.
