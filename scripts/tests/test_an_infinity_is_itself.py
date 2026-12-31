"""An infinity equals itself and nothing else, by every comparison with a tolerance.

|x - y| <= abs + rel * max(|x|, |y|) holds for any y where x is infinite: both sides are. Each comparison of that shape is given
an infinity against a number, a number against an infinity, the two infinities against each other and one against itself
(COMPARE); a new one is found in the text of the scripts (found) and must end in `< math.inf`, or be named in GUARDED."""

import ast
import itertools
import math
import subprocess
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts"), str(ROOT / "harness"), str(ROOT / "harness" / "sizes"), str(ROOT / "fuzz"), str(ROOT / "bench")]
import causes  # noqa: E402
import compare  # noqa: E402
import corroboration  # noqa: E402
import edge_agreements  # noqa: E402
import kernels  # noqa: E402
import key_teeth  # noqa: E402
import left_out  # noqa: E402
import oracle_jobs  # noqa: E402
import printed_calls  # noqa: E402
import reproduce  # noqa: E402
import separation  # noqa: E402
import sized_agreement  # noqa: E402
from bench import run as bench_run  # noqa: E402
from bench import verdict as bench_verdict  # noqa: E402
from harness.sizes import sized as harness_sized  # noqa: E402
from runner import again, hits_spectrum, judge, known, leading_eigen, objects, proven, readings, replay, sized, tool_rules, verify  # noqa: E402

INF, REL, ABS = math.inf, 1e-9, 1e-12
TOL = {"rel": REL, "abs": ABS}


def inner(file: str, name: str):
    """A function that another holds, by itself."""
    f = next(n for n in ast.walk(ast.parse((ROOT / file).read_text())) if isinstance(n, ast.FunctionDef) and n.name == name)
    room = {"math": math}
    exec(compile(ast.Module([f], []), file, "exec"), room)
    return room[name]


def by_rule(x, y):
    """objects._by_rule, the rule due giving y and the tool x."""
    was, name = tool_rules.barrat_igraph, "barrat_igraph"
    tool_rules.barrat_igraph = lambda g: [y]
    try:
        return objects._by_rule(name)(None, {}, [x]) == [1.0]
    finally:
        tool_rules.barrat_igraph = was


def reproduced(x, y):
    was = oracle_jobs.entry_rules, oracle_jobs.sampled, oracle_jobs.documented_input, reproduce.golden_rel
    oracle_jobs.entry_rules, oracle_jobs.sampled = (lambda _p: ((1e-6, 1e-6), "values", [], [])), (lambda _p: False)
    oracle_jobs.documented_input, reproduce.golden_rel = (lambda _p: False), (lambda p: p)
    try:
        return reproduce.cause_small("p", [("", repr(x), repr(y))]).startswith("within")
    finally:
        oracle_jobs.entry_rules, oracle_jobs.sampled, oracle_jobs.documented_input, reproduce.golden_rel = was


def reproduced_sized(x, y):
    was = oracle_jobs.entries, oracle_jobs.rerun_tolerance, reproduce.sized_tags
    oracle_jobs.entries, oracle_jobs.rerun_tolerance = (lambda: {}), (lambda _e, _o: ((1e-6, 1e-6), False))
    reproduce.sized_tags = lambda _f: set()
    try:
        return reproduce.cause_sized("o", "f", "e", [("", repr(x), repr(y))]).startswith("within")
    finally:
        oracle_jobs.entries, oracle_jobs.rerun_tolerance, reproduce.sized_tags = was


def leading(x, y):
    return leading_eigen.check(SimpleNamespace(values=lambda: [y]), {}, [x], REL, ABS)[0]


def summaries(module, x, y):
    """Two summaries of vectors that differ in one element."""
    a, b = ([v, *(float(i % 7) for i in range(400))] for v in (x, y))
    if module is sized:
        two = sized.summaries_agree(sized.summarize(a), sized.summarize(b), TOL)[0]
        if two != sized.summary_agree(a, sized.summarize(b), REL, ABS)[0]:
            raise AssertionError("summaries_agree and summary_agree say otherwise")
        return two
    return module.summary_agree(a, module.summarize(b), REL, ABS)[0]


def equal_edges(x, y):
    was, edge_agreements.flat = edge_agreements.flat, lambda _golden, side, *_a: [x if side == "a" else y]
    try:
        return edge_agreements.equal(Path(), ("a", "k"), ("b", "k"), "g", {"k": {"oracles": {}, "tolerance": TOL}})
    finally:
        edge_agreements.flat = was


def case(x, y=0.0):
    return causes.Case(1, [], False, [(x,)], [(y,)])


