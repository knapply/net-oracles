"""The runner asset on its own: extracted outside the tree it reads what the tree reads and says of a candidate what the tree
says. A file that the runner reads and the asset lacks was once an empty answer: rows that rest on one source were then
counted as agreed. The plants: each file of runner/asset_files.txt left out is an error that names it."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT)]
import asset_alone  # noqa: E402
import refpack  # noqa: E402

BESIDE = [ln for ln in (ROOT / refpack.BESIDE).read_text().splitlines() if ln.strip() and not ln.startswith("#")]
# one source, a constant, a trivial reference, an ordinary value and one that has a range
ENTRIES = ("ap_densest", "mis_check", "nx_louvain_seeded", "degree_all", "density_simple", "closeness")

# Run with `python -IB PROBE DIR [REFS CANDIDATE OUT]`: only DIR is on the path. Prints what each reader of DIR/runner returns,
# the classes of a small verify run, and the files of DIR outside runner/ that were opened.
PROBE = r'''
import hashlib, importlib, json, os, pkgutil, sys
top = os.path.realpath(sys.argv[1])
sys.path.insert(0, top)
opened = set()


def seen(event, args):
    if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
        p = os.path.abspath(os.fsdecode(args[0]))        # a link into the tree is no file of DIR
        if p.startswith(top + os.sep):
            opened.add(os.path.relpath(p, top))


sys.addaudithook(seen)
names, skipped = [], []
import runner
for m in pkgutil.walk_packages(runner.__path__, "runner."):
    if ".tests" in m.name or m.name.endswith("__main__"):
        continue
    try:
        importlib.import_module(m.name)
        names.append(m.name)
    except ModuleNotFoundError as e:
        if e.name.split(".")[0] in ("runner", "harness", "scripts", "data"):
            raise
        skipped.append(m.name)
from runner import candidate, config, eigen_space, lineage, randomized, ranges, references, verify
assert os.path.realpath(runner.__file__).startswith(top + os.sep)
def still(x):                                 # sets and dicts in one order: that of a set changes from process to process
    return (sorted(((still(k), still(v)) for k, v in x.items()), key=repr) if isinstance(x, dict) else sorted(map(still, x), key=repr)
            if isinstance(x, (set, frozenset)) else [still(y) for y in x] if isinstance(x, (list, tuple)) else x)
said = lambda x: hashlib.sha256(repr(still(x) if isinstance(x, dict) else sorted(still(x), key=repr)).encode()).hexdigest()
got = {"modules": names, "skipped": skipped}
for name, value in (("one_source", references.one_source()), ("trivial_references", references.trivial_references()),
                    ("input_independent", references.input_independent()), ("ranges", ranges.live()),
                    ("libraries", randomized.libraries()), ("lineage", lineage.load()), ("relabel", verify.load_relabel()["kinds"])):
    got[name] = [len(value), said(value)]
got["size_of_terms"] = eigen_space.size_of_terms(3, [(0, 1, 2.0), (1, 2, -1.0)], "laplacian")
paths = {}                                    # every file named by a constant of a module
for name in names:
    for k, v in vars(sys.modules[name]).items():
        if not k.startswith("__") and isinstance(v, (str, os.PathLike)) and os.path.isfile(p := os.fspath(v)):
            if os.path.realpath(p).startswith(top + os.sep):
                paths[f"{name}.{k}"] = [os.path.relpath(os.path.realpath(p), top), hashlib.sha256(open(p, "rb").read()).hexdigest()]
got["paths"] = paths
if len(sys.argv) > 2:
    refs, cand, out = sys.argv[2:]
    v, _items, s = verify.run_verify(config.load(), candidate.load(cand), refs, out, canaries=False, emit=lambda s: None)
    got["rows"] = sorted((r.id, r.klass, str(r.outcome), r.info["class"]) for r in v.rows)
    got["verdict"] = {k: s["verdict"][k] for k in ("agreed", "not_judged")}
got["opened"] = sorted(p for p in opened if not p.startswith(("runner" + os.sep, "examples" + os.sep)) and "__pycache__" not in p)
print("GOT " + json.dumps(got, sort_keys=True))
'''


def probe(top, *more):
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0"}
    env.pop("PYTHONPATH", None)
    # no compiled module is read: of one that is up to date the source is never opened
    return subprocess.run([sys.executable, "-IB", "-X", f"pycache_prefix={os.devnull}/none", "-c", PROBE, str(top), *map(str, more)], cwd=top, env=env,
                          capture_output=True, text=True, timeout=600)


def answer(p):
    if p.returncode:
        raise AssertionError(p.stderr[-2000:])
    return json.loads(next(ln for ln in p.stdout.splitlines() if ln.startswith("GOT "))[4:])


def extracted(top):
    """The files of the asset from the working tree, under `top` as they are extracted."""
    for d in refpack.RUNNER_PATHS:
        shutil.copytree(ROOT / d, top / d, ignore=shutil.ignore_patterns("__pycache__"))
    for f in BESIDE:
        (top / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / f, top / f)


class Alone(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.tmp, cls.top = Path(tmp.name), Path(tmp.name) / "asset"
        extracted(cls.top)

    def world(self):
        """A reference directory with ENTRIES alone, and a candidate that gives a reference's answers back."""
        import yaml
        from runner import replay, references as refs
        d = self.tmp / "refs"
        (d / "manifest").mkdir(parents=True)
        for x in ("fixtures", "golden"):
            (d / x).symlink_to(ROOT / "harness" / x)
        specs = {k: s for _a, k, s in refs.load_manifest(str(ROOT / "harness")) if k in ENTRIES}
        self.assertEqual(set(specs), set(ENTRIES))
        (d / "manifest" / "a.yaml").write_text(yaml.safe_dump(specs))
        replay.prepare(str(d), str(self.tmp / "cand"), ["karate", "two_triangles_isolate"], emit=lambda s: None)
        return d, self.tmp / "cand"

    def test_it_reads_and_says_what_the_tree_does(self):
        d, cand = self.world()
        tree, alone = (answer(probe(top, d, cand, self.tmp / out)) for top, out in ((ROOT, "o1"), (self.top, "o2")))
        self.assertEqual([p for p in tree["opened"] if p not in BESIDE], [],
                         f"the runner reads this outside runner/, and {refpack.BESIDE} does not name it")
        for k in tree:
            self.assertEqual(tree[k], alone[k], k)
        for k in ("one_source", "trivial_references", "input_independent", "ranges", "libraries"):
            self.assertGreater(alone[k][0], 0, k)
        classes = {c for *_x, c in alone["rows"]}
        self.assertLessEqual({"match", "one_source", "match_constant"}, classes)

    def test_each_file_left_out_is_an_error_that_names_it(self):
        self.assertGreater(len(BESIDE), 4)
        for f in BESIDE:
            with self.subTest(f):
                (self.top / f).rename(self.tmp / "kept")
                try:
                    p = probe(self.top)
                finally:
                    (self.tmp / "kept").rename(self.top / f)
                self.assertNotEqual(p.returncode, 0)
                self.assertIn(Path(f).stem, p.stderr.strip().splitlines()[-1])

    def test_without_a_reference_directory_it_says_so(self):
        """harness/ of the asset holds lists and no references: `verify` with none named must not read it as empty."""
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        env.pop("PYTHONPATH", None)
        p = subprocess.run([sys.executable, "-m", "runner", "verify", "--candidate", "examples/candidate-networkx", "--out",
                            str(self.tmp / "o3")], cwd=self.top, env=env, capture_output=True, text=True, timeout=300)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("harness", p.stderr + p.stdout)
        self.assertNotIn("verify passes", p.stdout)


class Compared(unittest.TestCase):
    """scripts/asset_alone.py, which the hosted job runs on whole networks with the archive itself."""

    def test_a_row_counted_otherwise_is_named(self):
        tree = {str(i): ("pass", "match", c) for i, c in enumerate(asset_alone.CLASSES)}
        self.assertEqual(asset_alone.problems(tree, dict(tree)), [])
        self.assertIn("1: ('pass', 'match', 'one_source') in the tree, ('pass', 'match', 'match') in the asset",
                      asset_alone.problems(tree, {**tree, "1": ("pass", "match", "match")}))
        self.assertIn("no row in the asset", asset_alone.problems(tree, {k: v for k, v in tree.items() if k != "0"})[0])
        self.assertEqual(len(asset_alone.problems({}, {})), len(asset_alone.CLASSES))        # a run that shows nothing


if __name__ == "__main__":
    unittest.main()
