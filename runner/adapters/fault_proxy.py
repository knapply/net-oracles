"""Plants a fault around any adapter process (the canaries and the mutation run).

    python -m runner.adapters.fault_proxy --fault JSON [--env JSON] -- CMD...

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

The randomized lane's plants (runner.randomized) change the per-seed answer blocks of a fetch (each
block its length, then [the reported quality,] a label per node), knowing the graph from the load
request; `objective`, `resolution` and `weighted` say how a changed partition's quality is reported
(honestly, so that only the planted layer can see the fault):

    RQ     the reported quality of every answer off by 1e-6
    RDIS   in every answer a node moved into a group it has no edge to (a disconnected group); for an
           entry whose properties name neither connected nor dominant, a group cut in two whose merge
           back gains (not merge-optimal) instead
    RCONST every seed answered with the first seed's answer (a degenerate distribution)
    RTURN  the answers of the first half of the seeds given again for the second half (each right, half as many draws)
    RUNIF  every answer's labels drawn uniformly among its groups (a generator seeded by the block)
    RWORST every seed answered with the worst of 20 answers (its own and those of the next 19 seeds): each a
           partition the method gives, so only the law of the quality shows the worse search
    RCUT   in the first `count` answers that allow it a group cut in two parts that gain by merging, no other property broken
    RNOND  the answers of the seeds rotated by an offset the operating system draws (each answer
           correct, the run not reproducible)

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
from runner import cells, config, references  # noqa: E402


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


RANDOMIZED = ("RQ", "RDIS", "RCONST", "RTURN", "RUNIF", "RNOND", "RWORST", "RCUT")
WORST_OF = 20
_GRAPH = {}


def _answer(block, n):
    """(quality or None, labels) of one answer block."""
    return (block[0], block[1:]) if len(block) == n + 1 else (None, block)


def _honest(fault, labels, q):
    if q is None:
        return []
    from runner import layers
    g = _GRAPH.get("simple")
    if g is None:
        g = _GRAPH["simple"] = layers.SimpleGraph.from_objects_graph(_GRAPH["graph"], bool(fault.get("weighted")))
    exact = layers.objective(fault.get("objective", "modularity"), g, labels, fault.get("resolution", 1.0))
    return [float("nan") if exact is None else float(exact)]


def _split(fault, lab, adj):
    """The labels with one group cut in two (the first half of its nodes in breadth-first order
    within it, the rest), the first cut, largest group first, whose merge back gains: an answer
    that is not merge-optimal, for an entry whose properties hold no connected or dominant row."""
    from runner import layers
    if "simple" not in _GRAPH:
        _GRAPH["simple"] = layers.SimpleGraph.from_objects_graph(_GRAPH["graph"], bool(fault.get("weighted")))
    g, name, gamma = _GRAPH["simple"], fault.get("objective", "modularity"), fault.get("resolution", 1.0)
    base = layers.objective(name, g, lab, gamma)
    if base is None:
        return lab
    groups = layers.groups_of(lab)
    fresh = max(lab) + 1.0
    for c in sorted(groups, key=lambda c: (-len(groups[c]), c)):
        members = set(groups[c])
        if len(members) < 2:
            continue
        order, seen = [], set()
        for s0 in sorted(members):
            if s0 in seen:
                continue
            seen.add(s0)
            queue = [s0]
            while queue:
                v = queue.pop(0)
                order.append(v)
                for u in sorted(adj[v]):
                    if u in members and u not in seen:
                        seen.add(u)
                        queue.append(u)
        cut = list(lab)
        for v in order[:len(order) // 2]:
            cut[v] = fresh
        q = layers.objective(name, g, cut, gamma)
        if q is not None and base - q > 1e-6:
            return cut
    return lab


def _cut(fault, lab, adj):
    """The labels with one group cut in two so that of the entry's properties only merge_optimal fails; the group and
    the length of the cut are the first that do it; None without one."""
    from runner import layers
    if "simple" not in _GRAPH:
        _GRAPH["simple"] = layers.SimpleGraph.from_objects_graph(_GRAPH["graph"], bool(fault.get("weighted")))
    groups, fresh = layers.groups_of(lab), max(lab) + 1.0
    spec = {k: fault[k] for k in ("objective", "resolution", "weighted", "properties") if k in fault}
    spec["slack"] = 1e-10
    for c in sorted(groups, key=lambda c: (-len(groups[c]), c)):
        members = set(groups[c])
        for start in sorted(members):
            order, queue = [], [start]
            while queue:
                v = queue.pop(0)
                if v not in order:
                    order.append(v)
                    queue += [u for u in sorted(adj[v]) if u in members and u not in order]
            for k in range(2, len(order) - 1):
                part = set(order[:k])
                cut = [fresh if v in part else x for v, x in enumerate(lab)]
                if [name for name, ok, _d in layers.property_checks(_GRAPH["simple"], cut, spec) if not ok] == ["merge_optimal"]:
                    return cut
    return None


def _worst(bs, n):
    """Each block replaced by the one of lowest reported quality among itself and the WORST_OF - 1 after it."""
    q = [_answer(list(b), n)[0] for b in bs]
    if None in q:
        return bs
    return [list(bs[min(((i + j) % len(bs) for j in range(WORST_OF)), key=lambda k: q[k])]) for i in range(len(bs))]


def perturb_blocks(fault, vals):
    import os as _os
    import random as _random
    from runner import layers
    f = fault["fault"]
    try:
        bs = layers.blocks(vals)
    except layers.LayerError:
        return vals
    n = _GRAPH["graph"].n if "graph" in _GRAPH else None
    if f == "RCONST":
        bs = [list(bs[0]) for _ in bs] if bs else bs
    elif f == "RTURN":
        bs = [list(bs[i % max(1, len(bs) // 2)]) for i in range(len(bs))]
    elif f == "RWORST" and n is not None:
        bs = _worst(bs, n)
    elif f == "RNOND" and len(bs) > 1:
        k = 1 + int.from_bytes(_os.urandom(8), "little") % (len(bs) - 1)
        bs = bs[k:] + bs[:k]
    elif n is not None:
        g = _GRAPH["graph"]
        adj = g.simple_adj()
        out, left = [], int(fault.get("count", 0))
        for i, b in enumerate(bs):
            q, lab = _answer(list(b), n)
            if f == "RQ" and q is not None:
                out.append([q + 1e-6] + lab)
                continue
            if f == "RUNIF":
                k = len(set(lab))
                rng = _random.Random(1000003 * i + 17)
                lab = [float(rng.randrange(k)) for _ in lab]
            elif f == "RCUT":
                cut = _cut(fault, lab, adj) if left else None
                lab, left = (lab, left) if cut is None else (cut, left - 1)
            elif f == "RDIS" and not set(fault.get("properties") or ["connected"]) & {"connected", "dominant"}:
                lab = _split(fault, lab, adj)
            elif f == "RDIS":
                moved = False
                for v in range(n):
                    for c in sorted(set(lab)):
                        if c != lab[v] and not any(lab[u] == c for u in adj[v]):
                            lab = list(lab)
                            lab[v] = c
                            moved = True
                            break
                    if moved:
                        break
            out.append(_honest(fault, lab, q) + list(lab))
        bs = out
    return layers.encode_blocks(bs)


def transform(fault, req, line):
    try:
        resp = json.loads(line)
    except ValueError:
        return line                                  # garbage stays garbage
    if not isinstance(resp, dict) or resp.get("ok") is not True:
        return line
    op = req.get("op") if isinstance(req, dict) else None
    if op == "call":
        _GRAPH["mode"] = (req.get("settings") or {}).get("mode")
    if op == "load" and isinstance(req.get("directed"), bool):
        _GRAPH["directed"] = req["directed"]
    if op == "load" and fault["fault"] in RANDOMIZED and req.get("path"):
        from runner import objects
        _GRAPH["graph"] = objects.Graph.from_csv(req["path"], req["n"], req.get("directed", False),
                                                 req.get("weighted", False))
        _GRAPH.pop("simple", None)
        return line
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
    elif op == "fetch" and fault["fault"] in ("P1", "P3", "SET", "MUT", "MUT1", "EXTRA", "PERM") + RANDOMIZED:
        # planted on the form the judge compares: other labels for the same groups would be no fault
        fn = perturb_blocks if fault["fault"] in RANDOMIZED else (
            lambda f, vals: perturb(f, references.received(vals, _GRAPH.get("mode"), _GRAPH.get("directed"))))
        if isinstance(resp.get("values"), list):
            # null is NA (no value, runner/cells.py): planted on as the NaN it is, sent back as null
            resp["values"] = [cells.to_json(v) for v in fn(fault, [float(cells.from_json(v)) for v in resp["values"]])]
            resp["len"] = len(resp["values"])
        elif resp.get("file"):
            with open(resp["file"], "rb") as fh:
                raw = fh.read()
            vals = fn(fault, list(struct.unpack(f"<{len(raw) // 8}d", raw)))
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
    ap.add_argument("--env", default="{}", help="variables for CMD alone, as a JSON object")
    args = ap.parse_args(argv[:i])
    fault = json.loads(args.fault)
    child = subprocess.Popen(argv[i + 1:], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             env=config.with_variables(json.loads(args.env)))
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
