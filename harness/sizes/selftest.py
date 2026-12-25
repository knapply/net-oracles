#!/usr/bin/env python3
"""Self-test of the packed golden format and the summary comparison
(sizes/sized.py): vectors that agree pass, and every kind of
disagreement the summary can see is caught.

    python3 sizes/selftest.py
"""

from __future__ import annotations

import math
import random
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sized  # noqa: E402


def main() -> int:
    rng = random.Random(7)
    n = 5000
    floats = [rng.random() * 10 for _ in range(n)]
    ints = [float(rng.randrange(50)) for _ in range(n)]
    with_nan = floats[:]
    with_nan[3] = float("nan")
    groups = [tuple(sorted(rng.sample(range(100), 3))) for _ in range(3000)]
    problems = []

    def expect(name, got, want):
        if got != want:
            problems.append(f"{name}: got {got}, wanted {want}")

    # Round trip through a pack.
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        small = [1.0, float("nan"), 3.5, (1.0, 2.0)[0]]
        sized.write_pack("t", "f", "v", {"a": sized.record(small), "b": sized.record(floats),
                                         "c": sized.record(groups)}, {"d": "timeout"}, root)
        pack = sized.read_pack("t", "f", root)
        expect("full record", "full" in pack["entries"]["a"], True)
        expect("summary record", "summary" in pack["entries"]["b"], True)
        expect("skipped", pack["skipped"], {"d": "timeout"})
        got = [sized._dec(v) for v in pack["entries"]["a"]["full"]]
        expect("full values", [v if v == v else None for v in got], [1.0, None, 3.5, 1.0])

    s_f, s_i, s_n, s_g = (sized.summarize(v) for v in (floats, ints, with_nan, groups))
    ok = lambda ours, theirs, rel=1e-9, a=1e-12, mode="values", exact=False: \
        sized.summary_agree(ours, theirs, rel, a, mode, exact)[0]
    expect("equal floats", ok(floats, s_f), True)
    expect("float jitter within tolerance", ok([x * (1 + 1e-12) for x in floats], s_f), True)
    expect("equal ints exact", ok(ints, s_i, 0, 0, exact=True), True)
    expect("equal groups", ok(groups, s_g, 0, 0, exact=True), True)
    expect("nan equal", ok(with_nan, s_n), True)
    bumped = floats[:]
    bumped[17] += 1.0
    expect("one sampled-or-not float changed by 1 (sum differs)", ok(bumped, s_f), False)
    swapped = floats[:]
    swapped[0], swapped[1] = swapped[1], swapped[0]
    idx = set(sized.sample_indices(n))
    expect("swap of two entries (seen by the projections, sampled or not)", ok(swapped, s_f), False)
    legacy = {k: v for k, v in s_f.items() if k not in ("proj", "nonfin")}
    expect("swap against a summary without projections (seen only if sampled)",
           sized.summary_agree(swapped, legacy, 1e-9, 1e-12)[0], not ({0, 1} & idx))
    changed = ints[:]
    changed[100], changed[200] = changed[200] + 1, changed[100] - 1
    expect("integer vectors differing, sum preserved", ok(changed, s_i, 0, 0, exact=True), False)
    expect("length", ok(floats[:-1], s_f), False)
    expect("nan count", ok(floats, s_n), False)
    regrouped = groups[:]
    regrouped[0] = (0, 1, 2)
    expect("one group differs", ok(regrouped, s_g, 0, 0, exact=True), False)
    # Groups are held row by row: the same members regrouped, a member moved where the sample does
    # not look, and a distance row with an unreachable pair (the hash survives the infinity).
    frows = [tuple(rng.random() * 10 for _ in range(3)) for _ in range(3000)]
    s_r = sized.summarize(frows)
    free = [i for i in range(3000) if i not in set(s_r["idx"])]
    moved = frows[:]
    moved[free[0]] = (moved[free[0]][1], moved[free[0]][0], moved[free[0]][2])
    expect("equal float groups", ok(frows, s_r), True)
    expect("two members of an unsampled group exchanged", ok(moved, s_r), False)
    resized = frows[:]
    resized[free[1]], resized[free[2]] = resized[free[1]] + resized[free[2]][:1], resized[free[2]][1:]
    expect("group sizes moved between unsampled groups", ok(resized, s_r), False)
    dist = [tuple(float(rng.randrange(1, 9)) for _ in range(30)) for _ in range(2000)]
    dist[5] = (math.inf,) + dist[5][1:]
    s_d = sized.summarize(dist)
    expect("groups with an infinity keep their hash", "sha" in s_d, True)
    dfree = [i for i in range(2000) if i not in set(s_d["idx"])]
    off = dist[:]
    off[dfree[0]] = (off[dfree[0]][0] + 1,) + off[dfree[0]][1:]
    off[dfree[1]] = (off[dfree[1]][0] - 1,) + off[dfree[1]][1:]
    expect("equal distance rows exact", ok(dist, s_d, 0, 0, exact=True), True)
    expect("distance rows differing off the sample, sum kept (hash)", ok(off, s_d, 0, 0, exact=True), False)
    expect("the same with a tolerance (projections)", ok(off, s_d), False)
    expect("ge accepts equal", ok(floats, s_f, mode="ge"), True)
    lowered = [x - 1.0 for x in floats]
    expect("ge rejects lower", ok(lowered, s_f, mode="ge"), False)
    expect("le accepts lower", ok(lowered, s_f, mode="le"), True)
    expect("inf kept apart", sized.summarize([1.0, math.inf])["pinf"], 1)
    expect("sample positions depend on n only", sized.sample_indices(n), sorted(idx))
    # A pack of a real network records the file it was computed on; another file makes it stale.
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        sized.write_pack("t", "real", "v", {}, {}, root, source_sha256="aa")
        sized.write_pack("t", "gen", "v", {}, {}, root)
        real, gen_ = sized.read_pack("t", "real", root), sized.read_pack("t", "gen", root)
        expect("pack records its source", real.get("source_sha256"), "aa")
        expect("generated pack records none", "source_sha256" in gen_, False)
        expect("pack on the pinned file is current", sized.stale(real, "aa"), False)
        expect("pack on another file is stale", sized.stale(real, "bb"), True)
        expect("pack with no record is stale for a real network", sized.stale(gen_, "aa"), True)
        expect("generated fixture has no pin to be stale against", sized.stale(gen_, None), False)
        expect("no pack is not stale", sized.stale(None, "aa"), False)
        sized.write_pack("t", "named", "v", {}, {}, root, graph_sha256="g1")
        named = sized.read_pack("t", "named", root)
        expect("a pack on the same graph is current", sized.stale(named, None, "g1"), False)
        expect("a pack on another graph is stale (a changed seed)", sized.stale(named, None, "g2"), True)
        expect("a pack that names no graph is not called stale", sized.stale(gen_, None, "g1"), False)
    for p in problems:
        print("FAIL", p)
    print(f"{len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
