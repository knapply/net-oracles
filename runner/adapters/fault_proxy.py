"""Plants a fault around any adapter process (the canaries and the mutation run).

    python -m runner.adapters.fault_proxy --fault JSON -- CMD...

Starts CMD, passes every request line to it unchanged and every response line
back, perturbing what the adapter answers. Faults ({"fault": ...}):

    P1   the first value of a fetch scaled by 1 + 1e-8
    P3   the last value of a fetch dropped
    P5   a load report with one node missing
    P5M  a load report with one edge missing (node count and degree digest kept)
    P5D  a load report whose degree digest differs (node and edge counts kept)
    P5E  a load report whose edge digest differs (counts and degree digest kept)
    EXTRA  float(value) appended to the vector (default 0)
    PERM   the values at `i` and `j` swapped (the order the protocol carries, after the adapter
           made the vector canonical)
    REFUSE the call answered `unsupported`: a refusal where a value is due
    SET  float(value) (a string, so infinities travel) written at `index`
    MUT  every finite value v written as v * 1.5 + 7 and NaN as 1 (the
         mutation run: what a judge lets through under it is what it cannot see)
    MUT1 one value per vector changed as MUT does: the first finite or NaN value at or
         after index (k mod length), k counting the fetches of the process, so a
         judge that looks at only some indices of a vector is seen too

The proxy works at the protocol level, so it wraps a candidate whatever it is
built from. The candidate's stderr is inherited (the executor's log).
"""
import argparse
import json
import math
import struct
import subprocess
import sys
from pathlib import Path

if str(Path(__file__).resolve().parents[2]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from runner import cells  # noqa: E402


_FETCHES = [0]


def _mut(v):
    return 1.0 if v != v else (v if math.isinf(v) else v * 1.5 + 7)


def perturb(fault, vals):
    f = fault["fault"]
    if f == "EXTRA":                                 # an empty vector gets its extra value too
        return vals + [float(fault.get("value", 0.0))]
    if not vals:
        return vals
    if f == "MUT1":
        k = _FETCHES[0]
        _FETCHES[0] += 1
        n = len(vals)
        for step in range(n):
            i = (k + step) % n
            if not math.isinf(vals[i]):
                vals[i] = _mut(vals[i])
                break
        return vals
    if f == "P1":
        vals[0] *= 1 + 1e-8
    elif f == "P3":
        vals = vals[:-1]
    elif f == "SET":
        vals[int(fault["index"])] = float(fault["value"])
    elif f == "PERM":
        i, j = int(fault["i"]), int(fault["j"])
        vals[i], vals[j] = vals[j], vals[i]
    elif f == "MUT":
        vals = [_mut(v) for v in vals]
    return vals


def transform(fault, req, line):
    try:
        resp = json.loads(line)
    except ValueError:
        return line                                  # garbage stays garbage
    if not isinstance(resp, dict) or resp.get("ok") is not True:
        return line
    op = req.get("op") if isinstance(req, dict) else None
    if op == "load" and fault["fault"] == "P5" and isinstance(resp.get("loaded_n"), int):
        resp["loaded_n"] -= 1
    elif op == "load" and fault["fault"] == "P5M" and isinstance(resp.get("loaded_m"), int):
        resp["loaded_m"] -= 1
    elif op == "load" and fault["fault"] == "P5D" and isinstance(resp.get("degree_digest"), str):
        d = resp["degree_digest"]
        resp["degree_digest"] = ("1" if d[:1] == "0" else "0") + d[1:]
    elif op == "load" and fault["fault"] == "P5E" and isinstance(resp.get("edge_digest"), str):
        d = resp["edge_digest"]
        resp["edge_digest"] = ("1" if d[:1] == "0" else "0") + d[1:]
    elif op == "call" and fault["fault"] == "REFUSE":
        resp = {"ok": False, "unsupported": "planted refusal"}
    elif op == "fetch" and fault["fault"] in ("P1", "P3", "SET", "MUT", "MUT1", "EXTRA", "PERM"):
        if isinstance(resp.get("values"), list):
            # null is NA (no value, runner/cells.py): planted on as the NaN it is, sent back as null
            resp["values"] = [cells.to_json(v) for v in perturb(fault, [float(cells.from_json(v)) for v in resp["values"]])]
            resp["len"] = len(resp["values"])
        elif resp.get("file"):
            with open(resp["file"], "rb") as fh:
                raw = fh.read()
            vals = perturb(fault, list(struct.unpack(f"<{len(raw) // 8}d", raw)))
            with open(resp["file"], "wb") as fh:
                fh.write(struct.pack(f"<{len(vals)}d", *vals))
            resp["len"] = len(vals)
    else:
        return line
    return (json.dumps(resp) + "\n").encode()


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if "--" not in argv:
        sys.exit("usage: fault_proxy --fault JSON -- CMD...")
    i = argv.index("--")
    ap = argparse.ArgumentParser()
    ap.add_argument("--fault", required=True)
    args = ap.parse_args(argv[:i])
    fault = json.loads(args.fault)
    child = subprocess.Popen(argv[i + 1:], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    out = sys.stdout.buffer
    for line in sys.stdin.buffer:
        try:
            req = json.loads(line)
        except ValueError:
            req = None
        try:
            child.stdin.write(line)
            child.stdin.flush()
        except BrokenPipeError:
            break
        resp = child.stdout.readline()
        if not resp:
            break
        out.write(transform(fault, req, resp))
        out.flush()
    try:
        child.stdin.close()
    except BrokenPipeError:
        pass
    rc = child.wait()
    return rc if rc >= 0 else 128 - rc


if __name__ == "__main__":
    sys.exit(main())
