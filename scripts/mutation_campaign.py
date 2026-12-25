#!/usr/bin/env python3
"""The mutation campaign of the runner's alarms: remove or weaken one check of the judge at a time
and require the selftest to notice.

    python3 scripts/mutation_campaign.py            # the whole campaign (the weekly workflow)
    python3 scripts/mutation_campaign.py --check    # only that every mutation still applies
    python3 scripts/mutation_campaign.py --only j10,s1 [--jobs N] [--report FILE.tsv] [--keep DIR]
    python3 scripts/mutation_campaign.py --list

A planted fault proves an alarm fires; it does not prove the alarm is the reason it fired. Where
two checks stand behind one another (the edge digest also sees a lost node, the sum also sees a
moved maximum) either can be deleted and every plant still comes out as planted. So each alarm is
listed here as a mutation: a file of runner/, the text of the check, the text that removes or
weakens it, and the plants of `python3 -m runner selftest` that must then miss. A run

  1. requires every mutation to apply: its text occurs exactly once in the file (a check that was
     rewritten or dropped fails here, so the list cannot fall behind the code);
  2. runs the named plants on the unchanged runner: each must be flagged;
  3. for each mutation, copies runner/ to a scratch directory, applies it, and runs the plants it
     names there: at least one of them must be MISSED. A mutant no named plant misses SURVIVES and
     fails the campaign: nothing would notice if that check stopped working. A mutant under which
     the selftest cannot run at all is reported as BROKEN and fails too (it shows nothing).

Exit 0 when every mutant is killed. --check does step 1 only (the checks workflow runs it on every
change; scripts/tests/test_mutation_campaign.py holds the list's shape).
"""
from __future__ import annotations

