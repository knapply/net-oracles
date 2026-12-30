#!/usr/bin/env python3
"""Reference packs: the reference outputs of one commit's harness/, and from
2026.12.2 on the runner that judges against them, as versioned, reproducible
release assets.

    python3 scripts/refpack.py build TAG [--commit SHA] [--out DIR]
    python3 scripts/refpack.py verify DIR/refpack-TAG.tar.zst [--commit SHA]
    python3 scripts/refpack.py source TAG       # the commit a tag's pack is built from
    python3 scripts/refpack.py sized TAG --tier mid [--commit SHA] [--out DIR] [--sources DIR]

A pack is cut from the tree of harness/ at one commit, read from git objects
(never from the working tree), so a build depends on the commit alone:

    refpack-TAG.tar.zst   the references
        PACK.json         schema, version, harness commit, tree digest, tool
                          versions, counts
        FILES.sha256      sha256 of every other file of the archive
        fixtures/ fixtures-extra/ manifest/ golden/ golden-sized/ provenance/
                          byte for byte the files of harness/ at the commit,
                          at the same relative paths
        statements/       from 2026.12.6 on: what each entry computes and returns, in
                          words (and `input`, the rule by which the network it is asked
                          of is made). An author who is judged against the pack reads
                          the entries there and needs no other file of harness/
        rows.tsv          one line per (fixture, entry, oracle) of the small
                          corpus: comparison mode, tolerance, class, golden
                          file and its sha256
        expect.toml       per fixture: number of rows and a digest of their ids
    harness-TAG.tar.zst   every other file of harness/ at the commit (oracle
                          scripts, derived inputs, environment tools), with its
                          own HARNESS.json and FILES.sha256
    runner-TAG.tar.zst    from 2026.12.2 on: runner/ (judge, planner, executor,
                          selftest, adapters, catalog, tests) and
                          examples/candidate-networkx/ at the same commit, at
                          their repository paths (no __pycache__), and the
                          files of the commit's runner/asset_files.txt: what
                          the runner reads outside runner/ (a commit without
                          that list has none), with
                          RUNNER.json and FILES.sha256; extracted, it runs
                          `python3 -m runner selftest` and the example.
                          PACK.json names it (runner_asset) and records its
                          sha256 (runner_sha256). Packs before 2026.12.2 have
                          no runner asset and their bytes are unchanged.

Together the two archives hold every file of harness/; `tree_digest` (sha256
over the sorted relative paths and the sha256 of each file, EXPORT.json left
out) is computed over their union and must equal the digest the commit's
harness/EXPORT.json records, when it has one. Each archive is written next to
a `.sha256` file. Archives are sorted, with fixed owners, modes and
timestamps (the commit's time), and compressed by zstandard at a fixed level
in one thread, so two builds of one tag give the same bytes.

Rows. A row is one (fixture, entry, oracle) the manifest compares: the entry
applies to the fixture (`applies_to`, `requires_weights`) and the oracle
covers it (an oracle `base/variant` only on its `only_on` fixtures). Classes:
`undefined` (the oracle declares no unique value there: `undefined_on`,
`undefined_when`, or outside a plain oracle's `only_on`), `documented` (a
convention difference: `differs_when` tags of the fixture, `differs_on`,
`pending_on`), `bound` (compare mode `ge` or `le`: one-sided), `value`
otherwise. From 2026.12.6 on `build` refuses, and `verify` fails, a pack in which
a `value`, `bound` or `documented` row has no golden file: such a row claims a
comparison nobody can make. A row over the oracle's declared `size_limit` on a
real small network is not a row of these packs, as the runner plans none. Earlier
packs keep their rows and bytes. A row id is FIXTURE/ENTRY/ORACLE. A candidate's plan is the rows
whose entry it implements.

Sized assets. `sized` builds sized-TIER-TAG.tar.zst from a commit whose harness/
has sizes/gen.py: the fixtures of the tier that gen.py generates (seeded), built
by that commit's own generator in a scratch directory, with the commit's
golden-sized/ packs of those fixtures and their lines of provenance/ (the sha256, run and
machine of each: scripts/provenance.py), manifest/ and sizes/limits.yaml, at their
harness/ paths, plus SIZED.json (schema, kind "sized", tier, version, harness
commit, fixture names, generator sha256) and FILES.sha256; written like the other
archives, so two builds give the same bytes. With `--sources DIR` (verified copies
of the pinned source files, named as the release assets of `sized-sources`) it
also holds the real networks of the tier (sizes/sources.yaml) built from them
by that commit's fetch.py, each with its source.raw, the lock
(sizes/sources.lock.json) and LICENCES.txt; a network is built only from a file
whose sha256 is the pin, and is left out, with the reason in SIZED.json
"excluded_real", when its file is missing, or when a golden pack of it does not
record the pinned sha256 (`source_sha256`) or no pack exists. The judge reads it with `python3 -m runner verify --sized FILE`
(runner/sized.py), held to the candidate's pin.toml [sized.TIER].

Sources. A tag's pack is built from the tagged commit, unless packs/sources.toml
names another commit for it (the first pack is cut from the tree pinned before
packs existed). A tag is never rebuilt into a different pack.

Needs PyYAML and zstandard (pinned in packs/requirements.txt) and git.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import subprocess
import sys
import tarfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from runner import declared, scaled  # noqa: E402
from runner.sized import over_size_limit  # noqa: E402

SOURCES = ROOT / "packs" / "sources.toml"
PACK_SCHEMA = 1
ZSTD_LEVEL = 19
RUNNER_FROM = (2026, 12, 2)
COMPLETE_FROM = (2026, 12, 6)
RUNNER_PATHS = ("runner", "examples/candidate-networkx")
BESIDE = "runner/asset_files.txt"        # the commit's own list, so that the asset of an earlier commit keeps its bytes
PACK_DIRS = ("fixtures", "fixtures-extra", "manifest", "golden", "golden-sized", "provenance")
TEXTS = "statements"                     # in the pack from COMPLETE_FROM on (pack_dirs); before that in the harness asset
CLASSES = ("value", "bound", "documented", "undefined")


# ------------------------------------------------------------------ git

def git(*args: str, binary: bool = False):
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, check=True)
    return r.stdout if binary else r.stdout.decode().strip()


def source_commit(tag: str) -> str:
    """The commit a tag's pack is built from (packs/sources.toml, else the tag itself)."""
    if SOURCES.exists():
        src = tomllib.loads(SOURCES.read_text()).get(tag)
        if src:
            return git("rev-parse", "--verify", src["commit"] + "^{commit}")
    return git("rev-parse", "--verify", tag + "^{commit}")


