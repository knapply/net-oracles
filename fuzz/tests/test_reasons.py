"""The reasons for which the lane's scripts give no value, read from the scripts themselves, against the
lines of fuzz/known/stops.tsv: each has its line, so that no night is red over one, and no line speaks
of a reason or a size limit the script no longer has.

    python3 -m unittest discover -s fuzz/tests -v
"""
import ast
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "fuzz"), str(ROOT / "harness")]
import run  # noqa: E402
import triage  # noqa: E402

ORACLES = ROOT / "harness" / "oracles"
ANY = "11"        # what stands in a reason for a part the script computes (a count)


def assigned(tree: ast.AST) -> dict[str, list[ast.expr]]:
    """{name: every expression the script assigns to it}."""
    out: dict[str, list[ast.expr]] = {}
    for a in ast.walk(tree):
        if isinstance(a, ast.Assign):
            for target in a.targets:
                pairs = [(target, a.value)]
                if isinstance(target, ast.Tuple) and isinstance(a.value, ast.Tuple):
                    pairs = list(zip(target.elts, a.value.elts))
                for x, value in pairs:
                    if isinstance(x, ast.Name):
                        out.setdefault(x.id, []).append(value)
    return out


def values(node: ast.expr, names: dict[str, list[ast.expr]]) -> list:
    """Every constant the expression can be: names, a choice, a look-up in a dictionary of the script."""
    if isinstance(node, ast.Constant):
        return [node.value]
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Pow, ast.Mult)):
        a, b = (values(e, names)[0] for e in (node.left, node.right))
        return [a ** b if isinstance(node.op, ast.Pow) else a * b]
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return [a + b for a in values(node.left, names) for b in values(node.right, names)]
    if isinstance(node, ast.Name):
        return [v for e in names.get(node.id, []) for v in values(e, names)]
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and (ORACLES / f"{node.value.id}.py").exists():     # another module's constant
        theirs = assigned(ast.parse((ORACLES / f"{node.value.id}.py").read_text(encoding="utf-8")))
        return [v for e in theirs.get(node.attr, []) for v in values(e, theirs)]
    if isinstance(node, ast.IfExp):
        return values(node.body, names) + values(node.orelse, names)
    if isinstance(node, ast.Dict):
        return [v for e in node.values for v in values(e, names)]
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "get":
        return values(node.func.value, names) + [v for e in node.args[1:] for v in values(e, names)]
    if isinstance(node, ast.JoinedStr):
        parts = [""]
        for p in node.values:
            inside = [ANY]
            if isinstance(p, ast.Constant):
                inside = [p.value]
            elif isinstance(p.value, ast.Name) and p.value.id.isupper():
                inside = values(p.value, names)
            parts = [f"{a}{b}" for a in parts for b in inside]
        return parts
    return []


def reasons(script: Path, call_of: str = "unit.Declined") -> set[str]:
    """What the script can say after `declined: ` (unit.Declined, or unit.nothing in a function whose None it is), or with
    unit.Refused after `refused: `."""
    text = script.read_text(encoding="utf-8")
    if script.suffix == ".R":
        out = set(re.findall(r'\bdecline\((?:paste\()?\s*"([^"]+)"', text))
        for name in set(re.findall(r"\bdecline\(([A-Z][A-Z_0-9]*)\)", text)):       # a sentence kept under a name
            found = re.findall(rf'^{name} <- "([^"]+)"$', text, re.M)
            if len(found) != 1:
                raise AssertionError(f"{script.name}: decline({name}): a reason this test cannot read")
            out |= set(found)
        return out
    tree, out = ast.parse(text), set()
    names = assigned(tree)
    for call in ast.walk(tree):
        what = ast.unparse(call.func) if isinstance(call, ast.Call) else ""
        if what == call_of or what == "unit.nothing" and call_of == "unit.Declined":
            found = [v for v in values(call.args[0], names) if v]
        elif what == "unit.within" and call_of == "unit.Declined":
            unit = values(call.args[2], names)[0] if len(call.args) > 2 else "nodes"
            found = [f"more than {v} {unit}" for v in values(call.args[1], names)]
        else:
            continue
        if not found:
            raise AssertionError(f"{script.name}:{call.lineno}: a reason this test cannot read")
        out |= set(found)
    return out


SHARED = {"spectral_radius"}         # modules of harness/ whose functions the scripts import, and that decline
# A radius of ties without a sign that its bounds do not enclose closely enough within their steps: one line of stops.tsv for every
# script, by a condition that asks the same function.
NEVER = re.compile(r"^the largest eigenvalue is enclosed only between ")


def shared(script: Path) -> set[str]:
    """What a function of SHARED that the script imports says for it."""
    if script.suffix == ".R":
        return set()
    tree = ast.parse(script.read_text(encoding="utf-8"))
    brought = {x.module: {a.asname or a.name for a in x.names} for x in ast.walk(tree) if isinstance(x, ast.ImportFrom) and x.module in SHARED}
    caught = {id(y) for x in ast.walk(tree) if isinstance(x, ast.Try) and any(h.type and ast.unparse(h.type) == "unit.Declined" for h in x.handlers)
              for b in x.body for y in ast.walk(b)}               # there the script says its own words instead
    used = {x.id for x in ast.walk(tree) if isinstance(x, ast.Name) and id(x) not in caught}
    calls = {x.id for x in ast.walk(tree) if isinstance(x, ast.Name)}
    names = {n for n, its in brought.items() if its & used or not its & calls}
    return {x for n in names for x in reasons(ROOT / "harness" / f"{n}.py") if not NEVER.match(x)}


