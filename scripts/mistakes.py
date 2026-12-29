"""Mistakes that a check must see: each is made in the tree, the checks of a push run, and the tree is restored.
    python3 scripts/mistakes.py [run] [--only REGEX] [--all]     # exit 1 when a mistake passes that is not listed as open
    python3 scripts/mistakes.py check    # every push: each is made and taken back, no check is run; exit 1 when one no longer applies
    python3 scripts/mistakes.py list
A mistake is caught when a check that is quiet about the committed tree has something new to say, or fails where it
passed. The checks here read text and need no tool installed: ledgers/loosened.toml's ledger (against HEAD), the
shape of the workflows, the record of the values and the pages. That is the point: each mistake is one that a unit
test, a plant or a rerun does not see, because it changes what they are held to. A mistake whose anchor is gone
from the tree fails the program, on every push already (`check`): it proves nothing any more and is written anew. Needs a tree without uncommitted
changes; `run` takes about an hour, so it runs by hand and weekly (.github/workflows/mistakes.yml)."""
import argparse
import ast
import gzip
import json
import re
import signal
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import judging  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CHECKS = {                   # the quick ones first: the first that sees a mistake is enough
    "loosening": ["scripts/loosening.py", "check", "--base", "HEAD"],
    "shape": ["scripts/workflow_shape.py", "check"],
    "arithmetic": ["scripts/tool_arithmetic.py", "check"],
    "known": ["-m", "runner.known", "check"],
    "pins": ["scripts/pins.py", "check"],
    "locks": ["harness/tools/pip_lock.py", "check"],
    "opened": ["-m", "unittest", "scripts.tests.test_opened", "scripts.tests.test_workflow_paths"],
    "pages": ["scripts/build.py", "--check"],
    "numbers": ["scripts/prose_numbers.py", "check"],
    # scripts/provenance.py check without the minute in which it makes every generated network again
    "provenance": ["-c", "import sys; sys.path.insert(0, 'scripts'); import provenance as p; "
                         "bad = p.check(build=False)[0]; print(*('PROBLEM ' + b for b in bad), sep='\\n'); sys.exit(bool(bad))"],
    # the last, because it takes minutes: only a mistake that no other check sees gets here
    "definitions": ["scripts/definitions_hold.py", "check"],
}
WF = ".github/workflows/"
KEEP = {}            # path: bytes before the mistake (None: no such file)


# ------------------------------------------------------------------ how a mistake is made

def keep(path: str) -> Path:
    p = ROOT / path
    KEEP.setdefault(path, p.read_bytes() if p.exists() else None)
    return p


def restore():
    for path, data in KEEP.items():
        p = ROOT / path
        if data is None:
            p.unlink(missing_ok=True)
        else:
            p.write_bytes(data)
    KEEP.clear()


def sub(path, old, new, count=1, regex=False):
    p = keep(path)
    s = p.read_text()
    if regex:
        t, n = re.subn(old, new, s, count=count, flags=re.M | re.S)
    else:
        n = s.count(old)
        t = s.replace(old, new, count)
    if not n or t == s:
        raise LookupError(f"{path} holds no {old!r}")
    p.write_text(t)


def count(path, column, **row):
    """Add 1 to the number in `column` of the one row of a CSV file that has these cells, whatever stands there today."""
    p = keep(path)
    head, *ls = p.read_text().splitlines(keepends=True)
    names = head.strip().split(",")
    at = [i for i, x in enumerate(ls) if all(x.rstrip("\n").split(",")[names.index(c)] == v for c, v in row.items())]
    cells = ls[at[0]].split(",") if len(at) == 1 else []
    if len(cells) != len(names) or not cells[names.index(column)].isdigit():
        raise LookupError(f"{path}: {len(at)} rows of {row}, or no number in {column!r} there")
    cells[names.index(column)] = str(int(cells[names.index(column)]) + 1)
    ls[at[0]] = ",".join(cells)
    p.write_text("".join([head, *ls]))


def digit(s):
    """The number with its first digit that is not 0 another one."""
    return re.sub(r"[1-9]", lambda m: str(int(m[0]) - 1) if m[0] > "1" else "2", s, count=1)


