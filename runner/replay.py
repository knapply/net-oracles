"""The replay candidate and its mutants: the runner and the judge proven with no real tool.

    python3 -m runner.replay prepare  --refs DIR --out CAND
    python3 -m runner.replay fixtures --shard K/N
    python3 -m runner verify --candidate CAND --refs DIR --pin --out OUT [--fixtures A,B]
    python3 -m runner.replay coverage --candidate CAND --verify-out OUT [--verify-out OUT2 ...]
    python3 -m runner.replay mutants  --candidate CAND --refs DIR --out OUT [--shard K/N] [--entries REGEX]

prepare   writes a candidate directory CAND for runner/adapters/replay.py: entries.toml maps every
          manifest entry, picks.json names for each (fixture, entry) cell the one golden file its
          answer is read from, and rowinfo.json classes every planned row by output kind and
          tolerance class. A cell is judged against every oracle of its entry, so the pick is the
          golden that the most rows of the cell accept (a row with no declaration must match it;
          a row declared undefined that has a golden must match it too, or it would need a
          reason); the rows no pick can satisfy are listed in unanswerable.json with the reason.
fixtures  prints the networks of shard K (from 0) of N, separated by commas, for `verify --fixtures`: the names
          of the reference directory's networks (references.fixture_names), each in one shard.
unanswerable   prints those rows, by kind (no_golden: a script that wrote nothing where its oracle applies;
          no_reference; shape; value), and holds each to its line in runner/unanswerable.tsv.
verify    the real lane, unchanged: the candidate is an ordinary candidate directory. --pin writes
          the vectors of the rows that are not value-checked (declared, undefined, partial) from
          this same run and judges with them, so those rows pass by construction and are counted
          apart (their classes are printed); every other row is judged on its value.
coverage  rows judged per output kind and per tolerance class with their outcomes, from the
          verify run(s), and the rows the replay cannot answer (each with its reason: the
          references of two oracles of the row's cell disagree beyond the row's tolerance with no
          declaration, so no candidate can pass both). Fails when a planned row was not judged or
          a row fails that is not on that list; the planned rows are those of the
          networks `prepare` was given (all, without --fixtures).
mutants   plants each fault of FAULTS in one row of every (output kind, tolerance class) group the
          plan has, through runner.adapters.fault_proxy (protocol-level faults) or the replay
          adapter's own `fault` option (faults of the raw output, before the comparison mode makes
          it canonical), judges each planted cell by the row's own rule (verify.settle, the pins
          taken from the clean cell), and prints the matrix group x fault: `caught` and `ok` are
          what the judge must do, `MISSED` (a fault that passes) and `FALSE` (an equivalent answer
          that fails) are judge findings and fail the command, and so does `WRONG` (a fault caught
          with an outcome that is not the one it plants, CAUGHT_AS: a crash is not a catch); `-` is a fault the group cannot
          carry (no row of the group has, say, two distinct values). --entries makes a group of
          each entry it names, so that a fault is planted in every one of them; --plant-form-hole
          is the control of TURN_RAW (a comparison that reads every list as a set must miss it).

Output kinds: refusal (the reference declares the cell undefined), side_file (a vector longer than
the host's inline limit), partition, sets, edges, cycles (lists in any order, by what is free
inside one: runner.references.LISTS), multiset (`sorted`), object (a vector of groups), matrix
(n x n values), scalar, vector, empty, object_check (an entry that declares an `object` check: its
goldens are the oracles' checks, not an object, so the replay cannot answer it: listed as
unanswerable, and the mutant matrix leaves it to runner/tests/test_objects.py). Tolerance classes: exact, rel, abs, abs+rel (two-sided, no
declaration), ge, le (one-sided), partial, declared (a waived difference held by its pin).
"""
import argparse
import json
import math
import os
import re
import sys
import time

from runner import candidate as candmod, config, estimates, judge as judgemod, plan as planmod, portable, references as refs, \
    verify
from runner.adapters import host as hostmod
from runner.schema import Outcome

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADAPTER = os.path.join(REPO, "runner", "adapters", "replay.py")
BUILD = "replay-1"

# fault -> (where it is planted, expected: "fail" or "pass"; PERM_RAW depends on the mode)
FAULTS = {
    "CLEAN": ("none", "pass"),            # the replay itself, the control
    "OUT": ("proxy", "fail"),             # one value just outside the row's tolerance (1.25 x)
    "IN": ("proxy", "pass"),              # the same value just inside (0.5 x)
    "NAN": ("proxy", "fail"),             # a NaN where a number is due
    "VAL": ("proxy", "fail"),             # a number where the reference's answer is NaN
    "DROP": ("proxy", "fail"),            # the last value dropped
    "EXTRA": ("proxy", "fail"),           # one value appended
    "PERM": ("proxy", "fail"),            # two values of the canonical vector swapped (protocol order)
    "PERM_RAW": ("adapter", None),        # two nodes' answers swapped before the mode is applied
    "TURN_RAW": ("adapter", "fail"),      # one list of a list of lists turned into another: an arc reversed, a
                                          # weight where a node stands, a cycle walked through other nodes
    "RELABEL_EQ": ("adapter", "pass"),    # partition labels renamed by a bijection
    "RELABEL_BAD": ("adapter", "fail"),   # two groups of a partition merged
    "REFUSE": ("proxy", "fail"),          # `unsupported` where a value is due
    "LOAD_E": ("proxy", "fail"),          # the load proof's edge digest differs
    "LOAD_N": ("proxy", "fail"),          # the load proof is one node short
}
PROXY_FAULT = {"REFUSE": "REFUSE", "LOAD_E": "P5E", "LOAD_N": "P5", "DROP": "P3", "EXTRA": "EXTRA", "PERM": "PERM"}
KINDS = ("scalar", "vector", "matrix", "object", "multiset", "partition") + refs.LISTS + ("side_file", "refusal", "empty")
TOLS = ("exact", "rel", "abs", "abs+rel", "ge", "le", "partial", "declared")