import argparse
import concurrent.futures
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# (id, file under runner/, the check, its replacement, the plants that must miss, what the alarm is)
MUTATIONS = [
    # ---- the comparison (runner/judge.py)
    ("nan-any", "judge.py", "        return a != a and b != b and cells.is_na(a) == cells.is_na(b)",
     "        return True", ("P4",), "NaN equals only NaN"),
    ("na-nan", "judge.py", "        return a != a and b != b and cells.is_na(a) == cells.is_na(b)",
     "        return a != a and b != b", ("JNA",), "NA is not NaN"),
    ("rel-wide", "judge.py", 'tol["abs"] + tol["rel"] * max(abs(a), abs(b)) + tol.get("unit_rel", 0.0)',
     'tol["abs"] + 3 * tol["rel"] * max(abs(a), abs(b)) + tol.get("unit_rel", 0.0)', ("T2R",),
     "the relative tolerance"),
    ("abs-wide", "judge.py", 'return abs(a - b) <= tol["abs"] +', 'return abs(a - b) <= 3 * tol["abs"] +', ("T2A",),
     "the absolute tolerance"),
    ("unit-wide", "judge.py", 'max(abs(a), abs(b)) + tol.get("unit_rel", 0.0) * max(1.0, abs(b))\n\n\n#',
     'max(abs(a), abs(b)) + 3 * tol.get("unit_rel", 0.0) * max(1.0, abs(b))\n\n\n#', ("T2U",), "the per-unit tolerance"),
    ("inf-finite", "judge.py", "    if math.isinf(a) or math.isinf(b):\n        return False\n    return abs(a - b) <= tol",
     "    return abs(a - b) <= tol", ("JIF", "JFI"), "an infinity never equals a finite value"),
    ("length", "judge.py", "    return len(a) == len(b) and all(_eq(x, y, tol) for x, y in zip(a, b))",
     "    return all(_eq(x, y, tol) for x, y in zip(a, b))", ("P3a",), "vectors of two lengths never match"),
    ("swapped", "judge.py", "        if o is not None and _same(ours, o, tol):", "        if False:", ("P2",),
     "an answer equal to another cell's reference is named swapped"),
    ("permuted", "judge.py", "    if _same(sorted(ours, key=_sort_key), sorted(ref, key=_sort_key), tol):", "    if False:",
     ("JPM",), "the reference's values in another order are named permuted"),
    ("undefined-length", "judge.py", "all(v != v for v in ours) and (len(ours) == len(ref_vals) or not ref_vals)",
     "all(v != v for v in ours)", ("JUL",), "an undefined row accepts NaN of the reference's length only"),
    ("no-variation", "judge.py", "    if hi - lo > floor:", "    if False:", ("JCV", "JCS"),
     "a vector with no variation does not pass a reference with variation"),
    ("no-variation-nudge", "judge.py", "    if z - a > level(a, z):", "    if z != a:", ("JCF",),
     "a last-bit difference is no variation"),
    ("no-variation-residue", "judge.py", "NEARLY_FLAT = 1e-3", "NEARLY_FLAT = 0.0", ("JCN",),
     "a right constant agrees with a solver's residue"),
    ("no-variation-noise", "judge.py", "    floor = max(float(noise), level(lo, hi))", "    floor = max(1.0, level(lo, hi))", ("JCE",),
     "a sampled reference's variation beyond its own error counts"),
    # ---- the verdict
    ("nothing-judged", "judge.py", "return self.required > 0 and self.required == self.judged and all(", "return all(",
     ("J0", "JRJ"), "a verdict needs rows, each planned row judged"),
    ("canary-expect", "judge.py", "            if r.outcome != r.expect:", "            if False:", ("H1",),
     "a canary passes at its planted outcome only"),
    # ---- the timing proofs
    ("threads", "judge.py", '        if outer >= c["threads_min_wall_s"] and cpu > outer * (threads + c["threads_margin"]):',
     "        if False:", ("JTT",), "more CPU time than the declared threads"),
    ("inner-over-outer", "judge.py", '        if inner > outer + c["inner_over_outer_s"]:', "        if False:", ("JTI",),
     "a reported time above the observed time"),
    ("outer-minus-inner", "judge.py", '        if outer - inner > max(c["clock_abs_s"], c["clock_rel"] * outer):',
     "        if False:", ("JTO",), "work outside the reported time"),
    ("fetch-time", "judge.py",
     '    if t["fetch_s"] is not None and t["fetch_s"] > c["fetch_base_s"] + c["fetch_per_byte_s"] * nbytes:',
     "    if False:", ("JTF",), "work hidden in the fetch"),
    # ---- the load proof (runner/run.py)
    ("loaded-n", "run.py", '    if resp["loaded_n"] != g["n"]:', "    if False:", ("LN",), "the node count loaded"),
    ("loaded-m", "run.py", '    if resp["loaded_m"] != g["m"]:', "    if False:", ("LM",), "the edge count loaded"),
    ("degree-digest", "run.py", '    if want_degrees is not None and resp["degree_digest"] != want_degrees:', "    if False:",
     ("LD",), "the degree sequence loaded"),
    ("edge-digest", "run.py", '    elif resp["edge_digest"] != want_edges:', "    elif False:", ("LE", "P5s"),
     "the edge list loaded"),
    ("no-edge-digest", "run.py", "    if want_edges is None:\n        facts.append(", "    if False:\n        facts.append(",
     ("LX",), "a load that cannot be proved fails"),
    ("version-pin", "run.py", '        if pin is not None and resp["version"] != pin:', "        if False:", ("P14",),
     "the tool version of the lock"),
    # ---- the verify lane's rules (runner/verify.py)
    ("one-sided-finite", "verify.py",
     "        if not (math.isfinite(a) and math.isfinite(b)):\n            return Outcome.mismatch_value, f\"index {i}: {a!r} against {b!r} (a one-sided",
     "        if False:\n            return Outcome.mismatch_value, f\"index {i}: {a!r} against {b!r} (a one-sided",
     ("VOI",), "a one-sided row needs finite values"),
    ("other-side", "verify.py", "        if other is not None:\n            reach", "        if False:\n            reach",
     ("VOS",), "the open side of a bound"),
    ("bound-slack", "verify.py",
     '        slack = tol["abs"] + tol["rel"] * max(abs(a), abs(b))\n        if (mode == "ge" and a < b - slack)',
     '        slack = 3 * (tol["abs"] + tol["rel"] * max(abs(a), abs(b)))\n        if (mode == "ge" and a < b - slack)',
     ("VO2", "VL2"), "the slack of a bound"),
    ("pin-value", "verify.py", '        if not judgemod._eq(a, p, tol):\n            return False, f"index {i}: {a!r}, pinned {p!r}"',
     '        if False:\n            return False, f"index {i}: {a!r}, pinned {p!r}"', ("VPU", "VD2"),
     "a pinned value that moved"),
    ("no-variation-rule", "verify.py",
     "        if why:\n            return Outcome.mismatch_value, why\n    return out", "    return out", ("JCV", "JCE"),
     "the verify lane applies the rule to every matched row"),
    # ---- a waived row, and what a gate may lean on (runner/declared.py, runner/verify.py)
    ("whole-factor", "declared.py",
     "            bad = min((_unfit(tool, xs, forms, tol, rng) for xs in _scaled(forms, other)), key=len)",
     "            bad = [i for i in range(len(tool)) if all(i in _unfit(tool, xs, forms, tol, rng) "
     "for xs in _scaled(forms, other) + [other])]", ("VWO",), "one factor for the whole answer"),
    ("established", "verify.py", "    if known is not None and not known[0]:", "    if False:", ("VSB",),
     "a waived row holds the candidate to the established value"),
    ("own-share", "verify.py", '    if n["own_tested"] > OWN_SHARE * held:', "    if False:", ("JGO",),
     "the share of the candidate's own conventions"),
    ("own-word", "verify.py", '    if n["own_untested"]:\n        listed', "    if False:\n        listed", ("JGW",),
     "a row on its author's word is no pass"),
    ("own-listed", "verify.py", "if f in known], OWN_TESTED), (forms, OWN_UNLISTED)", "if f in known], OWN_TESTED), "
     "(forms, OWN_TESTED)", ("JGL",), "a convention nobody documents is its author's own"),
    ("none-agreed", "verify.py", '    if not n["agreed"]:', "    if False:", ("JGN",), "a pass needs an agreed row"),
    ("declined-share", "verify.py", '    if n["declined"] > DECLINED_SHARE * every:', "    if False:", ("JGD",),
     "the share of refusals"),
    # ---- what the candidate is handed (runner/verify.py)
    ("opaque-input", "verify.py", '        sources[gid] = g["path"]\n        g["path"] = new\n',
     '        sources[gid] = g["path"]\n', ("NIN",), "the candidate's input is a copy outside the reference tree"),
    ("renamed-answer", "verify.py", "        out[perm[i]] = v\n", "        out[i] = v\n", ("NRP", "NRH"),
     "a node-indexed reference follows the renaming"),
    ("renamed-order", "verify.py", "    rng.shuffle(rows)\n", "    directed = True\n", ("NRR",),
     "the row order of a renamed input says nothing"),
    ("renamed-id", "verify.py", 'row["settings"], fixture=rid_g, fixture_meta=hashlib.sha256(rid_g.encode()).hexdigest())',
     'row["settings"])', ("NRI",), "a renamed input names no fixture"),
    ("renamed-problem", "verify.py", "            if outcome not in RELABEL_PASSED:\n                what = ",
     "            if False:\n                what = ", ("NRL",), "a failed renamed question fails the run"),
    ("renamed-seed", "verify.py", '    rng = random.Random("relabel:" + seed)', '    rng = random.Random("relabel:")',
     ("NRS",), "the run's seed decides the renaming"),
    # ---- the sized summaries (runner/sized.py)
    ("sum", "sized.py",
     '    if abs(mine["sum"] - theirs["sum"]) > abs_ * nfin + rel * max(mine["sumabs"], theirs["sumabs"]):', "    if False:",
     ("ZSU",), "the sum of a sized vector"),
    ("extremes", "sized.py", '    for name in ("min", "max"):\n        if not _close(mine[name], theirs[name], rel, abs_):',
     '    for name in ("min", "max"):\n        if False:', ("ZMX", "ZMN"), "the extremes of a sized vector"),
    ("order-statistics", "sized.py",
     '    for name in ("q", "top"):\n        for i, (a, b) in enumerate(zip(mine[name], theirs[name])):\n            if not _close(a, b, rel, abs_):',
     '    for name in ("q", "top"):\n        for i, (a, b) in enumerate(zip(mine[name], theirs[name])):\n            if False:',
     ("ZQ", "ZTP"), "the order statistics and top values of a sized vector"),
    ("sample", "sized.py",
     '    for i, a, b in zip(theirs["idx"], mine["val"], theirs["val"]):\n        if not _close(a, b, rel, abs_):',
     '    for i, a, b in zip(theirs["idx"], mine["val"], theirs["val"]):\n        if False:', ("ZSA",),
     "the seeded sample of a sized vector"),
    ("counts", "sized.py", '    for k in ("nan", "pinf", "ninf"):\n        if mine[k] != theirs[k]:',
     '    for k in ("nan", "pinf", "ninf"):\n        if False:', ("ZNA", "ZPI", "ZNI"), "the counts of NaN and infinities"),
    ("nonfinite-positions", "sized.py",
     '        if nonfinite_sha(ours) != theirs.get("nonfin"):\n            return False, "the positions of NaN or infinite values',
     '        if False:\n            return False, "the positions of NaN or infinite values', ("ZNP",),
     "the positions of NaN and infinities"),
    ("projections", "sized.py", "        if abs(d - t) > allow:", "        if False:", ("ZPJ", "ZGP"),
     "every element of a sized vector within its tolerance"),
    ("integer-hash", "sized.py",
     '    if exact and mine["kind"] == "int" and theirs["kind"] == "int" and mine["sha"] != theirs["sha"]:', "    if False:",
     ("ZIH",), "whole-number vectors compared exactly in full"),
    ("summary-length", "sized.py", '    if len(ours) != theirs["n"]:\n        return False, f"length',
     '    if False:\n        return False, f"length', ("ZLN",), "the length of a sized vector"),
    ("group-sizes", "sized.py", '        if "lens" in theirs and mine["lens"] != theirs["lens"]:', "        if False:", ("ZGL",),
     "the size of every group"),
    ("group-hash", "sized.py",
     '        if exact and "sha" in mine and "sha" in theirs:\n            if mine["sha"] == theirs["sha"]:\n                return True, "", False',
     '        if exact and "sha" in mine and "sha" in theirs:\n            if True:\n                return True, "", False',
     ("ZGH", "SX"), "groups compared exactly in full"),
    ("group-hash-infinity", "sized.py", "        if all(x.is_integer() for x in flat):\n            s[\"sha\"]",
     "        if len(flat) == len(members) and all(x.is_integer() for x in flat):\n            s[\"sha\"]", ("ZGH",),
     "the hash of groups survives an infinity"),
    ("group-counts", "sized.py", "            if k in theirs and mine[k] != theirs[k]:", "            if False:", ("ZGC",),
     "the counts of NaN and infinite group members"),
    ("group-nonfinite", "sized.py", '            if nonfinite_sha(flat) != theirs.get("nonfin"):', "            if False:", ("ZGN",),
     "the positions of NaN and infinite group members"),
    # ---- the layers (runner/layers.py)
    ("recompute", "layers.py", '    ok = d <= Fraction(float(spec.get("tol", 1e-12)))', "    ok = True", ("RQ",),
     "the reported quality recomputed"),
    ("connected", "layers.py", "        if len(seen) != len(members):", "        if False:", ("LCN",), "connected groups"),
    ("node-optimal", "layers.py",
     '    gain, where = _gains_node(g, lab, spec["objective"], gamma)\n    ok = gain <= Fraction(float(spec.get("slack", 0.0)))',
     '    gain, where = _gains_node(g, lab, spec["objective"], gamma)\n    ok = True', ("LNO",), "no node gains by moving"),
    ("merge-optimal", "layers.py",
     '    gain, where = _gains_merge(g, lab, spec["objective"], gamma)\n    ok = gain <= Fraction(float(spec.get("slack", 0.0)))',
     '    gain, where = _gains_merge(g, lab, spec["objective"], gamma)\n    ok = True', ("LMO",), "no two groups gain by merging"),
    ("dominant", "layers.py", "        if score and score.get(lab[v], Fraction(0)) < max(score.values()):", "        if False:",
     ("LDM",), "every label dominant among its neighbours"),
    ("finite-labels", "layers.py",
     "    return f\"node {bad[0]}'s label {lab[bad[0]]!r} is not a finite number\" if bad else \"\"", '    return ""',
     ("LFL",), "a label per node is a finite number"),
    ("label-count", "layers.py", '    if len(lab) != n:\n        return f"{len(lab)} labels for {n} nodes"',
     '    if False:\n        return f"{len(lab)} labels for {n} nodes"', ("LLN",), "a label per node"),
    ("holm", "layers.py", "        if pvalues[i] <= alpha / (m - rank):", "        if False:", ("RCONST", "RUNIF"),
     "the rejections of the distribution tests"),
    ("ks", "layers.py", '    return [("ks", d, p_ks), (f"chi2[{df}]", c2, p_c2)]',
     '    return [("ks", d, 1.0), (f"chi2[{df}]", c2, p_c2)]', ("LKS",), "the Kolmogorov-Smirnov test"),
    ("chi-square", "layers.py", '    return [("ks", d, p_ks), (f"chi2[{df}]", c2, p_c2)]',
     '    return [("ks", d, p_ks), (f"chi2[{df}]", c2, 1.0)]', ("LCH",), "the chi-square test"),
    ("determinism", "layers.py", '        h.update(struct.pack("<d", float(x)))', "        pass", ("RNOND",),
     "the same seeds give the same bytes"),
]


