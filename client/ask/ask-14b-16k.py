# Historical snapshot. Connection settings and credentials redacted.

client_settings = ("192.0.2.1", 18443, "REDACTED", "REDACTED")
"""Send the public test question to the approved PC endpoint using a pinned certificate."""
API_KEY = "REDACTED"
import argparse

import hashlib
from http.client import HTTPSConnection
import ipaddress
import json
from pathlib import Path
import ssl
import sys
import time

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--local-test", action="store_true")
parser.add_argument("address", type=ipaddress.IPv4Address)
parser.add_argument("port", type=int)
parser.add_argument("certificate", type=Path)
parser.add_argument("fingerprint", help="Expected SHA-256 of the PC certificate in DER form")
settings = globals().get("client_settings")
if settings:
    address, port, certificate, fingerprint = settings
    args = parser.parse_args([address, str(port), "embedded", fingerprint])
else:
    args = parser.parse_args()
    certificate = args.certificate.read_text()
if args.local_test and str(args.address) != "127.0.0.1":
    parser.error("Use 127.0.0.1 for a local test")
if not args.local_test and (not args.address.is_private or args.address.is_link_local or args.address.is_loopback):
    parser.error("Use the approved private LAN address")
if args.port not in range(1024, 65536) or args.port == 50052:
    parser.error("Use the approved inference API port")
context = ssl.create_default_context(cadata=certificate)
question = "What does TCP do? Answer briefly."
if settings and sys.argv[1:2] == ["--prompt-file"]:
    if len(sys.argv) != 3:
        raise SystemExit("Usage: python ask-windows.py --prompt-file question.txt")
    question = Path(sys.argv[2]).read_text(encoding="utf-8-sig")
body = json.dumps({"messages": [{"role": "user", "content": question}],
                   "temperature": 0, "stream": True})


def connect():
    conn = HTTPSConnection(str(args.address), args.port, context=context, timeout=900)
    conn.connect()
    if conn.sock.getpeercert(binary_form=True) != expected:
        conn.close()
        raise RuntimeError("Unexpected certificate")
    return conn


expected = ssl.PEM_cert_to_DER_cert(certificate)
if hashlib.sha256(expected).hexdigest() != args.fingerprint.lower().replace(":", ""):
    raise SystemExit("Certificate fingerprint mismatch")
conn = connect()
conn.request("POST", "/v1/chat/completions", body, {"Content-Type": "application/json"})
status = conn.getresponse().status
conn.close()
if status not in (401, 403):
    raise SystemExit(f"Anonymous request returned {status}. Stop the test.")
print(f"Anonymous HTTPS request returned {status}.")
if settings and sys.argv[1:] == ["--probe"]:
    raise SystemExit(0)
key = API_KEY
if len(key) != 64 or any(c not in "0123456789abcdef" for c in key):
    raise SystemExit("Expected 64 hexadecimal characters. Paste only the key.")
start = time.monotonic_ns()
conn = connect()
connected = time.monotonic_ns()
conn.request("POST", "/v1/chat/completions", body,
             {"Content-Type": "application/json", "Authorization": "Bearer " + key})
response = conn.getresponse()
if response.status == 401:
    raise SystemExit("The gateway rejected the supplied key. Check the current session key.")
if response.status != 200:
    raise SystemExit(f"HTTP {response.status}")
first = None
answer = []
for line in response:
    if not line.startswith(b"data: "):
        continue
    if line.strip() == b"data: [DONE]":
        break
    choices = json.loads(line[6:]).get("choices")
    if choices and (text := choices[0]["delta"].get("content")):
        if first is None:
            first = time.monotonic_ns()
        answer.append(text)
else:
    raise SystemExit("Incomplete stream")
end = time.monotonic_ns()
conn.close()
if first is None:
    raise SystemExit("No text received")
print(json.dumps({"anonymous_status": status, "authenticated_status": response.status,
                  "connection_ms": (connected-start)/1e6, "first_text_ms": (first-start)/1e6,
                  "complete_ms": (end-start)/1e6, "answer": "".join(answer)}))