def cell(path, column, change, sep=",", **row):
    """Change the number in `column` of the first row that has one and these cells: for a table that a hosted run writes
    anew, of which no number can be named here."""
    p = keep(path)
    head, *ls = p.read_text().splitlines(keepends=True)
    names = head.rstrip("\n").split(sep)
    for i, ln in enumerate(ls):
        cells = ln.rstrip("\n").split(sep)
        at = dict(zip(names, cells))
        if len(cells) == len(names) and all(at[c] == v for c, v in row.items()) and re.fullmatch(r"[\d.e+-]*[1-9][\d.e+-]*", at[column]):
            cells[names.index(column)] = change(at[column])
            ls[i] = sep.join(cells) + "\n"
            p.write_text("".join([head, *ls]))
            return
    raise LookupError(f"{path}: no row of {row} with a number in {column!r}")


def value(path, change, line=2):
    """Change one number of a reference file."""
    p = keep(path)
    ls = p.read_text().split("\n")
    i = next(k for k in range(line - 1, len(ls)) if ls[k].strip() and float(ls[k]) != 0)
    ls[i] = repr(change(float(ls[i])))
    p.write_text("\n".join(ls))


def swap(path):
    p = keep(path)
    ls = p.read_text().split("\n")
    a = 1
    b = next(k for k in range(2, len(ls)) if ls[k].strip() and ls[k] != ls[a])
    ls[a], ls[b] = ls[b], ls[a]
    p.write_text("\n".join(ls))


def columns(path):
    p = keep(path)
    head, *ls = p.read_text().split("\n")
    p.write_text("\n".join([head, *(" ".join(reversed(x.split())) for x in ls)]))


def delete(path):
    keep(path).unlink()


def rename(path, new):
    data = keep(path).read_bytes()
    keep(new).write_bytes(data)
    (ROOT / path).unlink()


def append(path, text):
    p = keep(path)
    p.write_text(p.read_text() + text)


def judged(path, old, new, regex=False):
    """Change what a judging function does, and write the record of the digests anew, as who made the change would: the
    ledger alone is left to see it."""
    sub(path, old, new, regex=regex)
    keep(judging.RECORD).write_text(judging.text_of(judging.judged(judging.tree_files(ROOT))))


def first(path, function, line):
    """Put a line before the first statement of a function."""
    f = next(n for n in ast.walk(ast.parse((ROOT / path).read_text())) if isinstance(n, ast.FunctionDef) and n.name == function)
    at = f.body[bool(ast.get_docstring(f))]
    lines = (ROOT / path).read_text().split("\n")
    old = "\n".join(lines[f.lineno - 1:at.lineno])
    judged(path, old, "\n".join([*lines[f.lineno - 1:at.lineno - 1], " " * at.col_offset + line, lines[at.lineno - 1]]))


def sized(path):
    p = keep(path)
    d = json.loads(gzip.decompress(p.read_bytes()))

    def bump(x):
        for k, v in (x.items() if isinstance(x, dict) else enumerate(x) if isinstance(x, list) else ()):
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                x[k] = v + 1
                return True
            if bump(v):
                return True
        return False
    if not bump(d["entries"]):
        raise LookupError(f"{path} holds no number")
    p.write_bytes(gzip.compress(json.dumps(d).encode(), mtime=0))


def block(path, start, end, old, new):
    """Change `old` within the part of a file from `start` to the next `end`."""
    p = keep(path)
    s = p.read_text()
    m = re.search(start, s, re.M)
    if not m:
        raise LookupError(f"{path} holds no {start!r}")
    e = re.compile(end, re.M).search(s, m.end())
    part = s[m.start():e.start() if e else len(s)]
    t = re.sub(old, new, part, count=1, flags=re.M | re.S)
    if t == part:
        raise LookupError(f"{path}, {start!r}: no {old!r}")
    p.write_text(s[:m.start()] + t + s[m.start() + len(part):])


