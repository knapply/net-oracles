#!/usr/bin/env python3
"""Generate the mid-size and large fixtures of the corpus.

The main fixtures (fixtures/) are small enough for the exact
definition oracles. This tier adds networks that only the fast reference
tools can follow:

  mid    about 1,000 to 10,000 nodes
  large  about 100,000 to 1,000,000 edges

A fixture is written to fixtures-sized/<name>/ in the format of
the main fixtures (edges.csv, meta.json, tags computed by
common.structure_tags) plus `"size": "mid" | "large"` in meta.json and the
tag `size_mid` / `size_large`. The directory is not committed. Two kinds of
fixture:

  seeded generators   built here with the standard library's random.Random
                      (G(n, m), Holme-Kim power-law, microcanonical
                      stochastic block models, several components,
                      two-mode; directed, weighted and loop / multi-edge
                      variants), so the output depends only on the seeds
                      recorded in meta.json;
  real networks       fetched by sizes/fetch.py from the sources
                      listed in sources.yaml, whose licence the script
                      checks and whose file hash is pinned in sources.lock.

    python3 sizes/gen.py [--tier mid|large|all] [--only NAME ...] [--out DIR]
    python3 sizes/gen.py --list

`ensure()` (used by run_sized.py and reproduce.py) builds what is
missing and keeps what is there when meta.json carries the same generator
version and spec.
"""

from __future__ import annotations

import csv
import hashlib
import json
import random
import shutil
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
HARNESS = HERE.parent
sys.path.insert(0, str(HARNESS))
from common import structure_tags  # noqa: E402

OUT = HARNESS / "fixtures-sized"
GENERATOR_VERSION = 2


@dataclass
class Spec:
    name: str
    tier: str            # mid | large
    family: str          # gnm | plc | sbm | islands | twomode | dense
    directed: bool = False
    seed: int = 0
    weights: str | None = None     # None | "integer" (1..10) | "real" (0.1..3)
    messy: tuple[float, float] | None = None   # (loop fraction, duplicate fraction)
    params: dict = field(default_factory=dict)

    def describe(self) -> str:
        bits = [f"{self.family} {self.params}", "directed" if self.directed else "undirected",
                f"seed {self.seed}"]
        if self.weights:
            bits.append(f"{self.weights} weights")
        if self.messy:
            bits.append(f"loops {self.messy[0]}, repeated edges {self.messy[1]}")
        return ", ".join(bits)


