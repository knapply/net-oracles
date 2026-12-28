"""The judges read the known keys, and with them every cause (fuzz/causes.py), in jobs that install little: agreement.yml
installs packs/requirements.txt, no more. A cause that imports another package breaks the judge on the first graph that
comes to it, so what the code can reach is read here, function by function, and held to that file; and what stands in for a
package is held to the package."""
import ast
import itertools
import math
import random
import re
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "fuzz"))
import causes  # noqa: E402

BASES = (ROOT, ROOT / "fuzz", ROOT / "harness", ROOT / "scripts")
IMPORTED_AS = {"pyyaml": "yaml"}


def installed() -> set[str]:
    names = re.findall(r"^([A-Za-z0-9_.-]+)==", (ROOT / "packs" / "requirements.txt").read_text(), re.M)
    return {IMPORTED_AS.get(x.lower(), x.lower()) for x in names}


class Reach:
    """The packages that the functions of a file can come to import. A function reaches those it names, in its own module or
    in another of the repository by an imported name; a module brings what stands at its top level, but for a block
    `if __name__ == "__main__"`."""
    def __init__(self, bases=BASES):
        self.bases, self.modules = bases, {}

    def file(self, module: str) -> Path | None:
        for base in self.bases:
            for p in (base / (module.replace(".", "/") + ".py"), base / module.replace(".", "/") / "__init__.py"):
                if module and p.exists():
                    return p
        return None

    def module(self, path: Path) -> tuple[dict, list]:
        if path not in self.modules:
            named, top = {}, []
            for x in ast.parse(path.read_text(encoding="utf-8")).body:
                if isinstance(x, ast.If) and "__name__" in ast.unparse(x.test):
                    continue
                if isinstance(x, (ast.FunctionDef, ast.ClassDef)):
                    named[x.name] = x
                    top.extend(x.decorator_list)
                else:
                    top.append(x)
                    for target in getattr(x, "targets", []):
                        for y in ast.walk(target):
                            if isinstance(y, ast.Name):
                                named.setdefault(y.id, x)
            self.modules[path] = named, top
        return self.modules[path]

    @staticmethod
    def imported(nodes):
        for x in itertools.chain.from_iterable(map(ast.walk, nodes)):
            for a in x.names if isinstance(x, (ast.Import, ast.ImportFrom)) else ():
                if isinstance(x, ast.ImportFrom):
                    yield a.asname or a.name, x.module or "", a.name
                else:
                    yield a.asname or a.name.split(".")[0], a.name, None

    def packages(self, start: Path) -> dict[str, str]:
        """{package: a function that imports it}"""
        out, seen, todo = {}, set(), []

        def add(path, name):
            if (path, name) not in seen:
                seen.add((path, name))
                todo.append((path, name))
        for name in (None, *self.module(start)[0]):
            add(start, name)
        while todo:
            path, name = todo.pop()
            named, top = self.module(path)
            nodes = top if name is None else [named[name]]
            known = {a: (m, n) for a, m, n in self.imported(top)}
            for a, m, n in self.imported(nodes):
                known[a] = m, n
                target = (n and self.file(f"{m}.{n}")) or self.file(m)
                if target:
                    add(target, None)
                elif m.split(".")[0] not in sys.stdlib_module_names and not any((b / m.split(".")[0]).is_dir() for b in self.bases):
                    out.setdefault(m.split(".")[0], f"{path.name} {name or 'at the top'}")
            for x in itertools.chain.from_iterable(map(ast.walk, nodes)):
                if isinstance(x, ast.Name) and x.id in named:
                    add(path, x.id)
                elif isinstance(x, ast.Name) and x.id in known and known[x.id][1]:
                    target = self.file(known[x.id][0])
                    if target and known[x.id][1] in self.module(target)[0]:
                        add(target, known[x.id][1])
                elif isinstance(x, ast.Attribute) and isinstance(x.value, ast.Name) and x.value.id in known:
                    m, n = known[x.value.id]
                    target = self.file(f"{m}.{n}" if n else m)
                    if target and x.attr in self.module(target)[0]:
                        add(target, x.attr)
        return out