def read(script: Path) -> list[Path]:
    """The other oracle scripts that it imports, at any depth: it can say what they say, and need not."""
    out, todo = [], [script] if script.suffix == ".py" else []
    while todo:
        tree = ast.parse(todo.pop().read_text(encoding="utf-8"))
        names = {a.name for x in ast.walk(tree) if isinstance(x, ast.Import) for a in x.names} | {x.module for x in ast.walk(tree) if isinstance(x, ast.ImportFrom)}
        new = [p for p in (script.parent / f"{n}.py" for n in sorted(filter(None, names)) if n.endswith("_oracle")) if p.exists() and p not in [script, *out]]
        out += new
        todo += new
    return out


def helpers(script: Path) -> list[Path]:
    """The modules beside the script that it imports: what they say, it says. (Another oracle script, whose entries it
    reads otherwise, is not one: it has reasons for entries that the script never asks for.)"""
    if script.suffix == ".R":
        return []
    names = {a.name for x in ast.walk(ast.parse(script.read_text(encoding="utf-8"))) if isinstance(x, ast.Import) for a in x.names}
    return [p for p in (script.parent / f"{n}.py" for n in sorted(names) if not n.endswith("_oracle")) if p.exists()]


def problems(scripts: list[Path], stops: list[dict]) -> list[str]:
    """Reasons without a line, lines without a reason. A sentence that a line of every script (`*`) gives word for word needs none of its own."""
    out = []
    anyone = {r["output"].pattern for r in stops if r["script"] == "*"}
    for s in scripts:
        lines = [r for r in stops if r["script"] == s.name and r["output"].pattern.startswith("^declined: ")]
        said = {f"declined: {x}" for p in (s, *helpers(s)) for x in reasons(p)} | {f"declined: {x}" for x in shared(s)}
        for x in sorted(said):
            size = triage.SIZE_LIMIT.match(x)
            hit = [r for r in lines if r["output"].search(x)]
            if not hit:
                if f"^{re.escape(x)}$".replace("\\ ", " ") not in anyone:
                    out.append(f"{s.name}: no line for: {x}")
            elif size and [r["min_n"] for r in hit] != [int(size.group(1)) + 1]:
                out.append(f"{s.name}: the line for `{x}` has min_n {[r['min_n'] for r in hit]}")
        may = said | {f"declined: {x}" for o in read(s) for p in (o, *helpers(o)) for x in reasons(p)} | {f"declined: {x}" for o in read(s) for x in shared(o)}
        out += [f"{s.name}: the script never says {r['output'].pattern}" for r in lines
                if not any(r["output"].search(x) for x in may)]
    return out


def refusals(scripts: list[Path], stops: list[dict]) -> list[str]:
    """A definition calls no tool, so what it says after `refused: ` is its own words too: the same two
    directions, by the text alone (a line may ask for a tag)."""
    out = []
    for s in scripts:
        lines = [r for r in stops if r["script"] == s.name and r["output"].pattern.startswith("^refused: ")]
        said = {f"refused: {x}" for p in (s, *helpers(s)) for x in reasons(p, "unit.Refused")}
        out += [f"{s.name}: no line for: {x}" for x in sorted(said) if not any(r["output"].search(x) for r in lines)]
        out += [f"{s.name}: the script never says {r['output'].pattern}" for r in lines
                if not any(r["output"].search(x) for x in said)]
    return out


