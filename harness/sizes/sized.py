"""The sized tier: which entries run on which fixture, and how its golden
values are stored and compared.

Golden storage. A full golden file per (oracle, fixture, entry) would put
tens of megabytes in git, so the sized tier keeps one gzip-compressed JSON
pack per (oracle, fixture): golden-sized/<oracle>/<fixture>.json.gz,

    {"oracle": ..., "fixture": ..., "version": "networkx 3.x",
     "entries": {<entry>: <value record>, ...},
     "skipped": {<entry>: <reason>, ...},
     "carried": {<entry>: <why no run recomputes it>, ...},
     "graph_sha256": <the network the values were computed on (graph_digest)>}

`carried` is present only where an update kept committed values that its run could not
write (scripts/oracle_jobs.py carry_over): those values are not of the pack's `version`.

A value record is, for a vector of at most FULL_MAX values, the vector
itself (`{"full": [...]}`; a value is a number, a list of numbers for a
group, null for NaN and for NA, no value, with the places of the NA among the
members laid end to end in `na` where there are any), and for a longer one a
summary (`{"summary": {...}}`):

    n         length
    kind      "int" (every finite value a whole number), "float", or
              "tuple" (groups: cliques, sets)
    nan, pinf, ninf   counts of NaN and infinities
    sum, sumabs, min, max   over the finite values (math.fsum)
    q         the 0, 10, ..., 100 percent order statistics of the finite values
    top       the TOP largest finite values
    idx, val  SAMPLE entries at seeded positions (sample_indices(n)): the
              positions depend only on n, so another implementation's vector
              is sampled at the same places
    sha       SHA-256 of the canonical text of the vector (kind "int", and
              "tuple" where every finite member is a whole number; NaN and
              infinities are spelled out in the text, so an unreachable pair
              does not take the hash from a distance matrix)
    proj      {"b", "k", "dot"}, the seeded random projections of the
              finite values in 64 blocks of positions (see projections); for
              kind "tuple", of the members of every group laid end to end
    nonfin    SHA-256 of the positions and kinds of NaN and infinities
    na, nas   how many of the cells counted in `nan` are NA, no value
              (runner/cells.py), and, where there are any, the SHA-256 of
              their places; a summary written before has neither, and does
              not tell NA from NaN
    members, lens   kind "tuple": the number of members of all groups, and the
              SHA-256 of the sizes of the groups in order (with nan, pinf, ninf
              counted over the members; q, top, min and max are not kept)

Comparison (summary_agree): length, kind-independent counts, and the
sampled entries within the entry's tolerance; the sum, extremes, order
statistics, and top values within the tolerance too (an elementwise bound
of rel*|x| + abs implies each of these bounds, so a vector that agrees
elementwise always passes); and, where the entry has zero tolerance (or
compares partitions and sets), the hash must be equal: integer vectors,
partitions, and clique lists are then compared exactly in full. A
floating-point vector above FULL_MAX is also held element by element at the
row's tolerance by `proj` and `nonfin` (a vector that agrees elementwise
always passes; values at the wrong positions, or an error beyond the
tolerance by more than a block of positions, fail). A vector of groups is
bound row by row in the same way: the sizes of all groups by `lens`, and
every member by the hash where the comparison is exact, by `proj` and
`nonfin` over the members where it has a tolerance. A summary written before
`proj` (or, for groups, before `lens`) has none and is judged by the
statistics and the sample only.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import math
import os
import random
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
HARNESS = HERE.parent
sys.path.insert(0, str(HARNESS))
if str(HARNESS.parent) not in sys.path:
    sys.path.append(str(HARNESS.parent))
from runner import cells, references  # noqa: E402

FIXTURES_SIZED = HARNESS / "fixtures-sized"
GOLDEN_SIZED = Path(os.environ.get("NETORACLES_GOLDEN_SIZED_DIR") or HARNESS / "golden-sized")

FULL_MAX = 1000
SAMPLE = 256
TOP = 16
ROW_CAP = 32     # members of a sampled group kept in a summary

_limits = None


# The state of a skipped (entry, oracle) pair in a pack, from its recorded reason
# (run_sized.py writes them): `size`, the fixture is past what the tool finishes within
# the time or memory given (a size limit); `tool`, the tool or its script declined or
# rejected the input; `script`, the oracle script itself failed before it computed any
# entry (a script error: a run_sized.py group that records one fails); `plan`, the pair
# was not run by this job (time budget) or is no longer planned. A reason of no known
# shape is a script error, so a new kind of failure cannot pass unclassified.
# A pair whose script ran to its end, wrote nothing and gave no reason (run_sized.decline).
UNEXPLAINED = "unexplained: the oracle script wrote no value for this input and gave no reason"
# What packs written before the reason was recorded say of such a pair (golden_audit.py sized fails on it).
BARE = "declined: the oracle script wrote no value for this input"
SKIP_STATES = (
    ("no result within", "size"),
    ("out of memory", "size"),
    ("rejected by the tool", "tool"),
    ("declined", "tool"),
    ("tool error", "tool"),
    ("script error", "script"),
    ("unexplained", "script"),
    ("no one answer", "plan"),
    ("not attempted", "plan"),
    ("not planned", "plan"),
    ("not computed on the pinned source file", "plan"),
)


def skip_state(why: str) -> str:
    """size, tool, script or plan: the state of a skipped pair (SKIP_STATES)."""
    for prefix, state in SKIP_STATES:
        if why.startswith(prefix):
            return state
    return "script"


def limits() -> dict:
    global _limits
    if _limits is None:
        _limits = yaml.safe_load((HERE / "limits.yaml").read_text())
    return _limits


# ------------------------------------------------------------------ admission

def cost_class(params: dict) -> str | None:
    """The cost class of an entry's call (its `params`), or None if it does
    not run at these sizes."""
    lim = limits()
    for v in lim.get("variants", []):
        if all(params.get(k) == val for k, val in v["match"].items()):
            return v["class"]
    return lim["fns"].get(params["fn"])


def no_one_answer(spec: dict, meta: dict) -> str | None:
    """Why the entry has no one answer on the network of `meta`, whatever the tool, or None. The small
    corpus lists such fixtures by name (undefined_on, held to runner/hits_spectrum.py); here the rule is
    read from the network. HITS (`uniqueness: hits`): on an undirected bipartite network with edges every
    component gives two blocks, one the transpose of the other, so the leading singular value is repeated
    and the vector a tool returns follows its start and the machine's rounding."""
    if (spec.get("uniqueness") == "hits" and not meta["directed"] and meta["m"]
            and "bipartite" in meta.get("tags", [])):
        return "no one answer: the leading singular value of an undirected bipartite network is repeated"
    return None