def by_id():
    return {m[0]: m for m in MUTATIONS}


def apply_problems(root: Path = ROOT) -> list[str]:
    """Why a mutation no longer applies to the runner under `root` ([] when each applies)."""
    out = []
    texts: dict[str, str] = {}
    for mid, name, old, new, plants, _what in MUTATIONS:
        if name not in texts:
            texts[name] = (root / "runner" / name).read_text()
        n = texts[name].count(old)
        if n != 1:
            out.append(f"{mid}: its check occurs {n} times in runner/{name} (exactly once is due): the check was "
                       "rewritten or dropped; bring the mutation up to date")
        if old == new or not plants:
            out.append(f"{mid}: changes nothing, or names no plant")
    ids = [m[0] for m in MUTATIONS]
    out += [f"{i}: listed twice" for i in sorted({i for i in ids if ids.count(i) > 1})]
    return out


def plant_problems(root: Path = ROOT) -> list[str]:
    """Plants a mutation names that the selftest does not run."""
    sys.path.insert(0, str(root))
    try:
        from runner import selftest
    finally:
        sys.path.pop(0)
    known = set(selftest.PLANTS)
    return [f"{mid}: names the plant {p}, which the selftest does not run"
            for mid, _f, _o, _n, plants, _w in MUTATIONS for p in plants if p not in known]


