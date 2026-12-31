# Distributed Inference Lab

Review the proposed [cluster architecture](docs/expansion/Design.md), [feature specification](docs/expansion/Features.md) and [sprint backlog](docs/expansion/Sprints.md).

Run Qwen2.5-14B across two CUDA GPUs on separate WSL 2 hosts and chat from a third computer over HTTPS. This research implementation targets a trusted home network, one active inference slot and a fixed GPU pair. It requires no agent accounts.

**Start here** · [Server setup and pinned build](server/README.md) · [Chat client](client/README.md) · [Research and designs](docs/README.md) · [Logging](Logging/README.md)

## Reproduce a session

1. Follow the server guide on both hosts. Verify mirrored networking, model checksums, free VRAM and effective firewall scope. Keep unauthenticated llama.cpp RPC isolated on the direct cable. Copy the example configuration once per machine and adapt the addresses.
2. Set the same fresh `LAB_RUN_ID` on both hosts. Run the role checks. Start the laptop worker first, then the PC gateway. Each supervisor launches its own native process. See [exact commands](server/README.md#configure-and-check).
3. Privately transfer the generated profile to an authorized client on the allowed LAN. Verify its fingerprint independently. Run `python client/chat.py --profile PATH --timings` with Python 3.10+. The standard library handles interactive prompts, TLS and streaming without installing a GPU runtime or Python packages on clients.
4. Confirm the first answer, ask a follow-up, then check request IDs and both hosts’ run logs. Stop the gateway before the worker with Ctrl+C. Confirm both ports closed.

The original distributed run succeeded. The refactored supervisors still need a two-host acceptance run. A session profile is a shared credential. Keep it private. The gateway has no public deployment or per-user access management.

## Contribute

Run these from the checkout root in Ubuntu with OpenSSL installed. No model is required.

```bash
python3 -m unittest discover -s client -v
python3 -m unittest discover -s server -v
python3 -m unittest discover -s tests -v
```

Keep experimental patches in [tools/experiments](tools/experiments). Report the revision, configuration without secrets, hardware, expected behavior and sanitized evidence. Exclude models, profiles, private keys and raw traces. See [operational status](STATUS.md) for known limits.