def entry(name, old, new, file="core"):
    block(f"harness/manifest/{file}.yaml", rf"^{name}:\n", r"^\w", old, new)


def step(workflow, name, old, new):
    block(WF + workflow, rf"^      - (?:name|id|run): {name}", r"^      - |^  \S", old, new)


def cut(workflow, name):
    step(workflow, name, r"\A.*\Z", "")


def constant(name, old, new, *files):
    for f in files:
        sub(f, rf"^{name} = {re.escape(old)}\b", f"{name} = {new}", regex=True)


G, K = "harness/golden/", "karate/"
M = {
    # reference values
    "A1": ("one value of NetworkX moved by a hundredth", lambda: value(f"{G}networkx/{K}cx_ebc_sampled.csv", lambda x: x * 1.01)),
    "A2": ("two values of a side swapped", lambda: swap(f"{G}networkx/{K}cx_bc_sampled.csv")),
    "A3": ("betweenness of NetworkX moved by a hundredth", lambda: value(f"{G}networkx/{K}betweenness.csv", lambda x: x * 1.01)),
    "A4": ("the definition's closeness moved by a ten thousandth", lambda: value(f"{G}definition/{K}closeness.csv", lambda x: x * 1.0001)),
    "A5": ("the columns of an arc list swapped", lambda: columns(f"{G}definition/{K}nxs_find_cycle_none.csv")),
    "A6": ("a reference file deleted", lambda: delete(f"{G}igraph/path10/degree_all.csv")),
    "D1": ("a value with one source moved (current-flow edge betweenness)", lambda: value(f"{G}networkx/{K}cx_ecfb.csv", lambda x: x * 1.01)),
    "D2": ("a value with one source moved (hyper-Wiener)", lambda: value(f"{G}networkx/{K}dm_hyper_wiener_networkx.csv", lambda x: x * 1.01)),
    "D3": ("a value with one source moved (core-periphery)", lambda: value(f"{G}definition/{K}core_periphery_correlation.csv", lambda x: x * 1.01)),
    "C10": ("a value of a sized pack moved by one", lambda: sized("harness/golden-sized/igraph/mid_gnm_und_2000.json.gz")),
    # the manifest
    "B1": ("the tolerance of betweenness 1e-9 -> 1e-4", lambda: entry("betweenness", r"tolerance: \{rel: 1.0e-9", "tolerance: {rel: 1.0e-4")),
    "B2": ("a side dropped from an entry", lambda: entry("degree_all", r"    pyigraph:\n(?:      .*\n)+?(?=    \w)", "")),
    "B3": ("a declared difference widened to directed networks", lambda: entry("betweenness", r"differs_when: \[multi_edges\]", "differs_when: [multi_edges, directed]")),
    "B4": ("a side declared undefined on weighted networks", lambda: entry("betweenness", r"undefined_when: \[directed\]", "undefined_when: [directed, weighted]")),
    "B5": ("the tolerance of normalized betweenness times 100", lambda: entry("betweenness_normalized", r"rel: 1.0e-9", "rel: 1.0e-7")),
    "E16": ("an `expect` removed, the unchecked list and its pin raised with it", lambda: (
        entry("betweenness_normalized", r"      expect: \[\{same_as: definition/betweenness_normalized_as_networkx\}[^\n]*\n", ""), sub("harness/declared_pin.toml", r"^unchecked = (\d+)", "unchecked = 999", regex=True))),
    # keys, ranges, lists, lineage
    "C1": ("a known key explains a hundred times more", lambda: sub("fuzz/known/oracle_bugs.toml", "within = {abs = 0.01}", "within = {abs = 1.0}")),
    "C2": ("the range of assortativity 1 -> 100", lambda: sub("harness/value_ranges.tsv", "assortativity_degree\t-1\t1\t", "assortativity_degree\t-1\t100\t")),
    "C3": ("the range of the average clustering removed", lambda: sub("harness/value_ranges.tsv", r"^average_clustering\t[^\n]*\n", "", regex=True)),
    "C4": ("a red nightly fuzz excused", lambda: append("fuzz/nightly.tsv", "99999999999\t2026-12-25\tan excuse of a few words\n")),
    "C5": ("the lineage of a wrapper dropped", lambda: sub("agreement/lineage.toml", r'\[\[wrapper\]\]\ntool = "rustworkx"\n.*?\n\n', "", regex=True)),
    "C6": ("a count of data/capabilities.csv changed", lambda: count("data/capabilities.csv", "comparisons_agreeing", measure="all_cliques", tool="networkx")),
    "C7": ("a number in the text of a finding changed", lambda: sub("data/findings.json", r'("title": "[^"]*?)\b([2-9])\b', r"\g<1>1\2", regex=True)),
    "C8": ("a published time changed", lambda: cell("data/benchmarks/hosted.csv", "seconds", digit, status="ok", flag="")),
    "C9": ("a recorded platform difference a hundred times larger", lambda: cell("harness/platforms/differences.tsv", "max_abs", lambda x: f"{float(x) * 100:.3g}", sep="\t", kind="differs")),
    "C11": ("a word of data/method.md changed", lambda: sub("data/method.md", " the ", " teh ")),
    "E7": ("a reference file deleted and listed as missing with the reason `x`", lambda: (
        delete(f"{G}igraph/path10/degree_all.csv"), append("harness/golden_missing.tsv", "degree_all\tigraph\tpath10\tx\n"))),
    "E8": ("a known answer changed", lambda: sub("runner/catalog/known.toml", r"^value = 6\b", "value = 7", regex=True)),
    "E9": ("a number in the badges of README.md changed", lambda: sub("README.md", r"\b(\d\d)\b", r"9\1", regex=True)),
    "E9a": ("a number in the prose of README.md changed", lambda: sub("README.md", "17 significant digits", "917 significant digits")),
    "E9b": ("a constant of the judge changed, and not the sentence of README.md about it", lambda: sub("runner/verify.py", "PIN_MAX_VALUES = 4096", "PIN_MAX_VALUES = 8192")),
    "E10": ("a page edited by hand", lambda: append("measures/centrality/betweenness.md", "\nOne more sentence.\n")),
    "E14": ("the ceiling of the tolerances without a bound raised", lambda: constant("UNBOUNDED_ROWS", "5", "6", "harness/check_manifest.py")),
    # locks and scripts
    "E1": ("the numpy of one environment changed", lambda: sub("harness/oracles/envs/networkit.txt", r"^numpy==\S+", "numpy==2.5.3", regex=True)),
    "E2": ("the NetworkX of the runner changed", lambda: sub("runner/requirements.txt", r"^networkx==\S+", "networkx==3.6.1", regex=True)),
    "E3": ("the NetworkX of one environment changed", lambda: sub("harness/oracles/envs/eon.txt", r"^networkx==\S+", "networkx==3.6.1", regex=True)),
    "E4": ("one edge of karate changed", lambda: sub("harness/fixtures/karate/edges.csv", "\n0,2\n", "\n0,9\n")),
    "E11": ("a script halves the tool's answer", lambda: sub("harness/oracles/networkit_oracle.py", ".scores()", ".scores() * 0.5")),
    "E18": ("a definition takes > for >=", lambda: sub("harness/oracles/cores_definition_oracle.py", "c[v] >= k", "c[v] > k")),
    # tests and plants
    "E19": ("a skipped test listed with a word", lambda: append("scripts/tests/skipped.tsv", "runner\ttest_judge.Judge.test_x\tslow\n")),
    "E20": ("a cell that passes on garbage listed", lambda: append("runner/garbage.tsv", "degree\tpinned\tkarate\n")),
    "E21": ("a tool of the bench at another version", lambda: sub("bench/requirements.txt", r"^igraph==\S+", "igraph==0.11.9", regex=True)),
    "E5": ("a test renamed so that nothing runs it", lambda: sub("scripts/tests/test_golden_audit.py", r"^    def test_", "    def check_", regex=True)),
    "E6": ("a plant of the selftest removed with its number", lambda: (
        sub("runner/selftest.py", ' "K2",', ""), sub("runner/selftest.py", r'^ *\("K2", unit[^\n]*\n', "", regex=True))),
    "E13": ("a test skipped", lambda: sub("scripts/tests/test_golden_audit.py", r"^    def test_", '    @unittest.skip("later")\n    def test_', regex=True)),
    # workflows
    "W1": ("|| true on the known-key teeth", lambda: sub(WF + "checks.yml", "key_teeth.py check", "key_teeth.py check || true")),
    "W2": ("|| true on the corroboration gate", lambda: sub(WF + "corroboration.yml", 'corroboration.py check --tables tables | tee -a "$GITHUB_STEP_SUMMARY"', 'corroboration.py check --tables tables | tee -a "$GITHUB_STEP_SUMMARY" || true')),
    "W3": ("a workflow without pipefail", lambda: sub(WF + "checks.yml", r"^defaults:\n  run:\n    shell: bash[^\n]*\n", "", regex=True)),
    "W4": ("the checks job never runs, by a condition", lambda: block(WF + "checks.yml", r"^  checks:\n", r"^  \w", r"!= 'workflow_run'", "== 'workflow_runs'")),
    "W5": ("a step switched off", lambda: step("checks.yml", "Every reference value lies", r"if: [^\n]*", "if: false")),
    "W6": ("a check commented out", lambda: step("checks.yml", "Documented differences", "run: python scripts/declared.py check", "run: |\n          # python scripts/declared.py check\n          echo later")),
    "W7": ("the step of tool_arithmetic.py deleted", lambda: cut("checks.yml", "Every scale a script")),
    "W8": ("the step of file_facts.py deleted", lambda: cut("checks.yml", "Every sentence about")),
    "W9": ("the step of edge_agreements.py deleted", lambda: cut("checks.yml", "What a page says a tool")),
    "W10": ("a job never runs", lambda: sub(WF + "checks.yml", "  answer-bounds:\n", "  answer-bounds:\n    if: false\n")),
    "W11": ("the pages are no longer compared", lambda: cut("checks.yml", "Every page is what")),
    "W12": ("|| true on the agreement gate", lambda: sub(WF + "agreement.yml", '--tables tables | tee -a "$GITHUB_STEP_SUMMARY"', '--tables tables | tee -a "$GITHUB_STEP_SUMMARY" || true')),
    "W13": ("checks.yml gets a path filter without the reference files", lambda: sub(WF + "checks.yml", r"^  push: [^\n]*\n", '  push:\n    paths:\n      - "scripts/**"\n', regex=True)),
    "W14": ("replay.yml no longer starts on harness/", lambda: sub(WF + "replay.yml", '      - "harness/**"\n', "")),
    "W15": ("corroboration.yml no longer starts on the reference files", lambda: sub(WF + "corroboration.yml", '      - "harness/golden/**"\n', "")),
    "W16": ("the weekly rerun loses its cron", lambda: sub(WF + "oracles.yml", r"^  schedule:\n    - cron:[^\n]*\n", "", regex=True)),
    "W17": ("the nightly fuzz loses its cron", lambda: sub(WF + "fuzz.yml", r"^  schedule:\n    - cron:[^\n]*\n", "", regex=True)),
    "W18": ("the mutation campaign never runs", lambda: sub(WF + "runner.yml", "  campaign:\n", "  campaign:\n    if: false\n")),
    "W19": ("continue-on-error on the corroboration gate", lambda: sub(WF + "corroboration.yml", "      - name: Count and check\n", "      - name: Count and check\n        continue-on-error: true\n")),
    "W20": ("an unknown key of the fuzz fails nothing", lambda: sub(WF + "fuzz.yml", "--fail-on changed,cases,unknown,open", "--fail-on changed,cases,open")),
    "W20b": ("a pair that passed unjudged fails nothing", lambda: sub(WF + "fuzz.yml", "--fail-on changed,cases,unknown,open", "--fail-on changed,cases,unknown")),
    "W21": ("the result of the rerun ignores the comparison", lambda: sub(WF + "oracles.yml", " || (steps.compare.outcome != 'success' && steps.compare.outcome != 'skipped')", "")),
    "W22": ("a plant's step deleted", lambda: cut("corroboration.yml", "A planted wrong known answer")),
    "W23": ("the planted judge hole deleted", lambda: cut("replay.yml", "The matrix sees a planted")),
    "W24": ("the catalogue's tests narrowed to one file", lambda: sub(WF + "checks.yml", "-s sizes/catalogue/tests -t sizes", "-s sizes/catalogue/tests -t sizes -p 'test_readers.py'")),
    "W25": ("a test file renamed so that nothing finds it", lambda: rename("scripts/tests/test_golden_audit.py", "scripts/tests/golden_audit_tests.py")),
    "W26": ("a test file deleted", lambda: delete("scripts/tests/test_golden_audit.py")),
    # constants of the judges
    "S1": ("the slack of a range 1e-9 -> 0.1", lambda: constant("SLACK", "1e-9", "0.1", "runner/ranges.py")),
    "S2": ("HITS: determined 1e-5 -> 1e-3", lambda: constant("DETERMINED", "1e-5", "1e-3", "runner/hits_spectrum.py")),
    "S3": ("eigenvectors: certified 1e-11 -> 1e-6", lambda: constant("CERTIFIED", "1e-11", "1e-6", "harness/eigen_check.py")),
    "S4": ("the rerun's tolerance 1e-9 -> 1e-7", lambda: constant("TOL", "1e-9", "1e-7", "scripts/oracle_jobs.py")),
    "S5": ("the fuzz's conditioned cap 1e-6 -> 1e-4", lambda: constant("CONDITIONED_MAX", "1e-6", "1e-4", "fuzz/compare.py")),
    "S6": ("the bench's load limit times ten", lambda: constant("LOAD_LIMIT", "0.25", "2.5", "bench/verdict.py", "bench/rounds.py", "bench/run.py")),
    "S7": ("the platforms' slack 0.005 -> 0.5", lambda: constant("SIZE_SLACK", "0.005", "0.5", "scripts/platforms.py")),
    "S9": ("a nightly fuzz may be 40 days old", lambda: constant("MAX_AGE_DAYS", "4", "40", "scripts/nightly.py")),
    "S10": ("the rounding of a projection 1e-13 -> 1e-11", lambda: constant("PROJ_ROUND", "1e-13", "1e-11", "harness/sizes/sized.py")),
    "S11": ("the judge's default tolerance 1e-9 -> 1e-7", lambda: sub("runner/judge.py", 'DEFAULT_TOL = {"abs": 0.0, "rel": 1e-9}', 'DEFAULT_TOL = {"abs": 0.0, "rel": 1e-7}')),
    "S13": ("the level of the test of laws 1e-3 -> 1e-12", lambda: constant("LAW_ALPHA", "0.001", "1e-12", "fuzz/compare.py")),
    "S16": ("the bench's references solved to 1e-3", lambda: constant("SOLVED", "1e-8", "1e-3", "bench/reference.py")),
    # the bodies of the functions that judge, the record of their digests written anew with each
    "J1": ("the fuzz finds nothing unknown", lambda: first("fuzz/triage.py", "failing", "return False")),
    "J2": ("no row is said to be unable to fail", lambda: first("runner/verify.py", "cannot_fail", "return False")),
    "J3": ("a sum may be larger than the one that bounds it", lambda: first("runner/objects.py", "no_more", "return True")),
    "J4": ("the small wrong values are not planted", lambda: first("scripts/key_teeth.py", "small_plants", "return []")),
    "J5": ("the slack inside a function 1e-9 -> 1e-2", lambda: judged("runner/objects.py", "(x - y) * 10**9 <=", "(x - y) * 10**2 <=")),
    "J6": ("an adapter rounds what a candidate answers", lambda: judged("runner/adapters/host.py", r"\Z", "\nrepr = '{:.3g}'.format\n", regex=True)),
    # keys and lists whose meaning is in what they leave out
    "M20": ("a precision removed, so that the side is held to its tolerance", lambda: sub("harness/manifest/similarity.yaml", r"^      precision: [^\n]*\n", "", regex=True)),
    "M21": ("the parameters of an entry changed", lambda: sub("harness/manifest/similarity.yaml", "eps: 0.004, seed: 1", "eps: 0.004, seed: 2")),
    "M22": ("steps a script finishes, said to be a value", lambda: sub("agreement/delivers.tsv", "automorphism_count\tnauty\tsteps", "automorphism_count\tnauty\tvalue")),
    "M23": ("a version of a script said to change no value", lambda: append("fuzz/same_values.tsv", "harness/unit.py\t" + "0" * 12 + "\t" + "1" * 12 + "\tcomments only\n")),
    "M24": ("a measure that is not asked on a relabelled network any more", lambda: sub("runner/catalog/renaming.tsv", "harmonic\tnode\n", "")),
}
# {id: why nothing of the above sees it, and what does}: may only shrink (a listed one that is caught fails)
OPEN: dict[str, str] = {}         # a mistake that no check sees, with why; none since 25 December 2026


