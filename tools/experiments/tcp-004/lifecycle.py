"""Exercise the grouped sender against a bounded, private test peer.

The peer owns the length limit and deadline. Neither is an RPC server guarantee.
"""
import json
import os
from pathlib import Path
import socket
import struct
import subprocess
import tempfile
import time

TOOLS = Path(__file__).resolve().parent
LIB = Path.home() / "inference-lab-deps/llama-tcp-004"
BASE = LIB.parent / "llama-timing-003/build/bin"
HEADER = struct.Struct("=BQ")
FRAMES = [(1, b"A" * 305 + b"B" * 20480), (2, b"A" * 12), (3, b"")]


def read_exact(peer, count, deadline):
    data = bytearray()
    while len(data) < count:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("Frame deadline")
        peer.settimeout(remaining)
        chunk = peer.recv(min(97, count - len(data)))
        if not chunk:
            raise EOFError("Truncated frame")
        data.extend(chunk)
    return bytes(data)


def read_frame(peer, deadline):
    cmd, length = HEADER.unpack(read_exact(peer, HEADER.size, deadline))
    if length > 65536:
        raise ValueError("Test peer size limit")
    return cmd, read_exact(peer, length, deadline)


def check_invalid(data, error, close):
    sender, peer = socket.socketpair()
    with sender, peer:
        sender.sendall(data)
        if close:
            sender.shutdown(socket.SHUT_WR)
        try:
            read_frame(peer, time.monotonic() + 0.2)
        except error:
            return
        raise RuntimeError("Invalid stream accepted")


def check_sender(executable, disconnect):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        listener.settimeout(5)
        env = {**os.environ, "LD_LIBRARY_PATH": f"{LIB}:{BASE}", "LAB_TCP_INFO": "1"}
        with subprocess.Popen([executable, str(listener.getsockname()[1])], env=env,
                              stderr=subprocess.PIPE, text=True) as client:
            try:
                with listener.accept()[0] as peer:
                    start = time.monotonic_ns()
                    deadline = time.monotonic() + 5
                    for expected in FRAMES:
                        if read_frame(peer, deadline) != expected:
                            raise RuntimeError("Frame mismatch")
                    elapsed = time.monotonic_ns() - start
                    if not disconnect:
                        peer.sendall(b"\x2a")
                _, trace = client.communicate(timeout=5)
                if client.returncode != (6 if disconnect else 0):
                    raise RuntimeError(f"Unexpected sender status {client.returncode}: {trace}")
                if not disconnect:
                    payload = sum(len(body) for _, body in FRAMES)
                    print(json.dumps({"payload_bytes": payload, "frame_bytes": payload + 3 * HEADER.size,
                                      "elapsed_ns": elapsed, "payload_Mbit_s": payload * 8000 / elapsed}))
            finally:
                if client.poll() is None:
                    client.kill()


if __name__ == "__main__":
    check_invalid(b"\x01", EOFError, True)
    check_invalid(HEADER.pack(1, 8) + b"123", EOFError, True)
    check_invalid(HEADER.pack(1, 2**64 - 1), ValueError, False)
    check_invalid(HEADER.pack(1, 8) + b"123", TimeoutError, False)
    with tempfile.TemporaryDirectory() as temp:
        executable = Path(temp) / "check"
        subprocess.run(["c++", "-std=c++17", "-I", str(LIB), str(TOOLS / "check.cpp"),
                        str(LIB / "libggml-rpc.so.1"), f"-Wl,-rpath-link,{BASE}", "-o", str(executable)],
                       check=True)
        check_sender(executable, False)
        check_sender(executable, True)
    print("Passed fragmented reads, forced EINTR and short writes, truncated header and body, "
          "oversized length, peer deadline and disconnect before acknowledgement.")