# ------------------------------------------------------------------ classes

def value_positions(flat):
    """Indices of the values of a flat vector (a grouped one's header and group lengths left out)."""
    return list(estimates.values_at(flat))


def kind_of(meta, flat, n):
    if meta.get("object"):
        return "object_check"
    if meta["decl"] == "undefined":
        return "refusal"
    if meta["decl"] == "subspace":
        return "subspace"
    if len(flat) > hostmod.INLINE_VALUES:
        return "side_file"
    mode = meta["mode"]
    if mode == "partition" or mode in refs.LISTS:
        return mode
    if mode == "sorted":
        return "multiset"
    if not flat:
        return "empty"
    if flat[0] == -math.inf and len(flat) >= 2:
        return "object"
    if n >= 3 and len(flat) == n * n:
        return "matrix"
    return "scalar" if len(flat) == 1 else "vector"


def tol_of(meta, tol):
    if meta["special"] in ("ge", "le", "partial"):
        return meta["special"]
    if meta["decl"] in ("differs", "pending"):
        return "declared"
    if meta["decl"] == "subspace":
        return "subspace"
    a, r = tol["abs"], tol["rel"]
    return "exact" if a == 0 and r == 0 else "rel" if a == 0 else "abs" if r == 0 else "abs+rel"


# ------------------------------------------------------------------ prepare

def write_candidate(out, refs_dir, keys):
    os.makedirs(out, exist_ok=True)
    opts = json.dumps({"refs": os.path.abspath(refs_dir), "picks": "{dir}/picks.json"})
    cmd = ["{python}", "-P", "-m", "runner.adapters.host", "--tool", "replay", "--file", ADAPTER,
           "--options", opts, "--offline"]
    with open(os.path.join(out, "candidate.toml"), "w") as f:
        f.write("# The replay candidate (runner/replay.py prepare): answers from the committed references.\n")
        f.write('name = "replay"\nprotocol = 1\nbuild = "%s"\nthreads = [1]\ncmd = %s\n' % (BUILD, json.dumps(cmd)))
    with open(os.path.join(out, "entries.toml"), "w") as f:
        f.write("[verify]\n" + "".join(f'{json.dumps(k)} = {{fn = "replay"}}\n' for k in keys))
    if not os.path.exists(os.path.join(out, "picks.json")):
        with open(os.path.join(out, "picks.json"), "w") as f:
            f.write("{}")


def _ok(meta, ours, ref, tol):
    raw, _ = verify.row_raw(meta, ours, ref, tol)
    return raw == Outcome.match


def choose(b):
    """{cell: pick}, {row id: [kind, tol class]}, [unanswerable rows], {cell: flat answered}."""
    cells = {}
    for r in b.spec["rows"]:
        m = b.meta[r["id"]]
        cells.setdefault(f"{m['fixture']}/{m['entry']}", []).append((r, m))
    picks, info, bad, answers = {}, {}, [], {}
    for ck, rows in cells.items():
        cands = []
        for r, m in rows:
            rk = m["ref"].get("cell") or (m.get("subspace") or {}).get("golden_cell")
            if rk in b.flats and rk not in [c[0] for c in cands]:
                cands.append((rk, m))
        best = None
        for rk, m0 in cands:
            flat = b.flats[rk]
            fails = []
            for r, m in rows:
                if m["decl"] == "subspace":
                    # a value that is not unique: any answer in the leading singular subspace passes
                    # (verify.subspace_outcome), whichever oracle's golden it is
                    if verify.subspace_outcome(m, flat)[0] != Outcome.match:
                        fails.append((r, m))
                    continue
                if not m["has_golden"] and m["decl"] != "undefined":
                    # no golden to judge against: verify blocks the row (input_unavailable) whatever
                    # is answered, even where an empty answer would equal the empty reference
                    fails.append((r, m))
                    continue
                needs = m["decl"] is None or (m["decl"] == "undefined" and m["has_golden"])
                ref = b.flats.get(m["ref"].get("cell"), [])
                if needs and not _ok(m, flat, ref, r["tol"]):
                    fails.append((r, m))
            score = (len(fails), m0["decl"] is not None)
            if best is None or score < best[0]:
                best = (score, rk, fails)
        if best is None:
            # no golden of any oracle: the refusal, which every row declared undefined accepts; the
            # other rows have no reference at all
            picks[ck] = {"nan": True}
            answers[ck] = [math.nan]
            for r, m in rows:
                if m["decl"] not in ("undefined", "subspace"):
                    bad.append({"id": r["id"], "kind": "no_reference", "reason": "no golden of any oracle on this cell"})
                elif m["decl"] == "subspace":
                    bad.append({"id": r["id"], "kind": "no_golden",
                                "reason": "a value that is not unique, and no oracle's golden to answer with"})
        else:
            _s, rk, fails = best
            rec = b.refs[rk]
            picks[ck] = {"src": rec["subject"]["tool"], "var": rec["measure"]["entry"],
                         "lines": rec["measure"]["settings"]["lines"]}
            answers[ck] = b.flats[rk]
            for r, m in fails:
                if m["decl"] == "subspace":
                    _o, detail, _c = verify.subspace_outcome(m, answers[ck])
                    bad.append({"id": r["id"], "kind": "value",
                                "reason": f"replayed {rec['subject']['tool']}'s golden, off the leading singular "
                                          f"subspace: {detail}"})
                    continue
                ref = b.flats.get(m["ref"].get("cell"), [])
                raw, detail = verify.row_raw(m, answers[ck], ref, r["tol"])
                kind = ("no_golden" if not m["has_golden"] else "shape" if raw == Outcome.mismatch_shape
                        else "value")
                bad.append({"id": r["id"], "kind": kind,
                            "reason": f"replayed {rec['subject']['tool']}'s golden; {m['oracle']}'s "
                                      f"differs: {raw} {detail}"})
            if rows[0][1].get("object"):
                # the references of an object entry are the oracles' checks of their own objects, not
                # an object: the runner computes the checks from the candidate's object, so no golden
                # is an answer (runner/objects.py proves the checks on other lineages' objects)
                bad += [{"id": r["id"], "kind": "object",
                         "reason": "an object entry: the goldens hold the oracles' checks of their "
                                   "own objects, not an object to answer with"}
                        for r, _m in rows if r["id"] not in {x["id"] for x in bad}]
        for r, m in rows:
            n = b.spec["graphs"][m["fixture"]]["n"]
            info[r["id"]] = [kind_of(m, answers[ck], n), tol_of(m, r["tol"])]
    return picks, info, bad, answers