def measure(kind: str, n: int, m: int) -> float:
    return {"n_plus_m": n + m, "nm": n * m, "n": n}[kind]


def admitted(oracle: str, spec: dict, ospec: dict, n: int, m: int, tier: str) -> bool:
    """Whether the (entry, oracle) pair is compared on a fixture with n nodes
    and m edge rows in the given tier."""
    lim = limits()
    cfg = lim["oracles"].get(oracle)
    if cfg is None or tier not in cfg["tiers"]:
        return False
    if n > cfg["max_nodes"] or m > cfg["max_edges"]:
        return False
    cls = cost_class(spec["params"])
    if cls is None:
        return False
    if measure(lim["classes"][cls], n, m) > cfg["budget"][cls]:
        return False
    sl = ospec.get("size_limit")
    if sl:
        if n > sl.get("nodes", float("inf")) or m > sl.get("edges", float("inf")):
            return False
        if n * m > sl.get("nm", float("inf")) or n + m > sl.get("n_plus_m", float("inf")):
            return False
    return True


def oracle_name(script: Path) -> str | None:
    """The oracle a Python oracle script writes (None for R scripts, which serve several): its
    `# oracle-entries:` line, its ORACLE (communities_pyigraph_oracle.py writes pyigraph), or
    else its name."""
    import re
    text = script.read_text()
    head = "\n".join(text.splitlines()[:10])
    m = (re.search(r"^#\s*oracle-entries:\s*([A-Za-z0-9_.-]+)(?:\s+in((?:\s+[A-Za-z0-9_.-]+)+))?\s*$", head, re.M)
         or re.search(r"^ORACLE\s*=\s*[\"']([A-Za-z0-9_.-]+)[\"']", text, re.M))
    if m:
        return m.group(1)
    stem = script.stem.removesuffix("_oracle")
    return "networkx" if stem.endswith("_networkx") else stem


# ------------------------------------------------------------------ summaries

