"""Chat with a trusted Inference Lab gateway over pinned HTTPS."""
import argparse
import getpass
import hashlib
import json
import os
import ssl
import sys
import time
import uuid
from dataclasses import dataclass, field
from http.client import HTTPSConnection, HTTPException
from pathlib import Path


@dataclass(frozen=True)
class Profile:
    host: str
    port: int
    certificate: bytes
    tls: ssl.SSLContext
    key: str = field(repr=False)


def load_profile(path):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    required = ("host", "certificate", "fingerprint")
    if not isinstance(data, dict) or not all(isinstance(data.get(k), str) and data[k] for k in required):
        raise ValueError("Profile needs a host, certificate and fingerprint.")
    port = data.get("port")
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("Invalid profile port.")
    der = ssl.PEM_cert_to_DER_cert(data["certificate"])
    if hashlib.sha256(der).hexdigest() != data["fingerprint"].lower().replace(":", ""):
        raise ValueError("Certificate fingerprint mismatch. Get a fresh profile.")
    tls = ssl.create_default_context(cadata=data["certificate"])
    key = os.getenv("INFERENCE_LAB_API_KEY") or data.get("api_key") or getpass.getpass("API key: ")
    if not isinstance(key, str) or not key.strip() or not key.isascii() or not key.isprintable():
        raise ValueError("Invalid API key.")
    return Profile(data["host"], port, der, tls, key.strip())


def read_stream(response, started, timings):
    chunks = []
    first = None
    reason = None
    for line in response:
        if not line.startswith(b"data:"):
            continue
        payload = line[5:].strip()
        if payload == b"[DONE]":
            break
        event = json.loads(payload)
        if not isinstance(event, dict) or "error" in event:
            raise ValueError("The model reported a streaming error.")
        choices = event.get("choices")
        if not choices:
            continue
        choice = choices[0]
        reason = choice.get("finish_reason") or reason
        text = choice.get("delta", {}).get("content")
        if text:
            if first is None:
                first = time.monotonic()
            # Preserve normal text formatting while filtering terminal escape sequences.
            text = "".join(c for c in text if c.isprintable() or c in "\n\t")
            print(text, end="", flush=True)
            chunks.append(text)
    else:
        raise ValueError("Stream ended before completion.")
    if first is None:
        raise ValueError("The model returned no text.")
    print()
    if timings:
        print(f"First text {first-started:.3f}s | Complete {time.monotonic()-started:.3f}s",
              file=sys.stderr)
    if reason == "length":
        print("Output limit reached. Use /clear or shorten the question.", file=sys.stderr)
    return "".join(chunks)


def request(profile, messages, timings=False):
    body = json.dumps({"messages": messages, "stream": True}, ensure_ascii=False).encode()
    if len(body) > 262144 or sum(len(m["content"]) for m in messages) > 65536:
        raise ValueError("Chat too large. Use /clear or shorten the question.")
    request_id = str(uuid.uuid4())
    if timings:
        print(f"Request {request_id}", file=sys.stderr)
    started = time.monotonic()
    conn = HTTPSConnection(profile.host, profile.port, context=profile.tls, timeout=900)
    try:
        conn.connect()
        if conn.sock.getpeercert(binary_form=True) != profile.certificate:
            raise ValueError("Unexpected gateway certificate.")
        conn.request("POST", "/v1/chat/completions", body, {
            "Content-Type": "application/json",
            "Authorization": "Bearer " + profile.key,
            "X-Request-ID": request_id,
        })
        response = conn.getresponse()
        if response.status != 200:
            hints = {
                400: "Check the prompt or use /clear to shorten the conversation.",
                401: "Get an updated session profile.",
                403: "Check the gateway network and client permissions.",
                413: "Shorten the conversation or file.",
                429: "Gateway busy. Try again shortly.",
                503: "Check gateway readiness and worker connectivity.",
            }
            raise ValueError(f"HTTP {response.status} ({request_id}). "
                             + hints.get(response.status, "Check the gateway logs."))
        return read_stream(response, started, timings)
    finally:
        conn.close()


def chat(profile, timings):
    history = []
    print("Inference Lab | /help for commands")
    while True:
        try:
            question = input("\nYou > ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not question:
            continue
        command = question.lower()
        if command in ("/exit", "/quit", "/bye"):
            break
        if command == "/clear":
            history.clear()
            print("Conversation cleared.")
            continue
        if command == "/help":
            print("/clear resets history | /timings toggles request IDs and times | /exit quits")
            continue
        if command == "/timings":
            timings = not timings
            print("Timings on" if timings else "Timings off")
            continue
        turn = {"role": "user", "content": question}
        print("Assistant > ", end="", flush=True)
        try:
            answer = request(profile, history + [turn], timings)
        except KeyboardInterrupt:
            print("\nInterrupted. Partial turn discarded.")
            continue
        except (OSError, HTTPException, ValueError) as exc:
            print(f"\n{exc}", file=sys.stderr)
            continue
        history.extend([turn, {"role": "assistant", "content": answer}])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", type=Path, required=True, help="Private gateway JSON file")
    parser.add_argument("--prompt-file", type=Path, help="Send one UTF-8 file and exit")
    parser.add_argument("--timings", action="store_true", help="Show request ID and latency on stderr")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    try:
        profile = load_profile(args.profile)
        if args.prompt_file:
            question = args.prompt_file.read_text(encoding="utf-8-sig")
            if not question.strip():
                parser.error("The prompt file is empty.")
            request(profile, [{"role": "user", "content": question}], args.timings)
        else:
            chat(profile, args.timings)
    except (OSError, HTTPException, ValueError) as exc:
        parser.exit(1, f"Client error: {exc}\n")
    except (EOFError, KeyboardInterrupt):
        parser.exit(130, "Interrupted.\n")


if __name__ == "__main__":
    main()