def version_key(tag: str) -> tuple[int, ...] | None:
    """(YYYY, MM, N) of a tag YYYY.MM.N, else None."""
    parts = tag.split(".")
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        return None
    return tuple(int(p) for p in parts)


def has_runner(tag: str) -> bool:
    """A pack of this version carries the runner asset (2026.12.2 and later)."""
    k = version_key(tag)
    return k is not None and k >= RUNNER_FROM


def pack_dirs(tag) -> tuple:
    """The directories of harness/ that the reference pack of this version holds: from COMPLETE_FROM on the texts of
    the entries too, which an author judged against the pack has to read. Earlier packs keep their bytes."""
    return PACK_DIRS + ((TEXTS,) if tag and is_complete(tag) else ())


def is_complete(tag: str) -> bool:
    """A pack of this version holds a reference output for every row it claims to compare (2026.12.6
    and later). A tag that is no version is never released: the `reproduce` job of the oracles workflow
    builds such packs to compare them, and reports a lost output itself."""
    k = version_key(tag)
    return k is not None and k >= COMPLETE_FROM


def tree_files(commit: str, paths: tuple[str, ...]) -> dict[str, tuple[bytes, bool]]:
    """{repository path: (bytes, executable)} of the files under `paths` at the commit,
    __pycache__ and compiled files left out."""
    data = git("archive", "--format=tar", commit, "--", *paths, binary=True)
    out = {}
    with tarfile.open(fileobj=io.BytesIO(data)) as t:
        for m in t:
            if not m.isfile():
                continue
            if "__pycache__" in m.name.split("/") or m.name.endswith((".pyc", ".pyo")):
                continue
            out[m.name] = (t.extractfile(m).read(), bool(m.mode & 0o100))
    return out


def runner_paths(commit: str) -> tuple[str, ...]:
    """RUNNER_PATHS and the files that the commit's runner reads outside runner/."""
    try:
        text = git("show", f"{commit}:{BESIDE}")
    except subprocess.CalledProcessError:
        return RUNNER_PATHS
    return (*RUNNER_PATHS, *(ln for ln in text.splitlines() if ln.strip() and not ln.startswith("#")))


def runner_tree(commit: str) -> dict[str, tuple[bytes, bool]]:
    """The files of the runner asset at the commit; every one of runner_paths must exist there."""
    paths = runner_paths(commit)
    try:
        files = tree_files(commit, paths)
    except subprocess.CalledProcessError as e:
        files = {}
        if (missing := [p for p in paths[len(RUNNER_PATHS):] if p in e.stderr.decode()]):
            sys.exit(f"{commit}: {BESIDE} names {', '.join(missing)}, which the commit does not have")
    for p in RUNNER_PATHS:
        if not any(k.startswith(p + "/") for k in files):
            sys.exit(f"{commit}: no {p}/ tree (a pack from {'.'.join(map(str, RUNNER_FROM))} on carries it)")
    return files


def harness_files(commit: str) -> dict[str, tuple[bytes, bool]]:
    """{path relative to harness/: (bytes, executable)} at the commit."""
    data = git("archive", "--format=tar", commit, "harness", binary=True)
    out = {}
    with tarfile.open(fileobj=io.BytesIO(data)) as t:
        for m in t:
            if m.isfile():
                rel = m.name[len("harness/"):]
                out[rel] = (t.extractfile(m).read(), bool(m.mode & 0o100))
    if not out:
        sys.exit(f"{commit}: no harness/ tree")
    return out