class Reasons(unittest.TestCase):
    def test_every_refusal_of_a_definition_has_its_line(self):
        scripts = [s for s in sorted(ORACLES.glob("*definition_oracle.py")) if run.selected(s)]
        self.assertGreater(sum(1 for s in scripts if reasons(s, "unit.Refused")), 15)
        self.assertEqual(refusals(scripts, triage.load_silences()[0]), [])

    def test_a_planted_refusal_is_seen(self):
        with tempfile.TemporaryDirectory() as tmp:
            s = Path(tmp) / "plant_definition_oracle.py"
            s.write_text('NO = "no ties"\ndef cell(v, s, fx):\n    raise unit.Refused(NO + (" left" if v else ""))\n')
            line = {"script": s.name, "output": re.compile("^refused: no ties( left)?$"), "min_n": 0}
            self.assertEqual(refusals([s], [line]), [])
            self.assertEqual(len(refusals([s], [])), 2)
            self.assertEqual(len(refusals([s], [line, dict(line, output=re.compile("^refused: no nodes$"))])), 1)

    def test_a_reason_of_a_helper_is_the_scripts(self):
        with tempfile.TemporaryDirectory() as tmp:
            s = Path(tmp) / "plant_definition_oracle.py"
            s.write_text("import planted_walk\nimport other_oracle\n")
            for name, why in (("planted_walk", "no step"), ("other_oracle", "not asked")):
                (Path(tmp) / f"{name}.py").write_text(f'raise unit.Refused("{why}")\n')
            self.assertEqual(refusals([s], []), [f"{s.name}: no line for: refused: no step"])
            self.assertEqual(refusals([s], [{"script": s.name, "output": re.compile("^refused: no step$"), "min_n": 0}]), [])

    def test_a_script_can_say_what_the_ones_it_reads_say(self):
        with tempfile.TemporaryDirectory() as tmp:
            s = Path(tmp) / "plant_definition_oracle.py"
            s.write_text("import other_oracle\n")
            (Path(tmp) / "other_oracle.py").write_text('raise unit.Declined("not asked")\n')
            line = {"script": s.name, "output": re.compile("^declined: not asked$"), "min_n": 0}
            self.assertEqual(problems([s], [line]), [])
            self.assertEqual(problems([s], []), [])
            self.assertEqual(len(problems([s], [dict(line, output=re.compile("^declined: no nodes$"))])), 1)

    def test_a_line_of_every_script_holds_a_sentence_word_for_word(self):
        with tempfile.TemporaryDirectory() as tmp:
            s = Path(tmp) / "plant_definition_oracle.py"
            s.write_text('raise unit.Declined("no nodes")\n')
            for script, words, n in (("*", "^declined: no nodes$", 0), ("*", "^declined: no node", 1), ("other_oracle.py", "^declined: no nodes$", 1)):
                self.assertEqual(len(problems([s], [{"script": script, "output": re.compile(words), "min_n": 0}])), n)

    def test_a_reason_of_the_shared_radius_is_the_scripts(self):
        with tempfile.TemporaryDirectory() as tmp:
            s = Path(tmp) / "plant_oracle.py"
            s.write_text("from spectral_radius import spectral_radius\n")
            (found,) = problems([s], [])
            self.assertIn("largest modulus is not determined", found)
            s.write_text("from spectral_radius import spectral_radius\ntry:\n    r = spectral_radius(1)\nexcept unit.Declined:\n    r = 0\n")
            self.assertEqual(problems([s], []), [])
            s.write_text(s.read_text() + "r = spectral_radius(2)\n")
            self.assertEqual(len(problems([s], [])), 1)

    def test_a_sentence_that_a_script_of_r_keeps_under_a_name_is_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            s = Path(tmp) / "r_plant.R"
            s.write_text('NO_FIT <- "no maximum"\nf <- function(x) if (x) decline(NO_FIT) else decline("no nodes")\n')
            self.assertEqual(reasons(s), {"no maximum", "no nodes"})
            s.write_text(s.read_text().replace("NO_FIT <- ", "NO_FITS <- "))
            with self.assertRaises(AssertionError):
                reasons(s)

    def test_every_reason_of_the_lane_has_its_line(self):
        """A module beside the scripts runs in no night: what it says is held by the lines of the scripts that import it."""
        files = [s for s in sorted(ORACLES.iterdir()) if s.suffix in (".py", ".R") and run.selected(s)]
        asked = {x for s in files if s.name.endswith("_oracle.py") for x in helpers(s)}
        beside = [s for s in files if s.suffix == ".py" and not s.name.endswith("_oracle.py")]
        self.assertEqual([s.name for s in beside if reasons(s) and s not in asked], [])
        scripts = [s for s in files if s not in beside]
        self.assertGreater(sum(1 for s in scripts if reasons(s)), 40)
        self.assertEqual(problems(scripts, triage.load_silences()[0]), [])

    PLANT = ('import unit\nMAX, WHY = 7, {"a": "no ties"}\ndef cell(v, s, fx):\n    unit.within(fx.n, MAX)\n'
             '    raise unit.Declined(WHY.get(v, "no nodes") if v else f"the search gives {fx.n} trees")\n')
    LINES = [("^declined: more than 7 nodes$", 8), ("^declined: (no ties|no nodes)$", 0),
             (r"^declined: the search gives \d+ trees$", 0)]

    def judged(self, script: str, lines) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            s = Path(tmp) / "plant_oracle.py"
            s.write_text(script)
            return problems([s], [{"script": s.name, "output": re.compile(p), "min_n": n} for p, n in lines])

    def test_planted_gaps_are_seen(self):
        self.assertEqual(self.judged(self.PLANT, self.LINES), [])
        for script, lines in ((self.PLANT.replace("7", "9"), self.LINES),          # the limit was raised
                              (self.PLANT, [(self.LINES[0][0], 7), *self.LINES[1:]]),
                              (self.PLANT.replace("no ties", "no edges"), self.LINES),
                              (self.PLANT, [*self.LINES, ("^declined: too dense$", 0)])):
            self.assertTrue(self.judged(script, lines))
        with self.assertRaises(AssertionError):
            self.judged(self.PLANT.replace("fx.n, MAX", "fx.n, limit_of(fx)"), self.LINES)


if __name__ == "__main__":
    unittest.main()