def prepare(refs_dir, out, fixtures=None, emit=print):
    """`fixtures`: the networks to prepare for alone; coverage then holds the run to exactly those."""
    # a seed sample (compare: distribution) has no answer to replay: the randomized lane judges it
    # (runner/randomized.py, its plants in runner selftest)
    keys = [k for _a, k, s in refs.load_manifest(refs_dir) if s.get("compare") != "distribution"]
    write_candidate(out, refs_dir, keys)
    cand = candmod.load(out)
    b = verify.build(cand, refs_dir, refs.label(refs_dir), {}, {}, set(fixtures) if fixtures else None,
                     emit=lambda s: None)
    picks, info, bad, _answers = choose(b)
    # a row declared undefined whose golden differs from the answer replayed is explained by the
    # manifest's undefined_reason, as it is for any candidate (no expect/reasons.toml is written; a
    # declaration with no reason would fail the row as unexplained); a row with no declaration
    # cannot be excused
    # cannot be excused; nor can an answer that is no object where one is due, whatever the row declares
    reasons = [x for x in bad if b.meta[x["id"]]["decl"] == "undefined" and x["kind"] != "object"]
    known = {x["id"] for x in reasons}
    bad = [x for x in bad if x["id"] not in known]
    os.makedirs(os.path.join(out, "expect"), exist_ok=True)
    for name, obj in (("picks.json", picks), ("rowinfo.json", info), ("unanswerable.json", bad)):
        with open(os.path.join(out, name), "w") as f:
            json.dump(obj, f, sort_keys=True, indent=None if name != "unanswerable.json" else 1)
    emit(f"replay: {len(keys)} entries, {len(picks)} cells, {len(info)} rows; {len(reasons)} rows declared "
         f"undefined differ from the golden replayed (the manifest's reasons hold them); {len(bad)} rows no single answer "
         f"can satisfy")
    return 0


def shard_fixtures(refs_dir, shard):
    """The networks of shard "K/N": every N-th of the names in order, from the K-th on."""
    m = re.fullmatch(r"([0-9]+)/([0-9]+)", shard)
    if not m or not int(m[1]) < int(m[2]):
        raise ValueError(f"--shard {shard!r}: K/N with K from 0 to N - 1")
    names = refs.fixture_names(refs_dir)[int(m[1])::int(m[2])]
    if not names:
        raise ValueError(f"--shard {shard}: no network left for it")
    return names


# ------------------------------------------------------------------ coverage

def _table(title, counts, cols):
    lines = [f"| {title} | " + " | ".join(cols) + " | total |", "|" + "---|" * (len(cols) + 2)]
    for k in sorted(counts):
        row = counts[k]
        lines.append(f"| {k} | " + " | ".join(str(row.get(c, 0)) for c in cols) + f" | {sum(row.values())} |")
    return lines


