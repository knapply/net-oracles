"""`python3 -m runner randomized`: the layered checks of the randomized measures (harness/randomized.md).

    python3 -m runner randomized --candidate DIR [--refs DIR | --pack FILE --pack-sha256 HEX]
    python3 -m runner randomized --references [--refs DIR]          # reference tools against each other
    python3 -m runner randomized --candidate DIR --write-expect       # pin the answers' digests
    python3 -m runner randomized --candidate DIR --base COPY [--accept-expect-change]
                                     # held to a protected copy of entries.toml, pin.toml and expect/
    python3 -m runner randomized --candidate DIR --mutate [all|one]   # the mutation run

A manifest entry with a `randomized:` block is judged here, for the candidate entries.toml maps it
in [randomized] (an entry with a seed sample) or [verify] (determinism only). Per fixture of the
lane (layers.lane_fixture), three cells run the same call with the same seeds in fresh processes:
one thread, one thread again, and THREADS threads. Rows:

    ENTRY/FIXTURE/recompute       (a) on every seed's answer: the reported quality equals the exact
                                  quality of the returned partition within the entry's `tol`
    ENTRY/FIXTURE/partition, /connected, /node_optimal, /merge_optimal, /dominant, /groups_k, /dense
                                  (b) on every seed's answer
    ENTRY/FIXTURE/dist:ORACLE     (c) the sample of each statistic against the oracle's sample (its
                                  golden: one line `quality groups` per seed, the first `seeds`
                                  lines), two tests per statistic and two for answers that
                                  repeat one another (layers.repeats), Holm at the entry's `alpha` over
                                  the entry's whole family (every lane fixture and oracle, whatever
                                  --fixtures selects: family_size); an
                                  oracle side the manifest declares different or undefined on the
                                  fixture is `documented`, not tested
    ENTRY/all/pooled:STATISTIC    (c) all networks of a whole run together, in the same family: refused where the statistic
                                  lies further from every oracle than the oracles do from one another (pooled)
    ENTRY/all/pooled:repeats      (c) the same for answers given twice or three times over, in any order (given_again)
    ENTRY/FIXTURE/law:STATISTIC   not_judged, in place of the statistic's tests: rounding decides its law on this
                                  network (runner/rounding.py, runner/catalog/last_place.tsv), so another processor
                                  gives another law and no candidate is held to it
    ENTRY/FIXTURE/determinism     (d) the three answers are the same bytes, and the same bytes as the
                                  digest the candidate's expect/randomized.tsv pins (written on one
                                  platform with --write-expect, reproduced on every other)

The candidate is asked through its public interface only: `call` (its own spec from entries.toml)
and `seeds`, the list of seeds to run, one answer per seed, each answer a block (its length, then
its values: a label per node, after the reported quality when the entry `returns:
quality_labels`). The candidate's random stream is never replayed (no same-seed comparison with a
reference tool): the seeds only make the candidate's own answers reproducible.

Plants (`--candidate`, unless --no-canaries; runner selftest runs the same on a built-in stub):
the candidate behind runner.adapters.fault_proxy with RQ (the reported quality off by 1e-6), RDIS (a
node moved into a group it does not touch, or a group cut in two, the quality reported honestly), RCONST (every seed
answered with the first seed's answer), RTURN (the second half of the seeds answered with the answers of the first), RUNIF (labels drawn uniformly among the groups the answer
had, quality honest), RWORST (each answer the worst of 20 of the candidate's own: right partitions, a worse
search) and RNOND (the answers of the seeds rotated by a draw from the operating
system: each answer correct, the run not reproducible). Each must be flagged at the row it names.
"""
import argparse
import bisect
import hashlib
import json
import math
import os
import shutil
import sys
import tempfile
import time

from runner import candidate as candmod, cells, config, declared, judge as judgemod, layers, objects as objmod, plan as planmod, \
    references as refs, rounding
from runner.schema import Outcome, Status, blocked

SUBJECT = "candidate"
LANE = "randomized"
MATCH, FAIL, DOC = str(Outcome.match), str(Outcome.mismatch_value), str(Outcome.documented)
DEFAULT_SEEDS = 200
# The lane's seeds start here: far from the small seeds (0, 1, ...) the reference tools' samples are
# drawn with, so a candidate that is one of those tools is not compared with its own draws
SEED0 = 10001
LIMITS = {"wall_s": 900.0}
EXPECT = "randomized.tsv"
# (pid, fault options, the layer rows of which one must fail). A node moved into a group it does not
# touch leaves that group disconnected, and its label not dominant among its neighbours; where the
# entry holds neither property, a group cut in two whose merge gains is not merge-optimal.
PLANTS = (("RQ", {"fault": "RQ"}, ("recompute",)),
          ("RDIS", {"fault": "RDIS"}, ("connected", "dominant", "merge_optimal")),
          ("RCONST", {"fault": "RCONST"}, ("dist",)),
          ("RTURN", {"fault": "RTURN"}, ("dist",)),
          ("RUNIF", {"fault": "RUNIF"}, ("dist",)),
          ("RWORST", {"fault": "RWORST"}, ("dist",)),
          ("RNOND", {"fault": "RNOND"}, ("determinism",)))
WORST_OF = 20                  # of the plant RWORST, and of the worse search that a passing row's reach is stated for
MUTATIONS = {"all": "MUT", "one": "MUT1"}
SPEC_KEYS = {"returns", "objective", "resolution", "weighted", "tol", "properties", "slack", "k",
             "statistics", "seeds", "alpha", "skip_tags", "screen_blocks"}
RETURNS = ("labels", "quality_labels", "value")


# ------------------------------------------------------------------ the specs

def spec_problems(key, spec):
    """What is wrong with an entry's `randomized:` block (harness/check_manifest.py calls this)."""
    r = spec.get("randomized")
    if r is None:
        return [f"{key}: compare: distribution needs a randomized block"] if spec.get("compare") == "distribution" else []
    if not isinstance(r, dict):
        return [f"{key}: randomized must be a mapping"]
    out = [f"{key}: randomized: unknown key {k!r}" for k in sorted(set(r) - SPEC_KEYS)]
    ret = r.get("returns")
    if ret not in RETURNS:
        out.append(f"{key}: randomized.returns must be one of {', '.join(RETURNS)}")
    if ret == "quality_labels" and r.get("objective") not in layers.OBJECTIVES:
        out.append(f"{key}: randomized.returns quality_labels needs an objective of {sorted(layers.OBJECTIVES)}")
    for p in r.get("properties", []):
        if p not in layers.PROPERTIES:
            out.append(f"{key}: randomized: unknown property {p!r}")
        if p in ("node_optimal", "merge_optimal") and r.get("objective") not in ("modularity", "cpm", *layers.FLOWS):
            out.append(f"{key}: randomized: {p} needs objective modularity, cpm or a map equation")
        if p == "dense" and r.get("objective") not in ("modularity", "cpm"):
            out.append(f"{key}: randomized: dense (the Leiden refinement) needs objective modularity or cpm")
        if p == "groups_k" and not isinstance(r.get("k"), int):
            out.append(f"{key}: randomized: groups_k needs an integer k")
    if ret == "value" and (r.get("properties") or r.get("statistics")):
        out.append(f"{key}: randomized: an entry that returns a plain value has determinism only")
    if r.get("statistics"):
        if spec.get("compare") != "distribution":
            out.append(f"{key}: randomized.statistics needs compare: distribution (the goldens are seed samples)")
        for s in r["statistics"]:
            if s not in ("quality", "groups"):
                out.append(f"{key}: randomized: unknown statistic {s!r}")
        if "quality" in r["statistics"] and r.get("objective") not in layers.OBJECTIVES:
            out.append(f"{key}: randomized: the quality statistic needs an objective")
        a = r.get("alpha")
        if not (isinstance(a, float) and 0 < a < 0.05):
            out.append(f"{key}: randomized.alpha must be a family-wise level in (0, 0.05)")
        if not (isinstance(r.get("seeds"), int) and r["seeds"] >= 50):
            out.append(f"{key}: randomized.seeds must be an integer of at least 50")
    if spec.get("compare") == "distribution" and not r.get("statistics"):
        out.append(f"{key}: compare: distribution needs randomized.statistics")
    if not isinstance(r.get("skip_tags", []), list):
        out.append(f"{key}: randomized.skip_tags must be a list of fixture tags")
    return out


def entries(refs_dir):
    """[(area, key, spec)] of the manifest entries with a `randomized:` block."""
    return [(a, k, s) for a, k, s in refs.load_manifest(refs_dir) if s.get("randomized")]


def declared_away(ospec, fixture, tags):
    """The manifest's reason an oracle side is not held on this fixture (differs or undefined), or
    None."""
    for when, on, why in (("differs_when", "differs_on", "reason"),
                          ("undefined_when", "undefined_on", "undefined_reason")):
        spoken = declared.difference_tags(ospec, fixture) if when == "differs_when" else set(ospec.get(when) or [])
        if fixture in (ospec.get(on) or []) or spoken & tags:
            return str(ospec.get(why) or when).strip()
    return None


def reference_blocks(refs_dir, oracle, fixture, key, size=None):
    """An oracle's golden seed sample as blocks of `size` lines, [[(quality, groups)]], or None
    without the file: the first block is the reference sample (seeds 0..size-1), each further whole
    block a fresh draw the references are screened on (reference_rows). Without `size` the whole
    file is one block."""
    vals = refs.parse_golden(os.path.join(refs_dir, "golden", oracle, fixture, key + ".csv"))
    if vals is None:
        return None
    out = []
    for v in vals:
        t = v if isinstance(v, tuple) else (v,)
        out.append(tuple(round(float(x), layers.STAT_DIGITS) for x in t))
    if not size or len(out) <= size:
        return [out]
    return [out[:size]] + [out[i:i + size] for i in range(size, len(out) - size + 1, size)]


