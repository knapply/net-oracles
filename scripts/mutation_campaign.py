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
     names there: every one of them must be MISSED. A plant still flagged means that the mutant
     SURVIVES it: another check stands in front, so the plant does not show this one, and the
     campaign fails. A mutant under which the selftest cannot run at all is reported as BROKEN and
     fails too (it shows nothing).

Every plant of the selftest is named by a mutation, or by BY_REASON with why it needs none.

A rule that no plant reaches stands under TESTED with the unit test that holds it: the test passes on the unchanged tree and
must fail, by an assertion of its own, on a copy with the rule removed or weakened.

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
    ("abs-wide", "judge.py", 'return abs(a - b) <= tol["abs"] +', 'return abs(a - b) <= 3 * tol["abs"] +', ("T2A", "VP2", "VSR"),
     "the absolute tolerance"),
    ("unit-wide", "judge.py", 'max(abs(a), abs(b)) + tol.get("unit_rel", 0.0) * max(1.0, abs(b))\n\n\ndef at(',
     'max(abs(a), abs(b)) + 3 * tol.get("unit_rel", 0.0) * max(1.0, abs(b))\n\n\ndef at(', ("T2U", "K2"), "the per-unit tolerance"),
    ("inf-finite", "judge.py", "    if math.isinf(a) or math.isinf(b):\n        return False\n    return abs(a - b) <= tol",
     "    return abs(a - b) <= tol", ("JIF", "JFI"), "an infinity never equals a finite value"),
    ("length", "judge.py", "    return len(a) == len(b) and all(_eq(x, y, at(tol, i))",
     "    return all(_eq(x, y, at(tol, i))", ("P3a", "P3b"), "vectors of two lengths never match"),
    ("swapped", "judge.py", "        if o is not None and _same(ours, o, tol):", "        if False:", ("P2",),
     "an answer equal to another cell's reference is named swapped"),
    ("permuted", "judge.py", "    if _same(sorted(ours, key=_sort_key), sorted(ref, key=_sort_key), {k: v for k, v in tol.items() if k != \"more\"}):", "    if False:",
     ("JPM",), "the reference's values in another order are named permuted"),
    ("undefined-length", "judge.py", "all(v != v for v in ours) and (len(ours) == len(ref_vals) or not ref_vals)",
     "all(v != v for v in ours)", ("JUL", "KU"), "an undefined row accepts NaN of the reference's length only"),
    ("no-variation", "judge.py", "    if hi - lo > floor:", "    if False:", ("JCV", "JCS"),
     "a vector with no variation does not pass a reference with variation"),
    ("flat-and-zero", "judge.py", '        if max(abs(lo), abs(hi)) > FLAT_FLOOR["abs"] and _eq(0.0, lo, tol)', "        if False and _eq(0.0, lo, tol)",
     ("JCZ",), "a constant reference that zero equals tells no answer from none"),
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
     "        if False:", ("JTO", "P11"), "work outside the reported time"),
    ("fetch-time", "judge.py",
     '    if t["fetch_s"] is not None and t["fetch_s"] > c["fetch_base_s"] + c["fetch_per_byte_s"] * nbytes:',
     "    if False:", ("JTF", "P12"), "work hidden in the fetch"),
    # ---- the load proof (runner/run.py)
    ("loaded-n", "run.py", '    if resp["loaded_n"] != g["n"]:', "    if False:", ("LN",), "the node count loaded"),
    ("loaded-m", "run.py", '    if resp["loaded_m"] != g["m"]:', "    if False:", ("LM",), "the edge count loaded"),
    ("degree-digest", "run.py", '    if want_degrees is not None and resp["degree_digest"] != want_degrees:', "    if False:",
     ("LD",), "the degree sequence loaded"),
    ("edge-digest", "run.py", '    elif resp["edge_digest"] != want_edges:', "    elif False:", ("LE", "P5e", "P5w", "P5s", "V5e", "V5w", "V5s"),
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
     "        if why:\n            return Outcome.mismatch_value, why\n    room = ", "    room = ", ("JCV", "JCE"),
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
    ("none-agreed", "verify.py", '    if not agreed:', "    if False:", ("JGN",), "a pass needs an agreed row"),
    ("declined-share", "verify.py", '    if n["declined"] > DECLINED_SHARE * every:', "    if False:", ("JGD",),
     "the share of refusals"),
    # ---- what the candidate is handed (runner/verify.py)
    ("opaque-input", "verify.py", '        sources[gid] = g["path"]\n        g["path"] = new\n',
     '        sources[gid] = g["path"]\n', ("NIN",), "the candidate's input is a copy outside the reference tree"),
    ("renamed-answer", "renamed.py", "            out[perm[i]] = v\n", "            out[i] = v\n", ("NRP", "NRH"),
     "a node-indexed reference follows the renaming"),
    ("renamed-order", "verify.py", "    rows = [rows[k] for k in order]\n", "    directed = True\n", ("NRR",),
     "the row order of a renamed input says nothing"),
    ("told-id", "run.py", '        settings["fixture"] = "g" +', '        "g" +', ("NRW", "NRI"), "a call names no fixture"),
    ("told-digest", "run.py", 'HANDED = ("path", "n",', 'HANDED = ("path", "sha256", "n",', ("NRW", "NRI"),
     "a tool is not told the digest of the file"),
    ("told-meta", "run.py", 'if k != "fixture_meta"}', "if True}", ("NRI",), "nor the digest of what describes it"),
    ("renamed-whole", "verify.py", '    kind = rules["kinds"][m["entry"]]\n',
     '    kind = {"node": "node"}.get(rules["kinds"][m["entry"]])\n', ("NRC", "NRH"), "a value of the whole network is asked again too"),
    ("renamed-problem", "verify.py", "            if outcome not in RELABEL_PASSED:\n                what = ",
     "            if False:\n                what = ", ("NRL",), "a failed renamed question fails the run"),
    ("renamed-seed", "verify.py", '    rng = random.Random("relabel:" + seed)', '    rng = random.Random("relabel:")',
     ("NRS",), "the run's seed decides the renaming"),
    ("renamed-modes", "verify.py", 'graphs[rid_g]["type"] = renamed.of_nodes(g["type"], perm)', 'graphs[rid_g]["type"] = g["type"]', ("NRM",),
     "the mode of a node moves with the node"),
    # ---- the sized summaries (runner/sized.py)
    ("sum", "sized.py",
     '    if abs(mine["sum"] - theirs["sum"]) > abs_ * nfin + rel * size + _room(rel, abs_, size):', "    if False:",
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
    ("group-sum", "sized.py", '        if abs(mine["sum"] - theirs["sum"]) > abs_ * nm + rel', "        if False and rel", ("ZGS",),
     "the sum of the members of groups"),
    ("one-sided-summary", "sized.py", 'return len(summary.get("idx", ())) == summary.get("n")', "return True", ("ZUR",),
     "a limit is not read from a sample"),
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
     ("ZGH",), "groups compared exactly in full"),
    ("labels-hash", "sized.py", 'theirs["kind"] == "int" and mine["sha"] != theirs["sha"]:', 'theirs["kind"] == "int" and False:', ("SX",),
     "labels compared exactly in full"),
    ("group-hash-infinity", "sized.py", "        if all(x.is_integer() for x in flat):\n            s[\"sha\"]",
     "        if len(flat) == len(members) and all(x.is_integer() for x in flat):\n            s[\"sha\"]", ("ZGH",),
     "the hash of groups survives an infinity"),
    ("group-counts", "sized.py", "            if k in theirs and mine[k] != theirs[k]:", "            if False:", ("ZGC",),
     "the counts of NaN and infinite group members"),
    ("group-nonfinite", "sized.py", '            if nonfinite_sha(flat) != theirs.get("nonfin"):', "            if False:", ("ZGN",),
     "the positions of NaN and infinite group members"),
    ("na-count", "sized.py", '        if k != theirs["na"]:', "        if False:", ("ZVN", "ZVA", "ZVG"), "NA told from NaN by its count"),
    ("na-places", "sized.py", '        if places != theirs.get("nas"):', "        if False:", ("ZVP",), "NA told from NaN by its places"),
    ("na-older-summary", "sized.py", '    return (None, NA_UNTOLD) if k else None', "    return None", ("ZVO",),
     "NA beside a summary that cannot tell it is not judged"),
    ("na-undeclared", "sized.py", '    if declared is not None and "NA" not in declared:', "    if False:", ("ZVD", "ZVO"),
     "NA beside an older summary of an entry that declares none"),
    # ---- the layers (runner/layers.py)
    ("recompute", "layers.py", '    ok = d <= Fraction(float(spec.get("tol", 1e-12)))', "    ok = True", ("RQ",),
     "the reported quality recomputed"),
    ("connected", "layers.py", "        if len(seen) != len(members):", "        if False:", ("LCN", "RDIS"), "connected groups"),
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
    ("holm", "layers.py", "        if pvalues[i] <= alpha / (m - rank):", "        if False:", ("RCONST", "RUNIF", "RWORST"),
     "the rejections of the distribution tests"),
    ("ks", "layers.py", '    return [("ks", d, p_ks), (f"chi2[{df}]", c2, p_c2)]',
     '    return [("ks", d, 1.0), (f"chi2[{df}]", c2, p_c2)]', ("LKS",), "the Kolmogorov-Smirnov test"),
    ("chi-square", "layers.py", '    return [("ks", d, p_ks), (f"chi2[{df}]", c2, p_c2)]',
     '    return [("ks", d, p_ks), (f"chi2[{df}]", c2, 1.0)]', ("LCH",), "the chi-square test"),
    ("repeats", "layers.py", '("cycle of seeds", at, min(1.0, low * lags))]', '("cycle of seeds", at, 1.0)]', ("RTURN",),
     "answers given again in turn"),
    ("determinism", "layers.py", '        h.update(struct.pack("<d", float(x)))', "        pass", ("RNOND",),
     "the same seeds give the same bytes"),
    ("rounding-judged", "randomized.py", "        if why:\n            away[stat] = why", "        if False:\n            away[stat] = why",
     ("RLAW",), "a law that rounding decides is not judged"),
    ("rare-any", "randomized.py", "    if p > rounding.RARE_ALPHA:", "    if True:", ("RTEN",),
     "answers improvable more often than a library's are wrong"),
    ("rare-none", "randomized.py", "    if p > rounding.RARE_ALPHA:", "    if False:", ("RRARE",),
     "answers improvable as rarely as a library's are documented"),
    ("rare-unknown", "randomized.py", "    if x is None:\n        return FAIL, \"\"", "    if x is None:\n        return DOC, \"\"",
     ("RONE",), "one improvable answer is wrong where no library has any"),
    # ---- answers that rest on draws (runner/spread.py, runner/estimates.py, a manifest entry's `most`)
    ("draws-read", "verify.py", "        if (spread and out[0] == Outcome.mismatch_value", "        if (False and out[0] == Outcome.mismatch_value", ("DWH",),
     "a search is held to the draws of the tool's own"),
    ("draws-bound", "spread.py", '    return 2 * rec["worst"] - rec["median"]', '    return 2.01 * rec["worst"] - rec["median"]', ("DWO",),
     "the bound lies as far beyond the worst draw as that beyond the median"),
    ("draws-beyond", "verify.py", "            return again if again[0] == Outcome.match else (", '            return (Outcome.match, "") if again else (',
     ("DWO", "DWF", "DGO"), "an answer beyond the draws is wrong"),
    ("draws-open-side", "verify.py", "                and ordered_outcome(special, ours, ref, tol)[0] == Outcome.mismatch_value):",
     "                and True):", ("DWS", "DGS"), "the open side is held beside draws too"),
    ("draws-entry", "spread.py", "    own = table.get((entry, oracle, network)) if oracle != PROGRAM else None",
     "    own = next((r for k, r in table.items() if k[1:] == (oracle, network)), None) if oracle != PROGRAM else None", ("DWE",),
     "a line is of one entry"),
    ("draws-side", "spread.py", "    own = table.get((entry, oracle, network)) if oracle != PROGRAM else None",
     "    own = next((r for k, r in table.items() if k[::2] == (entry, network) and k[1] != PROGRAM), None)", ("DWX",), "a line is of one side"),
    ("draws-hold", "spread.py", '    return min(rec["best"], rec["worst"]) - slack <= x <= max(rec["best"], rec["worst"]) + slack', "    return True", ("DWR",),
     "a line whose draws do not hold the reference widens nothing"),
    ("draws-most", "verify.py", '[max(ref[0], most) if special == "le" else min(ref[0], most)]', "[max(ref[0], most)]", ("DGH", "DGP"),
     "a search for the most is held from below by its draws"),
    ("draws-better", "verify.py", '        if (mode == "ge" and a < b - slack) or (mode == "le" and a > b + slack):',
     '        if (mode == "ge" and abs(a - b) > slack) or (mode == "le" and a > b + slack):', ("DGB",),
     "a search that finds more than the tool's is not refused for it"),
    ("draws-of-groups", "verify.py", '        if out[0] == Outcome.match and meta["special"] in ("ge", "le") and meta.get("graph") is not None:',
     '        if False:', ("DGQ",), "inside a bound a value is still held to what groups can have"),
    ("draws-network-read", "verify.py", '    if m["special"] in ("ge", "le") and (m["entry"], m["oracle"]) in words.WITHIN:', "    if False:", ("DGQ",),
     "the network is read for a search's row"),
    ("draws-of-groups-all", "words.py", "        return rule(g, [float(x) for x in values]) or None", '        return "no"', ("DGW",),
     "a value that groups can have is not refused"),
    ("draws-program", "spread.py", "    return [own] + [r for (e, o, n), r in sorted(table.items()) if (e, n) == (entry, network) and o != oracle]", "    return [own]",
     ("DGP",), "what the program written from the statement reaches is reached"),
    ("draws-others", "spread.py", "if (e, n) == (entry, network) and o != oracle]", "if (e, n) == (entry, network) and o == PROGRAM]", ("DGT",),
     "what another tool reaches is reached"),
    ("draws-network", "spread.py", "if (e, n) == (entry, network) and o != oracle]", "if e == entry and o != oracle]", ("DGO",),
     "a line is of one network"),
    ("draws-loosest", "spread.py", '    return (max if mode == "le" else min)(bound(r) for r in recs)', '    return (min if mode == "le" else max)(bound(r) for r in recs)',
     ("DGP",), "the loosest of the bounds counts"),
    ("draws-program-alone", "spread.py", "    if own is None:\n        return None\n    return [own] + [r for",
     "    if own is None:\n        own = table.get((entry, PROGRAM, network))\n    if own is None:\n        return None\n    return [own] + [r for", ("DGA",),
     "the program's draws widen a tool's line and stand for none"),
    ("draws-order", "spread.py", "            if not (best <= median <= worst or best >= median >= worst):", "            if False:", ("DLO",),
     "a line's median lies between its ends"),
    ("draws-twice", "spread.py", "            if tuple(c[:3]) in out:", "            if False:", ("DLT",), "one line for a cell"),
    ("draws-finite", "spread.py", "            if not all(map(math.isfinite, (best, median, worst))):", "            if False:", ("DLI",),
     "a line holds finite numbers"),
    ("draws-enough", "spread.py", "            if int(c[3]) < FEWEST:", "            if False:", ("DLN",), "a line rests on 200 draws"),
    ("optimum-read", "verify.py", 'better(ours, ref, meta.get("most")):', "False:", ("DMH",), "a better mean quality is not wrong"),
    ("optimum-above", "verify.py", "y < x <= top + 1e-9", "y < x", ("DMO",), "no quality is above the optimum"),
    ("optimum-below", "verify.py", "y < x <= top + 1e-9", "x <= top + 1e-9", ("DML",), "a poorer mean keeps the window"),
    ("optimum-proven", "verify.py", "    if not most or len(ours) != 1 or len(ref) != 1 or len(most) != 1:\n        return False\n",
     "    most = most or [math.inf]\n    if len(ours) != 1:\n        return False\n    if most[0] == math.inf:\n        return ours[0] > ref[0]\n",
     ("DMN",), "without a proven optimum the window stays"),
    ("two-samples", "verify.py", "abs_ = max(abs_, estmod.widest(estimated[key], n_own, behind, refs.mode_values(raw, mode)))", "pass", ("DSH",),
     "two finite samples have the noise of both"),
    ("share-bound", "estimates.py", "    return third + math.sqrt(", "    return 1.0 + math.sqrt(", ("DSO", "DSI"), "how far a share may lie off"),
    ("share-own", "estimates.py", "        if not 0 <= x <= 1 + SURE or abs(x - y) > most + 1e-12:", "        if not 0 <= x <= 1 + SURE:", ("DSI",),
     "each share has the bound of its own size"),
    ("share-range", "estimates.py", "        if not 0 <= x <= 1 + SURE or abs(x - y) > most + 1e-12:", "        if abs(x - y) > most + 1e-12:", ("DSR",),
     "a share lies between 0 and 1"),
    ("exact-beside", "verify.py", "                        elif exact_sides and n_own and behind and raw is not None:",
     "                        elif exact_sides and n_own and raw is not None:", ("DSX",), "the exact side keeps the entry's tolerance"),
    ("draws-named", "verify.py", "                        elif exact_sides and n_own and behind and raw is not None:",
     "                        elif exact_sides and behind and raw is not None:", ("DSU",), "only an answer that names its draws has their room"),
    ("exact-precision", "verify.py", "                    if oracle in exact_sides and not n_own:", "                    if False:", ("DSE", "DEU"),
     "an answer that names no draws is held to the exact side's precision"),
    ("joint", "estimates.py", "    if got and got[0] > got[1]:", "    if False:", ("DSB",), "all shares together are an estimate of one law"),
    ("joint-most", "estimates.py", "    lam = min(lam, float(most)) if most else lam\n", "", ("DSB",), "how many shares one draw can raise"),
    ("mean-room", "estimates.py", "    return math.sqrt(one_draw(rec, draws, reference) / one", "    return 2 * math.sqrt(one_draw(rec, draws, reference) / one",
     ("DEO",), "a mean has the room of its draws"),
    ("mean-narrow", "estimates.py", "    return math.sqrt(one_draw(rec, draws, reference) / one", "    return 0.5 * math.sqrt(one_draw(rec, draws, reference) / one",
     ("DEH",), "a mean of fewer draws is judged for what it is"),
    ("draws-fewest", "estimates.py", "        if n < fewest(catalog[e]):", "        if False:", ("DEF",), "the fewest draws that may be declared"),
    # ---- a judge too strict, or too wide by an order: the controls and the coarse plants
    ("rel-ten", "judge.py", 'tol["abs"] + tol["rel"] * max(abs(a), abs(b)) + tol.get("unit_rel", 0.0)',
     'tol["abs"] + 20 * tol["rel"] * max(abs(a), abs(b)) + tol.get("unit_rel", 0.0)', ("P1", "C1"),
     "a value ten tolerances off, in a row and in a canary"),
    ("rel-narrow", "judge.py", 'tol["abs"] + tol["rel"] * max(abs(a), abs(b)) + tol.get("unit_rel", 0.0)',
     'tol["abs"] + 0.3 * tol["rel"] * max(abs(a), abs(b)) + tol.get("unit_rel", 0.0)', ("THR",),
     "a value inside the relative tolerance matches"),
    ("abs-narrow", "judge.py", 'return abs(a - b) <= tol["abs"] +', 'return abs(a - b) <= 0.3 * tol["abs"] +',
     ("THA", "VPH", "VDH"), "a value inside the absolute tolerance matches"),
    ("unit-narrow", "judge.py", 'max(abs(a), abs(b)) + tol.get("unit_rel", 0.0) * max(1.0, abs(b))\n\n\ndef at(',
     'max(abs(a), abs(b)) + 0.3 * tol.get("unit_rel", 0.0) * max(1.0, abs(b))\n\n\ndef at(', ("THU", "KH"),
     "a value inside the per-unit tolerance matches"),
    ("exact-bits", "judge.py", "    if a == b:                                  # also inf == inf and -0.0 == 0.0",
     "    if a == b or abs(a - b) <= 1e-12:", ("T0", "K0"), "a zero tolerance asks for the same number"),
    ("inf-itself", "judge.py", "    if a == b:                                  # also inf == inf and -0.0 == 0.0",
     "    if a == b and not math.isinf(a):", ("JII",), "an infinity equals itself"),
    ("no-variation-floor", "judge.py", 'FLAT_FLOOR = {"abs": 1e-9, "rel": 1e-6}', 'FLAT_FLOOR = {"abs": 1e-2, "rel": 1e-6}',
     ("JCA",), "an answer that varies is held to the tolerance alone"),
    ("no-variation-solver", "judge.py",
     "    floor = max(float(noise), level(lo, hi))\n    if tol is not None:", "    floor = float(noise)\n    if False:",
     ("JCH",), "a reference that varies by a solver's residue counts as flat"),
    ("no-variation-sampled", "judge.py", "    floor = max(float(noise), level(lo, hi))", "    floor = level(lo, hi)", ("JCD",),
     "a sampled reference's own error is no variation"),
    ("missing-judged", "judge.py", "        if row.outcome != Outcome.missing:\n            judged += 1",
     "        if True:\n            judged += 1", ("P15",), "a planned cell without a record is not judged"),
    ("missing-blob", "judge.py", '    if vals is not None and len(vals) != rec["value"]["len"]:\n        return None\n    return vals',
     '    if vals is not None and len(vals) != rec["value"]["len"]:\n        return None\n    return [] if vals is None else vals',
     ("VU",), "a value vector that cannot be read is no value"),
    ("clock-strict", "judge.py", '        if outer - inner > max(c["clock_abs_s"], c["clock_rel"] * outer):',
     '        if outer - inner > 0:', ("JT0",),
     "a clean timing record passes"),
    # ---- the executor: each way a tool can fail is called by its name (runner/run.py)
    ("load-refused", "run.py", "    if facts:\n        raise CellFail(Status.wrong_input,",
     "    if False:\n        raise CellFail(Status.wrong_input,", ("P5a", "P5b", "P5c", "V5a", "V5b", "V5c"),
     "a load that differs from the fixture stops the cell"),
    ("stall", "run.py", '            if now - last_progress >= lim["stall_s"]:', "            if False:", ("P6",),
     "a process that does nothing"),
    ("wall-limit", "run.py", "                raise CellFail(Status.timeout, f\"wall limit", "                raise CellFail(Status.stalled, f\"wall limit",
     ("P7",), "a run at its wall limit is called a timeout"),
    ("memory-limit", "run.py", "                raise CellFail(Status.oom, f\"resident", "                raise CellFail(Status.crash, f\"resident",
     ("P10",), "a run past its memory limit is called out of memory"),
    ("exit-code", "run.py", "        if rc == 0:\n            return CellFail(Status.garbage,",
     "        if rc is not None:\n            return CellFail(Status.garbage,", ("P8a", "P8b"), "a tool that dies is a crash"),
    ("not-json", "run.py", '            raise CellFail(Status.garbage, f"not JSON: {head!r}")', '            resp = {"ok": False}',
     ("P9a",), "a line that is not JSON"),
    ("response-shape", "run.py", "        if name not in resp or not pred(resp[name]):", "        if False:", ("P9b",),
     "a response of the wrong shape"),
    ("record-per-cell", "run.py", "        out = [records[c.key] for c in cells]",
     "        out = [records[c.key] for c in cells + cells[-1:]]", ("P15x",), "one record per planned cell"),
    ("cache-audit", "run.py", "            if diff:\n                rows.append(", "            if False:\n                rows.append(",
     ("F17",), "a cached record that a new run contradicts"),
    # ---- the cache (runner/store.py, runner/plan.py)
    ("record-checksum", "store.py", "    if schema.sha256_text(schema.canon(rec)) != total:", "    if False:", ("F15",),
     "a cached record edited after it was written"),
    ("key-graph", "plan.py", '[graph["sha256"], graph["n"],', '[graph["n"],', ("P16", "F16"), "the graph is part of a cell's key"),
    ("key-settings", "plan.py", "akey, graph_sha, entry, settings, work]", "akey, graph_sha, entry, work]", ("P16", "F16"),
     "the settings are part of a cell's key"),
    ("key-version", "plan.py", 'tool.get("name"), tool.get("version"), tool.get("env_lock")', 'tool.get("name"), tool.get("env_lock")',
     ("P16", "F16"), "the tool's version is part of a cell's key"),
    ("key-adapter", "plan.py", "not cmd else None, [_file_digest(f) for f in files],", "not cmd else None, len(files),",
     ("P16", "F16"), "the adapter's text is part of a cell's key"),
    ("key-dirty", "plan.py", "        if diff.strip() or untracked.strip():", "        if False:", ("P16", "F16"),
     "an uncommitted change of the candidate is part of a cell's key"),
    # ---- the verify lane
    ("verify-load", "verify.py", '            parts["load"], parts["tool"] = lresp, resp\n            raise\n',
     '            parts["load"], parts["tool"] = lresp, resp\n', ("V5a", "V5b", "V5c", "V5e", "V5w", "V5s"),
     "the verify lane stops at a load that differs"),
    ("bound-narrow", "verify.py", '        slack = tol["abs"] + tol["rel"] * max(abs(a), abs(b))\n        if (mode == "ge" and a < b - slack)',
     '        slack = 0.3 * (tol["abs"] + tol["rel"] * max(abs(a), abs(b)))\n        if (mode == "ge" and a < b - slack)',
     ("VOH", "VLH"), "a value inside the slack of a bound matches"),
    ("expect-unfit", "verify.py", '    if fits is False and any(k not in ("same_as", "property") for f in expect for k in f):',
     "    if False:", ("VE2",), "a waived value that does not fit the declared form"),
    ("expect-fit", "verify.py", '    if fits is False and any(k not in ("same_as", "property") for f in expect for k in f):',
     '    if any(k not in ("same_as", "property") for f in expect for k in f):', ("VEH",), "a waived value that fits the declared form passes"),
    ("established-fit", "verify.py", "    if known is not None and not known[0]:", "    if known is not None:", ("VSG",),
     "a waived row passes with the established value"),
    ("own-fit", "verify.py", "        if fits:\n            return True, why, cls\n", "        if fits:\n            return False, why, cls\n",
     ("VWH",), "a candidate's reading that holds passes"),
    ("valid-only", "verify.py", '        if only and r.info["class"] == OBJECT_CHECKED:', "        if False:", ("BL", "BP"),
     "an object that proves nothing does not agree"),
    ("undecided", "verify.py", '    elif how == "NotDecided":\n        out = {"undecided":', '    elif how == "NotDecided":\n        out = {"refused":',
     ("BU",), "a check that cannot decide says so"),
    ("undecided-undefined", "verify.py", '                if m["decl"] == "undefined":\n                    r.outcome, r.info["class"] = Outcome.undefined',
     '                if False:\n                    r.outcome, r.info["class"] = Outcome.undefined', ("BN",),
     "a cell declared undefined waits for no decision"),
    ("broken-check", "verify.py", '    else:\n        out = {"broken": f"the runner', '    else:\n        out = {"refused": f"the runner',
     ("BE",), "a check that breaks is the runner's error, not the answer's"),
    ("check-time", "guarded.py", "os.WTERMSIG(status) in (signal.SIGXCPU, signal.SIGKILL):", "os.WTERMSIG(status) in (signal.SIGKILL,):",
     ("BT",), "a check past its time limit decides nothing"),
    ("check-time-apart", "guarded.py", "            if used - cpu0 > cpu:\n                return STOPPED,", "            if used - cpu0 > cpu:\n                return FAILED,",
     ("BW",), "nor does one where no process can be forked"),
    ("check-prints", "guarded.py", "    os.dup2(2, 1)\n", "", ("BO",), "what a check prints is no part of its answer"),
    # ---- the object checks and what they prove (runner/objects.py, runner/standing.py)
    ("rule-infinity", "objects.py", "<= abs_ + rel * max(abs(x), abs(y)) < math.inf)", "<= abs_ + rel * max(abs(x), abs(y)))",
     ("BIN", "BII", "BIF"), "a tool's rule: an infinity is itself alone, however wide a relative tolerance is there"),
    ("arcs-too-many", "objects.py",
     "    if any(not reach[c] >> a & 1 for a, c in (pairs[i] for i in cut)):\n        return [0.0]\n    fewest = fewest_arcs(g, len(cut))\n"
     "    return [b(fewest is None or len(cut) <= fewest)]", "    return [1.0]", ("BF",), "more arcs removed than needed"),
    ("nodes-too-many", "objects.py",
     "        if acyclic(g.n, more, g.directed):\n            return [0.0]\n    fewest = fewest_nodes(g, len(s))\n"
     "    return [b(fewest is None or len(s) <= fewest)]", "        pass\n    return [1.0]", ("BV",), "more nodes removed than needed"),
    ("colours-too-many", "objects.py",
     "    given = proper(adj, col) and _strategy_gives(g, adj, col, strategy) is not False\n    return [b(given), b(_few_colours(adj, col, strategy, given))]",
     "    return [b(proper(adj, col)), 1.0]", ("BC",), "a colouring that no greedy order gives"),
    ("matching-not-maximal", "objects.py", "    return [b(ok), b(ok and not any(u not in used for v in free for u in adj[v]))]",
     "    return [b(ok), b(ok)]", ("BM",), "a matching with an edge left free"),
    ("louvain-unmoved", "objects.py", "    return [1.0, b(q.total(lab) >= 0 and all(x <= LOUVAIN_STOPS * q.scale() for x in q.merge_gains(lab).values()))]",
     "    return [1.0, 1.0]", ("BQ",), "groups that would gain by joining"),
    ("answer-size", "objects.py", "    if len(flat) > most:", "    if False:", ("BS",), "an answer longer than any right one"),
    ("coordinate-size", "objects.py", "        return [(math.nan, math.nan), (0.0, 0.0)]", "        return [(0.0, 0.0), (0.0, 0.0)]", ("BX",),
     "coordinates whose squares are no numbers"),
    # ---- the overlay (runner/references.py, runner/verify.py, runner/candidate.py)
    ("overlay-read", "references.py", "                out.append((OVERLAY_AREA, key, spec))", "                pass", ("OM", "OC", "OS"),
     "the rows of an overlay are planned"),
    ("overlay-canary", "verify.py", "([OVERLAY_CANARY] if has_overlay else [])", "[]", ("OC",), "a canary on an overlay row"),
    ("overlay-counted", "verify.py",
     'head = "overlay." if r.get("overlay") else "sized." if r.get("sized") else ""\n        by.setdefault(head + r["graph"], [])',
     'head = "sized." if r.get("sized") else ""\n        by.setdefault(head + r["graph"], [])', ("OS",),
     "overlay rows counted apart"),
    ("overlay-public", "references.py", "        if key in public:", "        if False:", ("OR1",), "an overlay key of the public manifest"),
    ("overlay-key-form", "references.py",
     "                raise ReferenceError_(f\"{where}: oracle key {oracle!r} is not of the form <tool>/<entry> \"\n"
     "                                      \"(an overlay row reads another entry's goldens)\")",
     '                parts = [str(oracle), "degree"]', ("OR2",), "an overlay source that names no entry"),
    ("overlay-only-on", "references.py",
     "                raise ReferenceError_(f\"{where}: oracle {oracle!r} has no `only_on` (the fixtures it is read on)\")",
     "                os_[\"only_on\"] = only = []", ("OR3",), "an overlay source without its fixtures"),
    ("overlay-golden", "references.py", "                if fx not in undefined and not os.path.isfile(golden_path(", "                if False and not os.path.isfile(golden_path(",
     ("OR4",), "an overlay source with no reference file"),
    ("overlay-call", "verify.py", "        if missing:\n            raise refs.ReferenceError_(\"overlay.yaml: entry", "        if False:\n            raise refs.ReferenceError_(\"overlay.yaml: entry",
     ("OR5",), "an overlay entry with no call"),
    ("overlay-strict", "references.py", "                bad = overlay_problem(refs, spec, os_, tool, entry, public.get(entry))", "                bad = None",
     ("OR6", "OR7", "OR8", "OR9", "ORL", "ORW", "ORS", "ORR", "ORK"), "an overlay row held less strictly than the manifest holds its tool"),
    ("overlay-past", "references.py", "        if k in spec and spec[k] != source.get(k):", "        if False:", ("OR8", "OR9"),
     "an overlay row gives itself no way past the comparison"),
    ("overlay-open-side", "references.py", '        own = kept(spec, block, "other_side", None)', '        own = kept(spec, block, "other_side", ends)',
     ("ORL",), "an overlay row keeps the other side of a bound"),
    ("overlay-wider-side", "references.py", "            if not float(own.get(k, 0)) <= float(ends.get(k, 0)):", "            if False:", ("ORW",),
     "an overlay row's other side is no wider"),
    ("overlay-scaled", "references.py", '    if "scaled" in source and spec.get("scaled") != source["scaled"]:', "    if False:", ("ORS",),
     "an overlay row's tolerance goes with the weights where the manifest's does"),
    ("overlay-reading", "references.py", "    if read(spec) != read(source):", "    if False:", ("ORR",), "an overlay row is read as the manifest reads its source"),
    ("overlay-words", "references.py", "            if k not in its or own[k] != its[k]:", "            if False:", ("ORK",), "an overlay row's other words are the manifest's"),
    ("overlay-anchor", "candidate.py", 'ANCHORED = ("pin.toml", "entries.toml", OVERLAY, "expect")', 'ANCHORED = ("pin.toml", "entries.toml", "expect")',
     ("OA", "OAN"), "an overlay changed without a review"),
    # ---- the sized tier through a whole run
    ("sized-judged", "verify.py", "    if ok:\n        return Outcome.match, \"\"               # what the summary can miss",
     "    if True:\n        return Outcome.match, \"\"               # what the summary can miss", ("SM", "SX", "SU"),
     "what the summary comparison finds is the row's outcome"),
    ("sized-refused", "verify.py", "                if state == \"refused\":\n                    b.leave_out(", "                if False:\n                    b.leave_out(",
     ("SA",), "a reference of a size that the rule does not admit"),
    ("sized-one-source", "verify.py", " or sized_sources(sdir, limits, packs, area, spec, key, gid, g, tags)", "", ("SO",),
     "one library behind the cell of a large network"),
    ("sized-budget", "verify.py", "                    if mine is not None:", "                    if False:", ("SL",), "a row over the candidate's budget"),
    ("sized-counted", "verify.py",
     'head = "overlay." if r.get("overlay") else "sized." if r.get("sized") else ""\n        by.setdefault(head + r["graph"], [])',
     'head = "overlay." if r.get("overlay") else ""\n        by.setdefault(head + r["graph"], [])', ("SG",), "sized rows held to their planned number"),
    ("sized-canary", "verify.py", "([SIZED_CANARY] if has_sized else [])", "[]", ("SC",), "a canary on a sized row"),
    ("sized-files", "sized.py", "        if _sha_file(os.path.join(d, p)) != listed[p]:", "        if False:", ("ST",), "a file of a sized asset changed"),
    ("sized-pin", "sized.py", "    if have != sha256:", "    if False:", ("ST",), "a sized archive that is not the pinned one"),
    ("summary-strict", "sized.py", "> abs_ * nfin + rel * size + _room(rel, abs_, size)", ">= abs_ * 0", ("Z0",), "a vector agrees with its own summary"),
    # ---- the renamed inputs, the layers and the mutation runs
    ("renamed-object", "verify.py", "    if m.get(\"object\"):\n        passed =", "    if m.get(\"object\"):\n        return None\n        passed =", ("NRO", "NRT"),
     "an object asked again on the renamed graph"),
    ("groups-k", "layers.py", '    return have == k, "" if have == k', '    return True, "" if have == k', ("LGK",), "exactly k groups"),
    ("holm-strict", "layers.py", "        if pvalues[i] <= alpha / (m - rank):", "        if pvalues[i] <= 1.0:", ("R0",),
     "a correct randomized method passes"),
    ("mutation-run", "adapters/fault_proxy.py", "        vals = [_mut(v) for v in vals]", "        pass", ("RMUT", "SU"),
     "the mutation run changes the answers"),
    ("only-fixed-point", "standing.py",
     "    if not weighed and all(len(adj[v]) == len(comp) - 1 for comp in objects.pieces(adj) for v in comp):\n        return \"\"\n"
     "    if len(adj) <= optima.PARTITIONS_TO and not any(\n"
     "            fixed(x) for x in optima.partitions(len(adj)) if x != first_seen(lab)):\n        return \"\"\n", "", ("BR",),
     "one group where nothing else is a fixed point is the answer"),
]
# {plant: why no mutation of its own}: the alarm it shows is proved by the plants it names
BY_REASON = {
    "P13": "threads of a real process, which shows only on a machine with a free second CPU: a mutant would be told from "
           "the unchanged runner by the load of the machine. The proof it goes through is the mutation `threads`, seen by JTT",
    "VSD": "the other side of VSG's cell, which holds the established value: a plain row whose answer equals its reference. "
           "That an equal value matches is proved by JII, THR and VPH; that the side is read, by VSG and VSB",
}