# file: function: whether two numbers pass for the same
COMPARE = {
    "runner/again.py compared": lambda x, y: again.compared([y], [x]) == "",
    "runner/judge.py _eq": lambda x, y: judge._eq(x, y, TOL),
    "runner/judge.py _same": lambda x, y: judge._same([x], [y], TOL),
    "runner/readings.py _same": lambda x, y: readings._same([x], [y], TOL),
    "runner/replay.py _within": lambda x, y: replay._within(x, y, TOL),
    "runner/known.py within": lambda x, y: known.within(x, y, REL),
    "runner/sized.py _close": lambda x, y: sized._close(x, y, REL, ABS),
    "runner/sized.py near": lambda x, y: sized.near(x, y, TOL),
    "runner/objects.py _by_rule": by_rule,
    "runner/leading_eigen.py modularity": leading,
    "runner/hits_spectrum.py _same_cell": lambda x, y: hits_spectrum._same_cell(repr(x), repr(y)),
    "runner/verify.py other_total": lambda x, y: verify.other_total([x], [y]) == "",
    "harness/sizes/sized.py _close": lambda x, y: harness_sized._close(x, y, REL, ABS),
    "bench/run.py close": bench_run.close,
    "bench/verdict.py close": lambda x, y: bench_verdict.close(x, y, REL),
    "bench/verdict.py within": lambda x, y: bench_verdict.within(x, y, REL, ABS),
    "fuzz/compare.py close": lambda x, y: compare.close(x, y, REL, ABS),
    "fuzz/compare.py close, a bound without end": lambda x, y: compare.close(x, y, REL, ABS, INF),
    "fuzz/left_out.py alike": left_out.alike,
    "fuzz/causes.py Case.same": lambda x, y: case(0.0).same(x, y),
    "fuzz/causes.py _near_each": lambda x, y: causes._near_each([x], [y]),
    "fuzz/causes.py _is": lambda x, y: causes._is(case(x), [y]),
    "fuzz/causes.py _is_near": lambda x, y: causes._is_near([x], [y]),
    "fuzz/causes.py _is_ratio": causes._is_ratio,
    "scripts/corroboration.py limit_state": lambda x, y: corroboration.limit_state([{"a": [[x]], "b": [[y]]}])["equal"] == 1,
    "scripts/printed_calls.py close": lambda x, y: printed_calls.close([x], [y], REL, ABS),
    "scripts/reproduce.py cause_small": reproduced,
    "scripts/reproduce.py cause_sized": reproduced_sized,
    "scripts/oracle_jobs.py _close": lambda x, y: oracle_jobs._close(repr(x), repr(y), (ABS, REL)),
    "scripts/zero_division.py alike": inner("scripts/zero_division.py", "alike"),
    "scripts/kernels.py moved": lambda x, y: kernels.moved([(repr(x),)], [(repr(y),)]) == "",
    "scripts/separation.py same": lambda x, y: separation.same([x], [y], REL, ABS),
    "scripts/key_teeth.py near_to": lambda x, y: key_teeth.near_to([x], [y]),
    "scripts/sized_agreement.py within_bounds, a bound without end": lambda x, y: sized_agreement.within_bounds(
        {}, ("full", [x, 1.0]), ("full", [y, 1.0]), dict(TOL), [INF, INF]) == "",
    "scripts/edge_agreements.py equal": equal_edges,
    "runner/sized.py summaries_agree, summary_agree": lambda x, y: summaries(sized, x, y),
    "harness/sizes/sized.py summary_agree": lambda x, y: summaries(harness_sized, x, y),
}


BY_KEYS = "scripts/key_teeth.py plants an infinity in each side of the pairs that the key of this cause explains"
FINITE = "finite values only, by a test before"
DUE = "the bound grows with the value due, a finite one that is worked out"
OWN = "an iterate or a matrix of its own, no answer that is judged"
# where a bound grows with a value of the difference without `< math.inf`, and no line of COMPARE is about it
GUARDED = {
    "scripts/start_here.py near": "fractions, and a Fraction is never an infinity (golden() refuses one)",
    **{f"fuzz/causes.py {f}": BY_KEYS for f in (
        "_current_of_loops_at", "_eigen_equation", "_eliminated", "_extreme_within_epsilon", "_hits_stopped", "_igraph_cancellation",
        "_infinite_lengths", "_mean_within_slack", "_on_simple_paths", "_one_sum", "_tree_digits_lost", "chained_root_residual",
        "communicability_leaks", "gap_below_the_degrees", "leading_eigenvalue_of_parts", "leading_eigenvalue_of_parts_unit",
        "loop_added_and_taken_off", "loops_carry_current_weighted", "one_iteration_of_leiden_modularity", "other_is_lightest_of_most",
        "period_iterate", "stable_cpm_laws", "strengths_cancel", "weights_above_2_53")},
    "fuzz/compare.py _nx_power_bound": OWN, "runner/at_least.py gephi_iterate": OWN, "runner/perron.py _cycle_scale": OWN,
    "fuzz/causes.py seed_laws_near_of_many_groups": FINITE,
    "runner/at_least.py quality": FINITE, "runner/at_least.py rule": FINITE, "runner/at_least.py triples_with_parallels": FINITE,
    "runner/eigen_space.py check": FINITE, "runner/objects.py _christofides": FINITE, "runner/objects.py _stated_tours": FINITE,
    "scripts/answer_bounds.py own_problem": FINITE, "scripts/key_teeth.py defect_plants": FINITE,
    "runner/in_words.py rule": DUE,
    "runner/again.py rule": "test_a_vector_with_an_infinity_is_no_eigenvector", "runner/proven.py rule": "test_a_vector_with_an_infinity_is_no_eigenvector",
}