def block_size(spec):
    """The lines of an entry's reference sample: its oracles' `seeds` (params)."""
    n = (spec.get("params") or {}).get("seeds")
    return int(n) if isinstance(n, int) and n > 0 else None


def reference_sample(refs_dir, oracle, fixture, key, size=None):
    """[(quality, groups)] of an oracle's reference sample (the first `size` lines of its golden
    seed sample; every line without `size`), or None without the file."""
    blocks = reference_blocks(refs_dir, oracle, fixture, key, size)
    return None if blocks is None else blocks[0]


def seeds_side(refs_dir, manifest, ospec, fixture, tags):
    """(entry of seed samples, its oracle, law) of an oracle side of a mean over seeds (its
    `seed_sample: ENTRY/ORACLE`), or None without a sample on this fixture. law: `same`, `declared` (the
    manifest declares it different there) or `own` (declared, and the side's `own_law` names the
    finding with the cause)."""
    link = (ospec or {}).get("seed_sample")
    if not link:
        return None
    key, oracle = link.split("/")
    side = ((manifest.get(key) or {}).get("oracles") or {}).get(oracle)
    if side is None or fixture in (side.get("undefined_on") or []) or set(side.get("undefined_when") or []) & tags \
            or reference_sample(refs_dir, oracle, fixture, key) is None:
        return None
    law = "same" if not declared_away(side, fixture, tags) else "own" if side.get("own_law") else "declared"
    return key, oracle, law


def seeds_entry(refs_dir, manifest, ospec, fixture, tags):
    """The entry of seed samples that judges a candidate against this side on this fixture in place of
    the window on the mean, or None: where the side's law is declared different with no cause of
    its own named, the window stays the only comparison."""
    got = seeds_side(refs_dir, manifest, ospec, fixture, tags)
    return got[0] if got and got[2] != "declared" else None


def seed_pair(refs_dir, manifest, spec, a, b, fixture, tags):
    """(the seeds entry's spec, a's sample, b's sample, the sides that follow a law of their own),
    each sample flat, when the laws of the seeds judge the oracle sides a and b of `spec` on this
    fixture, so that the window on their means does not (harness/randomized.md, "The windows on a mean
    quality"); else None."""
    oracles = spec.get("oracles") or {}
    got = {o: seeds_side(refs_dir, manifest, oracles.get(o), fixture, tags) for o in (a, b)}
    if None in got.values() or got[a][0] != got[b][0]:
        return None
    own = [o for o in (a, b) if got[o][2] == "own"]
    if not own and any(g[2] == "declared" for g in got.values()):
        return None
    seeds = manifest[got[a][0]]
    samples = [refs.mode_values(refs.reference_block(refs.parse_golden(refs.golden_path(
        refs_dir, got[o][1], fixture, got[o][0])), seeds), "distribution") for o in (a, b)]
    return (seeds, *samples, own)


# ------------------------------------------------------------------ planning

def lane_fixtures(refs_dir, spec):
    from runner import verify
    out = {}
    weighted = bool((spec.get("randomized") or {}).get("weighted"))
    for gid, g in verify.corpus(refs_dir).items():
        if not verify.applies(spec, g):
            continue
        if set(g["tags"]) & set((spec.get("randomized") or {}).get("skip_tags", [])):
            continue
        if layers.lane_fixture(g["tags"], weighted, g["weighted"]):
            out[gid] = g
    return out


def threads_for(cand):
    from runner import portable
    return max([2, portable.usable_cpus()] + [int(t) for t in (cand.threads or [1])])


def build_spec(cand, refs_dir, tool=None, only=None, fixtures=None, seeds=None, threads=None, first=None):
    """(plan spec, [(row base, key, fixture, spec, call, seeds, [cell ids])]) for the candidate (or
    the plan tool `tool`, given as {name: plan tool})."""
    tool = tool or {SUBJECT: cand.tool()}
    tname = next(iter(tool))
    # three tools of one command: the session executor runs each in processes of its own, so the
    # repeat and the run with more threads start fresh
    variants = (("t1", tname, {"threads": 1}), ("t1b", tname + "~repeat", {"threads": 1, "repeat": 2}))
    tools = {tname: tool[tname], tname + "~repeat": tool[tname]}
    graphs, rows, groups = {}, [], []
    threads = threads or threads_for(cand)
    variants += ((f"t{threads}", tname + "~threads", {"threads": threads}),)
    tools[tname + "~threads"] = tool[tname]
    rand_map = dict(getattr(cand, "randomized_entries", {}) or {})
    for _area, key, spec in entries(refs_dir):
        if only and key not in only:
            continue
        r = spec["randomized"]
        if r["returns"] == "value":
            call = cand.verify_entries.get(key)
            sd = None
        else:
            call = rand_map.get(key)
            sd = list(range(first or SEED0, (first or SEED0) + int(seeds or r.get("seeds", DEFAULT_SEEDS))))
        if call is None:
            continue
        for gid, g in sorted(lane_fixtures(refs_dir, spec).items()):
            if fixtures and gid not in fixtures:
                continue
            graphs[gid] = g
            settings = ({"call": call, "mode": spec.get("compare", "values"), "fixture": gid} if sd is None
                        else {"call": call, "seeds": sd, "fixture": gid})
            base = f"{tname}/{key}/{gid}"
            ids = []
            for tag, tn, work in variants:
                rid = f"{base}#{tag}"
                rows.append({"id": rid, "tool": tn, "graph": gid, "entry": key, "settings": settings,
                             "work": work, "lane": LANE, "judge": "randomized", "limits": LIMITS})
                ids.append(rid)
            groups.append((base, key, gid, spec, call, sd, ids))
    gspec = {gid: {k: v for k, v in g.items() if k not in ("tags", "meta_sha256")} for gid, g in graphs.items()}
    return {"tools": tools, "graphs": gspec, "rows": rows}, groups


# ------------------------------------------------------------------ judging

def _graph(refs_dir, gid, g, weighted, cache):
    k = (gid, weighted)
    if k not in cache:
        og = objmod.Graph.from_csv(g["path"], g["n"], g["directed"], g["weighted"])
        cache[k] = layers.SimpleGraph.from_objects_graph(og, weighted)
    return cache[k]


def rare(key, name, bad, n, rates):
    """(outcome, what to add to the detail) of a property that `bad` of a candidate's n answers fail. An answer that
    can be improved is never right. Where an established library's own answers fail the same property of the entry, a
    candidate that does so no more often (Fisher's exact test, one-sided) differs for that documented reason; above
    it, or where no library fails, it is wrong."""
    x = rates.get((key, name))
    if x is None:
        return FAIL, ""
    p = rounding.more_often(bad, n, x["failures"], x["seeds"])
    told = f"{x['tool']} on {x['network']}, {x['system']}: {x['failures']} of {x['seeds']}, {x['finding']}; one-sided p {p:.2g}"
    if p > rounding.RARE_ALPHA:
        return DOC, f"; no more often than an established library ({told})"
    return FAIL, f"; more often than any established library ({told}, under {rounding.RARE_ALPHA})"


def grouping(labels):
    """A partition whatever its groups are called: a digest of the labels, numbered as they are met."""
    names = {}
    return hashlib.sha256(" ".join(str(names.setdefault(x, len(names))) for x in labels).encode()).hexdigest()[:16]


def judge_group(refs_dir, group, recs_by_id, blobs, gcache, corpus, pins=None, rates=None):
    """Rows of one (entry, fixture) except the distribution rows, and the candidate's sample per
    statistic ({stat: [values]}) for them (None when no answer could be read)."""
    base, key, gid, spec, call, sd, ids = group
    rates = rounding.worst_rates() if rates is None else rates
    r = spec["randomized"]
    rows = []
    recs = [recs_by_id.get(i) for i in ids]
    first = recs[0]
    if first is None or first["status"] != Status.ok:
        why = "no record" if first is None else first["detail"]
        st = blocked(first["status"]) if first is not None else str(Outcome.missing)
        return [judgemod.Row(f"{base}/answer", LANE, st, why)], None
    vals = [judgemod._values(x, blobs) if x is not None and x["status"] == Status.ok else None for x in recs]
    # (d) determinism: the three answers, and the pinned digest
    digests = [layers.determinism_digest(v) if v is not None else None for v in vals]
    if any(d is None for d in digests):
        bad = [ids[i].split("#")[1] for i, d in enumerate(digests) if d is None]
        rows.append(judgemod.Row(f"{base}/determinism", LANE, FAIL, "no answer from " + ", ".join(bad)))
    elif len(set(digests)) > 1:
        rows.append(judgemod.Row(f"{base}/determinism", LANE, FAIL,
                                 "the same seeds and input gave different answers: " + ", ".join(
                                     f"{ids[i].split('#')[1]} {d[:12]}" for i, d in enumerate(digests))))
    elif pins is not None and pins.get((key, gid)) not in (None, digests[0]):
        rows.append(judgemod.Row(f"{base}/determinism", LANE, FAIL,
                                 f"digest {digests[0][:12]} differs from the pinned {pins[(key, gid)][:12]} "
                                 "(expect/randomized.tsv: another platform or build answered otherwise)"))
    elif pins is not None and (key, gid) not in pins:
        rows.append(judgemod.Row(f"{base}/determinism", LANE, FAIL,
                                 "no pinned digest (python3 -m runner randomized --candidate DIR --write-expect)"))
    else:
        rows.append(judgemod.Row(f"{base}/determinism", LANE, MATCH, digests[0][:12]))
    if r["returns"] == "value":
        return rows, None
    g = _graph(refs_dir, gid, corpus[gid], bool(r.get("weighted")), gcache)
    try:
        bs = layers.blocks(vals[0])
        if len(bs) != len(sd):
            raise layers.LayerError(f"{len(bs)} answers for {len(sd)} seeds")
        answers = [layers.split_answer(b, r["returns"], g.n) for b in bs]
    except layers.LayerError as e:
        rows.append(judgemod.Row(f"{base}/answer", LANE, str(blocked(Status.garbage)), str(e)))
        return rows, None
    checks = {}
    for i, (q, lab) in enumerate(answers):
        res = layers.property_checks(g, lab, r)
        if r["returns"] == "quality_labels" and res[0][1]:
            ok, detail = layers.recompute_check(g, lab, q, r)
            res.append(("recompute", ok, detail))
        elif r["returns"] == "quality_labels":
            res.append(("recompute", False, "no partition"))
        for name, ok, detail in res:
            c = checks.setdefault(name, [0, None, 0, None])
            if not ok:
                c[0] += 1
                c[1] = c[1] or f"seed {sd[i]}: {detail}"
            elif detail:                            # passed with a reservation (`dense`: groups not decided)
                c[2] += 1
                c[3] = c[3] or f"seed {sd[i]}: {detail}"
    for name, (bad, detail, noted, note) in checks.items():
        passed = f"{len(answers)} answers" + (f"; {noted} of them with a reservation, the first: {note}" if noted else "")
        outcome, more = rare(key, name, bad, len(answers), rates) if bad else (MATCH, "")
        rows.append(judgemod.Row(f"{base}/{name}", LANE, outcome,
                                 f"{bad} of {len(answers)} answers: {detail}{more}" if bad else passed))
    sample = None
    if r.get("statistics") and checks.get("partition", [1])[0] == 0:
        sample = {s: [layers.statistic(s, g, lab, r) for _q, lab in answers] for s in r["statistics"]}
        sample["answers"] = [grouping(lab) for _q, lab in answers]
    return rows, sample