def by_id():
    return {m[0]: m for m in MUTATIONS}


# Rules that the selftest's plants do not reach: a network no fixture has, a definition's own script. (id, file of the
# repository, the check, its replacement, the test that must then fail, what the rule is.) The test passes on the unchanged
# tree and fails on the mutant; a test that cannot run there is BROKEN. An error in the mutant's own words counts as no kill.
SWAP2 = "runner.tests.test_again.SwapOfTwoEdges.test_every_small_graph"
MERGER = "runner.tests.test_in_words.Fitted.test_a_greedy_merger_that_is_not_the_best"
SWAPS, WORDS = "runner/again.py", "runner/in_words.py"
OVERLAY = "runner.tests.test_overlay.Refused."
TESTED = [
    ("groups-below", "runner/verify.py", "    if quality >= least - 1e-9 * (1.0 + abs(least)):\n        return \"\"", "    if True:\n        return \"\"",
     "runner.tests.test_spread.Objects.test_one_group_and_every_node_alone_fail_where_the_method_never_ends_there",
     "groups with every property are still held to what the method reaches"),
    ("groups-loosest", "runner/verify.py", '    least = spreadmod.loosest("ge", recs)', '    least = max(spreadmod.bound(r) for r in recs)',
     "runner.tests.test_spread.Objects.test_one_group_and_every_node_alone_fail_where_the_method_never_ends_there",
     "the loosest bound of the programs drawn counts"),
    ("swap2-new-loop", SWAPS, 'any(a != d and c != b and d not in near[a]',
     'any(c != b and d not in near[a]', SWAP2, 'a new edge from an end to itself is no swap'),
    ("swap2-twice", SWAPS, 'd not in near[a] and b not in near[c] and {a, d} != {c, b}\n',
     'd not in near[a] and b not in near[c]\n', SWAP2, 'the two new edges are not one and the same'),
    ("swap2-taken", SWAPS, 'and c != b and d not in near[a] and b not in near[c] and {a, d}',
     'and c != b and b not in near[c] and {a, d}', SWAP2, 'the first new edge must not be there yet'),
    ("swap2-loops", SWAPS, 'ends = [*m, *((b, a) for a, b in ties)]',
     'ends = [*ties, *((b, a) for a, b in ties)]', SWAP2, 'a loop is an end of a swap too'),
    ("swap2-both-ways", SWAPS, 'ends = [*m, *((b, a) for a, b in ties)]',
     'ends = [*m]', SWAP2, 'an edge is swapped from either end'),
    ("greedy-range", WORDS, 'if not -0.5 - 1e-12 <= v[0] <= most + Fraction(1, 10 ** 12):',
     'if False:', MERGER, 'a modularity above the best or below -1/2 is none'),
    ("greedy-unit", WORDS, 'if abs(off - round(off)) > unit * Fraction(1, 10 ** 12):',
     'if False:', MERGER, 'a modularity is a whole number of units'),
    ("greedy-run-off", WORDS, 'if run(g, ends, v[0], True) is False:',
     'if False:', MERGER, 'a value that no run of mergers ends at is wrong'),
    ("greedy-run-on", WORDS, 'if run(g, ends, v[0], True) is False:',
     'if True:', MERGER, 'and one that a run ends at is not'),
    ("greedy-given-up", WORDS, 'left -= len(pairs) if any_pair else 1 ',
     'left -= 1 ', MERGER, 'the runs of any merger are given up before they fill the memory'),
    ("overlay-source", 'runner/references.py', 'if source is None or tool not in source["oracles"]:', 'if source is None:',
     OVERLAY + "test_an_output_that_the_manifest_compares_with_nothing", 'an overlay row reads an output that the manifest holds an answer to'),
    ("overlay-pending", 'runner/references.py', 'if fx in side.get("pending_on", []):', 'if False:',
     OVERLAY + "test_a_value_under_review_or_none_at_all", 'an overlay row leans on no value under review'),
    ("overlay-undefined", 'runner/references.py', 'if not none(block) and (none(side)', 'if False and (none(side)',
     OVERLAY + "test_a_value_under_review_or_none_at_all", 'an overlay row leans on no output that the manifest calls no value'),
    ("mutation-survivor", 'runner/verify.py', '            why = "unexplained"\n        out.append', '            why = "empty"\n        out.append',
     "runner.tests.test_verdict_states.Survivors.test_a_finite_answer_that_passes_changed_is_a_hole", 'a changed answer that still passes is a hole in the judge'),
    ("swap-definition", 'harness/oracles/rewiring_definition_oracle.py', 'return [(1, 1, m)] if any_double_swap(fx, pairs) else [NA]',
     'return [(1, 1, m)] if fx.n >= 4 and any_double_swap(fx, pairs) else [NA]', SWAP2, 'the definition finds a swap on fewer than four nodes'),
    ("overlay-own-word", 'runner/references.py', 'if none(block) and not none(side) and fx', 'if False and fx',
     OVERLAY + "test_the_candidates_own_word_against_the_comparison", 'an overlay row is not undefined on its author\'s word'),
    ("own-size-limit", 'runner/verify.py', 'if cls == SIZE_LIMITED and detail.startswith(OWN_LIMIT):', 'if False:',
     "runner.tests.test_verdict_states.OwnSizeLimit", 'rows left out by the candidate\'s own size limit count as declined'),
    ("pinned-wrong", 'runner/verify.py', 'return "manifest" if how not in ("untested", "pinned") else "not_judged", how', 'return "manifest", how',
     "runner.tests.test_verdict_states.PinnedWrong", 'a pin moves no row out of not judged'),
    ("runner-variables", 'runner/candidate.py', 'if k.upper() in runner_variables())', 'if False)',
     "runner.tests.test_candidate_env.Variables.test_what_the_runner_sets_is_refused", 'a candidate does not set the number of threads itself'),
    ("tree-law", 'runner/objects.py', 'return whys[0] if whys and all(whys) else ""', 'return ""',
     "runner.tests.test_tree_law.Samples", 'a sample of trees is held to its law'),
    ("fresh-seed", 'runner/verify.py', '    seed = secrets.token_hex(16)', '    seed = "chosen"',
     "runner.tests.test_fresh.Found", 'no table made beforehand holds the networks made in the run'),
    ("fresh-judged", 'runner/verify.py', '"failed": [it["id"] for it in items if it["outcome"] not in RELABEL_PASSED]}', '"failed": []}',
     "runner.tests.test_fresh.Found", 'a wrong answer on a network made in the run fails'),
    ("no-network-wrong", 'runner/objects.py', 'ALWAYS_AN_ANSWER = frozenset({"girvan_newman", "degree_realization_valid"})',
     'ALWAYS_AN_ANSWER = frozenset({"girvan_newman"})', "runner.tests.test_said_of_objects.NoNetwork",
     'a wrong realization of the entry\'s own cases fails beside an undefined reference'),
]