# ------------------------------------------------------------ digests

def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def tree_digest(files: dict[str, bytes]) -> str:
    """sha256 over the sorted relative paths and each file's sha256 (path, NUL,
    digest), every file but EXPORT.json: the digest harness/EXPORT.json records."""
    h = hashlib.sha256()
    for rel in sorted(files):
        if rel != "EXPORT.json":
            h.update(rel.encode() + b"\0")
            h.update(hashlib.sha256(files[rel]).digest())
    return h.hexdigest()


def files_sha256(files: dict[str, bytes]) -> bytes:
    return "".join(f"{sha(files[p])}  {p}\n" for p in sorted(files)).encode()


# ---------------------------------------------------------------- rows

def golden_source(oracle: str, entry: str) -> tuple[str, str]:
    """An oracle key `base/variant` reads the golden files of entry `variant` of `base`."""
    if "/" in oracle:
        base, other = oracle.split("/", 1)
        return base, other
    return oracle, entry


def applies(spec: dict, meta: dict) -> bool:
    kind = spec.get("applies_to", "any")
    if kind == "directed" and not meta["directed"]:
        return False
    if kind == "undirected" and meta["directed"]:
        return False
    return not (spec.get("requires_weights") and not meta["weighted"])


def manifest(files: dict[str, bytes]) -> list[tuple[str, str, dict]]:
    """[(file, entry, spec)] in file order; an entry key appears once."""
    import yaml
    loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)      # the same values, ten times as fast
    out, seen = [], set()
    for rel in sorted(p for p in files if p.startswith("manifest/") and p.endswith(".yaml")):
        for key, spec in (yaml.load(files[rel], Loader=loader) or {}).items():
            if key in seen:
                sys.exit(f"manifest entry {key!r} defined twice")
            seen.add(key)
            out.append((rel, key, spec))
    return out


def fixtures(files: dict[str, bytes]) -> dict[str, dict]:
    out = {}
    for rel in sorted(files):
        parts = rel.split("/")
        if len(parts) == 3 and parts[0] == "fixtures" and parts[2] == "meta.json":
            out[parts[1]] = json.loads(files[rel])
    return out


def over_limit(files: dict[str, bytes], gid: str, meta: dict, oracle_spec: dict) -> bool:
    """The oracle's `size_limit` keeps it off this real small network (harness/common.py size_skip): the
    runner plans no row there (runner/verify.py)."""
    limit = oracle_spec.get("size_limit")
    if not limit or not gid.startswith("real_small_"):
        return False
    m = len(files[f"fixtures/{gid}/edges.csv"].splitlines()) - 1         # edge rows, below the header
    return over_size_limit(limit, meta["n"], m)


def unreferenced(rs: list[dict]) -> list[str]:
    """The ids of the rows that claim a comparison (value, bound, documented) and have no reference output."""
    return [r["id"] for r in rs if r["class"] != "undefined" and r["golden"] == "-"]


def unreferenced_problem(rs: list[dict]) -> str | None:
    bad = unreferenced(rs)
    if not bad:
        return None
    return (f"{len(bad)} value, bound or documented rows have no reference output: {', '.join(bad[:10])}"
            + (", ..." if len(bad) > 10 else "")
            + " (write the output, or declare the row undefined in the manifest with its reason)")


def golden_values(files: dict[str, bytes], path: str, lines=None) -> list | None:
    """The lines of a reference output, those of `lines` alone where its block names some; None where its cells are refused."""
    from runner import cells, references as refs
    fmt = int(files["golden/FORMAT"].decode()) if "golden/FORMAT" in files else 1
    try:
        values = cells.parse_text(files[path].decode(), fmt)
    except cells.CellError:
        return None
    return values if lines is None else refs.lines_of(values, lines)


def edge_weights(files: dict[str, bytes], gid: str) -> list[float]:
    """The weights of a network of the pack, none where it has none."""
    head, *rows_ = files[f"fixtures/{gid}/edges.csv"].decode().split()
    return [float(x.split(",")[2]) for x in rows_] if head.endswith(",weight") else []


