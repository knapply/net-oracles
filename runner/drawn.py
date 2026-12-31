"""A mean over drawn networks, held to what its draws allow.

small_world_sigma and rich_club_normalized divide a number of the network by its mean over random networks with the
same degrees. Every tool draws its own networks, so two right answers differ, and by how much hangs on the network and
on the place in the answer: the rich club of real_small_activsg200 at k = 6 is a count of ties among 6 nodes, and
the answers of two right programs, 200 networks each, lay 0.03 apart at one standard deviation, where at k = 1 they
lie 0.001 apart. One flat tolerance for all of them (rel 0.1 with abs 0.02; abs 0.15) was wrong both ways. It
failed a right program by chance: against the committed draw at k = 6 in 8 runs of 100, and a right sigma of
real_small_activsg200, where one round has a standard deviation of 0.56, in 79 of 100. And it let pass what the
draws tell apart: at k = 1 an answer 100 standard deviations off.

runner/catalog/draw_spread.tsv holds, for each value of such an answer, the mean and the standard deviation of one
draw, measured on tens of thousands of draws (harness/tools/draw_spread.py), and the number `per` of draws behind
one answer of the entry. The rule, for an answer x beside a reference r that is such a mean too:

    | f(x) - f(r) |  <=  room of the line

f is the scale on which the answer is a mean of draws: the value itself (`value`), or 1 / x (`reciprocal`) where the
answer is a constant over a mean, as the rich club's phi(k) over the mean phi(k) of the rewired networks. Where
the draws have no spread the two agree to SURE; where the reference is 0 on the reciprocal scale (phi(k) = 0, whatever
is drawn) the answer is 0.

The room has one of two rules, named in the line:

- `bounded`: the difference of two means of `per` draws is the mean of `per` independent differences, each with the
  variance 2 sd^2 and at most `range` (the largest draw less the smallest). Bernstein's inequality bounds its tail
  for every law with that variance and range, normal or not:

      room = b + sqrt(b^2 + 4 sd^2 L / per),    b = L range / (3 per),    L = ln(2 / ALARM)

  so a right answer is beyond it at one value with a probability of at most ALARM = 1e-6, and a row of 100 values
  with at most 1e-4. This is the rule of the rich club. A normal law would be wrong for it: on
  real_small_senate_month a rewiring changes phi(k) in one network of 2,000, the mean of 200 is one event or none, and
  5 standard deviations failed right pairs 50 times in 200,000 at each of twelve values;
- `normal`: Z = 5 standard deviations of the difference, Z sd sqrt(2 / per), 6e-7 at one value if the mean is normal.
  This is the rule of sigma, a mean of 10 rounds for which the range term of the other rule would be half the range
  of one round and tell nothing. Each round is itself a ratio of means over 20 networks, and what its law does to
  the rule is measured.

Measured, for both rules: the table holds, for each line, how many of 200,000 pairs of answers drawn from the
measured draws lay beyond the room (`beyond`), and runner/tests/test_drawn.py holds the sum of a row, and of all
rows, to the bounds it names.

What a pass says: no more than that the answer is as near as two right programs are. A row of these entries is counted as
within the sampling error and holds no value (runner/estimates.py), as before. What still fails is in the same test:
the coefficient without its division, the division by networks that were never rewired, by networks rewired once a
tie, and a mean of ratios in place of the ratio of means.

A row without lines in the table keeps the tolerance of the manifest, which gives nothing away (1e-9): the test
holds that every compared row of the small networks has its lines, but those whose reference is no number at all
(sigma of path10: no rewiring of a path has a triangle, and every tool writes NaN)."""
import math
import os

TABLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "catalog", "draw_spread.tsv")
FIELDS = 13
FEWEST = 400             # draws behind a line: its standard deviation is then known to 4 %
Z = 5.0
ALARM = 1e-6             # of one value under the rule `bounded`
RULES = ("bounded", "normal")
SURE = 1e-9              # relative, where nothing is drawn: the rounding of a sum of equal terms
SCALES = ("value", "reciprocal")