def judged_statistics(key, spec, gid, path, laws):
    """([statistic that is judged on this network], {statistic: why it is not}, whether the last-place criterion was run
    on this network for every one of them; True where the entry has no resolution to move)."""
    sha, judged, away, run = rounding.digest(path), [], {}, True
    for stat in spec["randomized"]["statistics"]:
        why, known = rounding.not_judged(laws, key, gid, stat, sha)
        run = run and known
        if why:
            away[stat] = why
        else:
            judged.append(stat)
    return judged, away, run or "resolution" not in spec["params"]


def family_size(refs_dir, key, spec, corpus, laws):
    """The number of tests of an entry's distribution family: two per judged statistic and two for repeated answers for every (lane
    fixture, oracle) with a reference sample that the manifest does not declare away, and one per statistic for all networks
    together (where some reference sample of it varies), with the two for answers given again on all of them (AGAIN). It is read
    from the manifest, the references and the last-place table alone, so it does not change with the fixtures a run
    selects or with what the candidate answers."""
    tests, seen = 0, {}
    for gid in lane_fixtures(refs_dir, spec):
        judged = judged_statistics(key, spec, gid, corpus[gid]["path"], laws)[0]
        tags = set(corpus[gid]["tags"]) | {"directed" if corpus[gid]["directed"] else "undirected"}
        for oracle, ospec in (spec.get("oracles") or {}).items():
            if declared_away(ospec or {}, gid, tags) is None and os.path.exists(
                    os.path.join(refs_dir, "golden", oracle, gid, key + ".csv")):
                tests += len(judged) * layers.TESTS_PER_STATISTIC + (layers.REPEAT_TESTS if judged else 0)
                for stat in judged:
                    values = seen.setdefault((stat, oracle), set())
                    size = block_size(spec)
                    si = spec["randomized"]["statistics"].index(stat)
                    values.add(len({t[si] for t in reference_sample(refs_dir, oracle, gid, key, size) if len(t) > si}) > 1)
    varied = len({stat for (stat, _o), several in seen.items() if True in several})
    return tests + varied + (len(AGAIN) if varied else 0)


def not_here_of(row, spec):
    return row.info["judged"] != list(spec["randomized"]["statistics"])


def signature(sample, judged):
    """One outcome per seed: the judged statistics of its answer together."""
    return list(zip(*(sample[stat] for stat in judged)))


ALL = "all"                    # the network of a row that takes every network of the entry together


def pooled(held, stats, blocks_of):
    """[(statistic, {oracle: z}, room)] of an entry's networks taken together: z is the sum over the networks of the rank
    sums of the candidate's sample among its own and the oracle's (layers.rank_shift), in standard deviations. A law that is a little
    off on every network is seen here and on none alone. `room` is how far the established tools of the entry stand from one another in the
    same measure (the mean over their blocks of seeds, of the pair furthest apart): what they do is no fault of a candidate.
    `held`: {network: (sample, judged statistics, {oracle: reference sample})}."""
    out = []
    for si, stat in stats:
        sides = sorted({o for _s, judged, refs_ in held.values() if stat in judged for o in refs_})
        z = {}
        for o in sides:
            got = [layers.rank_shift(sample[stat], [t[si] for t in refs_[o] if len(t) > si])
                   for sample, judged, refs_ in held.values() if stat in judged and o in refs_]
            var = sum(v for _w, v in got)
            if var > 0:
                z[o] = sum(w for w, _v in got) / var ** 0.5
        room = 0.0
        for i, a in enumerate(sides):
            for b in sides[i + 1:]:
                both = [gid for gid, (_s, judged, refs_) in held.items() if stat in judged and a in refs_ and b in refs_]
                blocks = [(blocks_of(a, gid), blocks_of(b, gid)) for gid in both]
                zs = []
                for k in range(min((min(len(x), len(y)) for x, y in blocks), default=0)):
                    got = [layers.rank_shift([t[si] for t in x[k] if len(t) > si], [t[si] for t in y[k] if len(t) > si]) for x, y in blocks]
                    if sum(v for _w, v in got) > 0:
                        zs.append(sum(w for w, _v in got) / sum(v for _w, v in got) ** 0.5)
                room = max(room, abs(sum(zs) / len(zs)) if zs else 0.0)
        if z:
            out.append((stat, z, room))
    return out


AGAIN = {2: "twice", 3: "three times"}       # how often each answer is given: the two tests of given_again


def not_multiple(a, b, times):
    """(the number of outcomes of sample a that come a number of times which is no multiple of `times`, the law of that number). Given the
    samples a and b together and that both are of one law, every split of them is as likely, whatever the law: each outcome's share
    in a is binomial with a fair coin, given that a has its size. No law is assumed, so P(number = i), the list returned, is exact."""
    import numpy as np
    n, count = len(a), {}
    for side, sample in enumerate((a, b)):
        for x in sample:
            count.setdefault(x, [0, 0])[side] += 1
    law = np.zeros((1, n + 1))                      # by the number so far, and by how much of a is given out
    law[0, 0] = 1.0
    for size in sorted(i + j for i, j in count.values()):
        new = np.zeros((len(law) + 1, n + 1))
        for i in range(min(size, n) + 1):
            odd = int(i % times != 0)
            new[odd:odd + len(law), i:] += math.exp(math.lgamma(size + 1) - math.lgamma(i + 1) - math.lgamma(size - i + 1)
                                                    - size * math.log(2)) * law[:, :n + 1 - i]
        law = new
    return sum(i % times != 0 for i, _j in count.values()), law[:, n] / law[:, n].sum()


def given_again(nets):
    """{times: (outcomes that come no multiple of `times`, p, the p of none at all)} over the networks of an entry together, `nets`
    (the sample, [the sample of each reference]) of each, one hashable outcome per seed. A candidate that answers a part of its seeds and
    gives each answer that many times has none, in whatever order it gives them, where of two samples of one law about half (two
    thirds) of the outcomes that are seen more than once or twice have some. On one network of few outcomes chance does that too; over all of
    them it does not. The established tools have not all one law, and beside a law of more outcomes than its own a right sample
    seems to lack some: a reference whose law the sample is refused beside is left out, and each network is held to the reference beside which the count is the least odd."""
    import numpy as np
    out = {}
    for times in AGAIN:
        seen, law = 0, np.ones(1)
        for a, refs_ in nets:
            k, own = max((not_multiple(a, b, times) for b in refs_), key=lambda x: float(x[1][:x[0] + 1].sum()))
            seen, law = seen + k, np.convolve(law, own)
        out[times] = seen, min(1.0, float(law[:seen + 1].sum())), float(law[0])
    return out


def pooled_p(z, room):
    """The p-value of a pooled row: the least of the distances, less `room`. The candidate is refused only where it stands away from
    every established tool of the entry."""
    return layers.both_sided(min(abs(x) for x in z.values()) - room)


def worse(sample, k=WORST_OF):
    """{value: P(value is the worst of k draws) - P(value)} of a sample's own law."""
    n, seen, out = len(sample), 0, {}
    for x in sorted(set(sample)):
        c = sample.count(x)
        out[x] = ((n - seen) ** k - (n - seen - c) ** k) / n ** k - c / n
        seen += c
    return out


def _level_z(p):
    lo, hi = 0.0, 40.0
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if layers.both_sided(mid) > p else (lo, mid)
    return hi


def least_mixture(sample, ref, level):
    """The smallest share of the answers that, if drawn from a worse search (the worst of WORST_OF of the candidate's own answers), moves the
    law of the quality on one network by the Kolmogorov-Smirnov distance that `level` rejects: a candidate with that share is refused
    in about half of its runs. None where no share is."""
    lo, hi, n, m = 0.0, 1.0, len(sample), len(ref)
    en = (n * m / (n + m)) ** 0.5
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if layers._probks((en + 0.12 + 0.11 / en) * mid) > level else (lo, mid)
    far = run = 0.0
    for _x, d in sorted(worse(sample).items()):
        run += d
        far = max(far, run)
    return hi / far if far >= hi else None