# The seeded fixtures. Names carry the tier; edit with care: the seeds are
# part of the fixture's identity (a changed spec regenerates it).
SPECS = [
    # ---- mid: 1,000 to 10,000 nodes --------------------------------------
    Spec("mid_gnm_und_2000", "mid", "gnm", False, 101, params={"n": 2000, "m": 10000}),
    Spec("mid_gnm_dir_3000", "mid", "gnm", True, 102, params={"n": 3000, "m": 15000}),
    Spec("mid_plc_und_5000", "mid", "plc", False, 103,
         params={"n": 5000, "k": 3, "p": 0.3}),
    Spec("mid_plc_dir_4000", "mid", "plc", True, 104,
         params={"n": 4000, "k": 3, "p": 0.3, "recip": 0.25}),
    Spec("mid_sbm_und_4000", "mid", "sbm", False, 105,
         params={"sizes": [500] * 8, "p_in": 0.02, "p_out": 0.0015}),
    Spec("mid_sbm_dir_3000", "mid", "sbm", True, 106,
         params={"sizes": [500] * 6, "p_in": 0.012, "p_out": 0.0008}),
    Spec("mid_gnm_und_int_2500", "mid", "gnm", False, 107, weights="integer",
         params={"n": 2500, "m": 12000}),
    Spec("mid_gnm_dir_real_2500", "mid", "gnm", True, 108, weights="real",
         params={"n": 2500, "m": 12000}),
    Spec("mid_plc_und_real_3000", "mid", "plc", False, 109, weights="real",
         params={"n": 3000, "k": 3, "p": 0.3}),
    Spec("mid_messy_und_2000", "mid", "gnm", False, 110, messy=(0.01, 0.05),
         params={"n": 2000, "m": 9000}),
    Spec("mid_messy_dir_int_2000", "mid", "gnm", True, 111, weights="integer",
         messy=(0.01, 0.05), params={"n": 2000, "m": 9000}),
    Spec("mid_islands_3000", "mid", "islands", False, 112,
         params={"pieces": [("gnm", 900, 3600), ("plc", 700, 3), ("sbm", 600, 4),
                            ("gnm", 300, 900), ("cycle", 100, 0), ("star", 60, 0)],
                 "isolates": 40}),
    Spec("mid_twomode_2500", "mid", "twomode", False, 113,
         params={"n1": 1500, "n2": 1000, "m": 9000}),
    Spec("mid_dense_und_1000", "mid", "dense", False, 114, params={"n": 1000, "m": 60000}),
    # ---- large: 100,000 to 1,000,000 edges -------------------------------
    Spec("large_gnm_und_300k", "large", "gnm", False, 201, params={"n": 60000, "m": 300000}),
    Spec("large_gnm_dir_real_250k", "large", "gnm", True, 202, weights="real",
         params={"n": 50000, "m": 250000}),
    Spec("large_plc_und_300k", "large", "plc", False, 203,
         params={"n": 100000, "k": 3, "p": 0.3}),
    Spec("large_plc_dir_400k", "large", "plc", True, 204,
         params={"n": 100000, "k": 3, "p": 0.3, "recip": 0.3}),
    Spec("large_sbm_und_500k", "large", "sbm", False, 205,
         params={"sizes": [5000] * 20, "p_in": 0.0016, "p_out": 0.00001}),
    Spec("large_messy_und_int_200k", "large", "gnm", False, 206, weights="integer",
         messy=(0.01, 0.05), params={"n": 40000, "m": 190000}),
    Spec("large_gnm_dir_int_1m", "large", "gnm", True, 207, weights="integer",
         params={"n": 200000, "m": 1000000}),
]


# ---------------------------------------------------------------- generators

def gnm(n: int, m: int, directed: bool, rng: random.Random) -> list[tuple[int, int]]:
    """m distinct edges (no loops) drawn uniformly; undirected edges are
    listed with a random orientation."""
    seen: set[tuple[int, int]] = set()
    edges = []
    while len(edges) < m:
        a, b = rng.randrange(n), rng.randrange(n)
        if a == b:
            continue
        key = (a, b) if directed or a < b else (b, a)
        if key in seen:
            continue
        seen.add(key)
        edges.append((a, b))
    return edges


def plc(n: int, k: int, p: float, rng: random.Random) -> list[tuple[int, int]]:
    """Holme and Kim (2002): preferential attachment with k links per new
    node, each after the first closing a triangle with probability p."""
    adj: list[set[int]] = [set() for _ in range(n)]
    pool: list[int] = list(range(k))        # nodes, repeated by degree
    edges = []

    def link(a: int, b: int) -> None:
        adj[a].add(b)
        adj[b].add(a)
        edges.append((a, b))
        pool.append(a)
        pool.append(b)

    for v in range(k, n):
        first = pool[rng.randrange(len(pool))]
        link(v, first)
        last = first
        for _ in range(k - 1):
            target = None
            if rng.random() < p:
                cands = [u for u in adj[last] if u != v and u not in adj[v]]
                if cands:
                    cands.sort()
                    target = cands[rng.randrange(len(cands))]
            if target is None:
                for _ in range(100):
                    t = pool[rng.randrange(len(pool))]
                    if t != v and t not in adj[v]:
                        target = t
                        break
            if target is not None:
                link(v, target)
                last = target
    return edges


def orient(edges: list[tuple[int, int]], recip: float,
           rng: random.Random) -> list[tuple[int, int]]:
    """A directed network from undirected edges: each gets a random
    direction and, with probability `recip`, also the opposite one."""
    out = []
    for a, b in edges:
        if rng.random() < 0.5:
            a, b = b, a
        out.append((a, b))
        if rng.random() < recip:
            out.append((b, a))
    return out


