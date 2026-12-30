# Historical snapshot. Connection settings and credentials redacted.

client_settings = ("192.0.2.1", 18443, "REDACTED", "REDACTED")
API_KEY = "REDACTED"
"""Interactive client for the Inference Lab HTTPS gateway."""
import hashlib
from http.client import HTTPSConnection, HTTPException
import json
import ssl
import sys


def stream(messages, settings, key):
    host, port, certificate, fingerprint = settings
    expected = ssl.PEM_cert_to_DER_cert(certificate)
    if hashlib.sha256(expected).hexdigest() != fingerprint:
        raise ValueError("Certificate fingerprint mismatch")
    tls = ssl.create_default_context(cadata=certificate)
    connection = HTTPSConnection(host, port, context=tls, timeout=900)
    try:
        connection.connect()
        if connection.sock.getpeercert(binary_form=True) != expected:
            raise ValueError("Unexpected gateway certificate")
        body = json.dumps({"messages": messages, "stream": True}).encode()
        connection.request("POST", "/v1/chat/completions", body,
                           {"Content-Type": "application/json", "Authorization": "Bearer " + key})
        response = connection.getresponse()
        if response.status == 400:
            raise ValueError("Question or history too long. Use /clear or shorten the question.")
        if response.status in (401, 403):
            raise ValueError("Access denied. Check the session key and Wi-Fi network.")
        if response.status != 200:
            raise ValueError(f"Gateway returned HTTP {response.status}")
        chunks = []
        reason = None
        for line in response:
            if not line.startswith(b"data: "):
                continue
            if line.strip() == b"data: [DONE]":
                break
            choices = json.loads(line[6:]).get("choices")
            if choices:
                choice = choices[0]
                reason = choice.get("finish_reason") or reason
                text = choice.get("delta", {}).get("content")
                if text:
                    print(text, end="", flush=True)
                    chunks.append(text)
        else:
            raise ValueError("Connection closed before the response finished.")
        if not chunks:
            raise ValueError("The model returned no text.")
        return "".join(chunks), reason
    finally:
        connection.close()


def chat(settings, key):
    history = []
    print("Qwen2.5 14B | Inference Lab | /clear to reset, /exit to leave")
    while True:
        try:
            question = input("\nYou > ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not question:
            continue
        if question.lower() in ("/exit", "/quit", "/bye"):
            break
        if question.lower() == "/clear":
            history.clear()
            print("Conversation cleared.")
            continue
        if question.lower() == "/help":
            print("Type a question and press Enter. /clear resets this chat. /exit quits.")
            continue
        turn = {"role": "user", "content": question}
        print("Assistant > ", end="", flush=True)
        try:
            answer, reason = stream(history + [turn], settings, key)
        except KeyboardInterrupt:
            print("\nInterrupted. The partial turn was discarded.")
            continue
        except (OSError, HTTPException, ValueError, KeyError, TypeError) as error:
            print(f"\n{error}")
            continue
        print()
        if reason == "length":
            print("Context limit reached. Use /clear to start a fresh conversation.")
        history.extend([turn, {"role": "assistant", "content": answer}])


if __name__ == "__main__":
    if "client_settings" not in globals() or "API_KEY" not in globals():
        raise SystemExit("Use the session-specific chat client generated on the PC.")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    chat(client_settings, API_KEY)