def least_mixture_pooled(held, si, stat, oracle, need):
    """The same of the networks together: the share that lowers the pooled rank sum by `need` standard deviations. A worse answer moves the
    rank sum by the reference's answers that it falls below and by no others: those of the candidate's own that it falls below move up."""
    shift = var = 0.0
    for sample, judged, refs_ in held.values():
        if stat not in judged or oracle not in refs_:
            continue
        a, b = sample[stat], [t[si] for t in refs_[oracle] if len(t) > si]
        beside = sorted(b)
        shift += len(a) * sum(d * (bisect.bisect_left(beside, x) + bisect.bisect_right(beside, x)) / 2 for x, d in worse(a).items())
        var += layers.rank_shift(a, b)[1]
    share = need * var ** 0.5 / -shift if shift < 0 else None
    return share if share is not None and share <= 1 else None


def longest_cycle(sig, answers, ref, level):
    """The largest N, in steps of a twentieth of the seeds, for which a candidate that answers only N of its seeds and repeats them
    in turn is refused, computed on its own answers; 0 where none is."""
    n = len(sig)
    step = max(1, n // 20)
    for size in range(n - step, 0, -step):
        turn = [i % size for i in range(n)]
        if min(p for _t, _x, p in layers.repeats([sig[i] for i in turn], ref, [answers[i] for i in turn])) <= level:
            return size
    return 0


def judge_distributions(refs_dir, key, spec, samples, corpus, prefix=SUBJECT, laws=None):
    """The dist rows of one entry: {fixture: candidate sample} against each oracle's reference
    sample, Holm at its alpha over the entry's whole family (family_size: every lane fixture and
    oracle, whichever of them this run holds). A run of some of the fixtures can therefore only
    reject what the whole run rejects (layers.holm); its passing rows say so (`partial family`),
    since a row may pass here and fail in the whole run. A statistic that rounding decides on a network is
    not tested there: one not_judged row says so, and with none left the oracles have no row.
    Each dist row has the two tests of every statistic and the two for repeated answers (layers.repeats). A whole run also
    has one row per statistic over all networks together (`pooled`) and one for answers given again there (given_again). A row that passes says the least fault of two kinds that it would have refused."""
    r = spec["randomized"]
    tests, rows, held, level_rows = [], [], {}, []
    size = block_size(spec)
    laws = rounding.laws() if laws is None else laws
    family = family_size(refs_dir, key, spec, corpus, laws)
    for gid, sample in sorted(samples.items()):
        judged, not_here, criterion = judged_statistics(key, spec, gid, corpus[gid]["path"], laws)
        rows += [judgemod.Row(f"{prefix}/{key}/{gid}/law:{stat}", LANE, str(Outcome.not_judged), why,
                              info={"worse_search_unseen": not judged}) for stat, why in sorted(not_here.items())]
        if not judged:
            continue
        tags = set(corpus[gid]["tags"]) | {"directed" if corpus[gid]["directed"] else "undirected"}
        held[gid] = (sample, judged, {})
        mine = signature(sample, judged)
        answers = sample.get("answers") or mine
        for oracle, ospec in sorted((spec.get("oracles") or {}).items()):
            ospec = ospec or {}
            rid = f"{prefix}/{key}/{gid}/dist:{oracle}"
            away = declared_away(ospec, gid, tags)
            ref = reference_sample(refs_dir, oracle, gid, key, size)
            if away is not None:
                rows.append(judgemod.Row(rid, LANE, DOC, away[:200]))
                continue
            if ref is None:
                rows.append(judgemod.Row(rid, LANE, str(Outcome.missing), "no reference sample (golden)"))
                continue
            held[gid][2][oracle] = ref
            k = len(rows)
            first = sample[r["statistics"][0]]
            top = max((first.count(x) for x in set(first)), default=0)
            rows.append(judgemod.Row(rid, LANE, MATCH, "", info={"distinct": len(set(first)), "judged": judged,
                                                                 "mode_share": top / max(1, len(first)),
                                                                 "last_place": criterion,
                                                                 "worst_of": "quality" in judged and r["returns"] == "quality_labels"}))
            for si, stat in enumerate(r["statistics"]):
                if stat not in judged:
                    continue
                refcol = [t[si] for t in ref if len(t) > si]
                for test, x, p in layers.two_sample(sample[stat], refcol):
                    tests.append((k, f"{stat} {test} {x:.3g} p {p:.2g}", p))
            theirs = [tuple(t[si] for si, stat in enumerate(r["statistics"]) if stat in judged) for t in ref]
            for test, x, p in layers.repeats(mine, theirs, answers):
                tests.append((k, f"{test} {x:.3g} p {p:.2g}", p))
            level_rows.append((k, gid, oracle, mine, answers, theirs))
    stats = list(enumerate(r["statistics"]))
    together = []
    if samples.keys() >= lane_fixtures(refs_dir, spec).keys():
        together = pooled(held, stats, lambda o, gid: reference_blocks(refs_dir, o, gid, key, size))
    for stat, z, room in together:
        said = ", ".join(f"{o} {x:+.1f}" for o, x in z.items())
        tests.append((len(rows), f"{stat} on all networks together: {said} standard deviations from the established samples, which "
                      f"stand up to {room:.1f} apart, p {pooled_p(z, room):.2g}", pooled_p(z, room)))
        rows.append(judgemod.Row(f"{prefix}/{key}/{ALL}/pooled:{stat}", LANE, MATCH, "", info={
            "judged": list(r["statistics"]), "last_place": True}))
    again = {}
    if together:
        # beside a law that is not the candidate's the count means nothing, and the row of that network and reference is refused by its own tests
        apart = {k for k, _d, p in tests if p <= float(r["alpha"]) / family}
        beside: dict = {}
        for k, gid, _oracle, mine, _answers, theirs in level_rows:
            if k not in apart:
                beside.setdefault(gid, (mine, []))[1].append(theirs)
        again = given_again(list(beside.values()))
        for times, (seen, p, _none) in again.items():
            tests.append((len(rows), f"answers given {AGAIN[times]}: {seen} outcomes on {len(beside)} networks come a number of times that is no "
                          f"multiple of {times}, p {p:.2g}", p))
        rows.append(judgemod.Row(f"{prefix}/{key}/{ALL}/pooled:repeats", LANE, MATCH, "", info={
            "judged": list(r["statistics"]), "last_place": True}))
    rej = layers.holm([p for _k, _d, p in tests], float(r["alpha"]), family)
    for (k, d, _p), bad in zip(tests, rej):
        if bad:
            rows[k].outcome = FAIL
            rows[k].detail = (rows[k].detail + "; " if rows[k].detail else "") + d
    n, m = len(tests), max(len(tests), family)
    level = float(r["alpha"]) / max(1, m)
    for row in rows:
        if row.outcome == MATCH:
            row.detail = f"no test rejects at family-wise {r['alpha']} (Holm over {m} tests)" if n == m else (
                f"partial family: no test of the {n} run rejects at family-wise {r['alpha']} over the "
                f"entry's {m} (Holm); the whole run may still reject it")
            row.info["partial_family"] = n != m
            if not_here_of(row, spec):
                row.detail += "; tested: " + ", ".join(row.info["judged"])
            if not row.info["last_place"]:
                row.detail += "; whether rounding decides the law on this network has not been measured"
    for k, gid, oracle, mine, answers, theirs in level_rows:
        if rows[k].outcome != MATCH:
            continue
        sample, judged, refs_ = held[gid]
        info = rows[k].info
        info["least_cycle"] = longest_cycle(mine, answers, theirs, level)
        info["least_share"] = None if "quality" not in judged else least_mixture(
            sample["quality"], [t[r["statistics"].index("quality")] for t in refs_[oracle]], level)
        rows[k].detail += "; refused would be " + (f"{info['least_cycle']} or fewer answers given in turn" if info["least_cycle"] else
                                                   "no answers given in turn, however few") + ", and in half of the runs " + share_text(info["least_share"])
    if again and rows[-1].outcome == MATCH:
        seen = [AGAIN[times] for times, (_seen, _p, none) in again.items() if none <= level]
        rows[-1].info["again"] = seen
        rows[-1].detail += "; refused would be " + (f"each answer given {' or '.join(seen)}, in any order" if seen else
                                                    "no answers given again in random order: too few outcomes")
    for stat, z, room in together:
        row = next(x for x in rows if x.id == f"{prefix}/{key}/{ALL}/pooled:{stat}")
        if stat == "quality" and row.outcome == MATCH:
            # a worse search lowers every z at once, and the least of them in size must leave the room: from where this sample stands
            got = [least_mixture_pooled(held, r["statistics"].index(stat), stat, o, max(z.values()) + _level_z(level) + room) for o in z]
            row.info["least_share"] = max(got) if all(got) else None
            row.detail += "; refused would be, in half of the runs, " + share_text(row.info["least_share"])
    return rows


def share_text(share):
    return (f"no share of answers from a worse search (the worst of {WORST_OF} of its own)" if share is None else
            f"{share:.0%} of answers from a worse search (the worst of {WORST_OF} of its own)")


def load_pins(cand):
    path = cand.expect_path(EXPECT)
    if not os.path.exists(path):
        return {}
    out = {}
    with open(path) as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            with candmod.reading(path):
                key, gid, digest = line.rstrip("\n").split("\t")
            out[(key, gid)] = digest
    return out


def write_pins(cand, digests):
    os.makedirs(cand.expect, exist_ok=True)
    with open(cand.expect_path(EXPECT), "w") as f:
        f.write("# The digest of the candidate's answer per (entry, fixture) of the randomized lane (the seeds\n"
                "# and input fixed): every platform and build must reproduce it. Generated by\n"
                "# `python3 -m runner randomized --candidate DIR --write-expect`; do not edit.\n")
        for (key, gid), d in sorted(digests.items()):
            f.write(f"{key}\t{gid}\t{d}\n")


# ------------------------------------------------------------------ running

def execute(spec, cfg, out_dir, quiet):
    """({row id: record}, {row id: values or None}) of a plan spec whose rows are each a cell of their
    own (their work differs)."""
    from runner import verify
    os.makedirs(out_dir, exist_ok=True)
    stage = tempfile.mkdtemp(prefix="runner-in-")            # opaque copies, as in the verify lane
    spec = dict(spec, graphs={gid: dict(g) for gid, g in spec["graphs"].items()})
    verify.stage_inputs(spec["graphs"], stage)
    plan = planmod.expand(spec, planmod.host_context(cfg))
    ex = verify.SessionExecutor(cfg, None, out_dir=out_dir, emit=(lambda s: None) if quiet else
                                (lambda s: print(s, file=sys.stderr, flush=True)))
    try:
        by_key = ex.run_cells(plan.cells)
        blobs = ex.blob_getter()
        by_id = {c.id: by_key.get(c.key) for c in plan.cells}
        values = {i: (judgemod._values(r, blobs) if r is not None and r["status"] == Status.ok else None)
                  for i, r in by_id.items()}
    finally:
        ex.drop_held()
        shutil.rmtree(stage, ignore_errors=True)
    missing = [row["id"] for row in spec["rows"] if row["id"] not in by_id]
    if missing:
        raise planmod.PlanError(f"rows merged into another cell: {missing[:3]}")
    return by_id, values


def run_lane(cand, refs_dir, cfg=None, out_dir=None, only=None, fixtures=None, seeds=None, tool=None,
             pins=None, quiet=False, threads=None, laws=None, rates=None, first=None):
    """Plan, run and judge the candidate (or the plan tool `tool`, {name: tool}, whose name prefixes
    the row ids): (rows, {(key, fixture): digest of the first answer})."""
    from runner import verify
    cfg = cfg or config.load()
    out_dir = out_dir or tempfile.mkdtemp(prefix="runner-randomized-")
    spec, groups = build_spec(cand, refs_dir, tool=tool, only=only, fixtures=fixtures, seeds=seeds,
                              threads=threads, first=first)
    if not groups:
        return [], {}
    prefix = next(iter(tool)) if tool else SUBJECT
    by_id, values = execute(spec, cfg, out_dir, quiet)
    recs = {i: (dict(r, value={"blob": i, "len": len(values[i])}) if values.get(i) is not None else r)
            for i, r in by_id.items()}
    corpus = verify.corpus(refs_dir)
    gcache, rows, samples, digests = {}, [], {}, {}
    for group in groups:
        rr, sample = judge_group(refs_dir, group, recs, values.get, gcache, corpus, pins, rates)
        rows += rr
        if values.get(group[6][0]) is not None:
            digests[(group[1], group[2])] = layers.determinism_digest(values[group[6][0]])
        if sample is not None:
            samples.setdefault(group[1], {})[group[2]] = sample
    specs = {k: s for _a, k, s in entries(refs_dir)}
    for key, smp in sorted(samples.items()):
        rows += judge_distributions(refs_dir, key, specs[key], smp, corpus, prefix, laws)
    return rows, digests


def plant_rows(cand, refs_dir, cfg, out_dir, quiet, targets, seeds=None, threads=None):
    """The plants around the candidate, each on the (entry, fixture) `targets` names for it ({pid:
    (entry, fixture)}, plant_targets): canary rows, each passing only when a row of the layer its
    fault targets fails. A plant whose target is None is a harness hole; one that `targets` does not name is left out (not_planted)."""
    out = []
    specs = {k: s for _a, k, s in entries(refs_dir)}
    for pid, fault, layers_hit in PLANTS:
        if pid not in targets:
            continue
        if targets[pid] is None:
            out.append(judgemod.Row(f"canary-{pid}", "plant", str(Outcome.harness_hole),
                                    "not planted: no entry and fixture of this run has a passing "
                                    + " or ".join(layers_hit) + " row to plant on", canary=True, expect=FAIL))
            continue
        entry, fixture = targets[pid]
        r = specs[entry]["randomized"]
        how = {"objective": r.get("objective", "modularity"), "resolution": r.get("resolution", 1.0),
               "weighted": bool(r.get("weighted")), "properties": list(r.get("properties", []))}
        tool = {f"canary_{pid}": cand.fault_tool(dict(fault, **how))}
        rows, _ = run_lane(cand, refs_dir, cfg, os.path.join(out_dir, pid), only={entry}, fixtures={fixture},
                           seeds=seeds, tool=tool, quiet=quiet, threads=threads)
        layer = lambda x: x.id.split("/")[-1].split(":")[0]
        hit = sorted((x for x in rows if layer(x) in layers_hit and x.outcome == FAIL), key=lambda x: layers_hit.index(layer(x)))
        detail = f"{hit[0].id.split('/')[-1]}: {hit[0].detail}" if hit else "not flagged: " + "; ".join(
            f"{x.id.split('/')[-1]} {x.outcome}" for x in rows)
        out.append(judgemod.Row(f"canary-{pid}/{entry}/{fixture}", "plant",
                                FAIL if hit else str(Outcome.harness_hole), detail[:300],
                                canary=True, expect=FAIL))
    return out


def plant_targets(rows):
    """{pid: (entry, fixture)}: for each plant an (entry, fixture) of the candidate's seed samples
    where a row of the layer it targets passes and determinism passes (so the run can answer), the
    fixture whose candidate sample spreads most first (most distinct qualities, the most frequent
    at most 80%; for RWORST one whose reported quality is judged): there a degenerate, uniform or rotated answer stands out, and a node has a group
    it does not touch to be moved into."""
    have = {}
    for r in rows:
        parts = r.id.split("/")
        if len(parts) < 4 or r.canary:
            continue
        have.setdefault((parts[1], parts[2]), {})[parts[3].split(":")[0]] = r
    ok = {k: v for k, v in sorted(have.items()) if v.get("determinism") is not None
          and v["determinism"].outcome == MATCH and v.get("dist") is not None and v["dist"].outcome == MATCH
          and v["dist"].info.get("mode_share", 1) <= 0.8}
    order = sorted(ok, key=lambda k: -ok[k]["dist"].info.get("distinct", 0))
    out = {}
    for pid, _fault, layers_hit in PLANTS:
        cands = [k for x in layers_hit for k in order if ok[k].get(x) is not None and ok[k][x].outcome == MATCH
                 and (pid != "RWORST" or ok[k]["dist"].info.get("worst_of", True))]
        out[pid] = cands[0] if cands else None          # the first layer named first (connected before dominant)
    return out


def not_planted(targets, rows, whole):
    """{pid: why} of the plants without a target that are no hole. A plant is owed where the run could carry it: in a whole run
    (every entry, network and seed of the lane), on a network where the answers are reproducible and a row of a layer the plant
    targets passes. A run in which no such row passes has nothing to plant on (a method that reports no quality has none to
    falsify), and a narrowed one may hold none that is suited."""
    held, out = {}, {}
    for r in rows:
        parts = r.id.split("/")
        if len(parts) >= 4 and not r.canary and r.outcome == MATCH:
            held.setdefault((parts[1], parts[2]), {})[parts[3].split(":")[0]] = r
    for pid, _fault, layers_hit in PLANTS:
        if targets.get(pid) is not None:
            continue
        names = [x for x in layers_hit if any("determinism" in have and x in have and (
            pid != "RWORST" or have[x].info.get("worst_of", True)) for have in held.values())]
        if not names:
            out[pid] = f"no {' or '.join(layers_hit)} row passes in this run" + (
                " for a method that reports the quality of its answers" if pid == "RWORST" else "")
        elif not whole:
            out[pid] = f"no network of this narrowed run is suited (its {names[0]} rows)"
    return out


SCREEN_BLOCKS = 2
SCREEN_ALPHA = 0.01


def libraries(path=os.path.join(config.REPO, "data", "tools.json")):
    """{tool: its library} of data/tools.json: two oracles of one library are one source. A missing file is an error,
    since every tool would then count as its own source."""
    with open(path) as f:
        return {t["id"]: t.get("library") or t["id"] for t in json.load(f) if isinstance(t, dict) and "id" in t}


def reference_rows(refs_dir, laws=None):
    """Every pair of oracle samples of an entry from different libraries, per lane fixture: the
    reference tools against each other, in two steps.

    The reference samples (seeds 0..seeds-1 of each side) by the lane's two tests per statistic,
    Holm at the entry's alpha over the pair's own tests. A pair rejected there differs.

    The screen. One block cannot tell a pair that shares a law from one whose p-value happened to
    land above the threshold: such a pair is rejected in a large share of other seed blocks, and a
    candidate that is one of the two tools then fails against the other by the luck of its seeds.
    So each side also holds SCREEN_BLOCKS fresh blocks (the lines after the reference sample: seeds
    seeds..2 seeds-1 and so on, drawn by the same call), from which no candidate verdict is read.
    Block k of one side is tested against block k of the other with the same tests, and a pair
    whose smallest p-value is under SCREEN_ALPHA in every fresh block differs too. Two tools of one
    law are flagged with probability at most (T SCREEN_ALPHA) ** SCREEN_BLOCKS a pair, T its tests
    (1.6e-3 with two statistics): the screen errs towards declaring a difference, which only takes
    a fixture out of what a candidate is held to against that reference.

    A pair fails when it differs, by either step, where neither side is declared away; when it
    is not declared and either side lacks the fresh blocks (it is not admitted as one law
    unscreened); and when a side lists the fixture in differs_on but no pair of the entry differs
    there by either step (a stale declaration). A fixture listed in differs_on is one where the law
    is not uniquely defined: with two libraries their pair must differ there; with three or more
    every side lists the fixture when any two differ, and a pair the tests cannot tell apart there
    is reported as agreeing where another pair differs. A side with a law of its own (`own_law`, the
    finding with the cause) lists only the fixtures where that side differs from another, and neither
    vouches for the others' lists nor is vouched for by them.

    A statistic whose law rounding decides on a network (runner/rounding.py) is left out there, as a candidate is not judged on
    it; where none is left the pair is not_judged. A listed fixture where the statistics that are left do not differ is
    not_judged as well: the difference may lie in the one that is left out."""
    from runner import verify
    laws = rounding.laws() if laws is None else laws
    library = libraries()
    corpus = verify.corpus(refs_dir)
    rows = []
    for _a, key, spec in entries(refs_dir):
        r = spec["randomized"]
        if not r.get("statistics"):
            continue
        alpha, size = float(r["alpha"]), block_size(spec)

        def differ(xa, xb, level, judged):
            """(rejected tests, smallest p) of two samples: Holm at `level` over the pair's tests of the judged statistics."""
            tests = []
            for si, stat in enumerate(r["statistics"]):
                if stat not in judged:
                    continue
                for test, x, p in layers.two_sample([t[si] for t in xa], [t[si] for t in xb]):
                    tests.append((f"{stat} {test} {x:.3g} p {p:.2g}", p))
            rej = layers.holm([p for _d, p in tests], level)
            return [d for (d, _p), bad in zip(tests, rej) if bad], min((p for _d, p in tests), default=1.0)

        for gid in sorted(lane_fixtures(refs_dir, spec)):
            tags = set(corpus[gid]["tags"]) | {"undirected"}
            sides = {}
            judged, away, _run = judged_statistics(key, spec, gid, corpus[gid]["path"], laws)
            left_out = "; ".join(f"{stat} is not judged, {why}" for stat, why in away.items())
            for o, os_ in sorted((spec.get("oracles") or {}).items()):
                blocks = reference_blocks(refs_dir, o, gid, key, size)
                if blocks is not None:
                    sides[o] = (blocks, declared_away(os_ or {}, gid, tags), gid in ((os_ or {}).get("differs_on") or []),
                                bool((os_ or {}).get("own_law")))
            names, g_rows = sorted(sides), []
            for i, a in enumerate(names):
                for b_ in names[i + 1:]:
                    if library.get(a, a) == library.get(b_, b_):
                        continue
                    # Holm over each pair's own tests, as the agreement and corroboration lanes judge
                    # two reference samples (scripts/agreement.py compare_distribution): the pair is
                    # one comparison of two references, not one of the many tests a candidate's entry makes
                    if not judged:
                        g_rows.append(judgemod.Row(f"reference/{key}/{gid}/{a}~{b_}", LANE, str(Outcome.not_judged), left_out,
                                                   info={"differs": False, "sides": (a, b_)}))
                        continue
                    ba, bb = sides[a][0], sides[b_][0]
                    first, _p0 = differ(ba[0], bb[0], alpha, judged)
                    fresh = [differ(x, y, 1.0, judged) for x, y in zip(ba[1:], bb[1:])][:SCREEN_BLOCKS]
                    screened = len(fresh) == SCREEN_BLOCKS
                    both = screened and all(p < SCREEN_ALPHA for _all, p in fresh)
                    ps = ", ".join(f"{p:.2g}" for _all, p in fresh)
                    doc, on = sides[a][1] or sides[b_][1], sides[a][2] or sides[b_][2]
                    why = "; ".join(first) if first else (
                        f"every fresh block rejects at {SCREEN_ALPHA} (smallest p {ps})" if both else "")
                    info = {"screened": screened, "fresh_p": [p for _all, p in fresh], "differs": bool(why),
                            "sides": (a, b_)}
                    if why and doc:
                        oc, detail = DOC, "differs (declared: " + doc[:120] + "): " + why
                    elif why:
                        oc, detail = FAIL, why
                    elif on and away:           # the difference may lie in what rounding decides: neither stale nor borne out
                        oc, detail = str(Outcome.not_judged), f"indistinguishable by {', '.join(judged)}, and listed in differs_on"
                    elif on:                    # settled below, once every pair of the fixture is known
                        info["stale"] = True
                        oc, detail = FAIL, ("stale declaration: listed in differs_on, but indistinguishable at "
                                            f"family-wise {alpha} over the pair's tests"
                                            + (f", and not rejected in every fresh block (smallest p {ps})"
                                               if screened else ""))
                    elif doc:
                        oc, detail = MATCH, f"indistinguishable at family-wise {alpha} over the pair's tests"
                    elif not screened:
                        oc, detail = FAIL, (f"not screened: {len(fresh)} of {SCREEN_BLOCKS} fresh blocks on both sides "
                                            "(randomized.screen_blocks; the lines after the reference sample), and a "
                                            "pair is admitted as one law only after them")
                    else:
                        oc, detail = MATCH, (f"indistinguishable at family-wise {alpha} over the pair's tests, and "
                                             f"not rejected in every fresh block at {SCREEN_ALPHA} (smallest p {ps})")
                    detail += f"; {left_out}" if left_out else ""
                    g_rows.append(judgemod.Row(f"reference/{key}/{gid}/{a}~{b_}", LANE, oc, detail, info=info))
            apart = [row.info["sides"] for row in g_rows if row.info["differs"]]
            own = {o for o in names if sides[o][3]}
            shared = any(not own & set(pair) for pair in apart)
            for row in g_rows:
                listed = [o for o in row.info["sides"] if sides[o][2]]
                if row.info.get("stale") and all(any(o in pair for pair in apart) if o in own else shared
                                                 for o in listed):
                    row.outcome = MATCH
                    row.detail = (f"indistinguishable at family-wise {alpha} over the pair's tests (the fixture is "
                                  "listed in differs_on for another pair of the entry's libraries)")
            rows += g_rows
    return rows


def mutation_survivors(rows, mode="all"):
    """Candidate rows that still pass under a mutation, with why they may: `reproducible`
    (determinism: the mutation is a function of the answer, so the same answers stay the same);
    `relabel` (a property of the partition, which v * 1.5 + 7 applied to every label is a
    relabelling of, and with one value mutated a label moved to a group of its own that breaks no
    property, such as an isolated node's); `one_answer` (a distribution row when one value of one
    seed's answer changed: one draw of 200 is below what the tests are built to see; a sample
    shifted as a whole is what they see, and every value mutated changes every block length, so
    the answer cannot be read at all); anything else is `unexplained`, a hole in the judge."""
    out = []
    for r in rows:
        if r.klass != "pass" or r.canary or r.outcome == Outcome.not_judged:      # held to nothing, so nothing passed
            continue
        layer = r.id.split("/")[-1].split(":")[0]
        if layer == "determinism":
            why = "reproducible"
        elif layer in ("partition", "connected", "node_optimal", "merge_optimal", "dominant", "groups_k", "dense"):
            why = "relabel"
        elif layer in ("dist", "pooled") and mode == "one":
            why = "one_answer"
        else:
            why = "unexplained"
        out.append((r.id, why))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python3 -m runner randomized")
    ap.add_argument("--candidate")
    ap.add_argument("--refs", default=os.path.join(config.REPO, "harness"),
                    help="a reference directory (default: this repository's harness/)")
    ap.add_argument("--pack", help="a reference pack (refpack-TAG.tar.zst) instead of --refs")
    ap.add_argument("--pack-sha256")
    ap.add_argument("--out")
    ap.add_argument("--entries", help="comma-separated entry keys (default: every randomized entry)")
    ap.add_argument("--fixtures", help="comma-separated fixtures (default: every fixture of the lane)")
    ap.add_argument("--seeds", type=int, help="seeds per answer (default: each entry's own; fewer is a quick run)")
    ap.add_argument("--first-seed", type=int, help=f"the first of the seeds (default {SEED0}): another sample of the same "
                    "library, to ask a law again that one sample failed; no digest is pinned for it (harness/randomized.md)")
    ap.add_argument("--jobs", type=int, default=0, help="networks at once, as in verify (default: config pool.jobs)")
    ap.add_argument("--references", action="store_true", help="the reference tools' samples against each other")
    ap.add_argument("--write-expect", action="store_true", help="write the candidate's expect/randomized.tsv")
    ap.add_argument("--base", default=None,
                    help="a protected copy of the candidate's entries.toml, pin.toml and expect/ (its "
                         "randomized.tsv digests among them): read from there, and the run fails when the "
                         "candidate's copies differ")
    ap.add_argument("--accept-expect-change", action="store_true",
                    help="with --base: print the diff of the anchored files for review and use the candidate's")
    ap.add_argument("--no-canaries", action="store_true")
    ap.add_argument("--mutate", nargs="?", const="all", choices=sorted(MUTATIONS))
    ap.add_argument("-q", "--quiet", action="store_true")
    args = ap.parse_args(argv)
    from runner import verify
    t0 = time.monotonic()
    refs_dir = args.refs
    if args.pack:
        if not args.pack_sha256:
            ap.error("--pack needs --pack-sha256")
        try:
            refs_dir = refs.open_pack(args.pack, args.pack_sha256, tempfile.mkdtemp(prefix="runner-rnd-pack-"))
        except refs.ReferenceError_ as e:
            print(f"INFRA randomized: {e}")
            return 2
    else:
        bad = refs.format_problems(refs_dir)
        if bad:
            print(f"INFRA randomized: {bad[0]}")
            return 2
    only = set(args.entries.split(",")) if args.entries else None
    fixtures = set(args.fixtures.split(",")) if args.fixtures else None
    if fixtures:
        specs = [s for _a, _k, s in refs.load_manifest(refs_dir) if s.get("compare") == "distribution"]
        try:
            refs.unknown_fixtures(fixtures, {g for s in specs for g in lane_fixtures(refs_dir, s)})
        except refs.ReferenceError_ as e:
            print(f"INFRA randomized: {e}")
            return 2
    if args.references:
        rows = reference_rows(refs_dir)
        return _report(rows, t0)
    if not args.candidate:
        ap.error("--candidate DIR (or --references)")
    if args.accept_expect_change and not args.base:
        ap.error("--accept-expect-change needs --base (the copy the change is reviewed against)")
    if args.write_expect and args.base:
        ap.error("--write-expect writes the candidate's own expect/; it refuses --base")
    try:
        cand = candmod.load(args.candidate)
        # what the lane is held to (expect/randomized.tsv, the [randomized] map of entries.toml) is
        # read from the protected copy, as in `verify --gate` and `known`: a candidate that rewrote its
        # own pinned digests fails here instead of passing layer (d) against them
        anchor = candmod.apply_anchor(cand, args.base, args.accept_expect_change) if args.base else []
    except candmod.CandidateError as e:
        print(f"INFRA randomized: {e}")
        return 2
    if anchor:
        for p in anchor:
            print(f"FAIL {p}")
        print(f"randomized fails: {len(anchor)} files the run is held to differ from the protected copy")
        return 1
    cfg = config.load()
    if args.jobs:
        cfg["pool"]["jobs"] = args.jobs
    bad = verify.pool_problems(cfg)
    if bad:
        print(f"INFRA randomized: {bad[0]}")
        return 2
    out_dir = args.out or tempfile.mkdtemp(prefix="runner-randomized-")
    if args.write_expect:
        rows, digests = run_lane(cand, refs_dir, cfg, out_dir, only, fixtures, args.seeds, quiet=args.quiet)
        bad = [r for r in rows if r.id.endswith("/determinism") and r.outcome != MATCH]
        for r in bad:
            print(f"FAIL {r.id}: {r.detail}")
        if bad:
            print(f"randomized fails: nothing written, the answers of {len(bad)} rows are not reproducible within this run")
            return 1
        write_pins(cand, digests)
        print(f"wrote {cand.expect_path(EXPECT)} ({len(digests)} digests)")
        return 0
    if args.mutate:
        tool = {SUBJECT: cand.fault_tool({"fault": MUTATIONS[args.mutate]})}
        rows, _ = run_lane(cand, refs_dir, cfg, out_dir, only, fixtures, args.seeds, tool=tool, quiet=args.quiet)
        surv = mutation_survivors(rows, args.mutate)
        unexplained = [s for s in surv if s[1] == "unexplained"]
        why = {}
        for _rid, w in surv:
            why[w] = why.get(w, 0) + 1
        print(f"mutation ({args.mutate}): {len(rows)} rows, {len(surv)} still pass: "
              + (", ".join(f"{c} {w}" for w, c in sorted(why.items())) or "none"))
        for rid, _w in unexplained:
            print(f"UNEXPLAINED survivor {rid}")
        failing = sum(1 for r in rows if r.klass != "pass")
        if unexplained or not failing:
            print("mutation run fails: " + (f"{len(unexplained)} changed answers still pass, unexplained" if unexplained else
                                            "no row failed" if rows else "no row was run"))
        return 1 if unexplained or not rows or not failing else 0
    try:
        if args.first_seed is not None and args.first_seed < 1:
            print("INFRA randomized: --first-seed is a whole number of at least 1")
            return 2
        pins = load_pins(cand) if (fixtures is None and args.seeds is None and args.first_seed is None) else None
    except candmod.CandidateError as e:
        print(f"INFRA randomized: {e}")
        return 2
    rows, _ = run_lane(cand, refs_dir, cfg, out_dir, only, fixtures, args.seeds, pins=pins, quiet=args.quiet, first=args.first_seed)
    left = {}
    if not args.no_canaries and rows:
        targets = plant_targets(rows)
        left = not_planted(targets, rows, only is None and fixtures is None and args.seeds is None and args.first_seed is None)
        rows += plant_rows(cand, refs_dir, cfg, out_dir, args.quiet, {p: t for p, t in targets.items() if p not in left}, seeds=args.seeds)
    return _report(rows, t0, left)


def told_of_rounding(rows):
    """What the run did not judge because rounding decides it, and where nobody has measured whether it does."""
    away, blind, unknown = {}, {}, {}
    for r in rows:
        parts = r.id.split("/")
        if r.canary or len(parts) < 4:
            continue
        if r.outcome == Outcome.not_judged:
            away.setdefault((parts[1], parts[3].split(":")[-1]), set()).add(parts[2])
            if r.info.get("worse_search_unseen"):
                blind.setdefault(parts[1], set()).add(parts[2])
        elif r.info.get("last_place") is False:
            unknown.setdefault(parts[1], set()).add(parts[2])
    out = [f"not judged: {key} {stat} on {', '.join(sorted(g))} (rounding decides its law there)" for (key, stat), g in sorted(away.items())]
    out += [f"a worse search goes unseen: {key} on {', '.join(sorted(g))} (no statistic is judged there)" for key, g in sorted(blind.items())]
    return out + [f"not measured: whether rounding decides the law of {key} on {', '.join(sorted(g))} (harness/tools/last_place.py)"
                  for key, g in sorted(unknown.items())]


def told_of_reach(rows):
    """What a pass of the distribution rows leaves open, in numbers, one line per entry: the least share of answers from a worse search
    that would have been refused in half of the runs, on all networks together and on one, how many answers given in turn, and
    whether answers given again in any order."""
    by, whole, again = {}, {}, {}
    for r in rows:
        parts = r.id.split("/")
        if r.canary or r.outcome != MATCH or len(parts) < 4:
            continue
        if "least_cycle" in r.info:
            by.setdefault(parts[1], []).append(r.info)
        elif "again" in r.info:
            again[parts[1]] = r.info["again"]
        elif parts[2] == ALL and "least_share" in r.info:
            whole[parts[1]] = r.info["least_share"]
    out = []
    for key, infos in sorted(by.items()):
        shares = [x["least_share"] for x in infos if x["least_share"] is not None]
        cycles = [x["least_cycle"] for x in infos if x["least_cycle"]]
        out.append(f"a pass of {key} can miss: a worse search (the worst of {WORST_OF} of its own answers) in less than "
                   + (f"{whole[key]:.0%} of the answers of every network" if whole.get(key) else "any share of the answers of every network")
                   + (f", or less than {min(shares):.0%} on one network alone ({len(shares)} of {len(infos)} rows can see one at all)" if shares
                      else ", and any share on one network alone")
                   + (f"; and repeated answers, but for {min(cycles)} to {max(cycles)} or fewer given in turn on {len(cycles)} of {len(infos)} rows"
                      if cycles else "; and repeated answers") + (f"; each answer given {' or '.join(again[key])} in any order is refused"
                                                                  if again.get(key) else ", and any given in random order" if cycles else ""))
    return out


def _report(rows, t0, left=None):
    """Prints the run and returns its exit code. `left`: the plants not planted, with why (not_planted)."""
    counts = {}
    plants = [r for r in rows if r.canary]
    for r in rows:
        if not r.canary:
            counts[str(r.outcome)] = counts.get(str(r.outcome), 0) + 1
    for r in rows:
        if r.canary:
            print(f"plant {r.id}: {'flagged' if r.klass == 'pass' else 'MISSED'} ({r.detail})")
        elif r.klass != "pass":
            print(f"{r.klass} {r.id}: {r.outcome} {r.detail}")
    for pid, why in (left or {}).items():
        print(f"plant canary-{pid}: not planted ({why}), so its alarm is not proved here")
    failed = [r for r in rows if r.klass != "pass"]
    passed = bool(rows) and not failed
    print(f"randomized: {len(rows) - len(plants)} rows (" + ", ".join(f"{n} {o}" for o, n in sorted(counts.items())) + ")"
          + (f"; planted wrong answers flagged {sum(r.klass == 'pass' for r in plants)} of {len(plants)}" if plants else ""))
    part = sum(1 for r in rows if r.info.get("partial_family"))
    if part:
        print(f"partial family: {part} distribution rows pass a part of their entry's tests (some fixtures were not "
              "run); a row that fails here fails in the whole run, a row that passes here may not")
    for line in told_of_rounding(rows):
        print(line)
    for line in told_of_reach(rows):
        print(line)
    mine, holes = [r for r in failed if not r.canary], [r.id.split("/")[0] for r in failed if r.canary]
    why = ([f"{len(mine)} rows failed, the first: {mine[0].id} {mine[0].outcome}"] if mine else []) + (
        [f"{len(holes)} planted wrong answers were not flagged or found no place ({', '.join(holes)})"] if holes else []) or [
        "no row was run: entries.toml [randomized] names no measure of this run"]
    never = candmod.not_started(r for r in rows if not r.canary)
    why = [candmod.NOT_STARTED + never] if never else why
    print(("randomized passes" if passed else "randomized fails: " + "; ".join(why)) + f"  ({time.monotonic() - t0:.0f} s)")
    if never:
        return 2
    return 0 if passed else 1


# ------------------------------------------------------------------ the selftest

SELFTEST_ENTRY = "stub_seeds"
SELFTEST_FIXTURE = "davis_twomode"     # the stub reaches 9 outcomes in 100 seeds, none in more than 30
SELFTEST_SEEDS = 100
# harness/fixtures/davis_twomode, carried in the runner because a released runner holds no harness/
# fixtures; runner/tests/test_randomized_fixture.py keeps the copy equal to the fixture
SELFTEST_EDGES = (
    (0, 18), (0, 19), (0, 20), (0, 21), (0, 22), (0, 23), (0, 25), (0, 26), (1, 18), (1, 19),
    (1, 20), (1, 22), (1, 23), (1, 24), (1, 25), (2, 19), (2, 20), (2, 21), (2, 22), (2, 23),
    (2, 24), (2, 25), (2, 26), (3, 18), (3, 20), (3, 21), (3, 22), (3, 23), (3, 24), (3, 25),
    (4, 20), (4, 21), (4, 22), (4, 24), (5, 20), (5, 22), (5, 23), (5, 25), (6, 22), (6, 23),
    (6, 24), (6, 25), (7, 23), (7, 25), (7, 26), (8, 22), (8, 24), (8, 25), (8, 26), (9, 24),
    (9, 25), (9, 26), (9, 29), (10, 25), (10, 26), (10, 27), (10, 29), (11, 25), (11, 26),
    (11, 27), (11, 29), (11, 30), (11, 31), (12, 24), (12, 25), (12, 26), (12, 27), (12, 29),
    (12, 30), (12, 31), (13, 23), (13, 24), (13, 26), (13, 27), (13, 28), (13, 29), (13, 30),
    (13, 31), (14, 24), (14, 25), (14, 27), (14, 28), (14, 29), (15, 25), (15, 26), (16, 26),
    (16, 28), (17, 26), (17, 28),
)
SELFTEST_TYPE = (0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)


def selftest_world(tmp, seeds=SELFTEST_SEEDS):
    """A reference directory (karate, one entry `stub_seeds` whose one oracle `stub` holds the
    sample of runner.adapters.stub_random over seeds 0..seeds-1) and a candidate that is the same
    method (runner.adapters.stub_random, answering the lane's own seeds): correct in law."""
    from runner.adapters import stub_random
    refs_dir = os.path.join(tmp, "randomized-refs")
    dst = os.path.join(refs_dir, "fixtures", SELFTEST_FIXTURE)
    os.makedirs(dst)
    with open(os.path.join(dst, "edges.csv"), "w") as f:
        f.write("from,to\n" + "".join(f"{a},{b}\n" for a, b in SELFTEST_EDGES))
    with open(os.path.join(dst, "meta.json"), "w") as f:
        json.dump({"n": len(SELFTEST_TYPE), "directed": False, "weighted": False,
                   "tags": ["bipartite", "symmetric_nodes", "twomode"], "type": list(SELFTEST_TYPE)}, f)
    os.makedirs(os.path.join(refs_dir, "manifest"))
    with open(os.path.join(refs_dir, "manifest", "selftest.yaml"), "w") as f:
        f.write(f"""{SELFTEST_ENTRY}:
  params: {{fn: stub, output: seed_sample, seeds: {seeds}}}
  applies_to: undirected
  compare: distribution
  tolerance: {{rel: 0, abs: 0}}
  randomized:
    returns: quality_labels
    objective: modularity
    tol: 1.0e-12
    properties: [connected, node_optimal, merge_optimal]
    slack: 1.0e-10
    statistics: [quality, groups]
    seeds: {seeds}
    alpha: 0.001
  oracles:
    stub: {{call: "runner.adapters.stub_random over seeds 0..{seeds - 1}"}}
""")
    with open(os.path.join(dst, "meta.json")) as f:
        n = json.load(f)["n"]
    h = stub_random.prepare({"path": os.path.join(dst, "edges.csv"), "n": n})
    gdir = os.path.join(refs_dir, "golden", "stub", SELFTEST_FIXTURE)
    os.makedirs(gdir)
    cells.write_format(os.path.join(refs_dir, "golden"))
    with open(os.path.join(gdir, SELFTEST_ENTRY + ".csv"), "w") as f:
        f.write("value\n")
        for s in range(seeds):
            lab = stub_random.partition(h, s)
            f.write(f"{stub_random.modularity(h, lab)!r} {len(set(lab))}\n")
    cand = os.path.join(tmp, "randomized-cand")
    os.makedirs(cand)
    with open(os.path.join(cand, "candidate.toml"), "w") as f:
        f.write('name = "selftest-randomized"\nprotocol = 1\n'
                'cmd = ["{python}", "-P", "-m", "runner.adapters.host", "--tool", "runner.adapters.stub_random", '
                '"--offline"]\n')
    with open(os.path.join(cand, "entries.toml"), "w") as f:
        f.write(f'[randomized]\n{SELFTEST_ENTRY} = {{fn = "stub"}}\n')
    return refs_dir, cand


def selftest(tmp, cfg):
    """[(pid, expect, got, note, ok)]: R0 the correct stub passes every row; RQ, RDIS, RCONST, RTURN, RUNIF, RWORST
    and RNOND each flagged at the layer it targets; RRARE documented, RTEN and RONE flagged (rare); RLAW not judged; RMUT the stub under the mutation fault fails a
    row and leaves no unexplained survivor."""
    refs_dir, cand_dir = selftest_world(tmp)
    cand = candmod.load(cand_dir)
    out_dir = os.path.join(tmp, "out-randomized")
    rows, _ = run_lane(cand, refs_dir, cfg, out_dir, quiet=True, threads=2)
    bad = [f"{r.id.split('/', 3)[-1]} {r.outcome}" for r in rows if r.klass != "pass"]
    layers_seen = sorted({r.id.split("/")[-1].split(":")[0] for r in rows})
    want = ["connected", "determinism", "dist", "merge_optimal", "node_optimal", "partition", "pooled", "recompute"]
    res = [("R0", "pass", "pass" if not bad and layers_seen == want else "; ".join(bad) or str(layers_seen),
            "a correct randomized method passes every layer", not bad and layers_seen == want)]
    targets = {pid: (SELFTEST_ENTRY, SELFTEST_FIXTURE) for pid, _f, _l in PLANTS}
    notes = {"RQ": "reported quality off by 1e-6", "RDIS": "a disconnected group, honest quality",
             "RCONST": "every seed the same answer", "RTURN": "half the seeds answered, and those answers again", "RUNIF": "uniformly random labels",
             "RWORST": "each answer the worst of 20 right ones", "RNOND": "answers differ under a fixed seed"}
    for row, (pid, _f, layers_hit) in zip(plant_rows(cand, refs_dir, cfg, out_dir, True, targets, threads=2), PLANTS):
        got = row.detail.split(":")[0] if row.klass == "pass" else row.outcome
        # the entry of the selftest holds every layer, so the first one a plant targets is the one that must see it
        res.append((pid, layers_hit[0], got, notes[pid], row.klass == "pass" and got.split()[0] == layers_hit[0]))
    how = {"objective": "modularity", "resolution": 1.0, "weighted": False, "properties": ["connected", "node_optimal", "merge_optimal"]}
    known = {(SELFTEST_ENTRY, "merge_optimal"): {"tool": "stub", "network": SELFTEST_FIXTURE, "system": "any", "failures": 10,
                                                 "seeds": 1000, "finding": "the selftest's"}}
    # one answer in a hundred can be improved, as in the library's own runs; ten in a hundred; one where no library's can
    for pid, count, rates, expect, note in (("RRARE", 1, known, DOC, "as rarely improvable as an established library's"),
                                            ("RTEN", 10, known, FAIL, "improvable ten times as often"),
                                            ("RONE", 1, {}, FAIL, "improvable once, where no library is")):
        tool = {SUBJECT: cand.fault_tool(dict(how, fault="RCUT", count=count))}
        got = {x.id.split("/")[-1]: str(x.outcome) for x in run_lane(cand, refs_dir, cfg, os.path.join(out_dir, pid), tool=tool,
                                                                    quiet=True, threads=2, rates=rates)[0]}
        others = {k: v for k, v in got.items() if k in ("connected", "node_optimal") and v != MATCH}
        res.append((pid, f"merge_optimal {expect}", f"merge_optimal {got.get('merge_optimal')}" + (f", {others}" if others else ""),
                    note, got.get("merge_optimal") == expect and not others))
    laws = {(SELFTEST_ENTRY, SELFTEST_FIXTURE, s): {
        "verdict": "decided by rounding", "smallest_p": "0", "of": "planted", "rejected_by": "stub", "alpha": "0.001", "tests": "1",
        "seeds": "1", "edges_sha256": rounding.digest(os.path.join(refs_dir, "fixtures", SELFTEST_FIXTURE, "edges.csv"))}
        for s in ("quality", "groups")}
    got = [x for x in run_lane(cand, refs_dir, cfg, os.path.join(out_dir, "RLAW"), quiet=True, threads=2, laws=laws)[0]
           if x.id.split("/")[-1].split(":")[0] in ("law", "dist", "pooled")]
    said = ", ".join(sorted(f"{x.id.split('/')[-1]} {x.outcome}" for x in got))
    want = "law:groups not_judged, law:quality not_judged"
    res.append(("RLAW", want, said, "a law that rounding decides is not judged, and not agreed", said == want))
    tool = {SUBJECT: cand.fault_tool({"fault": MUTATIONS["all"]})}
    mrows, _ = run_lane(cand, refs_dir, cfg, os.path.join(out_dir, "mut"), tool=tool, quiet=True, threads=2)
    surv = [s for s in mutation_survivors(mrows) if s[1] == "unexplained"]
    failing = [r for r in mrows if r.klass != "pass"]
    res.append(("RMUT", "a failing row, no unexplained survivor",
                f"{len(failing)} failing, {len(surv)} unexplained", "every value mutated (v * 1.5 + 7)",
                bool(failing) and not surv))
    return res
