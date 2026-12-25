# Proxy baseline test procedure

Record current addresses, WSL mode, proxy targets, firewall scope, iperf3 versions and host load on both machines before starting. Confirm the target is the direct Ethernet address and that both WSL proxy destinations match their current guest addresses. Recheck routing and listener ownership. Exchange handoffs through an agreed shared location or the user.

Preserve historical receiver rates separately: PC to laptop 488, 451, 507 Mbit/s; laptop to PC 845 Mbit/s once. Record the original settings if known. New runs with different settings cannot be treated as exact repeats.

Coordinate one test at a time. Select the receiving WSL node and start `iperf3 -s -1 -p 8765` there, provided the port is available. On the other WSL node run `iperf3 -c <receiver-windows-ethernet-ip> -p 8765 -t 30 -J` and capture complete JSON. Restart the one-shot server for each run. Verify the proxy mapping and observed server peer address, and capture the receiver output as well as sender output. Never assume an open Windows proxy listener establishes guest reachability.

For a fresh controlled series, use one stream, one warmup and five measured runs each direction, alternating directions where practical. Record initiating host, direction, server placement, timestamps and time zone, exact commands, tool versions, network mode, endpoints, CPU and memory load, adapter counters, retransmissions and errors. Save raw per-host outputs with unique run IDs. A fixed-initiator `-R` series is a separate condition with explicit role labels. Monitor both hosts and stop if unexpected exposure or traffic appears.

Interpret results as whole-path measurements. Proxy mode has separate TCP legs and changing direction also changes sender, receiver and inbound proxy host. No one run identifies the cause of an asymmetry. Compare matched configurations and report variability and missing observations.