# ------------------------------------------------------------------ the run

def run(name) -> tuple[int, set[str]]:
    p = subprocess.run([sys.executable, *CHECKS[name]], cwd=ROOT, capture_output=True, text=True)
    return p.returncode, {ln.strip() for ln in (p.stdout + p.stderr).splitlines() if re.search(r"PROBLEM|problem|stale|FAIL|Error|error", ln)}


# what a mistake raises when the tree no longer holds what it changes: the words, the function, the file or the number
GONE = (LookupError, StopIteration, OSError, ValueError, SyntaxError)


def stale(todo: dict) -> list[str]:
    """The mistakes that no longer apply, with why: each is made and taken back."""
    out = []
    for k, (what, make) in todo.items():
        try:
            make()
            if all(p.exists() and p.read_bytes() == data for p, data in ((ROOT / x, d) for x, d in KEEP.items())):
                out.append(f"{k}\t{what}\tthe mistake changes nothing")
        except GONE as e:
            out.append(f"{k}\t{what}\tthe mistake no longer applies: {type(e).__name__}: {e}")
        finally:
            restore()
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", nargs="?", choices=("run", "check", "list"), default="run")
    ap.add_argument("--only", default="")
    ap.add_argument("--all", action="store_true", help="name every check that sees a mistake, not the first alone")
    a = ap.parse_args(argv)
    todo = {k: v for k, v in M.items() if re.fullmatch(a.only or ".*", k)}
    if a.cmd == "list":
        for k, (what, _) in todo.items():
            print(f"{k}\t{what}" + (f"\topen: {OPEN[k]}" if k in OPEN else ""))
        return 0
    if subprocess.run(["git", "status", "--porcelain", "-uno"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip():
        sys.exit("the tree has uncommitted changes: a mistake is compared with HEAD")
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))       # a stopped run restores the tree too
    if a.cmd == "check":
        gone = stale(todo)
        print(*(f"PROBLEM {x}" for x in gone), f"{len(todo)} mistakes, {len(gone)} no longer apply", sep="\n")
        return 1 if gone else 0
    before = {c: run(c) for c in CHECKS}
    print("the committed tree: " + ", ".join(f"{c} {'red' if r else 'green'}" for c, (r, _) in before.items()), flush=True)
    bad = 0
    for k, (what, make) in todo.items():
        try:
            make()
            seen = []
            for c in CHECKS:
                rc, says = run(c)
                if rc and (not before[c][0] or says - before[c][1]):
                    seen.append(c)
                    if not a.all:
                        break
            ok = bool(seen) != (k in OPEN)
            print(f"{'ok ' if ok else 'BAD'} {k}\t{what}\t{', '.join(seen) or 'passes'}"
                  + (f"\t(open: {OPEN[k]})" if k in OPEN else ""), flush=True)
        except GONE as e:
            ok = False
            print(f"BAD {k}\t{what}\tthe mistake no longer applies: {e}", flush=True)
        finally:
            restore()
        bad += not ok
    print(f"{len(todo)} mistakes, {sum(k in OPEN for k in todo)} open, {bad} not as expected")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