def coverage(cand_dir, outs, emit=print):
    with open(os.path.join(cand_dir, "rowinfo.json")) as f:
        info = json.load(f)
    with open(os.path.join(cand_dir, "unanswerable.json")) as f:
        bad = json.load(f)
    seen, by_kind, by_tol, fails = set(), {}, {}, []
    for o in outs:
        if not os.path.isfile(os.path.join(o, "rows.jsonl")):
            emit(f"FAIL replay coverage: {o} holds no rows.jsonl: verify did not finish there")
            return 1
        with open(os.path.join(o, "rows.jsonl")) as f:
            for line in f:
                it = json.loads(line)
                if it["canary"]:
                    continue
                seen.add(it["id"])
                kind, tcls = info.get(it["id"], ["?", "?"])
                verdict = "PASS" if it["klass"] == "pass" else "FAIL"
                cls = it["class"] if verdict == "PASS" else "FAIL"
                by_kind.setdefault(kind, {}).setdefault(cls, 0)
                by_kind[kind][cls] += 1
                by_tol.setdefault(tcls, {}).setdefault(cls, 0)
                by_tol[tcls][cls] += 1
                if verdict == "FAIL":
                    fails.append(f"{it['id']}: {it['outcome']} {it['detail'][:160]}")
    cols = sorted({c for d in (by_kind, by_tol) for row in d.values() for c in row})
    lines = ["Rows judged per output kind (columns: verify classes; FAIL is any failing row)", ""]
    lines += _table("kind", by_kind, cols) + ["", "Rows judged per tolerance class", ""]
    lines += _table("tolerance", by_tol, cols)
    planned = set(info)
    fixtures = {x.split("/", 1)[0] for x in seen}
    left = sorted({x.split("/", 1)[0] for x in planned} - fixtures)
    lines += ["", f"rows planned {len(planned)} (fixtures run: {len(fixtures)}), judged {len(seen & planned)}, "
              f"failing {len(fails)}; rows the replay cannot answer: "
              f"{sum(1 for x in bad if x['id'].split('/', 1)[0] in fixtures)}"]
    known = {x["id"] for x in bad}
    for x in bad:
        if x["id"].split("/", 1)[0] in fixtures:
            lines.append(f"UNANSWERABLE {x['id']}: {x['reason']}")
    unexpected = [x for x in fails if x.split(":", 1)[0] not in known]
    for x in unexpected[:200]:
        lines.append(f"FAIL {x}")
    if left:
        lines.append(f"FAIL {len(left)} networks prepared for and not run: {', '.join(left)}")
    lines.append(f"failing rows outside the unanswerable list: {len(unexpected)}")
    for x in lines:
        emit(x)
    ok = not unexpected and planned <= seen
    emit("replay coverage passes (every row judged; every failing row is one no single answer can satisfy, listed "
         "above)" if ok else "replay coverage fails")
    return 0 if ok else 1


# ------------------------------------------------------------------ mutants

def _slack(a, b, tol):
    return tol["abs"] + tol["rel"] * max(abs(a), abs(b))


def _within(a, b, tol):
    """An independent statement of the two-sided rule (not the judge's code)."""
    if a != a or b != b:
        return a != a and b != b
    if math.isinf(a) or math.isinf(b):
        return a == b
    return abs(a - b) <= _slack(a, b, tol)


def moved(b, tol, k, down):
    """A value k times the row's tolerance from b (down: toward -inf, else away from zero; for an
    exact tolerance, one ulp), checked against _within; None when none is found."""
    if not math.isfinite(b):
        return None
    sign = -1.0 if (down if down is not None else b < 0) else 1.0
    if tol["abs"] == 0 and tol["rel"] == 0:
        if k <= 1:
            return None
        x = math.nextafter(b, sign * math.inf)
    else:
        if k * tol["rel"] >= 0.5:
            return None
        d = k * (tol["abs"] + tol["rel"] * abs(b))
        for _ in range(60):
            d = k * (tol["abs"] + tol["rel"] * max(abs(b), abs(b + sign * d)))
        x = b + sign * d
    if not math.isfinite(x) or x == b:
        return None
    return x if _within(x, b, tol) == (k <= 1) else None


def _distinct_pair(vals, pos, tol):
    for a in range(len(pos)):
        for c in range(a + 1, min(len(pos), a + 64)):
            i, j = pos[a], pos[c]
            if not _within(vals[i], vals[j], tol) and not (math.isinf(vals[i]) and math.isinf(vals[j])):
                return i, j
    return None


def _line_differs(x, y, tol):
    xs, ys = (x if isinstance(x, tuple) else (x,)), (y if isinstance(y, tuple) else (y,))
    return len(xs) != len(ys) or any(not _within(p, q, tol) for p, q in zip(xs, ys))


