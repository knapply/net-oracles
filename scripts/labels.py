#!/usr/bin/env python3
"""Names are not measured: no key, tolerance or explained difference bounds how far apart two node numbers are.

    python3 scripts/labels.py check     fail on a size given to names, and on an entry that must be classified and is not

harness/labels.toml lists the entries whose numbers are names (nodes, edges, groups, marks, hashes) and those of
whole numbers that count or measure. Held here:

    keys        a key of fuzz/known on names has no size (fuzz/triage.py load_known refuses it too), and none on an
                entry compared as a partition or as sets has one
    explained   agreement/sized_explained.toml explains no names by a size (scripts/sized_agreement.py refuses it too)
    tolerance   0 on names, on the entry and on each oracle, and no bound of `conditioned`, `other_side` or `expect`;
                beside numbers, below half a name on every network
    the list    from the reference outputs: an entry of whole numbers alone, or with a column (or a row) of them that
                could be nodes, that has a key with a size, and one whose numbers could all be nodes or edges of
                their network that has a tolerance, stands in the list; so does one of the first sort whose
                tolerance could reach from one of a million names to the next; and an entry among the names whose
                reference outputs hold a number that is not whole stands in the wrong list: a length beside the nodes
                of a path has a rounding, and under the tolerance of names, 0, a last digit is an error
"""
from __future__ import annotations

import functools
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "fuzz", ROOT / "harness", ROOT):
    sys.path.insert(0, str(p))
import common  # noqa: E402
import triage  # noqa: E402

GOLDEN = ROOT / "harness" / "golden"
MOST = 1e9          # no network here has as many nodes or edges
SIZED = (*triage.SIZES, "derived")


def bounds(spec: dict) -> list[tuple[str, dict]]:
    """(where, {abs, rel}) of every tolerance of an entry that is not 0."""
    sides = [("the entry", spec.get("tolerance"))] + [(o, (b or {}).get("tolerance")) for o, b in spec["oracles"].items()]
    return [(w, t) for w, t in sides if isinstance(t, dict) and any(float(t.get(k) or 0) for k in ("abs", "rel"))]


def sizes_in(node, at="") -> list[str]:
    """Where a block says how far two values may be apart: `within`, `conditioned`, `other_side`."""
    out = []
    if isinstance(node, dict):
        for k, v in node.items():
            here = f"{at}.{k}" if at else k
            if k in ("conditioned", "other_side") or k == "within" and v:
                out.append(here)
            else:
                out += sizes_in(v, here)
    elif isinstance(node, list):
        for v in node:
            out += sizes_in(v, at)
    return out


def numbers_of(path: Path) -> list[list[float]] | None:
    """The rows of a reference output as numbers, None where one is no number."""
    out = []
    for line in path.read_text().splitlines()[1:]:
        try:
            out.append([float(x) for x in line.replace(",", " ").split() if x != "NA"])
        except ValueError:
            return None
    return out


@functools.lru_cache(maxsize=1)
def committed() -> dict[str, list[Path]]:
    """{entry: its committed reference outputs}, from one listing: a search of its own for each of 1,700 entries is minutes."""
    out: dict[str, list[Path]] = {}
    for f in sorted(GOLDEN.glob("*/*/*.csv")):
        out.setdefault(f.stem, []).append(f)
    return out


def outputs_of(entry: str, golden: Path) -> list[Path]:
    return committed().get(entry, []) if golden == GOLDEN else sorted(golden.glob(f"*/*/{entry}.csv"))


def could_name(entry: str, every: bool = True, golden: Path = GOLDEN, top=None) -> tuple[bool, bool, bool]:
    """(whole: every number of every output is whole; ranged: they are all numbers of nodes or edges of their
    networks as well, three or more of them somewhere; part: in outputs with rows of several numbers, one column,
    or one row, is ranged). Without `every` only `ranged` is asked, and the first output that denies it ends the search."""
    whole = ranged = seen = many = wide = False
    lines: dict = {}
    first = True
    for f in outputs_of(entry, golden):
        rows = numbers_of(f)
        if rows is None:
            continue
        if first:
            whole = ranged = True
            first = False
        most = max((top or size_of)(f.parent.name), 1)
        wide = wide or any(len(r) > 1 for r in rows)
        finite = [x for r in rows for x in r if math.isfinite(x)]
        seen = seen or bool(finite)
        many = many or len(set(finite)) > 2
        whole = whole and all(x == int(x) for x in finite)
        ranged = ranged and all(x == int(x) and 0 <= x < most for x in finite)
        if not every:
            if not ranged:
                return False, False, False
            continue
        for at in (0, 1):                       # by column, and by row within a list of a few
            for i, r in enumerate(rows):
                for j, x in enumerate(r):
                    if at == 0 or len(rows) <= 3:
                        fine, values = lines.setdefault((at, (j, i)[at]), [True, set()])
                        if math.isfinite(x):
                            lines[at, (j, i)[at]][0] = fine and x == int(x) and 0 <= x < most
                            if len(values) < 3:
                                values.add(x)
    part = wide and any(ok and len(vals) > 2 for ok, vals in lines.values())
    return whole and seen, ranged and many, part and not whole