def rows(files: dict[str, bytes], complete: bool = False) -> list[dict]:
    """The rows of the manifest on the fixtures. `complete`, for packs from 2026.12.6 on: without those an
    oracle's `size_limit` keeps it from running."""
    fx = fixtures(files)
    out = []
    for _f, key, spec in manifest(files):
        oracles = spec.get("oracles") or {}
        mode = spec.get("compare", "values")
        tol = spec.get("tolerance") or {}
        for gid, meta in fx.items():
            if not applies(spec, meta):
                continue
            tags = set(meta.get("tags", [])) | {"directed" if meta["directed"] else "undirected"}
            for oracle, o in oracles.items():
                o = o or {}
                if "/" in oracle and gid not in o.get("only_on", []):
                    continue
                if complete and over_limit(files, gid, meta, o):
                    continue
                omode = o.get("compare", mode)
                otol = o.get("tolerance", tol)
                if (gid in o.get("undefined_on", []) or tags & set(o.get("undefined_when", []))
                        or ("only_on" in o and gid not in o["only_on"])):
                    klass = "undefined"
                elif (gid in o.get("pending_on", []) or gid in o.get("differs_on", [])
                      or tags & declared.difference_tags(o, gid)):
                    klass = "documented"
                elif omode in ("ge", "le"):
                    klass = "bound"
                else:
                    klass = "value"
                flags = []
                if o.get("partial") and mode == "values":
                    flags.append("partial")
                if "lines" in o:
                    flags.append("lines=" + ",".join(str(i) for i in o["lines"]))
                src, var = golden_source(oracle, key)
                gpath = f"golden/{src}/{gid}/{var}.csv"
                size = 1.0
                if spec.get("scaled") and gpath in files:
                    size = scaled.size(spec, golden_values(files, gpath, o.get("lines")), lambda gid=gid: edge_weights(files, gid))
                out.append({"id": f"{gid}/{key}/{oracle}", "fixture": gid, "entry": key, "oracle": oracle,
                            "compare": omode, "rel": float(otol.get("rel", 0)), "abs": float(otol.get("abs", 0)) * size,
                            "class": klass, "flags": ";".join(flags) or "-",
                            "golden": gpath if gpath in files else "-",
                            "golden_sha256": sha(files[gpath]) if gpath in files else "-"})
    return out


def rows_tsv(rs: list[dict]) -> bytes:
    cols = ("id", "fixture", "entry", "oracle", "compare", "rel", "abs", "class", "flags", "golden", "golden_sha256")
    lines = ["\t".join(cols)]
    for r in sorted(rs, key=lambda r: r["id"]):
        lines.append("\t".join(repr(r[c]) if isinstance(r[c], float) else str(r[c]) for c in cols))
    return ("\n".join(lines) + "\n").encode()


def expect_toml(rs: list[dict]) -> bytes:
    by: dict[str, list[str]] = {}
    for r in rs:
        by.setdefault(r["fixture"], []).append(r["id"])
    lines = ["# Per fixture: the number of (fixture, entry, oracle) rows of rows.tsv and the first 16",
             "# hex digits of the sha256 of their sorted ids joined by newlines.", ""]
    for g, ids in sorted(by.items()):
        lines += [f"[{g}]", f"rows = {len(ids)}",
                  f"ids = \"{hashlib.sha256(chr(10).join(sorted(ids)).encode()).hexdigest()[:16]}\"", ""]
    return "\n".join(lines).encode()


# ------------------------------------------------------------- archives

def write_tar_zst(path: Path, files: dict[str, bytes], execs: set[str], mtime: int) -> str:
    import zstandard
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.PAX_FORMAT) as t:
        for rel in sorted(files):
            ti = tarfile.TarInfo(rel)
            ti.size = len(files[rel])
            ti.mtime = mtime
            ti.mode = 0o755 if rel in execs else 0o644
            ti.uid = ti.gid = 0
            ti.uname = ti.gname = ""
            t.addfile(ti, io.BytesIO(files[rel]))
    data = zstandard.ZstdCompressor(level=ZSTD_LEVEL, threads=0, write_checksum=True,
                                    write_content_size=True).compress(buf.getvalue())
    path.write_bytes(data)
    digest = sha(data)
    (path.parent / (path.name + ".sha256")).write_text(f"{digest}  {path.name}\n")
    return digest


def read_tar_zst(path: Path) -> dict[str, bytes]:
    import zstandard
    with path.open("rb") as f:
        raw = zstandard.ZstdDecompressor().stream_reader(f).read()
    out = {}
    with tarfile.open(fileobj=io.BytesIO(raw)) as t:
        for m in t:
            if m.isfile():
                out[m.name] = t.extractfile(m).read()
    return out


# ---------------------------------------------------------------- build

def tool_versions(files: dict[str, bytes]) -> dict[str, str]:
    out = {}
    for rel in sorted(files):
        p = rel.split("/")
        if len(p) == 3 and p[0] == "golden" and p[2] == "VERSION":
            out[p[1]] = files[rel].decode(errors="replace").strip().splitlines()[0][:200] if files[rel].strip() else ""
    return out


