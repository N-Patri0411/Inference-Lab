# Inference Lab CLI

Run [chat.py](chat.py) with Python 3.10 or newer on a client connected to the approved home LAN. Python’s standard library provides HTTPS, certificate validation, terminal input, JSON and streaming. The client requires no pip packages, model files or GPU. All inference runs on the two compute hosts.

## Connect

Ask the operator to send the current gateway profile privately. Store the profile outside the checkout. Verify its certificate fingerprint with the operator through a trusted channel before first use. Anyone who has the profile with its API key can make requests while the gateway accepts that key.

From the repository root in Windows PowerShell, use the path where you saved the profile.

```powershell
python client/chat.py --profile "$env:USERPROFILE\Downloads\profile.json" --timings
```

On Linux, macOS or Ubuntu under WSL, run the following with the appropriate profile path.

```bash
python3 client/chat.py --profile "$HOME/profile.json" --timings
```

Use Ubuntu on the PC itself. During the original lab, Windows on the PC timed out reaching its own mirrored WSL Wi-Fi endpoint. Independent Windows clients reached the same address successfully.

A profile contains `host`, integer `port`, `certificate` (PEM), `fingerprint` (SHA-256 of the DER certificate in hexadecimal), and optionally `api_key`. The client checks the TLS chain and host, then compares the received certificate with the profile before sending the bearer key. Key selection uses `INFERENCE_LAB_API_KEY` first, then the profile, then a hidden prompt. Get a fresh profile when the certificate expires or the server rotates keys.

## Ask a question

Type a question and press Enter. Answers stream to stdout. Each completed turn stays in this process’s memory and travels with the next request. All turns, chat formatting and the next answer share the model context. The server operator controls server-side logs and retention.

- `/clear` resets history for this client.
- `/timings` toggles request IDs, time to first text and completion time. Use the ID to locate the request in gateway logs. Both durations include connection setup.
- `/exit` leaves the chat. Ctrl+C during a reply discards the partial turn locally.

For a single long prompt, save a UTF-8 text file and run the following. Timing output goes to stderr. Normal requests send one authenticated POST without the historical anonymous probe.

```bash
python3 client/chat.py --profile "$HOME/profile.json" --prompt-file question.txt --timings
```

The gateway permits 65,536 characters and 262,144 encoded bytes in a request. The model also enforces its own token budget. Shorten the input or clear history on HTTP 400 or 413. For HTTP 401 check the active session key and any environment override. For a connection timeout confirm gateway readiness, the Wi-Fi subnet and the profile address.

## Offline tests

```bash
python3 -m unittest discover -s client -v
```

These tests cover streaming, incomplete responses, authentication failure, certificate pinning, history, reset and file input using mock responses.

## Historical snapshots

[ask/](ask/) contains the six original desktop client variants for reference. The connection settings use a documentation address and redacted certificate values. All embedded keys were replaced with placeholders. Use the CLI above for live requests.
