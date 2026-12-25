#!/usr/bin/env python3
"""The tests of scripts/tests in parts that take about the same time, one job each, so that a push is answered soon.

    python3 scripts/parts.py run K/N       # the K-th of N parts (checks.yml, job scripts)
    python3 scripts/parts.py list N        # the files and the seconds of each part
    python3 scripts/parts.py all SUITE     # the tests of runner/, fuzz/ or bench/, in one part (their workflows)

Every file scripts/tests/test_*.py is in exactly one part, whatever the list of times says: scripts/tests/seconds.tsv
(file, seconds on the hosted machine) only balances the parts, and a file it does not name counts as the middle one of
those it does. The parts are made from the longest file down, each into the part with the least so far, so every job
works out the same division by itself. That the workflow runs all N of them is held by scripts/tests/test_parts.py.

A part fails when a test fails, when a file cannot be imported, or when a file holds no test at all. A skipped test
proves nothing, so on a hosted machine (GITHUB_ACTIONS) each one has a line in scripts/tests/skipped.tsv (suite, test,
why): one that is not listed fails the part, and so does a listed one that ran."""
import argparse
import os
import statistics
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "scripts" / "tests"
SECONDS = TESTS / "seconds.tsv"
SKIPPED = TESTS / "skipped.tsv"
SUITES = {"scripts": (TESTS, TESTS), "runner": (ROOT / "runner" / "tests", ROOT), "fuzz": (ROOT / "fuzz" / "tests", ROOT / "fuzz" / "tests"),
          "bench": (ROOT / "bench" / "tests", ROOT / "bench" / "tests")}      # the tests, and where their names begin
SLOWEST = 15        # tests printed with their time


def times(path: Path = SECONDS) -> dict[str, float]:
    rows = [x.split("\t") for x in path.read_text().splitlines() if x and not x.startswith("#")]
    return {f: float(s) for f, s in rows[1:]}


def parts(files: list[str], seconds: dict[str, float], n: int) -> list[list[str]]:
    usual = statistics.median(seconds.values()) if seconds else 1.0
    out, load = [[] for _ in range(n)], [0.0] * n
    for f in sorted(files, key=lambda f: (-seconds.get(f, usual), f)):
        k = load.index(min(load))
        out[k].append(f)
        load[k] += seconds.get(f, usual)
    return [sorted(p) for p in out]


def listed(suite: str, path: Path = SKIPPED) -> dict[str, str]:
    """{test: why it is skipped on the hosted machine of its workflow}"""
    rows = [x.split("\t") for x in path.read_text().splitlines() if x and not x.startswith("#")]
    if rows[:1] != [["suite", "test", "why"]] or any(len(r) != 3 or r[0] not in SUITES or not r[2].strip() for r in rows[1:]):
        raise SystemExit(f"{path}: not suite, test, why in every line")
    return {t: why for s, t, why in rows[1:] if s == suite}


def name_of(test) -> str:
    """file.Class.test, without the package; the file or class alone where that is skipped as a whole."""
    name = test.id()
    if name.startswith(("setUpClass (", "setUpModule (")):
        name = name.split("(")[1].rstrip(")")
    parts = name.split(".")
    return ".".join(parts[next((i for i, p in enumerate(parts) if p.startswith("test_")), 0):])


def skips(skipped: list, names: list[str], known: dict[str, str]) -> list[str]:
    """What the skipped tests [(test, reason)] of the files `names` and the list have against each other."""
    got = {name_of(t): why for t, why in skipped}
    mine = {t for t in known if t.split(".")[0] + ".py" in names}
    return ([f"{t} was skipped ({got[t]}) and scripts/tests/skipped.tsv does not list it" for t in sorted(set(got) - mine)]
            + [f"{t} is listed in scripts/tests/skipped.tsv and was not skipped: take it out" for t in sorted(mine - set(got))])


def files(root: Path = TESTS) -> list[str]:
    return sorted(p.name for p in root.glob("test_*.py"))


def run(names: list[str], root: Path = TESTS, stream=None, top: Path | None = None, known: dict[str, str] | None = None) -> int:
    """The tests of the files, one result for all; the seconds of each file are printed for the list of times.
    `known`: the skipped tests are held to it."""
    top = top or root
    sys.path.insert(0, str(top))
    result = unittest.TextTestRunner(stream=stream, verbosity=2, durations=SLOWEST)
    suites, empty, spent = [], [], {}
    for name in names:
        suite = unittest.defaultTestLoader.discover(str(root), pattern=name, top_level_dir=str(top))
        if not suite.countTestCases():
            empty.append(name)
        suites.append(Timed(name, suite, spent))
    done = result.run(unittest.TestSuite(suites))
    out = stream or sys.stderr
    print("\nfile\tseconds", *(f"{f}\t{s:.0f}" for f, s in sorted(spent.items(), key=lambda x: -x[1])), sep="\n", file=out)
    for name in empty:
        print(f"{name}: holds no test", file=out)
    bad = [] if known is None else skips(done.skipped, names, known)
    print(f"{done.testsRun} tests, {len(done.skipped)} skipped", *bad, sep="\n", file=out)
    return 0 if done.wasSuccessful() and not empty and not bad else 1


class Timed(unittest.TestSuite):
    def __init__(self, name, suite, spent):
        super().__init__([suite])
        self.name, self.spent = name, spent

    def run(self, result, debug=False):
        start = time.monotonic()
        super().run(result, debug)
        self.spent[self.name] = time.monotonic() - start
        return result


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("run").add_argument("part", help="K/N")
    sub.add_parser("list").add_argument("n", type=int)
    sub.add_parser("all").add_argument("suite", choices=sorted(set(SUITES) - {"scripts"}))
    a = ap.parse_args(argv)
    hosted = os.environ.get("GITHUB_ACTIONS") == "true"
    if a.cmd == "all":
        root, top = SUITES[a.suite]
        return run(files(root), root, None, top, listed(a.suite) if hosted else None)
    if a.cmd == "list":
        seconds = times()
        for k, p in enumerate(parts(files(), seconds, a.n), 1):
            print(f"{k}/{a.n}: {sum(seconds.get(f, 0) for f in p):.0f} s: {' '.join(p)}")
        return 0
    k, n = map(int, a.part.split("/"))
    if not 1 <= k <= n:
        ap.error(f"no part {a.part}")
    mine = parts(files(), times(), n)[k - 1]
    print(f"part {k} of {n}: {len(mine)} of {len(files())} files", file=sys.stderr)
    return run(mine, known=listed("scripts") if hosted else None)


if __name__ == "__main__":
    sys.exit(main())