def sbm(sizes: list[int], p_in: float, p_out: float, directed: bool,
        rng: random.Random) -> list[tuple[int, int]]:
    """Microcanonical stochastic block model: each block pair gets exactly
    round(p * pairs) distinct edges, placed uniformly."""
    offs = [0]
    for s in sizes:
        offs.append(offs[-1] + s)
    edges = []
    nb = len(sizes)
    for i in range(nb):
        for j in range(nb):
            if not directed and j < i:
                continue
            si, sj = sizes[i], sizes[j]
            if i == j:
                pairs = si * (si - 1) // (1 if directed else 2)
                p = p_in
            else:
                pairs, p = si * sj, p_out
            k = round(p * pairs)
            seen: set[tuple[int, int]] = set()
            while len(seen) < k:
                a, b = rng.randrange(si), rng.randrange(sj)
                if i == j:
                    if a == b:
                        continue
                    if not directed and a > b:
                        a, b = b, a
                if (a, b) in seen:
                    continue
                seen.add((a, b))
                edges.append((offs[i] + a, offs[j] + b))
    return edges


def twomode(n1: int, n2: int, m: int, rng: random.Random):
    """Random bipartite graph with m distinct edges. Returns (edges, types)
    with the two modes interleaved in the node order and every edge
    oriented at random."""
    n = n1 + n2
    types = [0] * n1 + [1] * n2
    rng.shuffle(types)
    first = [v for v in range(n) if types[v] == 0]
    second = [v for v in range(n) if types[v] == 1]
    seen: set[tuple[int, int]] = set()
    edges = []
    while len(edges) < m:
        a, b = first[rng.randrange(n1)], second[rng.randrange(n2)]
        if (a, b) in seen:
            continue
        seen.add((a, b))
        edges.append((a, b) if rng.random() < 0.5 else (b, a))
    return edges, types


def piece(kind: str, n: int, arg: int, rng: random.Random) -> list[tuple[int, int]]:
    if kind == "gnm":
        return gnm(n, arg, False, rng)
    if kind == "plc":
        return plc(n, arg, 0.3, rng)
    if kind == "sbm":
        blocks = arg
        size = n // blocks
        return sbm([size] * blocks, 0.05, 0.002, False, rng)
    if kind == "cycle":
        return [(i, (i + 1) % n) for i in range(n)]
    if kind == "star":
        return [(0, i) for i in range(1, n)]
    raise ValueError(kind)


