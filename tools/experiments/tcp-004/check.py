"""Verify the full byte stream and TCP_INFO on a short-lived loopback socket."""
from pathlib import Path
import os
import socket
import struct
import subprocess
import tempfile

tools = Path(__file__).resolve().parent
lib = Path.home() / "inference-lab-deps/llama-tcp-004"
base = lib.parent / "llama-timing-003/build/bin"
with tempfile.TemporaryDirectory() as temp, socket.socket() as listener:
    executable = Path(temp) / "check"
    subprocess.run(["c++", "-std=c++17", "-I", str(lib), str(tools / "check.cpp"),
                    str(lib / "libggml-rpc.so.1"), f"-Wl,-rpath-link,{base}", "-o", str(executable)], check=True)
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    listener.settimeout(5)
    with subprocess.Popen([executable, str(listener.getsockname()[1])],
                          env={**os.environ, "LD_LIBRARY_PATH": f"{lib}:{base}", "LAB_TCP_INFO": "1"},
                          stderr=subprocess.PIPE, text=True) as client:
        with listener.accept()[0] as peer:
            peer.settimeout(5)
            expected = b"".join(struct.pack("=BQ", command, len(data)) + data for command, data in
                                [(1, b"A"*305 + b"B"*20480), (2, b"A"*12), (3, b"")])
            stream = bytearray()
            while len(stream) < len(expected):
                received = peer.recv(4096)
                if not received:
                    raise RuntimeError("Unexpected EOF")
                stream.extend(received)
            if stream != expected:
                raise RuntimeError("Incorrect request bytes")
            peer.sendall(b"\x2a")
            _, trace = client.communicate(timeout=5)
            if client.returncode or [line.split()[2] for line in trace.splitlines() if line.startswith("TCP ")] != ["before", "after"]:
                raise RuntimeError(trace)
            print(f"Verified {len(stream)} bytes, three requests, EINTR, partial writes and TCP_INFO")
            print(trace)
