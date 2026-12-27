#!/usr/bin/env python3
"""Which entries' values go with the weights: found by running the definitions, and held against the manifest.

    python3 scripts/scaled_entries.py check [--script PART] [ENTRY ...]     # fails on an entry marked otherwise than it is
    python3 scripts/scaled_entries.py show ENTRY ...                         # the powers found, by network and place

A tolerance with an absolute part is loose where the values are light, so an entry whose values go with the weights says so
(`scaled`, runner/scaled.py), and the absolute part is then taken times the size of the values. A new entry could forget
it. Here every definition runs on small networks and again on the same networks with all weights / 4096 (a power of two:
no weight is rounded), and each number of the answer shows the power p of the weights it goes with: now = was / 4096 ** p.

- An entry with an absolute part in its tolerance, in a side's or in a precision, whose numbers go with the weights has
  `scaled`, and with the powers found at each place. One whose numbers do not has none.
- What the runs cannot settle stands in harness/scaled.tsv with the answer and its reason: `fixed` (the numbers do not go
  with the weights), `mixed` (a number is made of weights and of numbers of its own, so that no size of the weights is its
  size), or the powers, as `scaled` has them. A row that the runs contradict, or that they settle themselves, fails.
"""
from __future__ import annotations

import argparse
import contextlib
import copy
import csv
import fnmatch
import io
import json
import math
import os
import random
import signal
import sys
import tempfile
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TABLE = ROOT / "harness" / "scaled.tsv"
FACTOR = 4096
SECONDS = 20                # of one cell on a network of ten nodes, twice
REAL = ("twomode_weighted",)


class Late(BaseException):
    pass


def network(common, name: str, n: int, m: int, directed: bool, pairs=lambda a, b: True, low: int = 4, types=None):
    """n nodes, m edges among the `pairs`, weights in quarters from low / 4 to 10."""
    r = random.Random(name)
    every = [(a, b) for a in range(n) for b in range(n) if (a != b if directed else a < b) and pairs(a, b)]
    es = sorted(r.sample(every, m))
    ws = [r.choice([k for k in range(low, 40) if k]) / 4 for _ in es]
    tags = ["weighted", "fractional_weights"] + ["negative_weights"] * any(w < 0 for w in ws)
    fx = common.Fixture(name, n, directed, True, tags, [a for a, _b in es], [b for _a, b in es], ws)
    fx.type = types
    return fx


def networks(common) -> list:
    """None has the name of a committed network: some definitions do more on those."""
    out = [network(common, "u", 9, 16, False), network(common, "d", 8, 26, True), network(common, "t", 6, 11, True),
           network(common, "v", 6, 9, False), network(common, "acyclic", 7, 12, True, lambda a, b: a < b),
           network(common, "below", 7, 13, True, low=-12),
           network(common, "b", 10, 14, False, lambda a, b: a < 5 <= b, types=[0] * 5 + [1] * 5)]
    for name in REAL:
        d = ROOT / "harness" / "fixtures" / name
        meta = json.loads((d / "meta.json").read_text())
        rows = list(csv.DictReader((d / "edges.csv").open(newline="")))
        fx = common.Fixture("two_kinds", meta["n"], meta["directed"], True, meta["tags"], [int(r["from"]) for r in rows],
                            [int(r["to"]) for r in rows], [float(r["weight"]) for r in rows])
        fx.type = meta.get("type")
        out.append(fx)
    return out


def watched(fx):
    """The network, which notes in `read` whether its weights were asked for."""
    class Watched(type(fx)):
        def __getattribute__(self, name):
            if name in ("weights", "__dict__"):
                object.__setattr__(self, "read", True)
            return object.__getattribute__(self, name)
    out = copy.copy(fx)
    out.__class__ = Watched
    object.__setattr__(out, "read", False)
    return out


def light(fx):
    out = copy.copy(fx)
    out.name, out.weights = fx.name + "_light", [w / FACTOR for w in fx.weights]
    return out


