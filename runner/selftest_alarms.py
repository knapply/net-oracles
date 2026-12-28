"""The selftest's plants of single alarms: one planted fault per check, each expecting the exact
check that must see it.

The plants of runner/selftest.py run faults through the whole executor; several of the judge's
checks stand behind another check there (an edge digest also sees a lost node; a sum also sees a
moved maximum), so removing one of them changed no plant. Each plant here builds the one input that
a single check is for and requires that check's own answer: the outcome and, where two checks could
give the same outcome, the words of the check. `scripts/mutation_campaign.py` removes or weakens
each alarm in turn and requires a plant to miss; a mutation that no plant misses fails the campaign.

    J*   the judge's comparison and verdict (runner/judge.py)
    L*   the load proof (runner/run.py) and the layered checks (runner/layers.py)
    Z*   the sized summary comparison (runner/sized.py), check by check

Each function returns [(pid, expect, got, note, ok)].
"""
import math
import random

from runner import cells, config, judge as judgemod, layers, plan as planmod, run as runmod, schema, \
    sized as sizedmod
from runner.schema import Outcome

REL = {"abs": 0.0, "rel": 1e-9}


def _row(pid, expect, got, note):
    return (pid, str(expect), str(got), note, str(expect) == str(got))


# ------------------------------------------------------------------ the judge

def _judged(ours, ref, tol=REL, undefined=False):
    """The outcome the judge gives one verify row: the candidate's vector `ours` against the
    reference value `ref` (judge.judge on a one-row plan and a planted record)."""
    j = planmod.Judgement(id="row", kind="verify", subject="s", ref={"value": list(ref)}, tol=dict(tol),
                          undefined=undefined)
    name = schema.values_digest(ours)
    rec = {"key": "s", "status": "ok", "detail": "", "value": {"len": len(ours), "blob": name}}
    v = judgemod.judge(planmod.Plan([], [j]), {"s": rec}, {name: list(ours)}.get, {})
    return v


def judge_plants():
    out = []
    inf, nan = math.inf, math.nan
    base = [2.0, 3.0, 5.0, 1.0]
    # an infinity is no number within a relative tolerance of a finite one (rel * inf is inf)
    got = _judged([inf] + base[1:], base).rows[0]
    out.append(_row("JIF", "mismatch.value", got.outcome, "an infinite answer, a finite reference, rel 1e-9"))
    # with a unit part: without one the comparison's 0 * inf is NaN, and no number is below it either
    got = _judged(base, [inf] + base[1:], tol={"abs": 0.0, "rel": 1e-9, "unit_rel": 1e-9}).rows[0]
    out.append(_row("JFI", "mismatch.value", got.outcome, "a finite answer, an infinite reference, rel 1e-9"))
    same = _judged([inf, -inf] + base, [inf, -inf] + base).rows[0]
    flip = _judged([-inf] + base, [inf] + base).rows[0]
    out.append(_row("JII", "match, mismatch.value", f"{same.outcome}, {flip.outcome}",
                    "an infinity equals itself, not its negative"))
    # NA (not available) and NaN (not a number) are two answers
    got = _judged([cells.NA] + base[1:], [nan] + base[1:]).rows[0]
    ctl = _judged([nan] + base[1:], [nan] + base[1:]).rows[0]
    out.append(_row("JNA", "mismatch.value, match", f"{got.outcome}, {ctl.outcome}", "NA where the reference has NaN"))
    # the reference's values in another order
    got = _judged([3.0, 2.0, 5.0, 1.0], base).rows[0]
    out.append(_row("JPM", "mismatch.permuted", got.outcome, "the reference's values in another order"))
    # a declared-undefined row: NaN of the reference's length is the agreed answer, NaN of another is not
    got = _judged([nan] * 5, base, undefined=True).rows[0]
    ctl = _judged([nan] * 4, base, undefined=True).rows[0]
    out.append(_row("JUL", "mismatch.shape, undefined", f"{got.outcome}, {ctl.outcome}",
                    "undefined row, NaN of another length"))
    # a verdict passes only on rows: none planned, or fewer judged than planned, passes nothing
    one = _judged(base, base)
    none = judgemod.judge(planmod.Plan([], []), {}, {}.get, {})
    out.append(_row("J0", "False (True with its one row)", f"{none.passed} ({one.passed} with its one row)",
                    "a plan with no row passes nothing"))
    short = judgemod.Verdict(list(one.rows), 2, 1)
    out.append(_row("JRJ", "False", short.passed, "2 rows planned, 1 judged and passing"))
    return out