class Imports(unittest.TestCase):
    def test_the_judge_needs_no_more_than_its_job_installs(self):
        have = installed()
        self.assertIn("numpy", have)
        for name in ("fuzz/causes.py", "fuzz/compare.py", "scripts/agreement.py"):
            found = Reach().packages(ROOT / name)
            self.assertIn("numpy", found, name)
            self.assertEqual({p: at for p, at in found.items() if p not in have}, {}, name)

    def test_a_planted_import_is_found(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            (t / "far.py").write_text("def used():\n    import scipy.optimize\n\n\ndef unused():\n    import igraph\n")
            (t / "near.py").write_text("import far\n\n\ndef cause():\n    return far.used()\n")
            (t / "clean.py").write_text("import far\n\n\ndef cause():\n    import numpy\n")
            self.assertEqual(Reach((t,)).packages(t / "near.py"), {"scipy": "far.py used"})
            self.assertEqual(set(Reach((t,)).packages(t / "clean.py")), {"numpy"})

    def test_causes_that_once_needed_a_package_run_without_it(self):
        code = """
import sys
for x in ("networkx", "scipy", "igraph", "pandas"):
    sys.modules[x] = None
sys.path[:0] = ["fuzz", "."]
import causes
both = [(0, 2, 1.0), (1, 2, 1.0), (2, 1, 1.0)]
path = [(0, 1, 1.0), (1, 2, 1.0), (2, 3, 1.0), (3, 0, 1.0), (3, 4, 1.0)]
parts, square = tuple(1000.0 + v for v in range(5)), (2000.0, 2001.0, 2002.0, 2003.0)
assert causes.holds("cycles_left_out", 3, both, True, [], [(1.0, 2.0)])
assert causes.holds("blocks_not_maximal", 5, path, False, [parts], [parts, square])
assert causes.holds("other_is_best_cutoff", 3, [(0, 1, 1.0), (0, 2, 1.0), (2, 0, 1.0)], True, [1.0], [2.0])
assert causes._voronoi_possible(causes.Case(3, [(0, 1, 1.0), (1, 0, 1.0), (1, 2, 1.0)], True, [], []), [0, 0, 0], True) in (True, False)
"""
        r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])


class InPlaceOfAPackage(unittest.TestCase):
    """What causes.py computes itself is what networkx and scipy give."""
    def setUp(self):
        self.random = random.Random(20261225)

    def test_simple_cycles(self):
        import networkx as nx
        for _ in range(200):
            n, p = self.random.randint(1, 6), self.random.random() * 0.5
            arcs = {(u, v) for u in range(n) for v in range(n) if self.random.random() < p}
            g = nx.DiGraph(sorted(arcs))
            for bound in (None, 4, 2, 1):
                want = sorted(tuple(x[x.index(min(x)):] + x[:x.index(min(x))]) for x in nx.simple_cycles(g, length_bound=bound))
                self.assertEqual(sorted(causes._simple_cycles(n, arcs, bound)), want, (arcs, bound))

    def test_cuts_and_blocks(self):
        import networkx as nx
        found = 0
        for seed in range(120):
            n = self.random.randint(1, 7)
            g = nx.gnp_random_graph(n, self.random.random(), seed=seed)
            adj, among = {v: set(g[v]) for v in g}, {frozenset(g)}
            for k in range(1, 5):
                whole = [frozenset(x) for r in range(k + 1, n + 1) for x in itertools.combinations(range(n), r)
                         if nx.node_connectivity(g.subgraph(x)) >= k]
                for x in (frozenset(x) for r in range(k + 1, n + 1) for x in itertools.combinations(range(n), r)):
                    self.assertEqual(causes._cut_below(adj, x, k) is None, x in whole, (sorted(g.edges()), x, k))
                among = causes._maximal_blocks(adj, k, among)
                self.assertEqual(among, {x for x in whole if not any(x < y for y in whole)}, (sorted(g.edges()), k))
                found += len(among)
        self.assertGreater(found, 100)

    def test_each_has_its_own(self):
        for _ in range(500):
            lists = [[x for x in range(5) if self.random.random() < 0.35] for _ in range(self.random.randint(0, 5))]
            want = any(len(set(x)) == len(x) for x in itertools.product(*lists))
            self.assertEqual(causes._each_has_its_own(lists), want, lists)

    def test_the_fitted_power_law(self):
        """The exponent is where the likelihood is largest: scipy's zeta and search give the same distances."""
        from scipy.optimize import minimize_scalar
        from scipy.special import zeta
        for degrees in ([1, 1, 1, 2, 2, 3, 5, 8], [2] * 9 + [3] * 4 + [4, 4, 7, 20], [3, 3, 4, 5, 5, 6, 9, 9, 30]):
            low, n = degrees[0], len(degrees)
            logs = math.fsum(map(math.log, degrees))
            a = minimize_scalar(lambda a: a * logs + n * math.log(zeta(a, low)), bounds=(1.01, 20), method="bounded",
                                options={"xatol": 1e-11}).x
            below = at = seen = 0
            for x, k in sorted(Counter(degrees).items()):
                below = max(below, abs(seen / n - 1 + zeta(a, x) / zeta(a, low)))
                seen += k
                at = max(at, abs(seen / n - 1 + zeta(a, x + 1) / zeta(a, low)))
            for got, want in zip(causes._power_law_distances(degrees, low), (below, max(below, at))):
                self.assertAlmostEqual(got, want, delta=1e-7)


if __name__ == "__main__":
    unittest.main()