def write(root: Path, fx) -> None:
    """A definition may read the kinds of nodes from the network's file."""
    d = root / fx.name
    d.mkdir()
    meta = {"n": fx.n, "directed": fx.directed, "weighted": True, "tags": fx.tags}
    if fx.type:
        meta["type"] = fx.type
    (d / "meta.json").write_text(json.dumps(meta))
    (d / "edges.csv").write_text("from,to,weight\n" + "".join(f"{a},{b},{w!r}\n" for a, b, w in zip(fx.src, fx.tgt, fx.weights)))


def power(was: float, now: float):
    """p where now = was / FACTOR ** p, None where the number says nothing (0 both times, or not finite), `x` where no
    whole p does."""
    if not (math.isfinite(was) and math.isfinite(now)) or was == now == 0:
        return None
    if was * now <= 0:
        return "x"
    p = -math.log(now / was) / math.log(FACTOR)
    return round(p) if abs(p - round(p)) < 1e-6 else "x"


def found(cell, spec, fxs) -> dict:
    """{network: the power at each place, or why there is none} of one definition."""
    from runner import scaled
    out = {}
    for fx in fxs:
        if fx.directed is not (spec["applies_to"] == "directed") and spec["applies_to"] != "any":
            continue
        signal.alarm(SECONDS)
        asked = watched(fx)
        try:
            was = scaled.numbers(cell(asked) or [])
            if not asked.read:              # the script never asked for a weight: no weight can move its answer
                out[fx.name] = [0 if math.isfinite(x) and x else None for x in was]
                if any(p == 0 for p in out[fx.name]):
                    break
                continue
            now = scaled.numbers(cell(light(fx)) or [])
        except Late:
            out[fx.name] = f"over {SECONDS} seconds"
            break
        except Exception as e:                  # noqa: BLE001  (a definition refuses, declines or fails: no value there)
            out[fx.name] = f"{type(e).__name__}: {str(e)[:80]}"
            continue
        finally:
            signal.alarm(0)
        out[fx.name] = [power(x, y) for x, y in zip(was, now)] if len(was) == len(now) else ["x"] * max(len(was), len(now))
    return out


def absolute(spec: dict) -> bool:
    """Whether a bound of the entry has an absolute part."""
    blocks = [spec, *((o or {}) for o in spec["oracles"].values())]
    return any(float((b.get(k) or {}).get("abs") or 0) > 0 for b in blocks for k in ("tolerance", "precision") if isinstance(b.get(k), dict))


def kind(got: dict) -> str:
    """none (no number says anything), fixed, scaled or mixed."""
    ps = {p for v in got.values() if isinstance(v, list) for p in v if p is not None}
    return "none" if not ps else "fixed" if ps == {0} else "mixed" if "x" in ps else "scaled"


def fits(spec: dict, got: dict) -> str | None:
    """The first place where the powers that `scaled` states are not those found, or None."""
    from runner import scaled
    for name, v in got.items():
        if isinstance(v, list):
            for i, (p, said) in enumerate(zip(v, scaled.powers(spec, len(v)))):
                if p is not None and p != said:
                    return f"on {name} number {i} goes with the power {p} of the weights, and `scaled` says {said}"
    return None


def table(path: Path = TABLE) -> dict:
    """{entry, or a pattern of entries: [answer, reason]}."""
    rows = [x.split("\t") for x in path.read_text().splitlines() if x and not x.startswith("#")]
    return {r[0]: r[1:] for r in rows[1:]}


