#!/usr/bin/env python3
"""Temporary harmless two-address firewall check; never start an RPC worker."""
import argparse
import datetime
import selectors
import socket
import sys
import time

parser = argparse.ArgumentParser()
parser.add_argument('--ethernet', required=True)
parser.add_argument('--wifi', required=True)
parser.add_argument('--allowed-peer', required=True)
parser.add_argument('--port', type=int, default=50052)
parser.add_argument('--timeout', type=float, default=180.0)
args = parser.parse_args()

def log(*values):
    print(datetime.datetime.now().astimezone().isoformat(timespec='seconds'), *values, flush=True)

sel = selectors.DefaultSelector()
listeners = []
try:
    for label, addr in [('ETHERNET', args.ethernet), ('WIFI', args.wifi)]:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((addr, args.port))
        sock.listen(1)
        sock.setblocking(False)
        listeners.append(sock)
        sel.register(sock, selectors.EVENT_READ, label)
        log('READY', label, repr(sock.getsockname()))
    deadline = time.monotonic() + args.timeout
    while time.monotonic() < deadline:
        events = sel.select(max(0, deadline - time.monotonic()))
        for key, _ in events:
            conn, peer = key.fileobj.accept()
            with conn:
                conn.settimeout(5)
                local = conn.getsockname()
                log('ACCEPT', key.data, 'local', repr(local), 'peer', repr(peer))
                if key.data != 'ETHERNET' or peer[0] != args.allowed_peer:
                    log('UNEXPECTED_ACCEPT: stopping; no application data read')
                    sys.exit(2)
                data = conn.recv(64)
                log('RECEIVED', repr(data))
                if data != b'rpc-preflight-ethernet':
                    log('UNEXPECTED_PAYLOAD: stopping')
                    sys.exit(3)
                conn.sendall(b'rpc-preflight-ack')
                log('ACK_SENT; STOPPING')
                sys.exit(0)
    log('TIMEOUT: no permitted Ethernet connection')
    sys.exit(4)
finally:
    for sock in listeners:
        sock.close()
    sel.close()