def flat_plants():
    """A vector with no variation against a reference with variation, through the verify lane's
    own row comparison (verify.row_raw) at a tolerance wider than the reference's whole range."""
    from runner import verify
    out = []
    tol = {"abs": 0.04, "rel": 0.0}
    meta = {"special": None, "mode": "values", "other_side": None}
    ref = [0.31, 0.30, 0.33, 0.32, 0.30, 0.31]
    mean = [sum(ref) / len(ref)] * len(ref)
    got = verify.row_raw(meta, mean, ref, tol)[0]
    out.append(_row("JCV", "mismatch.value", got, "the reference's mean at every index, each within the tolerance"))
    near = [mean[0]] * 5 + [mean[0] + 1e-3]
    out.append(_row("JCA", "match", verify.row_raw(meta, near, ref, tol)[0],
                    "the same with one value 0.001 away: it varies, the tolerance decides"))
    flat_ref = [mean[0] + d for d in (0.0, 2e-10, -3e-10, 1e-10, 0.0, 4e-10)]
    out.append(_row("JCH", "match", verify.row_raw(meta, mean, flat_ref, tol)[0],
                    "a reference that varies by a solver's residue only (4e-10)"))
    # a reference that is itself an estimate: its own sampling error is no variation, more is
    rec = {"draws": 4000, "reference": 10000, "z": 5.0}
    sampled = dict(meta, sampled_reference=rec)
    noise = verify.reference_noise(rec, ref)
    out.append(_row("JCD", "match", verify.row_raw(sampled, mean, ref, tol)[0],
                    f"the reference an estimate from 10000 draws: its spread 0.03 is within its error ({noise:.3f})"))
    wide = [0.30, 0.29, 0.335, 0.32, 0.30, 0.31]
    rec2 = {"draws": 4000, "reference": 1000000, "z": 5.0}
    got = verify.row_raw(dict(meta, sampled_reference=rec2), [sum(wide) / 6] * 6, wide, tol)[0]
    out.append(_row("JCE", "mismatch.value", got,
                    f"an estimate from 1000000 draws varies by 0.045, its error gives {verify.reference_noise(rec2, wide):.4f}"))
    # a right constant beside a solver's residue inside the row's tolerance, and a last-bit nudge of either answer
    solver, residue = {"abs": 0.0, "rel": 1e-5}, [0.2 + 5e-7, 0.2 - 5e-7, 0.2, 0.2, 0.2]
    nudged = lambda c, n: [c + 1e-12] + [c] * (n - 1)
    got = [verify.row_raw(meta, v, residue, solver)[0] for v in ([0.2] * 5, nudged(0.2, 5))]
    out.append(_row("JCN", "match, match", ", ".join(got), "the constant answer to a nearly constant reference, and nudged"))
    got = [verify.row_raw(meta, v, ref, tol)[0] for v in (mean, nudged(mean[0], 6))]
    out.append(_row("JCF", "mismatch.value, mismatch.value", ", ".join(got),
                    "a constant for a reference that varies, and the same nudged by 1e-12"))
    # a reference that is one value throughout and equals zero within the tolerance tells no answer from none
    got = ["told" if not judgemod.cannot_tell(v, v, t) else "not told" for v, t in ((0.03, tol), (0.05, tol), (0.0, tol))]
    out.append(_row("JCZ", "not told, told, told", ", ".join(got), "the constant 0.03 at 0.04, 0.05 at 0.04, and zero itself"))
    summ = {"kind": "float", "n": 6, "min": 0.30, "max": 0.33}
    why = judgemod.flat_against_varied(mean, summ["min"], summ["max"])
    out.append(_row("JCS", "refused", "refused" if why else "accepted", "the same against a summary's extremes"))
    return out