def run_selftest(cwd: Path, plants: tuple[str, ...], timeout: int) -> tuple[dict[str, str], str]:
    """({plant: "flagged" | "MISSED"}, the end of the output) of the named plants under `cwd`."""
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    env.pop("PYTHONPATH", None)
    try:
        r = subprocess.run([sys.executable, "-B", "-m", "runner", "selftest", "--only", ",".join(plants)],
                           cwd=cwd, capture_output=True, text=True, timeout=timeout, env=env)
        text = r.stdout
        tail = (r.stdout + r.stderr).strip().splitlines()[-1:] or [""]
    except subprocess.TimeoutExpired:
        return {}, f"no result within {timeout} s"
    seen = {}
    for line in text.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[1] in ("flagged", "MISSED"):
            seen[parts[0]] = parts[1]
    return seen, tail[0][:200]


def run_mutant(m, scratch: Path, timeout: int) -> tuple[str, str, str]:
    """(id, KILLED | SURVIVED | BROKEN, detail) of one mutation in its own copy of runner/."""
    mid, name, old, new, plants, _what = m
    work = scratch / mid
    shutil.copytree(ROOT / "runner", work / "runner", ignore=shutil.ignore_patterns("__pycache__"))
    path = work / "runner" / name
    path.write_text(path.read_text().replace(old, new))
    seen, tail = run_selftest(work, plants, timeout)
    shutil.rmtree(work, ignore_errors=True)
    absent = [p for p in plants if p not in seen]
    missed = [p for p in plants if seen.get(p) == "MISSED"]
    if missed:
        return mid, "KILLED", "missed by " + ", ".join(missed)
    if absent:
        return mid, "BROKEN", f"the selftest did not report {', '.join(absent)} ({tail})"
    return mid, "SURVIVED", "flagged as on the unchanged runner: " + ", ".join(plants)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true", help="only check that every mutation applies")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--only", default="", help="comma-separated mutation ids")
    ap.add_argument("--jobs", type=int, default=max(1, min(4, (os.cpu_count() or 2) // 2)))
    ap.add_argument("--timeout", type=int, default=900, help="seconds for one selftest run")
    ap.add_argument("--report", type=Path, help="write the table here (TSV)")
    ap.add_argument("--keep", type=Path, help="the scratch directory (default: a temporary one, removed)")
    a = ap.parse_args(argv)
    if a.list:
        for mid, name, _o, _n, plants, what in MUTATIONS:
            print(f"{mid}\trunner/{name}\t{','.join(plants)}\t{what}")
        return 0
    bad = apply_problems() + plant_problems()
    for b in bad:
        print(f"FAIL {b}")
    if bad or a.check:
        print(f"mutations {len(MUTATIONS)}, applying {len(MUTATIONS) - len({b.split(':')[0] for b in bad})}")
        return 1 if bad else 0
    want = [x for x in a.only.split(",") if x]
    unknown = [x for x in want if x not in by_id()]
    if unknown:
        ap.error("no such mutation: " + ", ".join(unknown))
    todo = [m for m in MUTATIONS if not want or m[0] in want]
    plants = tuple(dict.fromkeys(p for m in todo for p in m[4]))
    base, tail = run_selftest(ROOT, plants, a.timeout * 2)
    not_flagged = [p for p in plants if base.get(p) != "flagged"]
    if not_flagged:
        print(f"FAIL the unchanged runner does not flag {', '.join(not_flagged)} ({tail}): nothing to compare with")
        return 1
    print(f"unchanged runner: {len(plants)} plants flagged")
    scratch = a.keep or Path(tempfile.mkdtemp(prefix="mutation-campaign-"))
    scratch.mkdir(parents=True, exist_ok=True)
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, a.jobs)) as ex:
            results = list(ex.map(lambda m: run_mutant(m, scratch, a.timeout), todo))
    finally:
        if not a.keep:
            shutil.rmtree(scratch, ignore_errors=True)
    what = {m[0]: m[5] for m in MUTATIONS}
    lines = [f"{mid}\t{state}\t{what[mid]}\t{detail}" for mid, state, detail in results]
    for line in lines:
        print(line)
    if a.report:
        a.report.write_text("mutation\tresult\talarm\tdetail\n" + "\n".join(lines) + "\n")
    killed = sum(1 for _m, s, _d in results if s == "KILLED")
    print(f"mutants {len(results)}, killed {killed}, survived {sum(1 for _m, s, _d in results if s == 'SURVIVED')}, "
          f"broken {sum(1 for _m, s, _d in results if s == 'BROKEN')}")
    return 0 if killed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
