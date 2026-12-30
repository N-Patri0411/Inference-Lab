"""Compare the fixed fixture. Numerical comparisons stop after the first divergent token."""
from array import array
import hashlib
import json
import math
from pathlib import Path
import sys

root = Path(sys.argv[1])
names = ("local", "separate", "grouped")
def read_run(name):
    path = root / name
    prompt = (path / "prompt.ids").read_text().splitlines()
    tokens = (path / "tokens.ids").read_text().splitlines()
    if len(prompt) != 17 or len(tokens) != 32:
        raise ValueError(f"Unexpected fixture length for {name}")
    data = {}
    for key, elements in (("activation", 48 * 5120), ("logits", 32 * 152064)):
        values = array("f")
        with (path / (key + ".f32")).open("rb") as source:
            values.fromfile(source, elements)
            if source.read(1) or not all(map(math.isfinite, values)):
                raise ValueError(f"Invalid {key} for {name}")
        data[key] = values
    digest = hashlib.sha256((path / "activation.f32").read_bytes()).hexdigest()
    return prompt, tokens, data, digest

runs = {name: read_run(name) for name in names}
def compare(left, right):
    prompt, tokens, data, _ = runs[left]
    other_prompt, other_tokens, other_data, _ = runs[right]
    if prompt != other_prompt:
        raise ValueError("Input tokens differ")
    first = next((i for i, pair in enumerate(zip(tokens, other_tokens)) if pair[0] != pair[1]), None)
    steps = 32 if first is None else first + 1
    result = {"first_token_difference_zero_based": first, "shared_input_steps": steps}
    for key, count in (("activation", (16 + steps) * 5120), ("logits", steps * 152064)):
        a, b = data[key][:count], other_data[key][:count]
        diffs = [abs(x-y) for x,y in zip(a,b)]
        result[key] = {"values": count, "exact_bytes": a.tobytes() == b.tobytes(),
                       "max_abs": max(diffs), "mean_abs": math.fsum(diffs)/count,
                       "outside_tolerance": sum(d > 1e-4 + 1e-4*abs(x) for x,d in zip(a,diffs))}
    return result

print(json.dumps({"activation_sha256": {k: v[3] for k,v in runs.items()},
                  "comparisons": {a+" vs "+b: compare(a,b) for a,b in
                                  (("local","separate"),("local","grouped"),("separate","grouped"))}}, indent=2))