def build(tag: str, commit: str, out: Path) -> dict:
    tree = harness_files(commit)
    files = {k: v[0] for k, v in tree.items()}
    execs = {k for k, v in tree.items() if v[1]}
    digest = tree_digest(files)
    recorded = None
    if "EXPORT.json" in files:
        recorded = json.loads(files["EXPORT.json"]).get("tree_digest")
        if recorded != digest:
            sys.exit(f"{commit}: tree digest {digest} differs from harness/EXPORT.json's {recorded}")
    mtime = int(git("show", "-s", "--format=%ct", commit))
    pack = {k: v for k, v in files.items() if k.split("/")[0] in pack_dirs(tag)}
    rest = {k: v for k, v in files.items() if k not in pack}
    rs = rows(files, is_complete(tag))
    if is_complete(tag) and (why := unreferenced_problem(rs)):
        sys.exit(f"{tag} refused: at {commit} {why}")
    counts = {"files": {d: sum(1 for k in pack if k.split("/")[0] == d) for d in pack_dirs(tag)
                        if d != "provenance" or any(k.startswith("provenance/") for k in pack)},    # older commits: none
              "fixtures": len({r["fixture"] for r in rs}), "entries": len({r["entry"] for r in rs}),
              "rows": len(rs), "rows_by_class": {c: sum(1 for r in rs if r["class"] == c) for c in CLASSES},
              "rows_with_golden": sum(1 for r in rs if r["golden"] != "-")}
    meta = {"schema": PACK_SCHEMA, "kind": "refpack", "version": tag, "harness_commit": commit,
            "tree_digest": digest, "tree_digest_recorded": recorded is not None,
            "tree_digest_scope": "every file of harness/ but EXPORT.json, over refpack and harness archives",
            "harness_asset": f"harness-{tag}.tar.zst", "tools_image": None,
            "tool_versions": tool_versions(files), "counts": counts}
    pack["rows.tsv"] = rows_tsv(rs)
    pack["expect.toml"] = expect_toml(rs)
    hmeta = {"schema": PACK_SCHEMA, "kind": "harness", "version": tag, "harness_commit": commit,
             "tree_digest": digest, "refpack_asset": f"refpack-{tag}.tar.zst"}
    rest["HARNESS.json"] = (json.dumps(hmeta, indent=1, sort_keys=True) + "\n").encode()
    rest["FILES.sha256"] = files_sha256(rest)
    out.mkdir(parents=True, exist_ok=True)
    result = {}
    if has_runner(tag):
        rtree = runner_tree(commit)
        run = {k: v[0] for k, v in rtree.items()}
        rmeta = {"schema": PACK_SCHEMA, "kind": "runner", "version": tag, "source_commit": commit,
                 "paths": list(runner_paths(commit)), "refpack_asset": f"refpack-{tag}.tar.zst",
                 "files": len(run), "files_sha256": sha(files_sha256(run))}
        run["RUNNER.json"] = (json.dumps(rmeta, indent=1, sort_keys=True) + "\n").encode()
        run["FILES.sha256"] = files_sha256(run)
        d3 = write_tar_zst(out / f"runner-{tag}.tar.zst", run, {k for k, v in rtree.items() if v[1]}, mtime)
        meta["runner_asset"] = f"runner-{tag}.tar.zst"
        meta["runner_sha256"] = d3
        result = {"runner_sha256": d3, "runner_files": len(run)}
    pack["PACK.json"] = (json.dumps(meta, indent=1, sort_keys=True) + "\n").encode()
    pack["FILES.sha256"] = files_sha256(pack)
    d1 = write_tar_zst(out / f"refpack-{tag}.tar.zst", pack, set(), mtime)
    d2 = write_tar_zst(out / f"harness-{tag}.tar.zst", rest, execs, mtime)
    return {"tag": tag, "commit": commit, "tree_digest": digest, "refpack_sha256": d1, "harness_sha256": d2,
            **result, "rows": counts["rows"], "rows_by_class": counts["rows_by_class"],
            "files": len(pack) + len(rest)}


# ---------------------------------------------------------------- sized

SIZED_TIERS = ("mid", "large")
_GEN = """
import json, sys
from pathlib import Path
h = Path(sys.argv[1])
sys.path[:0] = [str(h), str(h / "sizes")]
import gen
names = gen.ensure(sys.argv[2], Path(sys.argv[3]), fetch=False, verbose=False)
real, why = [], {}
if len(sys.argv) > 4:
    import fetch
    real, why = fetch.build_from_sources(Path(sys.argv[4]), sys.argv[2], Path(sys.argv[3]), gen)
print(json.dumps({"names": names, "real": real, "why": why}))
"""
_LIC = """
import sys
from pathlib import Path
h = Path(sys.argv[1])
sys.path[:0] = [str(h), str(h / "sizes")]
import fetch
sys.stdout.write(fetch.licences_text(sys.argv[2:]))
"""


def real_pack_problem(tree: dict, name: str, want: str) -> str | None:
    """Why the goldens of real network `name` in the commit's tree cannot go in a sized asset
    (none, or a pack that does not record the pinned source sha256), else None."""
    import gzip
    packs = [rel for rel in tree if rel.startswith("golden-sized/") and rel.endswith(f"/{name}.json.gz")]
    if not packs:
        return "no golden packs (no oracle computes it, or none has run on the pinned file yet)"
    for rel in sorted(packs):
        have = json.loads(gzip.decompress(tree[rel][0])).get("source_sha256")
        if have != want:
            return f"{rel} was computed on {have!r}, not the pinned file {want}"
    return None