def absolute_differences(node) -> list:
    return [z for c in ast.walk(node) if isinstance(c, ast.Call) and ast.unparse(c.func).split(".")[-1] in ("abs", "fabs", "norm")
            for z in ast.walk(c) if isinstance(z, ast.BinOp) and isinstance(z.op, ast.Sub)]


def names(node) -> set:
    return {ast.unparse(z) for z in ast.walk(node) if isinstance(z, (ast.Name, ast.Subscript, ast.Attribute))}


def found(text: str):
    """(line, function, comparison) of each |x - y| held to a product with x or y in it, but where the bound itself is held below infinity."""
    tree = ast.parse(text)
    functions = [f for f in ast.walk(tree) if isinstance(f, ast.FunctionDef)]
    for c in ast.walk(tree):
        if not isinstance(c, ast.Compare):
            continue
        sides = [c.left, *c.comparators]
        if any(ast.unparse(z) == "math.inf" for z in sides):
            continue
        for a, b in itertools.pairwise(sides):
            for far, bound in ((a, b), (b, a)):
                apart = absolute_differences(far)
                if apart and not absolute_differences(bound) and names(bound) & set().union(*map(names, apart)) and any(
                        isinstance(z, ast.BinOp) and isinstance(z.op, ast.Mult) for z in ast.walk(bound)):
                    at = [f.name for f in functions if f.lineno <= c.lineno <= f.end_lineno]
                    yield c.lineno, (at or ["-"])[-1], ast.unparse(c)


class AnInfinityIsItself(unittest.TestCase):
    def test_every_comparison(self):
        for where, same in COMPARE.items():
            with self.subTest(where):
                self.assertTrue(same(1.0, 1.0) and same(INF, INF) and same(-INF, -INF))
                self.assertEqual(same(1.0, 2.0), where.endswith("a bound without end"))
                for x in (INF, -INF):
                    for y in (0.0, 0.75, -3.0, 1e300, -x):
                        self.assertFalse(same(x, y), (x, y))
                        self.assertFalse(same(y, x), (y, x))

    def test_no_comparison_is_left_out(self):
        files = subprocess.run(["git", "ls-files", "bench/*.py", "fuzz/*.py", "runner/*.py", "scripts/*.py", "harness/*.py"],
                               cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
        self.assertGreater(len(files), 300)
        tested = {f"{w.split()[0]} {f.strip(',').removeprefix('Case.')}" for w in COMPARE for f in w.split()[1:]}
        seen = set()
        for f in files:
            if "/tests/" in f or f.startswith("harness/oracles/"):      # an oracle script works values out and judges none
                continue
            for line, function, text in found((ROOT / f).read_text()):
                seen.add(f"{f} {function}")
                self.assertTrue(f"{f} {function}" in tested | set(GUARDED), f"{f}:{line}: {text}: an infinity passes for any number there, "
                                "unless the bound is held `< math.inf`; else a line of COMPARE or GUARDED says why not")
        self.assertEqual(sorted(set(GUARDED) - seen), [], "no such comparison any more")

    def test_the_search_sees_the_hole(self):
        for text, holes in (("def f(x, y): return abs(x - y) <= 1e-9 * max(1.0, abs(x))", 1), ("def f(x, y): return abs(x - y) <= 1e-9", 0),
                            ("def f(x, y): return abs(x - y) <= 1e-9 * abs(y) < math.inf", 0), ("def f(x, y): return abs(x - y) > 1e-9 * abs(y)", 1),
                            ("def f(x, y): return np.linalg.norm(x - y) <= 1e-9 * np.linalg.norm(y)", 1)):
            self.assertEqual(len(list(found(text))), holes, text)

    def test_a_vector_with_an_infinity_is_no_eigenvector(self):
        g = objects.Graph(3, False, [(0, 1, 1.0), (1, 2, 1.0), (0, 2, 1.0)])
        flat = 1 / math.sqrt(3)
        for module in (again, proven):
            rule = module.leading_vector(False, 2, True, unit=True)
            self.assertEqual(rule(g, [flat] * 3), "", module.__name__)
            for bad in ([INF, flat, flat], [-INF, flat, flat], [INF, -INF, flat], [INF, INF, INF]):
                self.assertTrue(rule(g, bad), (module.__name__, bad))


if __name__ == "__main__":
    unittest.main()
