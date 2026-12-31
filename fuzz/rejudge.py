#!/usr/bin/env python3
"""The values of one fuzz run judged by the rules of another commit, without making the values anew.

    python3 fuzz/rejudge.py fuzzpack-DATE-SEED.tar.zst [--values-commit SHA] [--out FILE] [--summary FILE]

The pack (scripts/fuzzpack.py) holds the values and names the commit that made them. The known keys, the
cases, the manifest and the triage are those of the tree this file is in. A value is only judged when this
tree would make it the same way: an entry is refused, whole and with its reason, when for any tool of it

- a script that writes it differs between the two commits: its own source, a helper it imports or sources,
  the lock its tools are installed from (harness/run_oracles.py inputs_of names the files; comments and
  docstrings of Python source do not count), or the script is not in one of the two trees;
- its call differs: `params`, `applies_to`, `requires_weights` or `compare` of the entry;
- the entry, or the tool in it, is not in the manifest the values were made by, or a declaration that kept the
  tool from being asked (undefined_on, undefined_when, only_on, size_limit) has changed;

- it is judged by means of a refused entry: a known key or an `expect` of it names one as `same_as`, or the one is
  the other half of its HITS vectors;

and a case graph whose edges are not those of the case in this tree is left out. fuzz/same_values.tsv
names pairs of versions of one file between which no value can change (a change of the message of an error): a file
that moved from the one to the other is taken as the same.

The result says first which commit made the values and which judges them. Exit status: 0 everything was judged and
nothing is wrong; 1 a finding, as fuzz/triage.py --fail-on changed,cases,unknown,open; 3 no finding, and something was
refused: not a green run of the judging commit.
"""
from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import json
import re
import subprocess
import sys
import tarfile
import tempfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT / "scripts"), str(HERE), str(ROOT / "harness")]

SAME_VALUES = HERE / "same_values.tsv"
RULE = ("harness/run_oracles.py", "harness/manifest_reads.py")
ASKED = ("undefined_on", "undefined_when", "only_on", "size_limit")
CALL = ("params", "applies_to", "requires_weights", "compare")
AREA_RE = re.compile(r"^AREA\s*=\s*(.+)$", re.M)


def git(*args: str) -> bytes:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, check=True).stdout


def blob(data: bytes) -> str:
    """The name git gives a file of these bytes (`git hash-object`)."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


# ------------------------------------------------------- the two trees

def export(commit: str, dest: Path) -> Path:
    """The code of the oracle scripts at the commit (no fixtures, no values), with this tree's RULE, which says for
    both by one rule what a script reads."""
    names = git("ls-tree", "--name-only", commit, "harness/", "runner/").decode().split()
    want = [n for n in names if n.endswith((".py", ".R", ".tsv", ".toml"))
            or n in ("harness/oracles", "harness/tools", "harness/derived", "harness/manifest")]
    data = dest / "tree.tar"
    data.write_bytes(git("archive", "--format=tar", commit, *want))
    with tarfile.open(data) as t:
        t.extractall(dest, filter="data")
    data.unlink()
    (dest / "kernel.txt").write_text(kernel_of((dest / RULE[0]).read_text()))
    for f in RULE:
        (dest / f).write_bytes((ROOT / f).read_bytes())
    return dest


def kernel_of(source: str) -> str:
    """The literal of KERNEL, the settings every script is run with."""
    for node in ast.parse(source).body:
        names = [node.target] if isinstance(node, ast.AnnAssign) else getattr(node, "targets", [])
        if any(getattr(n, "id", None) == "KERNEL" for n in names):
            return ast.unparse(node.value)
    return ""


READS = """
import json, sys
from pathlib import Path
root = Path(sys.argv[1])
sys.path.insert(0, str(root / "harness"))
import run_oracles as ro
sys.path.insert(0, sys.argv[2])
from rejudge import needed, version
seen, plain = None, ro.source_bytes
def source_bytes(path):
    if not Path(path).is_file():        # a lock the tree does not have yet
        return b""
    data = plain(path)
    seen[Path(path).relative_to(root).as_posix()] = data
    return data