def fault_options(fault, meta, row, ours, ref, raw_lines, pinned, directed=True):
    """(options, expected) for planting `fault` in this row, or None when the row cannot carry it."""
    tol = row["tol"]
    mode, special = meta["mode"], meta["special"]
    base = ours if pinned else ref
    pos = [i for i in value_positions(ours) if i < len(base)] if len(base) == len(ours) else []
    pos = [i for i in pos if verify.judgemod.at(tol, i) is tol]         # with more room beside it, 1.25 tolerances are no fault
    if special == "partial" and not pinned:
        pos = [i for i in pos if ref[i] == ref[i]]
    where, expected = FAULTS[fault]
    if fault == "CLEAN":
        return {}, "pass"
    if fault in ("OUT", "IN"):
        k = 1.25 if fault == "OUT" else 0.5
        down = {"ge": True, "le": False}.get(special)
        if fault == "IN" and pinned and verify.pin_is_long(ours):
            # a long pin holds the exact encoding (verify.pin_digest): any change is drift, by design
            expected = "fail"
        for i in pos:
            x = moved(base[i], tol, k, down)
            if x is not None:
                return {"fault": "SET", "index": i, "value": repr(x)}, expected
        return None
    if fault == "NAN":
        i = next((i for i in pos if math.isfinite(base[i])), None)
        return None if i is None else ({"fault": "SET", "index": i, "value": "nan"}, expected)
    if fault == "VAL":
        i = next((i for i in pos if base[i] != base[i]), None)
        return None if i is None else ({"fault": "SET", "index": i, "value": "1.0"}, expected)
    if fault == "DROP":
        return ({"fault": "P3"}, expected) if ours else None
    if fault == "EXTRA":
        return {"fault": "EXTRA", "value": 0.0}, expected
    if fault == "PERM":
        p = _distinct_pair(ours, pos, tol)
        return None if p is None else ({"fault": "PERM", "i": p[0], "j": p[1]}, expected)
    if fault in ("REFUSE", "LOAD_E", "LOAD_N"):
        return {"fault": PROXY_FAULT[fault]}, expected
    if raw_lines is None or len(raw_lines) < 2:
        return None
    target = f"{meta['fixture']}/{meta['entry']}"
    if fault == "PERM_RAW":
        if meta["decl"] == "subspace":
            # a value that is not unique: a swap is a fault only where the swapped vector leaves the
            # leading singular subspace (on cycle7_dir every nonnegative vector is in it)
            for i in range(len(ours)):
                for j in range(i + 1, min(len(ours), i + 64)):
                    sw = list(ours)
                    sw[i], sw[j] = sw[j], sw[i]
                    if sw != list(ours) and verify.subspace_outcome(meta, sw)[0] != verify.Outcome.match:
                        return {"kind": "PERM_RAW", "i": i, "j": j, "target": target}, "fail"
            return None
        if mode == "sorted" or mode in refs.LISTS:
            return {"kind": "PERM_RAW", "i": 0, "j": len(raw_lines) - 1, "target": target,
                    "directed": bool(directed)}, "pass"
        if mode == "partition":
            sizes = {}
            for v in raw_lines:
                sizes[v] = sizes.get(v, 0) + 1
            for i in range(len(raw_lines)):
                for j in range(i + 1, len(raw_lines)):
                    a, c = raw_lines[i], raw_lines[j]
                    if a == a and c == c and a != c and (sizes[a] > 1 or sizes[c] > 1):
                        return {"kind": "PERM_RAW", "i": i, "j": j, "target": target}, "fail"
            return None
        for i in range(len(raw_lines)):
            for j in range(i + 1, min(len(raw_lines), i + 64)):
                if _line_differs(raw_lines[i], raw_lines[j], tol):
                    return {"kind": "PERM_RAW", "i": i, "j": j, "target": target}, "fail"
        return None
    if fault == "TURN_RAW":
        if meta["decl"] is not None or (mode != "sorted" and mode not in refs.LISTS):
            return None
        # another answer on any network: also where a cycle may be walked either way round
        same = _FORM(raw_lines, mode, False)
        for i, ln in enumerate(raw_lines[:TURN_LINES]):
            for how in TURNS:
                if isinstance(ln, tuple) and _FORM(turned(raw_lines, i, how), mode, False) != same:
                    return {"kind": "TURN_RAW", "i": i, "how": how, "target": target}, expected
        return None
    if mode != "partition" or any(isinstance(v, tuple) for v in raw_lines):
        return None
    labels = []
    for v in raw_lines:
        if v == v and v not in labels:
            labels.append(v)
    if fault == "RELABEL_EQ":
        return ({"kind": "RELABEL_EQ", "target": target}, "pass") if labels else None
    if len(labels) < 2:
        return None
    return {"kind": "RELABEL_BAD", "a": labels[0], "b": labels[1], "target": target}, "fail"


TURNS = ("reversed", "shifted", "swapped", "last")
_FORM = refs.canonical  # the forms as they are, also where plant_form_hole reads them loosely
TURN_LINES = 8          # the lines tried for a list that can be turned into another answer


def turn(g, how):
    """A list in another order: read from its end, begun at its second number, its first two
    numbers changed over, or its last two."""
    return {"reversed": g[::-1], "shifted": g[1:] + g[:1], "swapped": g[1:2] + g[:1] + g[2:],
            "last": g[:-2] + g[-1:] + g[-2:-1] if len(g) > 1 else g}[how]


def turned(lines, i, how):
    """The lines with line i in another order (turn)."""
    return list(lines[:i]) + [turn(lines[i], how)] + list(lines[i + 1:])


def _adapter_tool(cand, raw_fault):
    t = cand.tool(BUILD)
    cmd = list(t["cmd"])
    i = cmd.index("--options")
    opts = json.loads(cmd[i + 1])
    opts["fault"] = raw_fault
    cmd[i + 1] = json.dumps(opts, sort_keys=True)
    t["cmd"] = cmd
    return t


def plant_judge_hole():
    """The matrix's own control: a judge whose two-sided tolerance is ten times the row's (its _eq,
    which compare and the pins use). Run with it, the matrix must report OUT as MISSED."""
    real = judgemod._eq

    def wide(a, b, tol):
        return real(a, b, {k: (v * 10 if isinstance(v, float) else v) for k, v in tol.items()})
    judgemod._eq = wide


def plant_form_hole():
    """The matrix's second control: a comparison that reads every list of lists as a set of numbers,
    whatever its mode says, as `compare: sets` does. Run with it, the matrix must report TURN_RAW as
    MISSED wherever a list can be turned into another answer."""
    def loose(values, mode, directed=None):
        values = list(values)
        if mode in refs.LISTS or (mode == "sorted" and any(isinstance(v, tuple) for v in values)):
            mode = "sets"
        return _FORM(values, mode, directed)
    refs.canonical = loose