def tested_problems(root: Path = ROOT) -> list[str]:
    """Why a mutation of TESTED no longer applies under `root`, or which of its tests is not there."""
    out, seen = [], {m[0] for m in MUTATIONS}
    for mid, name, old, new, test, _what in TESTED:
        n = (root / name).read_text().count(old)
        if n != 1 or old == new:
            out.append(f"{mid}: its check occurs {n} times in {name} (exactly once is due, and a change of it)")
        file, cls, *method = test.split(".tests.")[1].split(".")
        text = (root / test.split(".tests.")[0] / "tests" / f"{file}.py").read_text()
        if f"class {cls}(" not in text or any(f"def {m}(" not in text for m in method):
            out.append(f"{mid}: {test} is no test")
        if mid in seen:
            out.append(f"{mid}: listed twice")
        seen.add(mid)
    return out


def tree(work: Path) -> None:
    """A copy of the repository under `work` in which the files that TESTED changes can be changed: the runner and the
    scripts of the harness are copied, and all else, which no mutation touches, are links. (Python reads a file to copy
    it, and a workflow has to start on every file it reads: .github/workflows/runner.yml.)"""
    code = {"runner", "harness"}
    work.mkdir(parents=True)
    for p in ROOT.iterdir():
        if p.name in code or p.name.startswith("."):
            continue
        (work / p.name).symlink_to(p)
    skip = shutil.ignore_patterns("__pycache__")
    for name in sorted(code - {"harness"}):
        shutil.copytree(ROOT / name, work / name, ignore=skip)
    (work / "harness").mkdir()
    for p in (ROOT / "harness").iterdir():
        if p.name == "oracles":
            shutil.copytree(p, work / "harness" / p.name, ignore=skip)
        elif p.is_file():
            shutil.copy(p, work / "harness" / p.name)
        elif p.name != "__pycache__":
            (work / "harness" / p.name).symlink_to(p)