def piece_nodes(kind: str, n: int, arg: int) -> int:
    return (n // arg) * arg if kind == "sbm" else n


def add_messy(edges, n: int, loops: float, dups: float, rng: random.Random):
    """Self-loops on random nodes and repeats of random edges, mixed in at
    random positions."""
    extra = [(v, v) for v in (rng.randrange(n) for _ in range(round(loops * len(edges))))]
    extra += [edges[rng.randrange(len(edges))] for _ in range(round(dups * len(edges)))]
    out = list(edges) + extra
    rng.shuffle(out)
    return out


def relabel(n: int, edges, rng: random.Random, types=None):
    """Random node labels, so that node order carries no information."""
    perm = list(range(n))
    rng.shuffle(perm)
    edges = [(perm[a], perm[b]) for a, b in edges]
    if types is not None:
        new = [0] * n
        for v, t in enumerate(types):
            new[perm[v]] = t
        types = new
    return edges, types


def build(spec: Spec):
    """(n, edges, weights or None, types or None) for a spec."""
    rng = random.Random(spec.seed)
    P = spec.params
    types = None
    if spec.family in ("gnm", "dense"):
        n = P["n"]
        edges = gnm(n, P["m"], spec.directed, rng)
    elif spec.family == "plc":
        n = P["n"]
        edges = plc(n, P["k"], P["p"], rng)
        if spec.directed:
            edges = orient(edges, P.get("recip", 0.0), rng)
    elif spec.family == "sbm":
        n = sum(P["sizes"])
        edges = sbm(P["sizes"], P["p_in"], P["p_out"], spec.directed, rng)
    elif spec.family == "islands":
        edges, n = [], 0
        for kind, size, arg in P["pieces"]:
            sub = piece(kind, size, arg, rng)
            edges += [(a + n, b + n) for a, b in sub]
            n += piece_nodes(kind, size, arg)
        n += P["isolates"]
    elif spec.family == "twomode":
        n = P["n1"] + P["n2"]
        edges, types = twomode(P["n1"], P["n2"], P["m"], rng)
    else:
        raise ValueError(spec.family)
    if spec.messy:
        edges = add_messy(edges, n, spec.messy[0], spec.messy[1], rng)
    edges, types = relabel(n, edges, rng, types)
    w = None
    if spec.weights == "integer":
        w = [float(rng.randint(1, 10)) for _ in edges]
    elif spec.weights == "real":
        w = [rng.uniform(0.1, 3.0) for _ in edges]
    return n, edges, w, types


# ------------------------------------------------------------------- writing

def write_fixture(out: Path, name: str, tier: str, n: int, edges, directed: bool, weights,
                  types, source: str, extra_meta: dict | None = None) -> dict:
    d = out / name
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    with open(d / "edges.csv", "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["from", "to"] + (["weight"] if weights is not None else []))
        for i, (a, b) in enumerate(edges):
            w.writerow([a, b] + ([weights[i]] if weights is not None else []))
    tags = structure_tags(n, edges, directed, weights, types)
    if "twomode" in tags:
        tags.discard("onemode")
    tags.add(f"size_{tier}")
    meta = {"n": n, "directed": directed, "weighted": weights is not None,
            "tags": sorted(tags), "source": source, "size": tier, "m": len(edges)}
    if types is not None:
        meta["type"] = types
    meta.update(extra_meta or {})
    (d / "meta.json").write_text(json.dumps(meta, indent=2) + "\n", newline="")
    return meta


def spec_key(spec: Spec) -> str:
    blob = json.dumps([GENERATOR_VERSION, spec.__dict__], sort_keys=True, default=list)
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


def make(spec: Spec, out: Path) -> dict:
    n, edges, w, types = build(spec)
    return write_fixture(out, spec.name, spec.tier, n, edges, spec.directed, w, types,
                         f"synthetic: {spec.describe()}; sizes/gen.py v{GENERATOR_VERSION}",
                         {"spec": spec_key(spec)})


def current(out: Path, name: str, key: str) -> bool:
    try:
        meta = json.loads((out / name / "meta.json").read_text())
    except (OSError, ValueError):
        return False
    return meta.get("spec") == key and (out / name / "edges.csv").exists()


def tiers_of(tier: str) -> list[str]:
    return ["mid", "large"] if tier in ("all", "") else tier.split(",")


def ensure(tier: str = "all", out: Path = OUT, only: list[str] | None = None,
           fetch: bool = True, verbose: bool = True) -> list[str]:
    """Builds the fixtures of the tier(s) that are missing or outdated and
    returns the names of every available fixture of the tier(s)."""
    want = tiers_of(tier)
    names = []
    for spec in SPECS:
        if spec.tier not in want or (only and spec.name not in only):
            continue
        key = spec_key(spec)
        if not current(out, spec.name, key):
            t = time.time()
            meta = make(spec, out)
            if verbose:
                print(f"  {spec.name}: n={meta['n']} m={meta['m']} "
                      f"({time.time() - t:.1f} s)", flush=True)
        names.append(spec.name)
    if fetch:
        import fetch as fetch_mod
        names += fetch_mod.ensure(want, out, only, verbose)
    return names


def tier_names(tier: str = "all") -> list[str]:
    """Every fixture name of the tier(s), generated and real, in name order, without building
    or fetching any (run_sized.py --shard splits this list)."""
    want = tiers_of(tier)
    import fetch as fetch_mod
    return sorted({s.name for s in SPECS if s.tier in want}
                  | {s["name"] for s in fetch_mod.sources() if s["tier"] in want})


def main() -> int:
    args = sys.argv[1:]
    if {"-h", "--help"} & set(args):
        print(__doc__.strip())
        return 0
    if "--list" in args:
        for s in SPECS:
            print(f"{s.name:<28} {s.tier:<6} {s.describe()}")
        return 0
    tier, out, only = "all", OUT, []
    it = iter(args)
    for a in it:
        if a == "--tier":
            tier = next(it)
        elif a == "--out":
            out = Path(next(it))
        elif a == "--only":
            only = []
            only.append(next(it))
        elif not a.startswith("--"):
            only.append(a)
    sys.path.insert(0, str(HERE))
    names = ensure(tier, out, only or None)
    print(f"{len(names)} sized fixtures in {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