def mutants(cand_dir, refs_dir, out, shard=None, per_group=1, jobs=0, groups=None, emit=print, fixtures=None, entries=None):
    import re
    t0 = time.time()
    cand = candmod.load(cand_dir)
    with open(os.path.join(cand_dir, "picks.json")) as f:
        picks = json.load(f)
    with open(os.path.join(cand_dir, "rowinfo.json")) as f:
        info = json.load(f)
    # a row no single answer can satisfy fails clean, so a fault planted there proves nothing
    unanswerable = set()
    if os.path.exists(os.path.join(cand_dir, "unanswerable.json")):
        with open(os.path.join(cand_dir, "unanswerable.json")) as f:
            unanswerable = {x["id"] for x in json.load(f)}
    cfg = config.load()
    if jobs:
        cfg["pool"]["jobs"] = jobs
    os.makedirs(out, exist_ok=True)
    ex = verify.SessionExecutor(cfg, None, out_dir=out, emit=lambda s: print(s, file=sys.stderr, flush=True))
    try:
        run = {"id": ex.run_id, "commit": ex.commit, "started": "", "cache": "miss", "origin_run": None}
        b = verify.build(cand, refs_dir, refs.label(refs_dir), dict(ex.host, calib=None), run, fixtures, emit=lambda s: None)
        by_group = {}
        for r in b.spec["rows"]:
            if r["id"] in unanswerable or verify.by_one_source(b.meta[r["id"]]):
                continue                # and a row with one source is not judged, whatever value is planted there
            k, t = info[r["id"]]
            if entries:                 # a group per entry, for the entries asked for
                if not re.fullmatch(entries, b.meta[r["id"]]["entry"]):
                    continue
                k = f"{k} {b.meta[r['id']]['entry']}"
            by_group.setdefault((k, t), []).append(r)
        keys = sorted(k for k in by_group if not k[0].startswith("object_check"))   # no golden is an object to plant in
        if groups:
            keys = [k for k in keys if re.search(groups, "/".join(k))]
        if shard:
            s, n = (int(x) for x in shard.split("/"))
            keys = [k for i, k in enumerate(keys) if i % n == s]
        golden_cache = {}

        def raw_of(m):
            p = picks.get(f"{m['fixture']}/{m['entry']}") or {}
            if "src" not in p:
                return None
            path = refs.golden_path(refs_dir, p["src"], m["fixture"], p["var"])
            if path not in golden_cache:
                golden_cache[path] = refs.parse_golden(path)
            raw = golden_cache[path]
            return refs.lines_of(raw, p["lines"]) if p.get("lines") is not None and raw is not None else raw

        tools = {verify.SUBJECT: cand.tool(BUILD)}
        rows, plants = [], {}           # plants: row id -> (group, fault, expected, orig id)
        used = set()
        for g in keys:
            for fault in FAULTS:
                got = 0
                for r in by_group[g]:
                    m = b.meta[r["id"]]
                    ours = _answer(b, picks, m, raw_of)
                    ref = b.flats.get(m["ref"].get("cell"), [])
                    if ours is None:
                        continue
                    pinned = verify.needs_pin(m, ours, ref)
                    fo = fault_options(fault, m, r, ours, ref, raw_of(m), pinned, b.spec["graphs"][m["fixture"]]["directed"])
                    if fo is None:
                        continue
                    opts, expected = fo
                    rid = f"mut-{fault}/{r['id']}"
                    if fault == "CLEAN":
                        tname = verify.SUBJECT
                    else:
                        tname = f"m{len(tools)}"
                        tools[tname] = (cand.fault_tool(opts, BUILD) if FAULTS[fault][0] == "proxy"
                                        else _adapter_tool(cand, opts))
                    rows.append(dict(r, id=rid, tool=tname, lane="plant"))
                    plants[rid] = (g, fault, expected, r["id"], opts)
                    used.add(r["id"])
                    got += 1
                    if got >= per_group:
                        break
        # every row a fault was planted in also runs clean (its pin comes from that clean cell)
        for rid in sorted(used):
            cid = f"mut-CLEAN/{rid}"
            if cid not in plants:
                r = next(x for x in b.spec["rows"] if x["id"] == rid)
                rows.append(dict(r, id=cid, tool=verify.SUBJECT, lane="plant"))
                plants[cid] = (next(g for g, _f, _e, o, _o in plants.values() if o == rid), "CLEAN", "pass", rid, {})
        spec = {"tools": tools, "graphs": b.spec["graphs"], "rows": rows}
        plan = planmod.expand(spec, planmod.host_context(cfg))
        for j in plan.judgements:
            orig = plants[j.id][3]
            j.ref = b.meta[orig]["ref"]
            b.meta[j.id] = dict(b.meta[orig], pin_id=orig)
        emit(f"[mutants] {len(keys)} groups, {len(rows)} planted rows, {len(plan.cells)} cells")
        for rk, rec in b.refs.items():
            if rec["value"] is not None:
                ex.keep_blob(b.flats[rk])
        records = ex.run_cells(plan.cells)
        for rk, rec in b.refs.items():
            records[rk] = rec
            if rec["value"] is not None:
                ex._blob(b.flats[rk], rec["value"]["digest"])
        blobs = ex.blob_getter()
        v = judgemod.judge(plan, records, blobs, cfg)
        verify.settle_rows(v.rows, plan, records, blobs, b, {})
        pins = {plants[r.id][3]: r.info["pin_now"] for r in v.rows
                if plants[r.id][1] == "CLEAN" and "pin_now" in r.info}
        v = judgemod.judge(plan, records, blobs, cfg)
        verify.settle_rows(v.rows, plan, records, blobs, b, pins)
    finally:
        ex.drop_held()
    return report(v.rows, plants, keys, out, t0, emit)


