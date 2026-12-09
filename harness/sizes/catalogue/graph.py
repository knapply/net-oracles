"""The network a reader produces, and its canonical form (what `fixture_sha256` hashes).

A reader turns the verified bytes of a network's source files into a `Graph`:

- `ids`: node ids as published (strings, NFC-normalised), in a fixed order: the source's own
  node list when it has one, else first appearance in the edge rows. Node index i is ids[i].
- `edges`: (source index, target index) in source order; repeats and self-loops are kept,
  nothing is sorted or deduplicated (unsorted and duplicate input is itself a test case).
- `weights`: one value per edge row (the fixture's weight), or None; `weight_name` names it.
- `edge_columns`: further per-edge values kept in the canonical files (layer, time, other
  weights), as {name: [value per edge]}; `layer` is the layer name of each edge in a
  multiplex network, `time` its time stamp in a temporal one.
- `node_columns`: per-node attributes, {name: [value per node]} (strings, numbers or None).
- `types`: for a two-mode network the mode (0 or 1) of each node, else None; `hyperedge_mode`
  is the mode whose nodes are hyperedges (votes, papers) when the two-mode network is a
  hypergraph's incidence graph.

Canonical files (UTF-8, NFC, LF, no BOM; tab separated; values never contain a tab or a line
break, which `check` refuses):

    nodes.tsv   index, id, then node columns in sorted name order
    edges.tsv   source id, target id, weight (when weighted), then edge columns in sorted name
                order
    header      {"directed", "weight", "edge_columns", "node_columns", "two_mode",
                 "hyperedge_mode"} as canonical JSON (sorted keys, no spaces)

fixture_sha256 = sha256 of b"canonical graph 1\\n" + header + b"\\n" + nodes.tsv +
edges.tsv. Tags and counts are derived from these files and are not hashed, so a new tag
definition never changes a network's content address.

Numbers are written as Python writes them: int as is, float by repr (shortest round trip), so
a value reads back exactly; None is the empty string.
"""
from __future__ import annotations

import hashlib
import json
import math
import unicodedata
from dataclasses import dataclass, field

CANONICAL_VERSION = 1


@dataclass
class Graph:
    ids: list[str]
    edges: list[tuple[int, int]]
    directed: bool
    weights: list[float | int] | None = None
    weight_name: str | None = None
    edge_columns: dict[str, list] = field(default_factory=dict)
    node_columns: dict[str, list] = field(default_factory=dict)
    types: list[int] | None = None
    hyperedge_mode: int | None = None

    @property
    def n(self) -> int:
        return len(self.ids)

    @property
    def m(self) -> int:
        return len(self.edges)

    def check(self) -> None:
        """Raises ValueError when the graph is not well formed."""
        n = self.n
        if len(set(self.ids)) != n:
            raise ValueError("node ids are not unique")
        for i in self.ids:
            if not isinstance(i, str) or _bad(i):
                raise ValueError(f"node id {i!r}: not a string without tabs and line breaks")
            if unicodedata.normalize("NFC", i) != i:
                raise ValueError(f"node id {i!r} is not NFC")
        for a, b in self.edges:
            if not (0 <= a < n and 0 <= b < n):
                raise ValueError(f"edge ({a}, {b}) outside 0..{n - 1}")
        if self.weights is not None:
            if len(self.weights) != self.m or not self.weight_name:
                raise ValueError("weights: one per edge row, and a weight_name")
            for w in self.weights:
                if isinstance(w, bool) or not isinstance(w, (int, float)) or not math.isfinite(w):
                    raise ValueError(f"weight {w!r} is not a finite number")
        for name, col in self.edge_columns.items():
            if len(col) != self.m:
                raise ValueError(f"edge column {name}: {len(col)} values for {self.m} edges")
        for name, col in self.node_columns.items():
            if len(col) != n:
                raise ValueError(f"node column {name}: {len(col)} values for {n} nodes")
        if self.types is not None:
            if len(self.types) != n or set(self.types) - {0, 1}:
                raise ValueError("types: 0 or 1 per node")
            for a, b in self.edges:
                if self.types[a] == self.types[b]:
                    raise ValueError("two-mode edge between nodes of one mode")
        for col in list(self.edge_columns.values()) + list(self.node_columns.values()):
            for v in col:
                if isinstance(v, str) and _bad(v):
                    raise ValueError(f"value {v!r} holds a tab or a line break")


def _bad(s: str) -> bool:
    return "\t" in s or "\n" in s or "\r" in s


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def fmt(v) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return repr(v)
    return str(v)


def header(g: Graph) -> dict:
    return {"directed": g.directed, "weight": g.weight_name if g.weights is not None else None,
            "edge_columns": sorted(g.edge_columns), "node_columns": sorted(g.node_columns),
            "two_mode": g.types is not None, "hyperedge_mode": g.hyperedge_mode}


def canonical(g: Graph) -> tuple[bytes, bytes, bytes]:
    """(header JSON, nodes.tsv, edges.tsv) of the graph."""
    g.check()
    ncols = sorted(g.node_columns)
    ecols = sorted(g.edge_columns)
    nodes = ["\t".join(["index", "id"] + (["type"] if g.types is not None else []) + ncols)]
    for i, x in enumerate(g.ids):
        row = [str(i), x] + ([str(g.types[i])] if g.types is not None else [])
        nodes.append("\t".join(row + [fmt(g.node_columns[c][i]) for c in ncols]))
    wcol = [g.weight_name] if g.weights is not None else []
    edges = ["\t".join(["source", "target"] + wcol + ecols)]
    for k, (a, b) in enumerate(g.edges):
        row = [g.ids[a], g.ids[b]] + ([fmt(g.weights[k])] if g.weights is not None else [])
        edges.append("\t".join(row + [fmt(g.edge_columns[c][k]) for c in ecols]))
    hdr = json.dumps(header(g), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return (hdr.encode(), ("\n".join(nodes) + "\n").encode(), ("\n".join(edges) + "\n").encode())


def fixture_sha256(g: Graph) -> str:
    hdr, nodes, edges = canonical(g)
    h = hashlib.sha256(f"canonical graph {CANONICAL_VERSION}\n".encode())
    h.update(hdr + b"\n")
    h.update(nodes)
    h.update(edges)
    return h.hexdigest()