def verdict_plants():
    """When a gate with no failing row is still no pass (verify.not_a_pass), each limit alone."""
    from runner import verify
    out = []

    def code(**kw):
        groups = dict({g: {} for g in verify.GROUPS + ("failed",)}, **{g: {"x": n} for g, n in kw.items()})
        return verify.exit_code(True, True, groups)
    out.append(_row("JGO", "0, 3", f"{code(agreed=90, own_tested=10)}, {code(agreed=89, own_tested=11)}",
                    "the candidate's own conventions on a tenth of the rows, and on more"))
    out.append(_row("JGW", "3", code(agreed=99, own_untested=1), "one row on its author's word"))
    m = {"decl": "differs", "waiver": "file", "special": None, "mode": "values", "has_golden": True, "own_listed": [],
         "own_reading": [{"scale": 2}]}
    cls = verify.settle(m, [2.0, 4.0], [1.0, 2.0], REL, {"relation": "differs", "values": [2.0, 4.0]}, None)[2]
    out.append(_row("JGL", "own_unlisted, own_untested", f"{cls}, {verify.row_group(cls, m)[0]}",
                    "a reading that holds and that the manifest does not know"))
    out.append(_row("JGN", "3", code(manifest=5, not_judged=5), "no row agrees with an established answer"))
    out.append(_row("JGD", "0, 3", f"{code(agreed=50, declined=50)}, {code(agreed=49, declined=51)}",
                    "half of the rows declined, and more"))
    return out


def timing_plants():
    """The timing proofs on planted records (judge.timing_proof): pure, so the machine's load cannot
    move them."""
    cfg = config.load()
    c = cfg["timing"]

    def rec(inner=1.0, outer=None, cpu=None, fetch=0.0, n=4):
        outer = inner + c["clock_abs_s"] / 2 if outer is None else outer
        return {"timing": {"inner_s": [inner], "outer_s": [outer], "cpu_s": [outer if cpu is None else cpu],
                           "fetch_s": fetch, "loops": 1, "noop_s": None}, "value": {"len": n}}
    out = [_row("JT0", None, judgemod.timing_proof(rec(), cfg), "a clean timing record passes every proof")]
    wall = max(1.0, 2 * c["threads_min_wall_s"])
    out.append(_row("JTT", "threads", judgemod.timing_proof(
        rec(wall, cpu=wall * (1 + 2 * c["threads_margin"]) + wall), cfg, threads=1),
        "CPU time of two threads on a one-thread row"))
    out.append(_row("JTI", "clock", judgemod.timing_proof(rec(1.0, outer=1.0 - 4 * c["inner_over_outer_s"]), cfg),
                    "the reported time exceeds the time observed"))
    over = 2 * max(c["clock_abs_s"], c["clock_rel"] * 1.0)
    out.append(_row("JTO", "clock", judgemod.timing_proof(rec(1.0 - over, outer=1.0), cfg),
                    "work outside the reported time"))
    out.append(_row("JTF", "clock", judgemod.timing_proof(
        rec(fetch=2 * (c["fetch_base_s"] + c["fetch_per_byte_s"] * 32)), cfg),
        "the fetch takes longer than its bytes allow"))
    return out


# ------------------------------------------------------------------ the load proof

def load_plants():
    """Each fact of the load proof named by itself (run.check_load): the plants of the executor
    (P5*, V5*) expect `wrong_input`, which the edge digest alone would give them."""
    g = {"n": 6, "m": 7}
    good = {"loaded_n": 6, "loaded_m": 7, "degree_digest": "d", "edge_digest": "e"}
    out = []
    for pid, change, words, note in (
            ("LN", {"loaded_n": 5}, "nodes 5 != 6", "the tool reports a node fewer"),
            ("LM", {"loaded_m": 6}, "edges 6 != 7", "the tool reports an edge fewer"),
            ("LD", {"degree_digest": "x"}, "degree digest differs", "another degree sequence"),
            ("LE", {"edge_digest": "x"}, "edge digest differs", "another edge list")):
        try:
            runmod.check_load(dict(good, **change), g, "d", "e")
            got = "accepted"
        except runmod.CellFail as f:
            got = f"{f.status}: {f.detail}"
        out.append((pid, f"wrong_input naming: {words}", got, note,
                    got.startswith("wrong_input") and words in got and got.count(";") == 0))
    try:
        runmod.check_load(dict(good), g, "d", None)
        got = "accepted"
    except runmod.CellFail as f:
        got = f"{f.status}: {f.detail}"
    out.append(("LX", "wrong_input: no edge digest", got, "a graph with no edge digest cannot be proved",
                got.startswith("wrong_input") and "no edge digest" in got))
    return out