def load(path=TABLE):
    """{(entry, network): [{"scale", "per", "draws", "mean", "sd", "range", "rule", "by", "pairs", "beyond"} for each index]}; a line that cannot be one is
    an error, and so is a network whose indices are not 0, 1, ... without a gap."""
    seen = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip() or line.startswith("#"):
                continue
            c = line.rstrip("\n").split("\t")
            if len(c) != FIELDS:
                raise ValueError(f"{path}: {len(c)} fields, not {FIELDS}: {line!r}")
            key, i = (c[0], c[1]), int(c[2])
            rec = {"scale": c[3], "per": int(c[4]), "draws": int(c[5]), "mean": float(c[6]), "sd": float(c[7]),
                   "range": float(c[8]), "rule": c[9], "by": c[10], "pairs": int(c[11]), "beyond": int(c[12])}
            where = f"{path}: {c[0]} {c[1]} index {i}"
            if rec["scale"] not in SCALES:
                raise ValueError(f"{where}: the scale is {rec['scale']!r}, not one of {SCALES}")
            if rec["rule"] not in RULES:
                raise ValueError(f"{where}: the rule is {rec['rule']!r}, not one of {RULES}")
            if not (math.isfinite(rec["mean"]) and math.isfinite(rec["sd"]) and rec["sd"] >= 0):
                raise ValueError(f"{where}: the mean or the spread is no finite number")
            if not (math.isfinite(rec["range"]) and rec["range"] >= 2 * rec["sd"] * (1 - 1e-9)):
                raise ValueError(f"{where}: the range is below twice the spread, which no draws have")
            if rec["draws"] < FEWEST or rec["per"] < 1:
                raise ValueError(f"{where}: {rec['draws']} draws, and a spread takes {FEWEST}")
            if i in seen.setdefault(key, {}):
                raise ValueError(f"{where} is listed twice")
            seen[key][i] = rec
    out = {}
    for key, recs in seen.items():
        if sorted(recs) != list(range(len(recs))):
            raise ValueError(f"{path}: {key[0]} {key[1]}: the indices are not 0 to {len(recs) - 1}")
        if len({(r["scale"], r["per"], r["rule"]) for r in recs.values()}) != 1:
            raise ValueError(f"{path}: {key[0]} {key[1]}: more than one scale, rule or number of draws")
        out[key] = [recs[i] for i in range(len(recs))]
    return out


def room(rec):
    """The most by which two right answers differ at one value, on the scale of `rec`, each the mean of its `per` draws."""
    n = rec["per"]
    if rec["rule"] == "normal":
        return Z * rec["sd"] * math.sqrt(2.0 / n)
    log = math.log(2.0 / ALARM)
    b = log * rec["range"] / (3.0 * n)
    return b + math.sqrt(b * b + 4.0 * rec["sd"] ** 2 * log / n) if rec["sd"] else 0.0


def on_scale(rec, x):
    """x on the scale of the line, or None where it has no place there (1 / 0, a value that is no number)."""
    if not math.isfinite(x):
        return None
    if rec["scale"] == "value":
        return x
    return None if x == 0 else 1.0 / x


def undrawn(rec, x):
    """Whether x is what a ratio of means gives when the network itself stands for every drawn one: 1 to SURE, where the
    draws have a spread. Sigma only (rule `normal`): a mean of rounds lands within 1e-9 of 1 in fewer than one of 10 million answers
    at the narrowest line (karate), while the rich club at a low k is 1 in most right answers (one rewiring in 2,000
    changes it on real_small_senate_month). Without this an answer of 1 lay within the room of florentine, 0.29 around
    1.25. A program that adds noise to 1 is not refused by this, only by the room."""
    return rec["rule"] == "normal" and rec["scale"] == "value" and rec["sd"] > 0 and abs(x - 1.0) <= SURE


def unlike(ours, ref, recs):
    """Why the answer `ours` is no draw of the law behind the reference `ref`, or "": the first value beyond its room.
    The two vectors and the lines have one length (the caller sees to it)."""
    for i, (x, r, rec) in enumerate(zip(ours, ref, recs)):
        if undrawn(rec, x) and not undrawn(rec, r):
            return (f"index {i}: {x!r} is the ratio of the network to itself, the answer of a program that draws no network; "
                    f"the draws of a right answer spread by {rec['sd'] / math.sqrt(rec['per']):.3g} and do not land on it")
        if x == r or (x != x and r != r):
            continue
        a, b = on_scale(rec, x), on_scale(rec, r)
        if a is None or b is None:
            return f"index {i}: {x!r} != {r!r} (no draw changes whether there is a value, or that it is 0)"
        most = room(rec) + SURE * max(abs(a), abs(b))
        if abs(a - b) > most:
            how = "1 / value: " if rec["scale"] == "reciprocal" else ""
            return (f"index {i}: {x!r} != {r!r} ({how}{a:.6g} against {b:.6g}, apart by {abs(a - b):.3g}, and the draws of two "
                    f"right answers leave {most:.3g}: runner/drawn.py)")
    return ""


def reach(ref, recs):
    """The most by which one value of a row that passes may be off, on the scale of the answer."""
    worst = 0.0
    for r, rec in zip(ref, recs):
        b = on_scale(rec, r)
        if b is None:
            continue
        most = room(rec) + SURE * abs(b)
        if rec["scale"] == "value":
            worst = max(worst, most)
        elif abs(b) > most:                    # 1 / (b - most) - 1 / b
            worst = max(worst, most / (abs(b) * (abs(b) - most)))
        else:
            return math.inf
    return worst