def judge(entry: str, spec: dict, got: dict, row: list | None) -> list[str]:
    """What is wrong with the marks of one entry."""
    from runner import scaled
    said, what = spec.get("scaled"), kind(got)
    if said is not None and (why := scaled.problem(said)):
        return [f"{entry}: scaled: {why}"]
    if not absolute(spec):
        return [f"{entry}: `scaled`, and no bound of it has an absolute part"] * (said is not None) + \
            [f"{entry}: a row in harness/scaled.tsv, and no bound of it has an absolute part"] * (row is not None)
    if row is not None and what == "scaled" and json.dumps(said) == row[0] and fits(spec, got):
        return []                   # on some networks one power, on others another: the row says why this one is right
    if row is not None and (what in ("fixed", "scaled") or what == "mixed" and row[0] != "mixed"):
        return [f"{entry}: harness/scaled.tsv says {row[0]}, and the runs find {what}: the row goes"]
    if what == "scaled":
        if said is None:
            ps = sorted({p for v in got.values() if isinstance(v, list) for p in v if p is not None})
            return [f"{entry}: its numbers go with the weights (powers {ps}), its bound has an absolute part, and it does not say `scaled`"]
        return [f"{entry}: {x}" for x in [fits(spec, got)] if x]
    if what == "fixed" or row and row[0] in ("fixed", "mixed"):
        return [f"{entry}: `scaled`, and its numbers do not go with the weights ({what if row is None else row[0]})"] * (said is not None)
    if row is None:
        return [f"{entry}: the runs do not settle whether its numbers go with the weights ({what}): a row in harness/scaled.tsv says it, with the reason"]
    return [] if json.dumps(said) == row[0] else [f"{entry}: `scaled` is {said!r}, and harness/scaled.tsv says {row[0]}"]


def run(entries=(), part: str = "") -> tuple[dict, dict]:
    """(manifest, {entry: the powers found}). In a process of its own: the definitions read the networks' folder at import."""
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["NETORACLES_FIXTURES_DIR"] = tmp
        sys.path[:0] = [str(ROOT), str(ROOT / "harness"), str(ROOT / "harness" / "oracles")]
        warnings.filterwarnings("ignore")
        import common
        import unit
        fxs = networks(common)
        for fx in fxs:
            write(Path(tmp), fx)
            write(Path(tmp), dict_type(light(fx), fx.type))

        def late(*_a):
            raise Late
        signal.signal(signal.SIGALRM, late)
        manifest, out = common.load_manifest(), {}
        for f in sorted((ROOT / "harness" / "oracles").glob("*definition_oracle.py")):
            if part not in f.name:
                continue
            mod = unit.load_unit(f)
            for e, spec in unit.manifest_of(mod).items():
                if mod.ORACLE in spec["oracles"] and absolute(spec) and (not entries or e in entries) and kind(out.get(e, {})) == "none":
                    with contextlib.redirect_stdout(io.StringIO()):
                        out[e] = {**out.get(e, {}), **found(lambda fx, e=e, spec=spec, mod=mod: mod.cell(e, spec, fx), spec, fxs)}
        return manifest, out


def dict_type(fx, types):
    fx.type = types
    return fx


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("cmd", choices=("check", "show"))
    ap.add_argument("entries", nargs="*")
    ap.add_argument("--script", default="", help="only the definition scripts with this in their name")
    a = ap.parse_args(argv)
    manifest, got = run(a.entries, a.script)
    if a.cmd == "show":
        for e in a.entries or got:
            print(e, kind(got.get(e, {})), json.dumps(got.get(e, {})))
        return 0
    listed, names = table(), a.entries or (list(got) if a.script else list(manifest))
    rows, serves = {}, set()
    for e in names:         # a row for one entry must be needed; a pattern counts for those of its entries that need it
        open_ = absolute(manifest[e]) and kind(got.get(e, {})) in ("none", "mixed")
        key = next((k for k in listed if k == e or "*" in k and open_ and fnmatch.fnmatchcase(e, k)), None)
        serves.add(key)
        rows[e] = listed.get(key)
    bad = [x for e in names for x in judge(e, manifest[e], got.get(e, {}), rows[e])]
    if not a.entries and not a.script:
        bad += [f"harness/scaled.tsv: {k} is no entry that needs it" for k in listed if k not in serves]
        bad += [f"harness/scaled.tsv: {e}: no reason" for e, r in listed.items() if len(r) < 2 or len(r[1].split()) < 4]
    for x in bad:
        print("PROBLEM", x)
    kinds = [kind(got.get(e, {})) for e in names if absolute(manifest[e])]
    print(f"{len(kinds)} entries whose bound has an absolute part: {kinds.count('scaled')} go with the weights, {kinds.count('fixed')} do not, "
          f"{len(kinds) - kinds.count('scaled') - kinds.count('fixed')} by harness/scaled.tsv; {len(bad)} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
