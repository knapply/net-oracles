"""The bound a seeded search sets for another.

A row that compares a candidate with the best result of a tool's seeded search (`compare: le`) used to
hold it to one draw within 1e-9: the same tool built for another system, which draws other numbers from
the same seed, failed in 16 of 21 cells that differ. One draw is no bound. What the tool can be said to
reach is a law, and runner/catalog/search_spread.tsv holds the best, the median and the worst of 200
independent draws of the entry's own call on each network.

The rule: a result is accepted up to as far beyond the worst draw as the worst lies beyond the median,

    bound = worst + (worst - median).

Why not the worst itself: one more honest draw lies beyond the worst of 200 in one case of 201, whatever
the law, on each network that has a spread, and a candidate is asked on dozens of them. Drawn again, 3 of
4,000 fresh results lay beyond the worst (4 networks) and none beyond the bound. Where all draws give one
result the bound is that result, and nothing is given away.

What it lets pass: a search somewhat worse than the tool's own. It says that a candidate searches no worse
than the tool can, never that it found the best; where the best is known (the definition's side: every
partition listed) that side decides, to 1e-9. A side without a line in the table keeps its one draw, and so
does one whose committed draw is not among the draws of its line (`holds`): that line is of another call,
another network or another release of the tool, and widens nothing.

A search for the most (`compare: ge`: a quality no smaller than the tool's) reads the same lines the other way
round: there the worst draw is the smallest, and the bound lies below it.

Several programs can stand behind one bound. Where several tools are drawn for one entry on one network, and
where a line's oracle is `definition`, the draws of a program written from the entry's statement alone
(harness/oracles/search_definition.py), each row of a tool takes the loosest of all their bounds (`loosest`): what
one right program reaches is reached, so a candidate that searches like one of them is not refused beside
another that happens to end better. A row whose tool has no line of its own keeps its one committed draw: the
other lines are held to nothing that says they are draws of its call. The definition's own row is a proven optimum
and takes no draws."""
import math
import os

TABLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "catalog", "search_spread.tsv")
FIELDS = 7
FEWEST = 200             # draws: what the rule and its measured rate of false alarms rest on


def load(path=TABLE):
    """{(entry, oracle, network): {"draws", "best", "median", "worst"}}; a line that cannot be one is an error."""
    out = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip() or line.startswith("#"):
                continue
            c = line.rstrip("\n").split("\t")
            if len(c) != FIELDS:
                raise ValueError(f"{path}: {len(c)} fields, not {FIELDS}: {line!r}")
            best, median, worst = map(float, c[4:])
            if not all(map(math.isfinite, (best, median, worst))):
                raise ValueError(f"{path}: {' '.join(c[:3])}: a draw is no finite number")
            if int(c[3]) < FEWEST:
                raise ValueError(f"{path}: {' '.join(c[:3])}: {c[3]} draws, and a bound takes {FEWEST}")
            if tuple(c[:3]) in out:
                raise ValueError(f"{path}: {' '.join(c[:3])} is listed twice")
            if not (best <= median <= worst or best >= median >= worst):
                raise ValueError(f"{path}: {' '.join(c[:3])}: the median is not between the best and the worst")
            out[tuple(c[:3])] = {"draws": int(c[3]), "best": best, "median": median, "worst": worst}
    return out


def holds(rec, x):
    """Whether the committed draw `x` of a search is among the draws of `rec` (to 1e-9)."""
    slack = 1e-9 * max(1.0, abs(x))
    return min(rec["best"], rec["worst"]) - slack <= x <= max(rec["best"], rec["worst"]) + slack


def bound(rec):
    """The worst result accepted beside the draws of `rec`."""
    return 2 * rec["worst"] - rec["median"]


PROGRAM = "definition"   # the oracle of a line drawn by the program written from the statement


def lines_for(table, entry, oracle, network):
    """The lines behind the bound of one row: the tool's own first and, beside it, those of every other program drawn
    for the entry on the network, the other tools and the one written from the statement. None without the tool's own
    line, and for the definition's row, which is a proven bound."""
    own = table.get((entry, oracle, network)) if oracle != PROGRAM else None
    if own is None:
        return None
    return [own] + [r for (e, o, n), r in sorted(table.items()) if (e, n) == (entry, network) and o != oracle]


def loosest(mode, recs):
    """The bound of a `le` (the largest accepted) or `ge` (the smallest accepted) row over its lines."""
    return (max if mode == "le" else min)(bound(r) for r in recs)