def fraction_in(entry: str, golden: Path = GOLDEN) -> str:
    """A reference output of the entry with a number that is not whole, '' where there is none."""
    for f in outputs_of(entry, golden):
        if any(math.isfinite(x) and x != int(x) for r in numbers_of(f) or [] for x in r):
            return f"{f.parent.parent.name}/{f.parent.name}"
    return ""


@functools.lru_cache(maxsize=None)
def size_of(fixture: str) -> int:
    """The larger of the numbers of nodes and edges of a fixture."""
    fx = common.load_fixture(fixture)
    return max(fx.n, len(fx.src))


def problems(manifest: dict, keys: list[dict], explained: list[dict], listed: dict | None = None, looks=could_name,
             fraction=fraction_in) -> list[str]:
    listed = triage.labels() if listed is None else listed
    every = [e for kind in listed.values() for e in kind]
    bad = [f"harness/labels.toml: {e} stands there twice" for e in sorted({e for e in every if every.count(e) > 1})]
    bad += [f"harness/labels.toml: {e} is no entry of the manifest" for e in sorted(set(every) - set(manifest))]
    names, beside = set(listed["names"]), set(listed["beside"])
    sized: dict[str, str] = {}
    for r in keys:
        if any(k in r["within"] for k in SIZED):
            sized[r["entry"]] = f"the key {r['entry']}/{r['tool']}/{r['group']}"
    for r in explained:
        sized[r["entry"]] = f"agreement/sized_explained.toml: {r['entry']}"
    for e, who in sorted(sized.items()):
        if e in names | beside:
            bad.append(f"{who} gives a size to names")
        elif (manifest.get(e) or {}).get("compare") in ("partition", "sets", "edges", "cycles"):
            bad.append(f"{who} gives a size to groups, which have none")
    for e in sorted(names & set(manifest)):
        bad += [f"{e}: a tolerance between names, {w} {t}" for w, t in bounds(manifest[e])]
        bad += [f"{e}: a bound between names, {w}" for w in sizes_in(manifest[e])]
        if where := fraction(e):
            bad.append(f"{e} stands among the names and has a number that is not whole ({where}): list it under [beside]")
    for e in sorted(beside & set(manifest)):
        bad += [f"{e}: a tolerance that reaches another name, {w} {t}" for w, t in bounds(manifest[e])
                if 2 * (float(t.get("abs") or 0) + float(t.get("rel") or 0) * MOST) >= 0.5]
    for e, spec in manifest.items():
        if e in every or spec.get("compare") in ("partition", "sets", "edges", "cycles") or e not in sized and not bounds(spec):
            continue
        reach = e in sized or any(2 * (float(t.get("abs") or 0) + float(t.get("rel") or 0) * 1e6) >= 0.5 for _w, t in bounds(spec))
        whole, ranged, part = looks(e, reach)
        if reach and (whole or part) or ranged:
            bad.append(f"{e} has {'a key with a size' if e in sized else 'a tolerance'} and whole numbers: are they names? "
                       "Say so in harness/labels.toml")
    return bad


def main() -> int:
    import sized_agreement
    bad = problems(triage.load_manifest(ROOT / "harness" / "manifest"),
                   [r for rs in triage.load_known().values() for r in rs], sized_agreement.load_explained())
    print("\n".join([*bad, f"{len(bad)} problem{'s' * (len(bad) != 1)}"]))
    return bool(bad)


if __name__ == "__main__":
    if sys.argv[1:] != ["check"]:
        sys.exit(__doc__)
    sys.path.insert(0, str(ROOT / "scripts"))
    sys.exit(main())