def run_test(cwd: Path, test: str, timeout: int) -> tuple[str, str]:
    """(passes | fails | broken, the end of the output) of one unit test under `cwd`."""
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    env.pop("PYTHONPATH", None)
    try:
        r = subprocess.run([sys.executable, "-B", "-m", "unittest", "-f", test], cwd=cwd, capture_output=True, text=True,
                           timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return "broken", f"no result within {timeout} s"
    last = (r.stderr.strip().splitlines() or [""])[-1]
    ran = "Ran 0 tests" not in r.stderr and "skipped" not in last
    return ("passes" if r.returncode == 0 and ran else "fails" if ran and last.startswith("FAILED (failures=") and "errors" not in last
            else "broken"), last[:200]


def run_tested(m, scratch: Path, timeout: int) -> tuple[str, str, str]:
    """(id, KILLED | SURVIVED | BROKEN, detail) of one mutation of TESTED in its own copy of the repository."""
    mid, name, old, new, test, _what = m
    work = scratch / mid
    tree(work)
    path = work / name
    path.write_text(path.read_text().replace(old, new))
    said, tail = run_test(work, test, timeout)
    shutil.rmtree(work, ignore_errors=True)
    return mid, {"fails": "KILLED", "passes": "SURVIVED"}.get(said, "BROKEN"), f"{test}: {tail}"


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
            for mid, _f, _o, _n, plants, _w in MUTATIONS for p in plants if p not in known] + unproved(selftest.PLANTS)