# ------------------------------------------------------------------ the layers

def _prop(g, lab, name, **spec):
    spec = dict({"objective": "modularity", "properties": [name]}, **spec)
    return {n: (ok, detail) for n, ok, detail in layers.property_checks(g, [float(x) for x in lab], spec)}


def layer_plants():
    """Layer (b) property by property, and the two tests of layer (c) each alone: a partition with
    exactly the defect the property is for, next to the partition without it."""
    out = []
    two_tri = [(0, 1), (1, 2), (0, 2), (3, 4), (4, 5), (3, 5), (2, 3)]
    g = layers.SimpleGraph(6, two_tri)
    good = [0, 0, 0, 1, 1, 1]
    # a group in two pieces: nodes 0 and 5 share a label with no path inside the group
    path = layers.SimpleGraph(4, [(0, 1), (1, 2), (2, 3)])
    bad, ok = _prop(path, [0, 1, 1, 0], "connected"), _prop(path, [0, 0, 1, 1], "connected")
    out.append(_row("LCN", "False, True", f"{bad['connected'][0]}, {ok['connected'][0]}", "a group that falls in pieces"))
    # one node move short of a local optimum: node 2 left in the other triangle
    bad, ok = _prop(g, [0, 0, 1, 1, 1, 1], "node_optimal"), _prop(g, good, "node_optimal")
    out.append(_row("LNO", "False, True", f"{bad['node_optimal'][0]}, {ok['node_optimal'][0]}",
                    "one node move short of a local optimum"))
    # one merge short: a triangle held as a pair and a single node
    bad, ok = _prop(g, [0, 0, 2, 1, 1, 1], "merge_optimal"), _prop(g, good, "merge_optimal")
    out.append(_row("LMO", "False, True", f"{bad['merge_optimal'][0]}, {ok['merge_optimal'][0]}",
                    "one merge short of a local optimum"))
    # a label that is not the most frequent among the node's neighbours
    p3 = layers.SimpleGraph(3, [(0, 1), (1, 2)])
    bad, ok = _prop(p3, [0, 1, 0], "dominant"), _prop(p3, [0, 0, 0], "dominant")
    out.append(_row("LDM", "False, True", f"{bad['dominant'][0]}, {ok['dominant'][0]}",
                    "a label not dominant among the neighbours"))
    # exactly k groups
    bad, ok = _prop(g, good, "groups_k", k=3), _prop(g, good, "groups_k", k=2)
    out.append(_row("LGK", "False, True", f"{bad['groups_k'][0]}, {ok['groups_k'][0]}", "two groups where k = 3 are due"))
    # a label that is no finite number, and a label missing: no partition
    nan = layers.property_checks(g, [0.0, 0.0, math.nan, 1.0, 1.0, 1.0], {"properties": []})[0]
    inf = layers.property_checks(g, [0.0, 0.0, math.inf, 1.0, 1.0, 1.0], {"properties": []})[0]
    short = layers.property_checks(g, [0.0, 0.0, 0.0, 1.0, 1.0], {"properties": []})[0]
    fine = layers.property_checks(g, [float(x) for x in good], {"properties": []})[0]
    out.append(_row("LFL", "False, False, True", f"{nan[1]}, {inf[1]}, {fine[1]}", "a NaN or infinite label"))
    out.append(_row("LLN", "False", short[1], "a label fewer than nodes"))
    # layer (c): a shift of a continuous statistic is the Kolmogorov-Smirnov test's (every outcome is
    # rare, the chi-square test has nothing to pool), and two samples on interleaved outcomes are
    # the chi-square test's (their distribution functions never part by more than one step)
    rng = random.Random(4)
    a = [rng.random() for _ in range(200)]
    b = [rng.random() + 0.4 for _ in range(200)]
    t = {name.split("[")[0]: p for name, _s, p in layers.two_sample(a, b)}
    out.append(("LKS", "ks p < 1e-6, chi2 p > 0.05", f"ks p {t['ks']:.3g}, chi2 p {t['chi2']:.3g}",
                "a shifted continuous statistic", t["ks"] < 1e-6 and t["chi2"] > 0.05))
    a = [float(2 * (i % 10)) for i in range(200)]
    b = [float(2 * (i % 10) + 1) for i in range(200)]
    t = {name.split("[")[0]: p for name, _s, p in layers.two_sample(a, b)}
    out.append(("LCH", "chi2 p < 1e-6, ks p > 0.05", f"chi2 p {t['chi2']:.3g}, ks p {t['ks']:.3g}",
                "interleaved outcomes", t["chi2"] < 1e-6 and t["ks"] > 0.05))
    return out