def sample_indices(n: int) -> list[int]:
    if n <= SAMPLE:
        return list(range(n))
    return sorted(random.Random(n * 1000003 + 17).sample(range(n), SAMPLE))


def _tup(v) -> tuple:
    return tuple(float(x) for x in v) if isinstance(v, tuple) else (float(v),)


def _text(vals) -> str:
    """Canonical text of a vector of numbers or tuples (each element a tuple
    of numbers; integers without a fraction, NaN as nan)."""
    out = []
    for v in vals:
        out.append(" ".join("nan" if x != x else
                            str(int(x)) if x.is_integer() and abs(x) < 1e15 else repr(x)
                            for x in _tup(v)))
    return "\n".join(out)


def na_places(vals):
    """(how many, the sha256 of the places) of the cells that are NA, no value (runner/cells.py), counted over the members
    laid end to end; the hash is None without any. A NaN and an NA are two answers: the formula has no number here, and the
    measure has no value here. Both are in `nan` and `nonfin`, which count and place every cell that is no number; `na` and
    `nas` say which of those are NA, so that one in the place of the other does not pass."""
    out = [str(i) for i, x in enumerate(x for v in vals for x in (v if isinstance(v, tuple) else (v,))) if cells.is_na(x)]
    return len(out), (hashlib.sha256("\n".join(out).encode()).hexdigest() if out else None)


def _with_na(s, vals):
    s["na"], nas = na_places(vals)
    if nas:
        s["nas"] = nas
    return s


def summarize(vals: list, proj: bool = True) -> dict:
    n = len(vals)
    if any(isinstance(v, tuple) for v in vals):
        tl = [_tup(v) for v in vals]
        members = [x for t in tl for x in t]
        flat = [x for x in members if x == x and not math.isinf(x)]
        idx = sample_indices(n)
        s = {"n": n, "kind": "tuple", "members": len(members),
             "nan": sum(1 for x in members if x != x),
             "pinf": sum(1 for x in members if x == math.inf),
             "ninf": sum(1 for x in members if x == -math.inf),
             "sum": math.fsum(flat), "sumabs": math.fsum(abs(x) for x in flat),
             "idx": idx, "len": [len(tl[i]) for i in idx],
             "val": [list(tl[i][:ROW_CAP]) for i in idx],
             "lens": hashlib.sha256(" ".join(str(len(t)) for t in tl).encode()).hexdigest()}
        # whole numbers, with NaN and infinities spelled out in the canonical text (an unreachable
        # pair in a distance matrix does not take the hash away from every other row)
        if all(x.is_integer() for x in flat):
            s["sha"] = hashlib.sha256(_text(tl).encode()).hexdigest()
        if proj and members:
            s["proj"] = {"b": min(PROJ_BLOCKS, len(members)), "k": PROJ_K, "dot": projections(members)}
            nf = nonfinite_sha(members)
            if nf:
                s["nonfin"] = nf
        return _with_na(s, vals)
    fin = [v for v in vals if v == v and not math.isinf(v)]
    s = {"n": n, "nan": sum(1 for v in vals if v != v),
         "pinf": sum(1 for v in vals if v == math.inf),
         "ninf": sum(1 for v in vals if v == -math.inf)}
    s["kind"] = "int" if all(float(v).is_integer() for v in fin) else "float"
    ordered = sorted(fin)
    s["sum"] = math.fsum(fin)
    s["sumabs"] = math.fsum(abs(v) for v in fin)
    s["min"] = ordered[0] if ordered else None
    s["max"] = ordered[-1] if ordered else None
    s["q"] = [ordered[round((len(ordered) - 1) * i / 10)] for i in range(11)] if ordered else []
    s["top"] = ordered[::-1][:TOP]
    idx = sample_indices(n)
    s["idx"] = idx
    s["val"] = [None if vals[i] != vals[i] else vals[i] for i in idx]
    if s["kind"] == "int":
        s["sha"] = hashlib.sha256(_text(vals).encode()).hexdigest()
    if proj and n:
        s["proj"] = {"b": min(PROJ_BLOCKS, n), "k": PROJ_K, "dot": projections(vals)}
        nf = nonfinite_sha(vals)
        if nf:
            s["nonfin"] = nf
    return _with_na(s, vals)

