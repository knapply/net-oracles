"""What rounding decides in a seeded search, and how often an established library's own answer can be improved: two
measured tables that the randomized lane (runner/randomized.py, harness/randomized.md) judges by.

runner/catalog/last_place.tsv, written by harness/tools/last_place.py: per entry, network and statistic, whether the law of
the statistic over the seeds survives a change of the resolution by one unit in the last place. Where it does not, exact
ties are decided by rounding, another processor gives another law, and the lane does not judge the statistic there.

runner/catalog/rare_failures.tsv: the counts of seeds whose partition fails a property of the definition, per library and
system, with the finding that describes them. A candidate that fails no more often than the worst of them is told so.
Standard library only."""
import hashlib
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
LAWS = os.path.join(HERE, "catalog", "last_place.tsv")
RATES = os.path.join(HERE, "catalog", "rare_failures.tsv")
LAW_COLUMNS = ("entry", "network", "statistic", "verdict", "smallest_p", "of", "rejected_by", "tools", "alpha", "tests",
               "seeds", "edges_sha256")
RATE_COLUMNS = ("entry", "property", "network", "tool", "system", "failures", "seeds", "finding")
RARE_ALPHA = 0.05       # above it the candidate's failures are no more frequent than the library's


def digest(path):
    """sha256 of a network's edge list, whatever the line endings of the checkout."""
    with open(path, "rb") as f:
        return hashlib.sha256(f.read().replace(b"\r\n", b"\n")).hexdigest()


def read(path, columns):
    with open(path, encoding="utf-8") as f:
        head, *rest = f.read().splitlines()
    if tuple(head.split("\t")) != columns:
        raise ValueError(f"{path}: columns {head!r}")
    return [dict(zip(columns, x.split("\t"))) for x in rest]


def laws(path=LAWS):
    return {(x["entry"], x["network"], x["statistic"]): x for x in read(path, LAW_COLUMNS)}


def not_judged(table, entry, network, statistic, sha):
    """(why the statistic is not judged there or None, whether the criterion was run on this very network)."""
    x = table.get((entry, network, statistic))
    if x is None or x["edges_sha256"] != sha:
        return None, False
    if x["verdict"] == "survives":
        return None, True
    return (f"rounding decides it here: its law changes when the resolution moves by one unit in the last place "
            f"({x['rejected_by']}; {x['of']}: p {x['smallest_p']}, Holm at {x['alpha']} over {x['tests']} tests of {x['seeds']} seeds)"), True


def worst_rates(path=RATES):
    """{(entry, property): the line of the largest share of failing seeds}."""
    out = {}
    for x in read(path, RATE_COLUMNS):
        x = dict(x, failures=int(x["failures"]), seeds=int(x["seeds"]))
        k = (x["entry"], x["property"])
        if x["failures"] and (k not in out or x["failures"] * out[k]["seeds"] > out[k]["failures"] * x["seeds"]):
            out[k] = x
    return out


def more_often(bad, n, known_bad, known_n):
    """The one-sided p of Fisher's exact test: how likely `bad` or more of the n are failures of one common rate with
    the known sample."""
    total, fails = n + known_n, bad + known_bad
    ways = math.comb(total, fails)
    return sum(math.comb(n, k) * math.comb(known_n, fails - k) for k in range(bad, min(n, fails) + 1)) / ways
