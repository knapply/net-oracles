"""The replay candidate: answers every manifest entry on every small-tier fixture from the committed
reference values themselves (a mock candidate that proves the runner and the judge with no real tool).

Served by runner.adapters.host (`--file runner/adapters/replay.py`). Options (host --options JSON):

    refs     the reference directory (an extracted pack or harness/)
    picks    a JSON file {"<fixture>/<entry>": pick}; a pick is {"src": oracle, "var": golden file stem,
             "lines": [..] or null} (the golden file the answer is read from) or {"nan": true}
             (no golden anywhere: the reference declares the cell undefined, the answer is NaN).
             Written by runner.replay from the plan, one golden per cell.
    fault    optional, a fault applied to the golden's lines BEFORE the comparison mode makes them
             canonical (what a real tool's raw output would look like), on the cell `target` only:
               PERM_RAW    node order permuted: lines i and j swapped (and every list written
                           another way that its mode leaves free: in `sets` reversed, in `edges`
                           the other end first, in `cycles` begun at its second node and, with
                           `directed` false, walked the other way round): a different answer
                           under `values`, `partition`, `ge`, `le`; the same answer under
                           `sorted`, `sets`, `edges` and `cycles`
               TURN_RAW    line i in another order (`how`: runner.replay.turned), chosen by
                           the driver so that it is another answer: an arc reversed, a weight
                           where a node stands, a cycle through its nodes in another order
               RELABEL_EQ  partition labels renamed by a bijection (the same partition)
               RELABEL_BAD two groups of a partition merged (another partition)
             `i`, `j` name the lines (PERM_RAW); `a`, `b` the labels merged (RELABEL_BAD).

The load proof is computed from the fixture file the runner hands over (node and edge counts, the
degree digest and the weighted edge digest), as a tool would report the graph it holds. Values go
back in the canonical form of settings.mode (runner.references.mode_values), as the protocol asks
of every candidate; a vector longer than the host's inline limit travels in the side file.
"""
import csv
import json
import math
import os

from runner import graphio, known, references

NAME = "replay"
BUILD = "replay-1"

_opt = {}
_picks = {}


class Unsupported(Exception):
    pass


def configure(options):
    _opt.update(options or {})
    with open(_opt["picks"]) as f:
        _picks.update(json.load(f))


def hello():
    return {"tool": NAME, "version": "1", "build": BUILD}


class Fixture:
    def __init__(self, graph):
        self.n = int(graph["n"])
        self.directed = bool(graph.get("directed"))
        self.weighted = bool(graph.get("weighted"))
        self.edges = []
        with open(graph["path"], newline="") as f:
            rows = csv.reader(f)
            next(rows)
            for r in rows:
                if r:
                    self.edges.append((int(r[0]), int(r[1])) + ((float(r[2]),) if self.weighted else ()))
        self.id = named(graph)


def named(graph):
    """The fixture whose file, size and kind the graph has, or None: a call does not name it."""
    base = os.path.join(_opt["refs"], "fixtures")
    with open(graph["path"], "rb") as f:
        text = f.read()
    for name in sorted(os.listdir(base)):
        edges = os.path.join(base, name, "edges.csv")
        if not os.path.exists(edges) or os.path.getsize(edges) != len(text):
            continue
        with open(edges, "rb") as f:
            same = f.read() == text
        with open(os.path.join(base, name, "meta.json")) as f:
            meta = json.load(f)
        if same and meta.get("type") == graph.get("type") and all(meta[k] == graph[k] for k in ("n", "directed", "weighted")):
            return name
    return None


def prepare(graph):
    if graph.get("format") != "edges_csv":
        raise Unsupported("the replay answers reference-pack fixtures only")
    return Fixture(graph)


def load_report(h):
    return {"loaded_n": h.n, "loaded_m": len(h.edges),
            "degree_digest": known.degree_digest(h.n, [e[:2] for e in h.edges]),
            "edge_digest": graphio.edge_digest(h.edges, h.directed, h.weighted)}


def _key(v):
    return ("nan", 0) if v != v else ("v", v)


def raw_fault(fault, lines, mode):
    """The fault applied to a golden's raw lines (module doc)."""
    kind = fault["kind"]
    lines = list(lines)
    if kind == "PERM_RAW":
        i, j = int(fault["i"]), int(fault["j"])
        lines[i], lines[j] = lines[j], lines[i]
        if mode == "sets":
            lines = [tuple(reversed(x)) if isinstance(x, tuple) else x for x in reversed(lines)]
        elif mode == "edges":           # the other end first, the weight where it was
            lines = [x[1:2] + x[:1] + x[2:] if isinstance(x, tuple) else x for x in reversed(lines)]
        elif mode == "cycles":          # begun at another node, and walked the other way round where that is the same cycle
            lines = [x[1:] + x[:1] if isinstance(x, tuple) else x for x in reversed(lines)]
            if not fault.get("directed", True):
                lines = [x[::-1] if isinstance(x, tuple) else x for x in lines]
        return lines
    if kind == "TURN_RAW":
        from runner import replay
        return replay.turned(lines, int(fault["i"]), fault["how"])
    if kind == "RELABEL_EQ":
        labels = sorted({_key(v) for v in lines if v == v})
        new = {k: 1000.0 + 3.0 * (len(labels) - r) for r, k in enumerate(labels)}
        return [v if v != v else new[_key(v)] for v in lines]
    if kind == "RELABEL_BAD":
        a, b = float(fault["a"]), float(fault["b"])
        return [a if v == b else v for v in lines]
    raise ValueError(f"unknown raw fault {kind!r}")


def measure(entry, settings, h):
    fx, mode = h.id, settings.get("mode", "values")
    pick = _picks.get(f"{fx}/{entry}")
    if pick is None:
        raise Unsupported(f"no reference value to replay for {fx}/{entry}")
    if pick.get("nan"):
        return [math.nan]
    raw = references.parse_golden(references.golden_path(_opt["refs"], pick["src"], fx, pick["var"]))
    if raw is None:
        raise Unsupported(f"golden {pick['src']}/{fx}/{pick['var']} is missing")
    lines = references.lines_of(raw, pick["lines"]) if pick.get("lines") is not None else raw
    fault = _opt.get("fault")
    if fault and fault.get("target") == f"{fx}/{entry}":
        lines = raw_fault(fault, lines, mode)
    return references.mode_values(lines, mode)


def values(entry, native, h):
    return native