ro.source_bytes = source_bytes
out = {}
for script in sorted((root / "harness" / "oracles").glob("*")):
    if script.suffix in (".py", ".R") and script.name in set(sys.argv[3:]):
        seen = {}
        ro.inputs_of(script, None)
        out[script.name] = {p: version(p, seen[p]) for p in needed(seen)}
print(json.dumps(out))
"""


def version(path: str, data: bytes) -> list[str]:
    """[the file's blob, what of it can reach a value]: for Python source the code without its comments, docstrings
    and layout, for anything else the bytes."""
    name = blob(data)
    if not path.endswith(".py"):
        return [name, name]
    tree = ast.parse(data)
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if isinstance(body, list) and body and isinstance(body[0], ast.Expr) \
                and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str) \
                and isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            body[0].value.value = ""
    return [name, hashlib.sha256(ast.dump(tree).encode()).hexdigest()]


DERIVED = re.compile(r"^\s*from\s+derived(?:\.(\w+)\s+import|\s+import\s+(\w+))|^\s*from\s+\.\s+import\s+(\w+)", re.M)
BATCH = ("harness/oracles/system_run.py", "harness/tools/conda_lock.py")


def needed(files: dict[str, bytes]) -> list[str]:
    """Of the files run_oracles.inputs_of reads for a script, those that can reach a value on a generated graph:
    without the manifests (compared entry by entry, refusals), without the modules of harness/derived/ it does not
    import, and without the runner of native tools (BATCH) where only unit.py names it, for units with a batch."""
    out = {p for p in files if not p.startswith(("harness/manifest/", "harness/derived/", "harness/fixtures/"))}
    if not any(b"system_run" in files[p] for p in out if p.endswith(".py") and p not in (*BATCH, "harness/unit.py")):
        out -= set(BATCH)
    todo = [p for p in out if p.endswith(".py")]
    while todo:
        for m in DERIVED.findall(files[todo.pop()].decode()):
            for name in m:
                p = f"harness/derived/{name}.py"
                if name and p in files and p not in out:
                    out |= {p}
                    todo.append(p)
    return sorted(out)


def reads(tree: Path, scripts: list[str]) -> dict[str, dict[str, list[str]]]:
    """{script: {file it depends on: its version}} in an exported tree; a script that is not there has no key."""
    r = subprocess.run([sys.executable, "-c", READS, str(tree), str(HERE), *scripts], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"what the scripts of {tree} read cannot be told: {r.stderr[-1500:]}")
    out = json.loads(r.stdout)
    for files in out.values():
        files["KERNEL"] = [(tree / "kernel.txt").read_text()] * 2
    return out


def same_values(path: Path = SAME_VALUES) -> set[tuple[str, str, str]]:
    with path.open() as f:
        rows = list(csv.DictReader((x for x in f if not x.startswith("#")), delimiter="\t"))
    bad = [r for r in rows if not all((r.get(k) or "").strip() for k in ("path", "before", "after", "reason"))]
    if bad:
        raise SystemExit(f"{path.name}: a line without a path, two blobs or a reason: {bad[0]}")
    return {(r["path"], r["before"], r["after"]) for r in rows}


def changed(before: dict, after: dict, same: set) -> dict[str, list[str]]:
    """{script: what of it changed}, for the scripts that are not the same in the two trees."""
    out = {}
    for s in sorted(set(before) | set(after)):
        if s not in before or s not in after:
            out[s] = ["the script is not in " + ("the tree of the values" if s not in before else "this tree")]
            continue
        a, b, none = before[s], after[s], ["-", "-"]
        diff = [p for p in sorted(set(a) | set(b)) if a.get(p, none)[1] != b.get(p, none)[1]
                and (p, a.get(p, none)[0], b.get(p, none)[0]) not in same]
        if diff:
            out[s] = diff
    return out


# ------------------------------------------------------- the entries

def literals(source: str) -> set[str]:
    return {n.value for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Constant) and isinstance(n.value, str)}


def writers(tree: Path, scripts: list[str], areas: list[str], oracles_of) -> list[tuple]:
    """[(script, its tools or None for any, its area or None for every one, the strings of its source or None)], as
    the text of the scripts says. A script that reads every manifest file (AREA = None) under the name of an area
    writes that area's entries and those of another whose `fn` its source names; one that is named for no area
    is held to write everything of its tool: refusing too much is safe."""
    import run_oracles
    out = []
    for s in scripts:
        p = tree / "harness" / "oracles" / s
        if not p.is_file():
            continue
        tools, named = oracles_of(p), None
        if p.suffix == ".R":
            area = run_oracles.area_of(p, areas)
        else:
            m = AREA_RE.search(p.read_text())
            try:
                area = ast.literal_eval(m.group(1).split("#")[0].strip()) if m else None
            except (ValueError, SyntaxError):
                area = None
            area = area if isinstance(area, str) else None
            if area is None and (own := run_oracles.area_of(p, areas)):
                area, named = own, literals(p.read_text())
        out.append((s, set(tools) if tools else None, area, named))
    return out


def writes(w: tuple, tool: str, area: str | None, spec: dict) -> bool:
    """Whether a script of `writers` can write the tool's values of the entry."""
    _s, tools, own, named = w
    return (tools is None or tool in tools) and (
        own is None or own == area or (named is not None and (spec.get("params") or {}).get("fn") in named))


def refusals(old: dict, new: dict, areas: dict, wrote: list, moved: dict) -> dict[str, str]:
    """{entry: why it is not judged}. `old`, `new`: the manifests of the values and of this tree; `areas`: {entry:
    the manifest file it is in}; `wrote`: writers of both trees; `moved`: changed()."""
    suspects = [w for w in wrote if w[0] in moved]
    out = {}
    for e, spec in new.items():
        if not spec.get("oracles"):
            continue
        was = old.get(e)
        if was is None:
            out[e] = "not in the manifest the values were made by"
            continue
        call = [k for k in CALL if was.get(k) != spec.get(k)]
        if call:
            out[e] = "its " + ", ".join(call) + " changed"
            continue
        for tool, block in spec["oracles"].items():
            if tool not in was["oracles"]:
                out[e] = f"{tool} was not asked for it"
                break
            a, b = was["oracles"][tool] or {}, block or {}
            keys = [k for k in ASKED if a.get(k) != b.get(k)]
            if keys:
                out[e] = f"{tool}: {', '.join(keys)} changed"
                break
            hit = [w[0] for w in suspects if writes(w, tool, areas.get(e), spec)]
            if hit:
                s = sorted(hit)[0]
                out[e] = f"{tool}: {s} changed ({', '.join(moved[s][:3])}{', ...' if len(moved[s]) > 3 else ''})"
                break
    return out


def named_entries(x) -> set[str]:
    """The entries that `same_as` names anywhere in a manifest entry or a known key ("oracle/entry")."""
    if isinstance(x, dict):
        own = {x["same_as"].split("/")[-1]} if isinstance(x.get("same_as"), str) else set()
        return own.union(*map(named_entries, x.values()))
    return set().union(*map(named_entries, x)) if isinstance(x, (list, tuple)) else set()


def with_dependents(refused: dict[str, str], manifest: dict, known: dict) -> dict[str, str]:
    """The refused entries and those judged by means of one of them, to the end."""
    from runner import not_unique
    needs = {e: named_entries(spec) for e, spec in manifest.items() if spec.get("oracles")}
    for (e, _tool), recs in known.items():
        if e in needs:
            needs[e] |= named_entries(recs)
    for e in needs:
        needs[e] |= {not_unique.partner(manifest, e)} - {None}
    out = dict(refused)
    while more := {e: min(n & set(out)) for e, n in needs.items() if e not in out and n & set(out)}:
        out.update({e: f"it is judged by means of {by}, which is refused" for e, by in more.items()})
    return out


# ------------------------------------------------------- the pack

def unpack(pack: Path, dest: Path, refuse) -> tuple[dict, int]:
    """(PACK.json, files left unread) of the pack, unpacked under dest: every file held to FILES.sha256, and the
    values of a refused entry not written. `refuse(dest, meta)` gives the refused entries; it is called once,
    before the first value (the members of a pack are sorted, and `values/` comes last)."""
    import zstandard
    listed: dict = {}
    seen, meta, no, left = set(), None, None, 0
    with pack.open("rb") as f, zstandard.ZstdDecompressor().stream_reader(f) as z, \
            tarfile.open(fileobj=z, mode="r|") as t:
        for m in t:
            if not m.isfile():
                continue
            if m.name.startswith("/") or ".." in m.name.split("/"):
                raise SystemExit(f"{pack.name}: unexpected member {m.name!r}")
            data = t.extractfile(m).read()
            if m.name == "FILES.sha256":
                listed = {p: d for d, p in (x.split("  ", 1) for x in data.decode().splitlines())}
                continue
            if listed.get(m.name) != hashlib.sha256(data).hexdigest():
                raise SystemExit(f"{pack.name}: {m.name} is not what FILES.sha256 lists")
            seen.add(m.name)
            if m.name == "PACK.json":
                meta = json.loads(data)
            if m.name.startswith("values/") and not m.name.endswith("/VERSION"):
                if no is None:
                    no = refuse(dest, meta)
                if m.name.rsplit("/", 1)[1].removesuffix(".csv") in no:
                    left += 1
                    continue
            p = dest / m.name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
    if meta is None or seen != set(listed):
        raise SystemExit(f"{pack.name}: files listed in FILES.sha256 are missing")
    if no is None:
        refuse(dest, meta)
    return meta, left


def edge_rows(p: Path) -> list[list]:
    """The header and the edges of a file in their order, each weight as the number it is: a run writes 4.0 where a case has 4."""
    head, *rows = [line.split(",") for line in p.read_text().split()]
    return [head, *([r[0], r[1], *map(float, r[2:])] for r in rows)]


def drop_cases(root: Path, cases: Path) -> list[str]:
    """Removes the case graphs whose edges or case this tree does not have; returns their names."""
    import shutil
    out = []
    for g in sorted((root / "graphs").glob("case-*")):
        mine = cases / g.name.removeprefix("case-") / "edges.csv"
        if not mine.is_file() or edge_rows(mine) != edge_rows(g / "edges.csv"):
            out.append(g.name)
            shutil.rmtree(g)
    return out


def judge(pack: Path, tree: str, values_commit: str | None = None, cases: Path | None = None) -> dict:
    """The triage of the pack by this tree (commit `tree`), with `refused`, `made_by` and `judged_by`."""
    import triage
    from run_oracles import declared_oracles
    mdir = ROOT / "harness" / "manifest"
    new, areas, found = triage.load_manifest(mdir), triage.areas_of(mdir), {}

    def refuse(dest: Path, meta: dict) -> dict:
        made = meta["harness_commit"]
        if values_commit and made != values_commit:
            raise SystemExit(f"{pack.name}: made by {made}, and the run asked for is of {values_commit}")
        scripts = sorted(json.loads((dest / "scripts.json").read_text()))
        with tempfile.TemporaryDirectory() as tmp:
            trees = []
            for name, commit in (("values", made), ("judge", tree)):
                (Path(tmp) / name).mkdir()
                trees.append(export(commit, Path(tmp) / name).resolve())
            found["moved"] = changed(*(reads(t, scripts) for t in trees), same_values())
            found["scripts"] = scripts
            names = sorted(set(areas.values()))
            wrote = [w for t in trees for w in writers(t, scripts, names, declared_oracles)]
        found["refused"] = with_dependents(
            refusals(triage.load_manifest(dest / "manifest"), new, areas, wrote, found["moved"]), new,
            triage.load_known(triage.KNOWN))
        return found["refused"]

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        meta, left = unpack(pack, root, refuse)
        gone = drop_cases(root, cases or triage.CASES)
        refused, moved = found["refused"], found["moved"]
        ran, large = triage.run_info(root)
        kept = {e: s for e, s in new.items() if e not in refused}
        # a script that changed may no longer stop: its stops are not findings about this tree
        ran = {s: r for s, r in ran.items() if s not in moved}
        res = triage.triage(root, kept, triage.load_known(triage.KNOWN), triage.load_silences(triage.KNOWN), ran, large,
                            areas, triage.default_jobs(), may_open=triage.load_open())
    held = [c for c in res["cases"] if c["entry"] in refused]
    res["cases"] = [c for c in res["cases"] if c["entry"] not in refused]
    res.update(made_by=meta["harness_commit"], judged_by=tree, pack=meta["name"], refused=refused,
               scripts_changed=moved, scripts_run=len(found["scripts"]), values_unread=left, graphs_left_out=gone,
               cases_refused=sorted({c["case"] for c in held}), entries_judged=sum(1 for s in kept.values() if s.get("oracles")))
    return res


def told(res: dict) -> str:
    """What was judged by what, before the triage's own summary."""
    lines = [f"values made by {res['made_by']} (pack {res['pack']})", f"judged by      {res['judged_by']}",
             f"entries judged {res['entries_judged']}, refused {len(res['refused'])}; scripts changed "
             f"{len(res['scripts_changed'])} of {res['scripts_run']}; {res['values_unread']} value files not read; case graphs "
             f"left out {len(res['graphs_left_out'])}, case graphs with a refused entry {len(res['cases_refused'])}"]
    why = Counter(re.sub(r"by means of \S+, which", "by means of an entry that", re.sub(
        r"^[\w.-]+: (\S+ changed)", r"\1", w)) for w in res["refused"].values())
    lines += [f"REFUSED {n} entries: {w}" for w, n in why.most_common()]
    lines += [f"LEFT OUT {g}: its edges are not those of the case in this tree" for g in res["graphs_left_out"]]
    return "\n".join(lines)


def outcome(res: dict) -> int:
    import triage
    if triage.failing(res, {"changed", "cases", "unknown", "open"}):
        return 1
    return 3 if res["refused"] or res["graphs_left_out"] or res["scripts_changed"] else 0


def main(argv=None) -> int:
    import triage
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("pack")
    ap.add_argument("--values-commit", help="the commit the pack must name")
    ap.add_argument("--out", help="the whole result (JSON)")
    ap.add_argument("--summary", help="append the summary to this file (markdown)")
    a = ap.parse_args(argv)
    if git("status", "--porcelain", "--untracked-files=no").strip():
        raise SystemExit("the tree has uncommitted changes: its commit does not say what judged the values")
    res = judge(Path(a.pack), git("rev-parse", "HEAD").decode().strip(), a.values_commit)
    text = told(res) + "\n" + triage.summary(res)
    rc = outcome(res)
    text += {0: "\nCLEAN: every entry was judged", 1: "\nFINDINGS among the entries judged",
             3: "\nNO FINDING among the entries judged; what is refused above was not judged"}[rc]
    print(text)
    if a.out:
        Path(a.out).write_text(json.dumps(res, indent=1, sort_keys=True) + "\n")
    if a.summary:
        with open(a.summary, "a") as f:
            f.write("```\n" + text + "\n```\n")
    return rc


if __name__ == "__main__":
    sys.exit(main())