# A floating-point vector longer than FULL_MAX is also pinned element by element, at the row's tolerance
# scheme, by seeded random projections: for each of PROJ_BLOCKS contiguous blocks of positions and each
# of PROJ_K seeded weight vectors r (entries in [-1, 1) from a counter-based generator that depends only
# on the position and the projection), the dot product r . x over the finite values of the block. A
# vector that agrees elementwise within rel*max(|a|,|b|) + abs agrees in every dot product within
# abs*sum|r| + rel*sum|r|*max(|a|,|b|) (+ rounding), so an honest vector always passes; values that are
# right as a multiset but sit at other positions, or an error at an unsampled position that exceeds the
# tolerance by more than the block's size, change a dot product beyond that bound. Positions of NaN and
# infinities are pinned exactly (`nonfin`). Numbers are the same with or without NumPy up to rounding.
PROJ_BLOCKS = 64
PROJ_K = 2
PROJ_ROUND = 1e-13          # rounding allowance, relative to sum|r||x| of the block
_M64 = (1 << 64) - 1


def _mix_py(i, j):
    z = (i * 0x9E3779B97F4A7C15 + (j + 1) * 0xD1B54A32D192ED03) & _M64
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & _M64
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & _M64
    z ^= z >> 31
    return (z >> 11) * 2.0 ** -52 - 1.0