def unproved(plants, mutations=None, by_reason=None) -> list[str]:
    """Plants that no mutation proves and no reason explains, and reasons that are not due."""
    by_reason = BY_REASON if by_reason is None else by_reason
    named = {p for m in (MUTATIONS if mutations is None else mutations) for p in m[4]}
    return ([f"{p}: no mutation names this plant, so nothing shows that its alarm is what it needs (a mutation, or a reason in "
             "BY_REASON)" for p in plants if p not in named and not by_reason.get(p, "").strip()]
            + [f"{p}: a reason for a plant that " + ("a mutation names" if p in named else "the selftest does not run")
               for p in by_reason if p in named or p not in plants])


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


def beside() -> list[str]:
    """What the runner reads outside runner/: the list of the runner asset, which scripts/tests/test_runner_asset.py holds."""
    return [ln for ln in (ROOT / "runner" / "asset_files.txt").read_text().splitlines() if ln.strip() and not ln.startswith("#")]


def run_mutant(m, scratch: Path, timeout: int) -> tuple[str, str, str]:
    """(id, KILLED | SURVIVED | BROKEN, detail) of one mutation in its own copy of runner/."""
    mid, name, old, new, plants, _what = m
    work = scratch / mid
    shutil.copytree(ROOT / "runner", work / "runner", ignore=shutil.ignore_patterns("__pycache__"))
    for f in beside():
        (work / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / f, work / f)
    path = work / "runner" / name
    path.write_text(path.read_text().replace(old, new))
    seen, tail = run_selftest(work, plants, timeout)
    shutil.rmtree(work, ignore_errors=True)
    absent = [p for p in plants if p not in seen]
    missed = [p for p in plants if seen.get(p) == "MISSED"]
    if absent:
        return mid, "BROKEN", f"the selftest did not report {', '.join(absent)} ({tail})"
    if len(missed) == len(plants):
        return mid, "KILLED", "missed by " + ", ".join(missed)
    return mid, "SURVIVED", "flagged as on the unchanged runner: " + ", ".join(p for p in plants if p not in missed)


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
        for mid, name, _o, _n, test, what in TESTED:
            print(f"{mid}\t{name}\t{test}\t{what}")
        return 0
    bad = apply_problems() + plant_problems() + tested_problems()
    for b in bad:
        print(f"FAIL {b}")
    if bad or a.check:
        print(f"mutations {len(MUTATIONS) + len(TESTED)}, applying {len(MUTATIONS) + len(TESTED) - len({b.split(':')[0] for b in bad})}")
        return 1 if bad else 0
    want = [x for x in a.only.split(",") if x]
    unknown = [x for x in want if x not in by_id() and x not in {m[0] for m in TESTED}]
    if unknown:
        ap.error("no such mutation: " + ", ".join(unknown))
    todo = [m for m in MUTATIONS if not want or m[0] in want]
    also = [m for m in TESTED if not want or m[0] in want]
    plants = tuple(dict.fromkeys(p for m in todo for p in m[4]))
    base, tail = run_selftest(ROOT, plants, a.timeout * 2) if plants else ({}, "")
    not_flagged = [p for p in plants if base.get(p) != "flagged"]
    if not_flagged:
        print(f"FAIL the unchanged runner does not flag {', '.join(not_flagged)} ({tail}): nothing to compare with")
        return 1
    first = {t: run_test(ROOT, t, a.timeout) for t in dict.fromkeys(m[4] for m in also)}
    if any(s != "passes" for s, _t in first.values()):
        print(f"FAIL on the unchanged tree: {[(t, *x) for t, x in first.items() if x[0] != 'passes']}: nothing to compare with")
        return 1
    print(f"unchanged runner: {len(plants)} plants flagged, {len(first)} tests pass")
    scratch = a.keep or Path(tempfile.mkdtemp(prefix="mutation-campaign-"))
    scratch.mkdir(parents=True, exist_ok=True)
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, a.jobs)) as ex:
            results = list(ex.map(lambda m: run_mutant(m, scratch, a.timeout), todo))
            results += ex.map(lambda m: run_tested(m, scratch, a.timeout), also)
    finally:
        if not a.keep:
            shutil.rmtree(scratch, ignore_errors=True)
    what = {m[0]: m[5] for m in [*MUTATIONS, *TESTED]}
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