def sized_provenance(tree: dict[str, bytes], names: list[str]) -> dict[str, bytes]:
    """The lines of harness/provenance for the sized packs of these networks, and the runs they name
    (a commit before the listing has none)."""
    out, runs = {}, set()
    for rel, data in tree.items():
        if rel.startswith("provenance/golden-sized/"):
            head, *lines = data.decode().splitlines()
            lines = [ln for ln in lines if ln.split("\t")[0].removesuffix(".json.gz") in names]
            runs |= {k.split("/")[0] for ln in lines for k in ln.split("\t")[2:]}
            if lines:
                out[rel] = "\n".join([head, *lines, ""]).encode()
    out.update({rel: tree[rel] for rel in (f"provenance/runs/{r}.json" for r in sorted(runs)) if rel in tree})
    return out


def sized_build(tag: str, commit: str, tier: str, out: Path, sources: Path | None = None) -> dict:
    import os
    import tempfile
    if tier not in SIZED_TIERS:
        sys.exit(f"tier {tier!r}: one of {', '.join(SIZED_TIERS)}")
    tree = harness_files(commit)
    if "sizes/gen.py" not in tree or "sizes/limits.yaml" not in tree:
        sys.exit(f"{commit}: no harness/sizes/gen.py and limits.yaml (no sized tier at this commit)")
    with_real = sources is not None and b"def build_from_sources" in tree.get("sizes/fetch.py", (b"",))[0]
    files: dict[str, bytes] = {}
    excluded: dict[str, str] = {}
    with tempfile.TemporaryDirectory(prefix="sized-") as tmp:
        h = Path(tmp) / "harness"
        for rel, (data, _x) in tree.items():
            if (rel.endswith(".py") and ("/" not in rel or rel.startswith("sizes/"))) or \
                    rel in ("sizes/sources.yaml", "sizes/sources.lock.json"):
                (h / rel).parent.mkdir(parents=True, exist_ok=True)
                (h / rel).write_bytes(data)
        # the codec of a reference cell (runner/cells.py, reference format 2) and the forms of a list (runner/references.py,
        # with what it imports), which the harness imports from its parent directory; commits before them have no such file
        for rel in ("runner/__init__.py", "runner/cells.py", "runner/references.py", "runner/schema.py"):
            try:
                data = git("show", f"{commit}:{rel}", binary=True)
            except subprocess.CalledProcessError:
                continue
            (Path(tmp) / rel).parent.mkdir(parents=True, exist_ok=True)
            (Path(tmp) / rel).write_bytes(data)
        fx = Path(tmp) / "fixtures-sized"
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "PYTHONHASHSEED": "0", "LC_ALL": "C"}
        cmd = [sys.executable, "-c", _GEN, str(h), tier, str(fx)] + ([str(Path(sources).resolve())] if with_real else [])
        r = subprocess.run(cmd, capture_output=True, text=True, env=env, cwd=tmp)
        if r.returncode != 0:
            sys.exit(f"sizes/gen.py at {commit[:12]} failed:\n{r.stderr[-2000:]}")
        built = json.loads(r.stdout.strip().splitlines()[-1])
        names = sorted(built["names"])
        excluded.update(built["why"])
        lock = json.loads(tree["sizes/sources.lock.json"][0]) if with_real else {}
        real = []
        for name in sorted(built["real"]):
            want = lock[name]["sha256"]
            why = real_pack_problem(tree, name, want)
            if why:
                excluded[name] = why
            else:
                real.append(name)
        for name in names + real:
            for part in ("edges.csv", "meta.json"):
                files[f"fixtures-sized/{name}/{part}"] = (fx / name / part).read_bytes()
        for name in real:
            files[f"fixtures-sized/{name}/source.raw"] = \
                (Path(sources) / f"{name}-{lock[name]['sha256'][:16]}.raw").read_bytes()
        if real:
            r = subprocess.run([sys.executable, "-c", _LIC, str(h)] + real, capture_output=True, text=True,
                               env=env, cwd=tmp)
            if r.returncode != 0:
                sys.exit(f"sizes/fetch.py licences at {commit[:12]} failed:\n{r.stderr[-2000:]}")
            files["LICENCES.txt"] = r.stdout.encode()
            files["sizes/sources.lock.json"] = tree["sizes/sources.lock.json"][0]
    allnames = sorted(names + real)
    for rel, (data, _x) in tree.items():
        p = rel.split("/")
        if (p[0] == "manifest" and rel.endswith(".yaml")) or rel == "sizes/limits.yaml":
            files[rel] = data
        elif p[0] == "golden-sized" and len(p) == 3 and p[2].removesuffix(".json.gz") in allnames:
            files[rel] = data
    files.update(sized_provenance({k: v[0] for k, v in tree.items()}, allnames))
    meta = {"schema": 1, "kind": "sized", "tier": tier, "version": tag, "harness_commit": commit,
            "fixtures": allnames, "generator_sha256": sha(tree["sizes/gen.py"][0]),
            "counts": {"fixtures": len(allnames),
                       "golden_packs": sum(1 for k in files if k.startswith("golden-sized/")),
                       "edge_rows": sum(files[f"fixtures-sized/{n}/edges.csv"].count(b"\n") - 1 for n in allnames)}}
    if with_real:
        meta["real_fixtures"] = real
        meta["excluded_real"] = dict(sorted(excluded.items()))
        meta["sources_lock_sha256"] = sha(tree["sizes/sources.lock.json"][0])
    files["SIZED.json"] = (json.dumps(meta, indent=1, sort_keys=True) + "\n").encode()
    files["FILES.sha256"] = files_sha256(files)
    out.mkdir(parents=True, exist_ok=True)
    mtime = int(git("show", "-s", "--format=%ct", commit))
    d = write_tar_zst(out / f"sized-{tier}-{tag}.tar.zst", files, set(), mtime)
    return {"tag": tag, "commit": commit, "tier": tier, "sized_sha256": d, **meta["counts"],
            **({"real_fixtures": real, "excluded_real": meta["excluded_real"]} if with_real else {})}