def _answer(b, picks, m, raw_of):
    p = picks.get(f"{m['fixture']}/{m['entry']}")
    if p is None:
        return None
    if p.get("nan"):
        return [math.nan]
    raw = raw_of(m)
    return None if raw is None else refs.mode_values(raw, m["mode"])


SYMBOL = {("fail", False): "caught", ("fail", True): "MISSED", ("pass", True): "ok", ("pass", False): "FALSE"}
# The outcomes a caught fault may be judged with: a fault caught for another reason (a crash of the
# planted cell, a garbage response) is not the judge seeing it, and is reported as WRONG.
VALUE_FAIL = ("mismatch.", "drift", "unexplained", "stale_waiver")
CAUGHT_AS = {"DROP": ("mismatch.shape", "drift"), "EXTRA": ("mismatch.shape", "drift"),
             "REFUSE": ("blocked:unsupported",), "LOAD_E": ("blocked:wrong_input",),
             "LOAD_N": ("blocked:wrong_input",)}


def report(rows, plants, keys, out, t0, emit):
    cells, findings, outcomes = {}, [], {}
    for r in rows:
        g, fault, expected, orig, opts = plants[r.id]
        passed = r.klass == "pass"
        sym = SYMBOL[(expected, passed)]
        if sym == "caught" and not str(r.outcome).startswith(CAUGHT_AS.get(fault, VALUE_FAIL)):
            sym = "WRONG"
        outcomes.setdefault((g, fault), []).append(str(r.outcome))
        prev = cells.get((g, fault))
        if prev is None or sym in ("MISSED", "FALSE", "WRONG"):
            cells[(g, fault)] = sym
        if sym in ("MISSED", "FALSE", "WRONG"):
            findings.append({"group": list(g), "fault": fault, "expected": expected, "row": orig,
                             "outcome": str(r.outcome), "detail": r.detail[:300], "fault_options": opts})
    faults = list(FAULTS)
    short = {f: f.replace("RELABEL_", "RL_").replace("_RAW", "_R") for f in faults}
    lines = ["| kind / tolerance | " + " | ".join(short[f] for f in faults) + " |",
             "|" + "---|" * (len(faults) + 1)]
    for g in keys:
        lines.append(f"| {g[0]} / {g[1]} | " + " | ".join(cells.get((g, f), "-") for f in faults) + " |")
    tally = {}
    for s in cells.values():
        tally[s] = tally.get(s, 0) + 1
    per_kind = {}
    for (g, f), s in cells.items():
        d = per_kind.setdefault(g[0], {})
        d[s] = d.get(s, 0) + 1
    lines += ["", "cells: " + ", ".join(f"{n} {s}" for s, n in sorted(tally.items()))]
    lines += [f"  {k}: " + ", ".join(f"{n} {s}" for s, n in sorted(d.items())) for k, d in sorted(per_kind.items())]
    for x in findings:
        lines.append(f"JUDGE FINDING {x['fault']} on {x['group'][0]}/{x['group'][1]} {x['row']}: expected "
                     f"{x['expected']}, judged {x['outcome']} ({x['detail'][:160]}) fault {json.dumps(x['fault_options'])}")
    lines.append(f"mutants: {len(rows)} planted rows in {time.time() - t0:.0f} s; "
                 + ("no judge finding" if not findings else f"{len(findings)} judge findings"))
    for x in lines:
        emit(x)
    with open(os.path.join(out, "matrix.json"), "w") as f:
        json.dump({"cells": [[list(g), fl, s, outcomes.get((g, fl))] for (g, fl), s in sorted(cells.items())],
                   "findings": findings},
                  f, indent=1)
    return 1 if findings else 0


# ------------------------------------------------------------------ the rows without an answer

LIST = os.path.join(REPO, "runner", "unanswerable.tsv")
UNANSWERABLE_KINDS = {
    "no_golden": "the row's oracle applies, is not declared undefined and wrote no golden (a script that "
                 "skips silently, above a node cap or otherwise)",
    "no_reference": "every oracle of the cell is declared undefined or wrote nothing: no reference at all",
    "shape": "two oracles' goldens differ in shape with nothing declared",
    "value": "two oracles' goldens differ beyond the row's tolerance with nothing declared",
}
# Rows the replay cannot answer by design, not open work: an object entry's goldens are the oracles'
# checks of their own objects, and the runner computes the checks from the candidate's object
# (runner/objects.py, proven on other lineages' objects). The list leaves them out, but they stay
# counted on their own line of the report ("not listed: object N"), so a change in their number is
# seen, and the object checks (runner/objects.py, runner/tests/test_objects.py) cover every one.
BY_DESIGN_KINDS = {
    "object": "an object entry: the runner checks the candidate's object; no golden is an answer",
}