# ------------------------------------------------------------------ the sized summaries

SUMMARY_N = 6400


def _spread(n=SUMMARY_N, seed=9):
    """n distinct values rank + 0.5 in a seeded order: every order statistic is one element."""
    vals = [i + 0.5 for i in range(n)]
    random.Random(seed).shuffle(vals)
    return vals


def summary_plants():
    """summary_agree check by check: for each, a vector that only that check stands against (the
    checks after it would pass it), compared with a summary without projections unless the plant
    is of the projections, and required to fail with that check's words."""
    out = []
    x = _spread()
    n = len(x)
    full = sizedmod.summarize(x)
    plain = {k: v for k, v in full.items() if k not in ("proj", "nonfin")}     # no projections
    at = {v: i for i, v in enumerate(x)}
    sampled = set(full["idx"])
    special = {at[v] for v in full["q"] + full["top"]} | {at[full["min"]], at[full["max"]]}
    free = [i for i in range(n) if i not in sampled and i not in special]
    wide = (0.0, 1e-2)            # rel, abs: the sum may move by n * abs = 64, one value by 0.01

    def detail(ours, theirs, rel, abs_, **kw):
        ok, why, _shape = sizedmod.summary_agree(ours, theirs, rel, abs_, **kw)
        return "agrees" if ok else why

    def plant(pid, words, got, note):
        out.append((pid, f"refused: {words}", got[:70], note, words in got))

    def moved(i, d):
        y = list(x)
        y[i] += d
        return y
    out.append(_row("Z0", "agrees", detail(x, plain, *wide), "the vector itself agrees with its summary"))
    # the sum: one value off the sample, off every order statistic, at a tight tolerance
    plant("ZSU", "sum ", detail(moved(free[0], 0.4), plain, 1e-12, 0.0), "a value moved where only the sum looks")
    # the extremes, the order statistics and the top values: within the sum's allowance each
    plant("ZMX", "max ", detail(moved(at[full["max"]], 0.4), plain, *wide), "the largest value moved")
    plant("ZMN", "min ", detail(moved(at[full["min"]], -0.4), plain, *wide), "the smallest value moved")
    plant("ZQ", "q[5] ", detail(moved(at[full["q"][5]], 0.4), plain, *wide), "the median moved")
    plant("ZTP", "top[1] ", detail(moved(at[full["top"][1]], 0.4), plain, *wide), "the second largest value moved")
    # a sampled position
    pos = next(i for i in full["idx"] if i not in special)
    plant("ZSA", f"index {pos}: ", detail(moved(pos, 0.4), plain, *wide), "a sampled value moved")
    # the counts of NaN and of each infinity
    for pid, v, words, note in (("ZNA", math.nan, "nan count 1 against 0", "a NaN added off the sample"),
                                ("ZPI", math.inf, "pinf count 1 against 0", "an infinity added off the sample"),
                                ("ZNI", -math.inf, "ninf count 1 against 0", "a negative infinity added off the sample")):
        y = list(x)
        y[free[1]] = v
        plant(pid, words, detail(y, plain, *wide), note)
    # the positions of the values that are no finite number: one infinity moved, its count kept
    xi = list(x)
    xi[free[2]] = math.inf
    yi = list(x)
    yi[free[3]] = math.inf
    yi[free[2]], yi[free[3]] = x[free[3]], math.inf
    yi = list(x)
    yi[free[3]] = math.inf                                # the infinity sits at another position
    plant("ZNP", "positions of NaN or infinite", detail(yi, sizedmod.summarize(xi), 0.0, 1e4),
          "an infinity at another position")
    # the projections: a value moved by more than its tolerance where the sum still allows it
    plant("ZPJ", "element by element", detail(moved(free[4], 4.0), full, *wide), "a value moved, seen by the projections alone")
    # whole numbers compared exactly: two values exchanged off the sample (the hash)
    ints = [float(v - 0.5) for v in x]
    si = sizedmod.summarize(ints)
    yi = list(ints)
    yi[free[5]], yi[free[6]] = yi[free[6]], yi[free[5]]
    plant("ZIH", "integer vectors differ (sha256", detail(yi, {k: v for k, v in si.items() if k != "proj"}, 0.0, 0.0,
                                                           exact=True), "whole numbers exchanged off the sample, exact")
    plant("ZLN", "length ", detail(x[:-1], plain, *wide), "a value fewer")
    # groups (a distance matrix by rows): the sizes of the groups, the members, an infinity kept in the hash
    rng = random.Random(12)
    rows = [tuple(rng.random() * 10 for _ in range(3)) for _ in range(3000)]
    sg = sizedmod.summarize(rows)
    gfree = [i for i in range(len(rows)) if i not in set(sg["idx"])]
    y = list(rows)
    y[gfree[0]], y[gfree[1]] = y[gfree[0]] + y[gfree[1]][:1], y[gfree[1]][1:]
    plant("ZGL", "group sizes differ", detail(y, sg, 1e-9, 1e-12), "a member moved to the next group, off the sample")
    y = list(rows)
    y[gfree[2]] = (y[gfree[2]][1], y[gfree[2]][0], y[gfree[2]][2])
    plant("ZGP", "group members", detail(y, sg, 1e-9, 1e-12), "two members of a group exchanged, off the sample")
    # one member far off, off the sample, compared with a summary without projections: only the sum of the members sees it
    y = list(rows)
    y[gfree[3]] = (y[gfree[3]][0] + 40.0,) + y[gfree[3]][1:]
    plant("ZGS", "sum ", detail(y, {k: v for k, v in sg.items() if k not in ("proj", "nonfin")}, 1e-9, 1e-12),
          "a member of a group moved where only the sum looks")
    # a limit on every index against a summary, which says nothing on one side of the values it does not hold
    from runner import verify
    low = [v if i in sampled else -1e30 for i, v in enumerate(x)]
    got = [verify.row_raw({"special": s, "mode": "values", "summary": full, "sized": True}, y, [], {"abs": 0.0, "rel": 1e-9})[0]
           for s, y in (("le", low), ("ge", [-v for v in low]), ("ge", x))]
    out.append(_row("ZUR", "undecided, undecided, undecided", ", ".join(got), "one-sided rows against a sample of the values"))
    dist = [tuple(float(rng.randrange(1, 9)) for _ in range(30)) for _ in range(2000)]
    dist[5] = (math.inf,) + dist[5][1:]
    sd = sizedmod.summarize(dist)
    dfree = [i for i in range(len(dist)) if i not in set(sd["idx"])]
    y = list(dist)
    y[dfree[0]] = (y[dfree[0]][0] + 1,) + y[dfree[0]][1:]
    y[dfree[1]] = (y[dfree[1]][0] - 1,) + y[dfree[1]][1:]
    got = detail(y, sd, 0.0, 0.0, exact=True)
    out.append(("ZGH", "refused: groups differ (sha256", got[:70], "distance rows with an unreachable pair, exact",
                "sha" in sd and "groups differ (sha256" in got))
    y = list(dist)
    y[dfree[2]] = (math.inf,) + y[dfree[2]][1:]
    plant("ZGC", "pinf count 2 against 1", detail(y, sd, 1e-9, 0.0), "one more unreachable pair in a group")
    y = list(dist)
    y[5], y[dfree[40]] = (dist[dfree[40]][0],) + dist[5][1:], (math.inf,) + dist[dfree[40]][1:]
    got = detail(y, {k: v for k, v in sd.items() if k != "sha"}, 1.0e-2, 1e3)
    plant("ZGN", "positions of NaN or infinite group members", got, "the unreachable pair in another group")
    return out