def has_sized(commit: str) -> bool:
    try:
        git("cat-file", "-e", f"{commit}:harness/sizes/gen.py")
        return True
    except subprocess.CalledProcessError:
        return False


# --------------------------------------------------------------- verify

def check_listing(name: str, files: dict[str, bytes]) -> list[str]:
    errs = []
    listed = {}
    for line in files.get("FILES.sha256", b"").decode().splitlines():
        d, p = line.split("  ", 1)
        listed[p] = d
    have = {p for p in files if p != "FILES.sha256"}
    for p in sorted(have ^ set(listed)):
        errs.append(f"{name}: {p} {'not listed in' if p in have else 'listed in, missing from'} FILES.sha256")
    for p in sorted(have & set(listed)):
        if sha(files[p]) != listed[p]:
            errs.append(f"{name}: {p} sha256 differs from FILES.sha256")
    return errs


def verify(pack_path: Path, commit: str | None) -> int:
    errs = []
    for kind in ("refpack", "harness", "runner"):
        p = pack_path.parent / pack_path.name.replace("refpack-", kind + "-", 1)
        side = p.parent / (p.name + ".sha256")
        if p.exists() and side.exists() and side.read_text().split()[0] != sha(p.read_bytes()):
            errs.append(f"{p.name}: sha256 differs from {side.name}")
    pack = read_tar_zst(pack_path)
    meta = json.loads(pack["PACK.json"])
    if meta.get("schema") != PACK_SCHEMA:
        errs.append(f"pack schema {meta.get('schema')} not supported")
    errs += check_listing("refpack", pack)
    hpath = pack_path.parent / meta["harness_asset"]
    har = read_tar_zst(hpath)
    errs += check_listing("harness", har)
    tree = {k: v for k, v in pack.items() if k.split("/")[0] in pack_dirs(meta.get("version"))}
    tree.update({k: v for k, v in har.items() if k not in ("HARNESS.json", "FILES.sha256")})
    if tree_digest(tree) != meta["tree_digest"]:
        errs.append(f"tree digest {tree_digest(tree)} differs from PACK.json's {meta['tree_digest']}")
    if json.loads(har["HARNESS.json"])["tree_digest"] != meta["tree_digest"]:
        errs.append("HARNESS.json and PACK.json record different tree digests")
    complete = is_complete(meta["version"])
    rs = rows(tree, complete)
    if rows_tsv(rs) != pack["rows.tsv"] or expect_toml(rs) != pack["expect.toml"]:
        errs.append("rows.tsv or expect.toml does not follow from the manifest and fixtures of the pack")
    if complete and (why := unreferenced_problem(rs)):
        errs.append(why)
    commit = commit or meta["harness_commit"]
    if commit != meta["harness_commit"]:
        errs.append(f"pack is of {meta['harness_commit']}, expected {commit}")
    try:
        git_tree = {k: v[0] for k, v in harness_files(commit).items()}
    except subprocess.CalledProcessError:
        git_tree = None
        errs.append(f"commit {commit} not in this clone: cannot compare with the checkout")
    if git_tree is not None:
        for p in sorted(set(git_tree) ^ set(tree)):
            errs.append(f"{p}: {'missing from the archives' if p in git_tree else 'not in the commit'}")
        same = sum(1 for p in set(git_tree) & set(tree) if sha(git_tree[p]) == sha(tree[p]))
        for p in sorted(set(git_tree) & set(tree)):
            if sha(git_tree[p]) != sha(tree[p]):
                errs.append(f"{p}: sha256 differs from the commit's file")
        print(f"{same} of {len(git_tree)} files of harness/ at {commit[:12]} identical in the archives")
    errs += verify_runner(pack_path, meta, commit, git_tree is not None)
    for e in errs:
        print("ERROR", e)
    print(("FAILED: " + str(len(errs)) + " problems") if errs else
          f"ok: {pack_path.name} {meta['version']} of {meta['harness_commit']}, tree {meta['tree_digest']}")
    return 1 if errs else 0