def load_list(path):
    """[(row, kind, reason)] of the rows known to have no answer."""
    with open(path) as f:
        lines = [x.rstrip("\n").split("\t") for x in f if x.strip() and not x.startswith("#")]
    if not lines or lines[0] != ["row", "kind", "reason"] or any(len(x) != 3 for x in lines):
        raise SystemExit(f"{path}: three columns, row, kind, reason")
    return [tuple(x) for x in lines[1:]]


def unanswerable(cand_dir, path=LIST, emit=print):
    """The rows no single answer can satisfy (unanswerable.json), each by name, held to the list `path`: a row that
    is not listed fails, whatever others went, and so does a line whose row has an answer by now or fails in
    another way. Each such row is open work: a silent skip becomes a computed value or a declaration, a
    disagreement is explained. The list is for what stays open with a reason, not for values still to be written."""
    with open(os.path.join(cand_dir, "unanswerable.json")) as f:
        rows = json.load(f)
    by_design = [x for x in rows if x.get("kind") in BY_DESIGN_KINDS]
    bad = {x["id"]: x for x in rows if x.get("kind") not in BY_DESIGN_KINDS}
    listed = load_list(path)
    by = {}
    for x in bad.values():
        by[x.get("kind", "unknown")] = by.get(x.get("kind", "unknown"), 0) + 1
    emit(f"rows without an answer: {len(bad)}, listed {len(listed)}")
    for k, n in sorted(by.items(), key=lambda kv: -kv[1]):
        emit(f"  {k:<13}{n:>7}  {UNANSWERABLE_KINDS.get(k, 'not classified')}")
    for k, why in BY_DESIGN_KINDS.items():
        n = sum(1 for x in by_design if x.get("kind") == k)
        if n:
            emit(f"  not listed: {k} {n}, {why}")
    fails, seen = [], set()
    for row, kind, why in listed:
        if row in seen:
            fails.append(f"{row}: listed twice")
        elif row not in bad:
            fails.append(f"{row}: has an answer by now, or is no row any more: remove its line")
        elif bad[row]["kind"] != kind:
            fails.append(f"{row}: listed as {kind}, is {bad[row]['kind']}: {bad[row]['reason']}")
        elif len(why.split()) < 5:
            fails.append(f"{row}: say why it has no answer")
        else:
            emit(f"LISTED {row} ({kind}): {why}")
        seen.add(row)
    # what two references disagree on first: a value that is wrong comes before one that is missing
    order = {"value": 0, "shape": 1}
    fails += [f"{i} ({x['kind']}): {x['reason']}" for i, x in sorted(bad.items(), key=lambda kv: (order.get(kv[1]["kind"], 2), kv[0]))
              if i not in seen]
    for x in fails:
        emit(f"FAIL unanswerable: {x}")
    emit(f"{len(fails)} problems with {portable.shown(path, REPO)}")
    return 1 if fails else 0


# ------------------------------------------------------------------ CLI

def main(argv):
    ap = argparse.ArgumentParser(prog="python3 -m runner.replay")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--refs", default=os.path.join(REPO, "harness"))
    p.add_argument("--out", required=True)
    p.add_argument("--fixtures", default="", help="comma-separated: prepare for these networks alone (default: all)")
    s = sub.add_parser("fixtures")
    s.add_argument("--refs", default=os.path.join(REPO, "harness"))
    s.add_argument("--shard", required=True, metavar="K/N")
    c = sub.add_parser("coverage")
    c.add_argument("--candidate", required=True)
    c.add_argument("--verify-out", action="append", required=True)
    e = sub.add_parser("unanswerable")
    e.add_argument("--candidate", required=True)
    e.add_argument("--list", default=LIST)
    m = sub.add_parser("mutants")
    m.add_argument("--candidate", required=True)
    m.add_argument("--refs", default=os.path.join(REPO, "harness"))
    m.add_argument("--out", required=True)
    m.add_argument("--shard", default=None, help="K/N: the K-th of N shards of the groups")
    m.add_argument("--per-group", type=int, default=1, help="rows planted per group and fault")
    m.add_argument("--jobs", type=int, default=0, help="cells at once (default: config pool.jobs)")
    m.add_argument("--groups", default=None, help="a regular expression on KIND/TOLERANCE: the groups planted")
    m.add_argument("--entries", default=None, help="a regular expression on the whole name of an entry: a group for each such entry")
    m.add_argument("--plant-judge-hole", action="store_true",
                   help="the control: judge with ten times each row's tolerance; OUT must come out MISSED")
    m.add_argument("--plant-form-hole", action="store_true",
                   help="the control: read every list of lists as a set of numbers; TURN_RAW must come out MISSED")
    a = ap.parse_args(argv)
    if a.cmd == "prepare":
        return prepare(a.refs, a.out, a.fixtures.split(",") if a.fixtures else None)
    if a.cmd == "fixtures":
        print(",".join(shard_fixtures(a.refs, a.shard)))
        return 0
    if a.cmd == "coverage":
        return coverage(a.candidate, a.verify_out)
    if a.cmd == "unanswerable":
        return unanswerable(a.candidate, a.list)
    if a.plant_judge_hole:
        plant_judge_hole()
    if a.plant_form_hole:
        plant_form_hole()
    return mutants(a.candidate, a.refs, a.out, a.shard, a.per_group, a.jobs, a.groups, entries=a.entries)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