def _weights_np(np, lo, hi, j):
    i = np.arange(lo, hi, dtype=np.uint64)
    z = i * np.uint64(0x9E3779B97F4A7C15) + np.uint64(((j + 1) * 0xD1B54A32D192ED03) & _M64)
    z = (z ^ (z >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
    z = (z ^ (z >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
    z ^= z >> np.uint64(31)
    return (z >> np.uint64(11)).astype(np.float64) * 2.0 ** -52 - 1.0


def projections(vals, bounds=False):
    """Block-by-block seeded projections of the finite values of a vector of numbers (non-finite
    ones count as 0): (dots, sums, wsums) as flat lists in block-major order, `sums` the
    sum |r||x| and `wsums` the sum |r| of each (block, projection); the last two only with `bounds`."""
    n = len(vals)
    b = min(PROJ_BLOCKS, n)
    size = -(-n // b) if n else 1
    dots, sums, wsums = [], [], []
    try:
        import numpy as np
    except ImportError:
        np = None
    if np is not None:
        x = np.asarray(vals, dtype=np.float64)
        x = np.where(np.isfinite(x), x, 0.0)
    for blk in range(b):
        lo, hi = blk * size, min(n, (blk + 1) * size)
        for j in range(PROJ_K):
            if np is not None:
                d = s = w = 0.0
                for a in range(lo, hi, 1 << 20):
                    e = min(hi, a + (1 << 20))
                    r = _weights_np(np, a, e, j)
                    d += float(np.dot(r, x[a:e]))
                    if bounds:
                        ar = np.abs(r)
                        s += float(np.dot(ar, np.abs(x[a:e])))
                        w += float(ar.sum())
            else:
                rs = [_mix_py(i, j) for i in range(lo, hi)]
                xs = [v if v == v and not math.isinf(v) else 0.0 for v in vals[lo:hi]]
                d = math.fsum(r * v for r, v in zip(rs, xs))
                s = math.fsum(abs(r) * abs(v) for r, v in zip(rs, xs)) if bounds else 0.0
                w = math.fsum(abs(r) for r in rs) if bounds else 0.0
            dots.append(d)
            sums.append(s)
            wsums.append(w)
    return (dots, sums, wsums) if bounds else dots


def nonfinite_sha(vals):
    """sha256 of the positions and kinds of the NaN and infinite values, or None without any."""
    out = [f"{i} {'nan' if v != v else 'inf' if v > 0 else '-inf'}" for i, v in enumerate(vals)
           if v != v or math.isinf(v)]
    return hashlib.sha256("\n".join(out).encode()).hexdigest() if out else None


def proj_agree(ours, theirs, rel, abs_, what="positions"):
    """(ok, detail): the projections of the vector `ours` against the summary's, within the row's
    tolerance (see above)."""
    if not 0 <= rel < 1:
        return True, ""       # a tolerance of 100 % or more bounds nothing
    p = theirs["proj"]
    dots, sums, wsums = projections(ours, bounds=True)
    if len(dots) != len(p["dot"]):
        return False, f"projections {len(dots)} against {len(p['dot'])} (summary)"
    size = -(-len(ours) // min(PROJ_BLOCKS, len(ours)))
    for k, (d, s, w, t) in enumerate(zip(dots, sums, wsums, p["dot"])):
        allow = abs_ * w + rel * (s + abs_ * w) / (1 - rel) + PROJ_ROUND * s
        if abs(d - t) > allow:
            blk = k // PROJ_K
            return False, (f"{what} {blk * size} to {min(len(ours), (blk + 1) * size) - 1}: projection "
                           f"{k % PROJ_K} is {d!r} against {t!r}, further than the tolerance allows "
                           f"({allow:.3g}) (summary, element by element)")
    return True, ""


def _close(a, b, rel: float, abs_: float) -> bool:
    if a is None or b is None:
        return a is None and b is None
    if a == b:
        return True
    if math.isinf(a) or math.isinf(b):  # an infinity matches only itself
        return False
    return abs(a - b) <= abs_ + rel * max(abs(a), abs(b))


def summary_agree(ours: list, theirs: dict, rel: float, abs_: float,
                  mode: str = "values", exact: bool = False) -> tuple[bool, str]:
    """Whether a vector `ours` (already canonical for the entry's mode, see
    canonical()) matches an oracle's summary; (ok, detail)."""
    if len(ours) != theirs["n"]:
        return False, f"length {len(ours)} vs {theirs['n']}"
    mine = summarize(ours, proj=False)
    if theirs["kind"] == "tuple" or mine["kind"] == "tuple":
        if theirs["kind"] != mine["kind"]:
            return False, "one side is a vector of groups, the other of numbers"
        if mine["members"] != theirs["members"]:
            return False, f"group members {mine['members']} vs {theirs['members']}"
        for k in ("nan", "pinf", "ninf"):
            if k in theirs and mine[k] != theirs[k]:
                return False, f"{k} count {mine[k]} vs {theirs[k]}"
        if "na" in theirs and (mine["na"], mine.get("nas")) != (theirs["na"], theirs.get("nas")):
            return False, "the places of NA (no value) differ"
        sample = list(zip(theirs["idx"], mine["val"], theirs["val"], mine["len"], theirs["len"]))
        if "lens" in theirs and mine["lens"] != theirs["lens"]:
            for i, a, b, la, lb in sample:
                if la != lb:
                    return False, f"index {i}: ours {a!r}, oracle {b!r}"
            return False, "group sizes differ (hash)"
        if exact and "sha" in mine and "sha" in theirs:
            if mine["sha"] == theirs["sha"]:
                return True, ""
            for i, a, b, la, lb in sample:
                if a != b or la != lb:
                    return False, f"index {i}: ours {a!r}, oracle {b!r}"
            return False, "groups differ (hash)"
        # (a summary written before `lens` has no hash when its groups hold an infinity)
        if exact and "lens" in theirs and ("sha" in mine) != ("sha" in theirs):
            return False, "groups of whole numbers on one side only (exact)"
        nm = mine["members"]
        if abs(mine["sum"] - theirs["sum"]) > abs_ * nm + rel * max(mine["sumabs"], theirs["sumabs"]):
            return False, f"sum {mine['sum']!r} vs {theirs['sum']!r}"
        for i, a, b, la, lb in sample:
            if la != lb or len(a) != len(b) or not all(
                    (x != x and y != y) or _close(x, y, rel, abs_) for x, y in zip(a, b)):
                return False, f"index {i}: ours {a!r}, oracle {b!r}"
        if "proj" in theirs:
            flat = [x for t in ours for x in _tup(t)]
            if nonfinite_sha(flat) != theirs.get("nonfin"):
                return False, "the positions of NaN or infinite group members differ"
            return proj_agree(flat, theirs, rel, abs_, "group members")
        return True, ""
    for k in ("nan", "pinf", "ninf"):
        if mine[k] != theirs[k]:
            return False, f"{k} count {mine[k]} vs {theirs[k]}"
    if "na" in theirs and (mine["na"], mine.get("nas")) != (theirs["na"], theirs.get("nas")):
        return False, "the places of NA (no value) differ"
    if mode in ("ge", "le"):
        idx = theirs["idx"]
        for i, a, b in zip(idx, [ours[i] for i in idx], theirs["val"]):
            if a != a or b is None:
                continue
            slack = abs_ if math.isinf(a) or math.isinf(b) else abs_ + rel * max(abs(a), abs(b))
            if (mode == "ge" and a < b - slack) or (mode == "le" and a > b + slack):
                return False, f"index {i}: ours {a!r}, oracle {b!r}"
        return True, ""
    if exact and mine["kind"] == "int" and theirs["kind"] == "int" and mine["sha"] != theirs["sha"]:
        for i, a, b in zip(theirs["idx"], mine["val"], theirs["val"]):
            if a != b:
                return False, f"index {i}: ours {a!r}, oracle {b!r}"
        return False, "integer vectors differ (hash)"
    nfin = mine["n"] - mine["nan"] - mine["pinf"] - mine["ninf"]
    if abs(mine["sum"] - theirs["sum"]) > abs_ * nfin + rel * max(mine["sumabs"], theirs["sumabs"]):
        return False, f"sum {mine['sum']!r} vs {theirs['sum']!r}"
    for name in ("min", "max"):
        if not _close(mine[name], theirs[name], rel, abs_):
            return False, f"{name} {mine[name]!r} vs {theirs[name]!r}"
    for name in ("q", "top"):
        for i, (a, b) in enumerate(zip(mine[name], theirs[name])):
            if not _close(a, b, rel, abs_):
                return False, f"{name}[{i}] {a!r} vs {b!r}"
    for i, a, b in zip(theirs["idx"], mine["val"], theirs["val"]):
        if not _close(a, b, rel, abs_):
            return False, f"index {i}: ours {a!r}, oracle {b!r}"
    if "proj" in theirs and mine["kind"] in ("float", "int"):
        if nonfinite_sha(ours) != theirs.get("nonfin"):
            return False, "the positions of NaN or infinite values differ"
        return proj_agree(ours, theirs, rel, abs_)
    return True, ""


def canonical(values, mode: str):
    """Puts results in a form where equal answers compare equal.

    values     as given (node-aligned vectors, scalars as one-element lists)
    sorted     order does not matter
    partition  group labels are arbitrary: relabel by first appearance
    sets       a collection of groups (such as cliques): order within and
               between groups does not matter
    edges, cycles  lists in any order, each in the form runner/references.py gives the mode
               (an edge either end first; a cycle begun at its least node), by that module's
               own function, so that no lane reads a form more loosely than another
    ge, le     as values (a bound: the comparison is one-sided)
    distribution  a seed sample, one line per seed: the order of the lines does not matter, so
               the lines are sorted as tuples (numbers in order, NaN last), the form
               runner/references.py gives the same mode; two samples are judged by their laws in
               the randomized lane (harness/randomized.md), never value by value
    """
    if mode in ("values", "ge", "le"):
        return list(values)
    if mode == "sorted":
        return sorted(values)
    if mode == "partition":
        seen = {}
        return [float(seen.setdefault(v, len(seen))) for v in values]
    if mode == "sets":
        groups = [v if isinstance(v, tuple) else (v,) for v in values]
        return sorted(tuple(sorted(g)) for g in groups)
    if mode in references.LISTS:
        return references.canonical(values, mode)
    if mode == "distribution":
        rows = [v if isinstance(v, tuple) else (v,) for v in values]
        return sorted(rows, key=lambda r: (any(x != x for x in r),
                                           tuple((x != x, 0.0 if x != x else x) for x in r)))
    raise ValueError(f"unknown comparison mode {mode!r}")


# ---------------------------------------------------------------------- packs

def pack_path(oracle: str, fixture: str, root: Path | None = None) -> Path:
    return (root or GOLDEN_SIZED) / oracle / f"{fixture}.json.gz"


def _enc(v):
    if isinstance(v, tuple):
        return [None if x != x else x for x in v]
    return None if v != v else v


def _dec(v):
    if isinstance(v, list):
        return tuple(float("nan") if x is None else float(x) for x in v)
    return float("nan") if v is None else float(v)


def full(rec: dict) -> list:
    """The values of a `full` record, the NA among its cells that are no number put back by their places (`na`; record)."""
    vals, na, i = [], set(rec.get("na") or ()), 0
    for v in rec["full"]:
        if isinstance(v, list):
            vals.append(tuple(cells.NA if i + j in na else _dec(x) for j, x in enumerate(v)))
            i += len(v)
        else:
            vals.append(cells.NA if i in na else _dec(v))
            i += 1
    return vals


def record(vals: list) -> dict:
    """The record of a vector in a pack: every value, or its summary. JSON spells NaN and NA alike (null), so the places of NA
    among the members laid end to end are written beside the values where there are any (`na`; runner/sized.py _full)."""
    members = sum(len(v) if isinstance(v, tuple) else 1 for v in vals)
    if len(vals) <= FULL_MAX and members <= 4 * FULL_MAX:
        na = [i for i, x in enumerate(x for v in vals for x in (v if isinstance(v, tuple) else (v,))) if cells.is_na(x)]
        return {"full": [_enc(v) for v in vals], **({"na": na} if na else {})}
    return {"summary": summarize(vals)}


def graph_digest(n, directed, weighted, edges_csv):
    """sha256 of the graph a fixture holds: its node count, direction and weights, and the bytes of
    its edges.csv (the edge rows in the order the reader made them). A source file read by another
    reader (node numbering, edge order, weights, a mis-parse that keeps the counts) is another graph
    with another digest."""
    h = hashlib.sha256(f"sized graph 1\n{int(n)} {int(bool(directed))} {int(bool(weighted))}\n".encode())
    h.update(edges_csv)
    return h.hexdigest()


def write_pack(oracle: str, fixture: str, version: str, entries: dict, skipped: dict,
               root: Path | None = None, source_sha256: str | None = None,
               graph_sha256: str | None = None) -> Path:
    """`source_sha256`: for a real network, the sha256 of the pinned source file the values were
    computed on (meta.json `source_sha256`); the judge refuses a pack that does not name the
    pin. Generated fixtures have none. `graph_sha256`: the network the values were computed on
    (graph_digest), generated or real; scripts/provenance.py check holds it to
    generated.lock.tsv and sources.lock.json."""
    p = pack_path(oracle, fixture, root)
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {"oracle": oracle, "fixture": fixture, "version": version,
           "entries": entries, "skipped": skipped}
    if source_sha256:
        rec["source_sha256"] = source_sha256
    if graph_sha256:
        rec["graph_sha256"] = graph_sha256
    blob = json.dumps(rec, separators=(",", ":"), allow_nan=True)
    with open(p, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", filename="", mtime=0,
                                             compresslevel=9) as gz:
        gz.write(blob.encode())
    return p


def stale(pack: dict | None, source_sha: str | None, graph_sha: str | None = None) -> bool:
    """A pack of a real network computed on another file than the pinned one (or on none
    recorded), or one that names another graph (graph_sha256): its values must not be kept or
    extended."""
    if not pack:
        return False
    if graph_sha and pack.get("graph_sha256", graph_sha) != graph_sha:
        return True
    return bool(source_sha) and pack.get("source_sha256") != source_sha


_cache: dict[tuple[str, str], dict | None] = {}


def read_pack(oracle: str, fixture: str, root: Path | None = None) -> dict | None:
    key = (oracle, fixture)
    if root is None and key in _cache:
        return _cache[key]
    p = pack_path(oracle, fixture, root)
    pack = None
    if p.exists():
        with gzip.open(p, "rb") as fh:
            pack = json.loads(fh.read().decode())
    if root is None:
        _cache[key] = pack
    return pack


def lookup(oracle: str, fixture: str, variant: str):
    """("full", values) | ("summary", dict) | ("skipped", reason) | None."""
    pack = read_pack(oracle, fixture)
    if pack is None:
        return None
    rec = pack["entries"].get(variant)
    if rec is not None:
        if "full" in rec:
            return "full", full(rec)
        return "summary", rec["summary"]
    if variant in pack["skipped"]:
        return "skipped", pack["skipped"][variant]
    return None


def read_csv(path: Path):
    """The values of a golden CSV file at any path (threads read their own scratch directories):
    numbers, tuples for lines with several values, None if the file does not exist. The harness's one
    reader, common.read_golden."""
    import common
    return common.read_golden(path)


def versions(oracles) -> dict[str, str]:
    out = {}
    for o in oracles:
        d = GOLDEN_SIZED / o
        found = set()
        for p in sorted(d.glob("*.json.gz")) if d.is_dir() else []:
            pack = read_pack(o, p.name.removesuffix(".json.gz"))
            if pack:
                found.add(pack["version"])
        if found:
            out[o] = "; ".join(sorted(found))
    return out