def verify_runner(pack_path: Path, meta: dict, commit: str, have_commit: bool) -> list[str]:
    """The runner asset a pack names: required from 2026.12.2 on, absent before."""
    version = str(meta.get("version"))
    if not has_runner(version) and "runner_asset" not in meta and "runner_sha256" not in meta:
        return []
    errs = []
    name = f"runner-{version}.tar.zst"
    if meta.get("runner_asset") != name:
        return [f"PACK.json: runner_asset {meta.get('runner_asset')!r}, expected {name!r}"]
    if not isinstance(meta.get("runner_sha256"), str):
        return ["PACK.json: no runner_sha256"]
    rpath = pack_path.parent / name
    if not rpath.exists():
        return [f"{name}: missing (PACK.json names it)"]
    have = sha(rpath.read_bytes())
    if have != meta["runner_sha256"]:
        return [f"{name}: sha256 {have} differs from PACK.json's runner_sha256 {meta['runner_sha256']}"]
    run = read_tar_zst(rpath)
    errs += check_listing("runner", run)
    try:
        rmeta = json.loads(run["RUNNER.json"])
    except (KeyError, ValueError):
        return errs + ["runner: no readable RUNNER.json"]
    beside = run.get(BESIDE, b"").decode().splitlines()
    paths = (*RUNNER_PATHS, *(ln for ln in beside if ln.strip() and not ln.startswith("#")))
    want = {"schema": PACK_SCHEMA, "kind": "runner", "version": version, "source_commit": meta.get("harness_commit"),
            "paths": list(paths), "refpack_asset": pack_path.name}
    for k, v in want.items():
        if rmeta.get(k) != v:
            errs.append(f"RUNNER.json: {k} {rmeta.get(k)!r}, expected {v!r}")
    tree = {k: v for k, v in run.items() if k not in ("RUNNER.json", "FILES.sha256")}
    if rmeta.get("files") != len(tree) or rmeta.get("files_sha256") != sha(files_sha256(tree)):
        errs.append("RUNNER.json: files or files_sha256 do not follow from the archive")
    for p in sorted(tree):
        if not any(p == r or p.startswith(r + "/") for r in paths) or "__pycache__" in p.split("/"):
            errs.append(f"runner: unexpected file {p}")
    if have_commit:
        try:
            git_tree = {k: v[0] for k, v in tree_files(commit, runner_paths(commit)).items()}
        except subprocess.CalledProcessError:
            return errs + [f"runner: {commit} has no {', '.join(paths)}"]
        for p in sorted(set(git_tree) ^ set(tree)):
            errs.append(f"runner: {p}: {'missing from the archive' if p in git_tree else 'not in the commit'}")
        for p in sorted(set(git_tree) & set(tree)):
            if sha(git_tree[p]) != sha(tree[p]):
                errs.append(f"runner: {p}: sha256 differs from the commit's file")
        if not set(git_tree) ^ set(tree):
            print(f"{len(git_tree)} files of {', '.join(paths)} at {commit[:12]} in the runner asset")
    return errs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("tag")
    b.add_argument("--commit")
    b.add_argument("--out", default="dist")
    v = sub.add_parser("verify")
    v.add_argument("pack")
    v.add_argument("--commit")
    s = sub.add_parser("source")
    s.add_argument("tag")
    z = sub.add_parser("sized")
    z.add_argument("tag")
    z.add_argument("--tier", required=True, choices=SIZED_TIERS)
    z.add_argument("--commit")
    z.add_argument("--out", default="dist")
    z.add_argument("--sources", help="directory of verified copies of the pinned source files "
                   "(release assets of sized-sources): the asset then holds the tier's real networks")
    z.add_argument("--if-present", action="store_true",
                   help="build nothing (and succeed) when the commit has no sized tier")
    a = ap.parse_args(argv)
    if a.cmd == "sized":
        commit = git("rev-parse", "--verify", a.commit + "^{commit}") if a.commit else source_commit(a.tag)
        if a.if_present and not has_sized(commit):
            print(json.dumps({"tag": a.tag, "commit": commit, "tier": a.tier, "sized": None}))
            return 0
        print(json.dumps(sized_build(a.tag, commit, a.tier, Path(a.out), Path(a.sources) if a.sources else None), indent=1))
        return 0
    if a.cmd == "build":
        commit = git("rev-parse", "--verify", a.commit + "^{commit}") if a.commit else source_commit(a.tag)
        print(json.dumps(build(a.tag, commit, Path(a.out)), indent=1))
        return 0
    if a.cmd == "verify":
        return verify(Path(a.pack), a.commit)
    print(source_commit(a.tag))
    return 0


if __name__ == "__main__":
    sys.exit(main())
