"""Summarize the timing-003 worker log without exporting prompts or raw traces."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path


def new_connection():
    return {"commands": Counter(), "gpu_events": Counter(), "in_bytes": Counter(),
            "out_bytes": Counter(), "graph_with_both_copies": Counter(), "closed": False}


def summarize(path):
    sessions = []
    session = None
    pending = None
    last_input = None
    digest = hashlib.sha256()
    malformed = 0
    for raw in path.open("rb"):
        digest.update(raw)
        line = raw.decode(errors="replace")
        if "Accepted client connection" in line:
            session = new_connection()
            sessions.append(session)
            pending = last_input = None
        elif "Client connection closed" in line and session:
            session["closed"] = True
        elif line.startswith("LAB "):
            parts = line.strip().split(maxsplit=6)
            if len(parts) != 7 or not parts[5].isdigit():
                malformed += 1
                continue
            if session is None:
                session = new_connection()
                sessions.append(session)
            _, start, end, _, kind, size, label = parts
            if kind == "server_command":
                session["commands"][label] += 1
            elif kind in ("cuda_submit", "cuda_sync", "server_graph", "server_recompute"):
                session["gpu_events"][kind] += 1
                if kind in ("server_graph", "server_recompute"):
                    pending = last_input
                    last_input = None
            elif kind in ("h2d", "h2d_async") and "l_out-35" in label:
                session["in_bytes"][size] += 1
                last_input = size
            elif kind in ("d2h", "d2h_async") and label == "norm":
                session["out_bytes"][size] += 1
                if pending is not None:
                    session["graph_with_both_copies"][pending + "->" + size] += 1
                    pending = None
    return {"worker_sha256": digest.hexdigest(), "malformed": malformed,
            "connections": len(sessions), "closed": sum(s["closed"] for s in sessions),
            "active_connections": [dict(connection=i, **s) for i, s in enumerate(sessions, 1)
                                   if s["gpu_events"] or s["in_bytes"] or s["out_bytes"]]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    print(json.dumps(summarize(parser.parse_args().log), indent=2))
