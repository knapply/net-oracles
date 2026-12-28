#!/usr/bin/env python3
"""Fuzz packs: one night's generated graphs and every tool's values on them,
as one reproducible archive, and the replay of a candidate implementation
against it.

    python3 scripts/fuzzpack.py build STAGE [--commit SHA] [--out DIR] [--keep FILE | --judged FILE]
    python3 scripts/fuzzpack.py verify DIR/fuzzpack-DATE-SEED.tar.zst [--commit SHA] [--judged FILE]
    python3 scripts/fuzzpack.py same DIR TRIAGE.json          # a triage of the extracted pack is the pack's own
    python3 scripts/fuzzpack.py extract PACK DEST
    python3 scripts/fuzzpack.py coverage PACK                 # graphs per family and tier (markdown)
    python3 scripts/fuzzpack.py cells PACK_OR_DIR             # what a candidate computes
    python3 scripts/fuzzpack.py replay PACK_OR_DIR --candidate DIR [--out FILE]

STAGE is the output of a fuzz run (fuzz/run.py, .github/workflows/fuzz.yml):
STAGE/graphs/ and STAGE/graphs.json from `fuzz/run.py graphs`, and
STAGE/groups/<group>/ (values/ and status.json) from `fuzz/run.py oracles`
for each job group.

Archive fuzzpack-DATE-SEED.tar.zst (DATE from the seed YYYYMMDD000 of a
scheduled night, else the commit's date):

    PACK.json        schema, kind, name, seed, plan, harness commit, generator
                     salt, tool versions, counts (graphs per tier and family,
                     rows per class, pairs per outcome, keys per status, cases)
    FILES.sha256     sha256 of every other file of the archive
    graphs/<graph>/edges.csv, meta.json      the graphs, as corpus fixtures
    graphs.tsv       per graph: kind (generated or case), tier, seed, family,
                     parameters, n, m, directed, weighted, tags
    manifest/        harness/manifest/ at the commit (the rules of every row)
    values/<oracle>/<graph>/<entry>.csv      every tool's values (golden layout),
                     values/<oracle>/VERSION the tool version that wrote them
    rows.tsv         one line per (graph, entry, oracle) with values or declared
                     undefined: compare mode, tolerance, class (value, bound,
                     documented, undefined), flags, value file and its sha256
    scripts.json     per oracle script: status, seconds, the graphs it stopped
                     on (with its last output lines), graphs timed out,
                     the entries it gave a reason for not answering
    known/ cases/    the known keys and the case.json of each known-key case
                     at the commit (fuzz/known, fuzz/cases)
    silences.tsv     every graph and entry on which a tool wrote nothing and the manifest declares
                     nothing: graph, entry, tool, how (stopped, silent, never, too large), status
    triage.json      the tool-against-tool triage (fuzz/triage.py) of the pack
    disagreements.tsv  every pair outcome other than agree or bound

A build reads its inputs from the stage and the commit's git objects
(manifest, known keys, cases), sorts every member, fixes owners, modes and
timestamps (the commit's time) and compresses at a fixed level, so two
builds of one stage give the same bytes. `verify` checks the sidecar
sha256, every file against FILES.sha256, regenerates every generated graph
from its seed (byte for byte), and recomputes rows.tsv and triage.json from
the pack's own files.

The triage is most of the work, so within one job it is made once: `--keep`
writes it with the digest of what it was made from (INPUTS below: the graphs,
values, manifest, known keys, cases and the scripts' status, the code of the
judge as it is on the disk, the versions of Python and numpy), and a build or a
verify with `--judged` takes it, after making that digest anew from its own
files: with another digest it stops. A digest cannot show that the same inputs
give the same triage twice. That is shown by a second triage on another machine:
`same` holds it to the pack's triage.json, disagreements.tsv and silences.tsv,
byte for byte.

Candidate replay. A candidate reads the pack (or its extraction), computes
each cell of `cells` (graph, entry: its own call for the manifest entry on
graphs/<graph>/) and writes DIR/<graph>/<entry>.csv in the value format of
the pack (a header line `value`, then one value per line, several values of
a group on one line separated by spaces, NA or nan for undefined), or
DIR/<graph>/<entry>.error with a message when it declines. `replay` then
compares the candidate with every oracle row of each cell, as the reference
comparison does: the oracle's mode (ge / le: the candidate must reach the
tool's bound), the oracle's tolerance (else the entry's), `partial`, and
the classes of rows.tsv. Outcomes per row: match, documented (differs on an
input the oracle's differs_when names), FAIL, candidate_error, missing (no
file), undefined (not compared). A FAIL against an oracle that a known key
blames for the entry is marked with that key's class (the tool's side is
known); every other FAIL is the candidate's to explain. The result is JSON
(--out) and a summary; replay judges, it never edits the pack.

Needs PyYAML, zstandard and git.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "fuzz"))
sys.path.insert(0, str(ROOT / "harness"))

PACK_SCHEMA = 2         # 2: silences.tsv, and a `within` on every known key
# Level 19 took 20 minutes per build on a 2 GB pack (one thread, so the output does not depend on
# the runner); level 10 takes under a minute for a pack a third larger.
ZSTD_LEVEL = 10
CLASSES = ("value", "bound", "documented", "undefined")


def git(*args: str, binary: bool = False):
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, check=True)
    return r.stdout if binary else r.stdout.decode().strip()


def tree_files(commit: str, path: str) -> dict[str, bytes]:
    """{path relative to `path`: bytes} of a directory at the commit."""
    data = git("archive", "--format=tar", commit, path, binary=True)
    out = {}
    with tarfile.open(fileobj=io.BytesIO(data)) as t:
        for m in t:
            if m.isfile():
                out[m.name[len(path) + 1:]] = t.extractfile(m).read()
    return out


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def files_sha256(files: Files) -> bytes:
    return "".join(f"{sha(files[p])}  {p}\n" for p in sorted(files)).encode()


class Files(dict):
    """{path in the pack: its bytes}. A file on disk is held by its place and read each time it is
    asked for: a plan's values are up to about 9 GB, and holding them all, and the tar of them all
    beside them, took more memory than a hosted machine has (run 51696132126, 4.07 GB of values)."""

    def __getitem__(self, k) -> bytes:
        v = super().__getitem__(k)
        return v.read_bytes() if isinstance(v, Path) else v

    def get(self, k, default=None):
        return self[k] if k in self else default

    def items(self):
        return ((k, self[k]) for k in self)

    def values(self):
        return (self[k] for k in self)

    def size(self, k) -> int:
        v = super().__getitem__(k)
        return v.stat().st_size if isinstance(v, Path) else len(v)

    def held(self, tops=None):
        """(path, bytes or place on disk) of the files under the top directories `tops`."""
        return [(k, v) for k, v in super().items() if tops is None or k.split("/")[0] in tops]


class _Hashed:
    """A file being written, with the sha256 of what was written."""

    def __init__(self, f):
        self.f, self.h = f, hashlib.sha256()

    def write(self, b) -> int:
        self.h.update(b)
        return self.f.write(b)

    def flush(self):
        self.f.flush()


def write_tar_zst(path: Path, files: Files, mtime: int) -> str:
    """The archive, one file in memory at a time."""
    import zstandard
    infos, size = [], 0
    for rel in sorted(files):
        ti = tarfile.TarInfo(rel)
        ti.size = files.size(rel)
        ti.mtime = mtime
        ti.mode = 0o644
        ti.uid = ti.gid = 0
        ti.uname = ti.gname = ""
        infos.append(ti)
        size += len(ti.tobuf(tarfile.PAX_FORMAT)) + -(-ti.size // tarfile.BLOCKSIZE) * tarfile.BLOCKSIZE
    size = -(-(size + 2 * tarfile.BLOCKSIZE) // tarfile.RECORDSIZE) * tarfile.RECORDSIZE
    c = zstandard.ZstdCompressor(level=ZSTD_LEVEL, threads=0, write_checksum=True, write_content_size=True)
    with path.open("wb") as f:
        out = _Hashed(f)
        # the tar's size, known beforehand, goes into the header; a tar of another size is an error
        with c.stream_writer(out, size=size, closefd=False) as z, \
                tarfile.open(fileobj=z, mode="w|", format=tarfile.PAX_FORMAT) as t:
            for ti in infos:
                t.addfile(ti, io.BytesIO(files[ti.name]))
        digest = out.h.hexdigest()
    (path.parent / (path.name + ".sha256")).write_text(f"{digest}  {path.name}\n")
    return digest


def read_tar_zst(path: Path, dest: Path) -> Files:
    """The files of the archive, unpacked under `dest` one at a time."""
    import zstandard
    out = Files()
    with path.open("rb") as f, zstandard.ZstdDecompressor().stream_reader(f) as z, \
            tarfile.open(fileobj=z, mode="r|") as t:
        for m in t:
            if m.isfile():
                if m.name.startswith("/") or ".." in m.name.split("/"):
                    sys.exit(f"{path.name}: unexpected member {m.name!r}")
                p = dest / m.name
                p.parent.mkdir(parents=True, exist_ok=True)
                with p.open("wb") as g:
                    shutil.copyfileobj(t.extractfile(m), g)
                out[m.name] = p
    return out


def write_dir(files, dest: Path) -> Path:
    """The (path, bytes or place on disk) pairs under `dest`: a file already on disk as a link to it."""
    for rel, b in files:
        p = dest / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(b, Path):
            p.symlink_to(b.resolve())
        else:
            p.write_bytes(b)
    return dest


def load_dir(src: Path) -> Files:
    return Files((str(p.relative_to(src)).replace("\\", "/"), p) for p in sorted(src.rglob("*")) if p.is_file())


def file_sha(p: Path) -> str:
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


# ----------------------------------------------------------------- rows

def manifest_of(files: Files) -> dict:
    import yaml
    out: dict = {}
    for rel in sorted(p for p in files if p.startswith("manifest/") and p.endswith(".yaml")):
        if rel == "manifest/presets.yaml":
            continue
        for k, v in (yaml.load(files[rel], Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader)) or {}).items():
            if isinstance(v, dict):
                out[k] = v
    return out


def graph_metas(files: Files) -> dict[str, dict]:
    out = {}
    for rel in sorted(files):
        p = rel.split("/")
        if len(p) == 3 and p[0] == "graphs" and p[2] == "meta.json":
            out[p[1]] = json.loads(files[rel])
    return out


def values_of(data: bytes) -> list:
    """The values of a value file."""
    from compare import read_values
    with tempfile.NamedTemporaryFile("wb", suffix=".csv") as t:
        t.write(data)
        t.flush()
        return read_values(t.name)


def rows(files: Files) -> list[dict]:
    """One row per (graph, entry, oracle) that has a value file or is declared undefined."""
    from compare import documented, undefined
    from triage import applies, tags_of, weighted_edges
    from runner import scaled
    man = manifest_of(files)
    out = []
    for g, meta in graph_metas(files).items():
        tags = tags_of(meta)
        for entry, spec in man.items():
            if not spec.get("oracles") or not applies(spec, meta):
                continue
            mode = spec.get("compare", "values")
            for o, ospec in spec["oracles"].items():
                if "/" in o:
                    continue
                ospec = ospec or {}
                path = f"values/{o}/{g}/{entry}.csv"
                has = path in files
                if undefined(ospec, g, tags):
                    klass = "undefined"
                elif not has:
                    continue
                elif documented(ospec, g, tags):
                    klass = "documented"
                elif ospec.get("compare", mode) in ("ge", "le"):
                    klass = "bound"
                else:
                    klass = "value"
                t = ospec["tolerance"] if "tolerance" in ospec else (spec.get("tolerance") or {})
                t = t or {}
                size = 1.0
                if spec.get("scaled") and has:
                    size = scaled.size(spec, values_of(files[path]), lambda g=g, meta=meta: [
                        w for *_uv, w in weighted_edges(files[f"graphs/{g}/edges.csv"].decode())] if meta["weighted"] else [])
                out.append({"id": f"{g}/{entry}/{o}", "graph": g, "entry": entry, "oracle": o,
                            "compare": ospec.get("compare", mode), "rel": float(t.get("rel", 0)),
                            "abs": float(t.get("abs", 0)) * size, "class": klass,
                            "flags": "partial" if ospec.get("partial") and mode == "values" else "-",
                            "file": path if has else "-", "sha256": sha(files[path]) if has else "-"})
    return sorted(out, key=lambda r: r["id"])


ROW_COLS = ("id", "graph", "entry", "oracle", "compare", "rel", "abs", "class", "flags", "file", "sha256")


def rows_tsv(rs: list[dict]) -> bytes:
    lines = ["\t".join(ROW_COLS)]
    for r in rs:
        lines.append("\t".join(repr(r[c]) if isinstance(r[c], float) else str(r[c]) for c in ROW_COLS))
    return ("\n".join(lines) + "\n").encode()


def read_rows_tsv(b: bytes) -> list[dict]:
    rd = csv.DictReader(io.StringIO(b.decode()), delimiter="\t")
    return [dict(r, rel=float(r["rel"]), abs=float(r["abs"])) for r in rd]


def triage_of(files: Files, too_large: list[str], unpacked: Path | None = None) -> dict:
    """The triage of the files. `unpacked`: where read_tar_zst put them; without it they are laid out anew, as links."""
    import triage
    with tempfile.TemporaryDirectory() as tmp:
        root = unpacked or write_dir(files.held(("graphs", "values", "manifest", "known", "cases")), Path(tmp))
        saved = triage.CASES
        try:
            triage.CASES = root / "cases"
            return triage.triage(root, manifest_of(files), triage.load_known(root / "known"),
                                 triage.load_silences(root / "known"), json.loads(files["scripts.json"]), too_large,
                                 triage.areas_of(root / "manifest"), triage.default_jobs(),
                                 may_open=triage.load_open(root / "known"))
        finally:
            triage.CASES = saved


# what a triage is made from: these files of the pack (INPUTS), and the judge itself (CODE)
INPUTS = ("graphs", "values", "manifest", "known", "cases", "scripts.json")
CODE = ("fuzz/*", "fuzz/known/*", "runner/*", "harness/*", "harness/oracles/*.py", "scripts/fuzzpack.py")
JUDGEMENT = ("triage.json", "disagreements.tsv", "silences.tsv")


def judge_code() -> list[Path]:
    """The files the judge is made of: everything a triage imports or reads from this repository is among them."""
    return sorted({p for pattern in CODE for p in ROOT.glob(pattern) if p.is_file()})


def inputs_digest(files: Files, too_large: list[str]) -> str:
    """One digest over the path and sha256 of everything the triage of these files is made from."""
    import numpy
    h = hashlib.sha256()
    for rel, v in sorted(files.held(INPUTS)):
        h.update(f"{file_sha(v) if isinstance(v, Path) else sha(v)}  {rel}\n".encode())
    for p in judge_code():
        h.update(f"{file_sha(p)}  code {p.relative_to(ROOT).as_posix()}\n".encode())
    h.update(json.dumps(["too_large", sorted(too_large), sys.version, numpy.__version__]).encode())
    return h.hexdigest()


def judgement_of(res: dict) -> dict[str, str]:
    """The three files of a pack that a triage writes."""
    return {"triage.json": json_bytes({k: v for k, v in res.items() if k not in ROW_LISTS}).decode(),
            "disagreements.tsv": disagreements_tsv(res).decode(), "silences.tsv": silences_tsv(res).decode()}


def judged(files: Files, too_large: list[str], kept: Path | None = None, unpacked: Path | None = None) -> dict:
    """{inputs: the digest, files: the three files}: made here, or the one in `kept` if it was made from these files."""
    digest = inputs_digest(files, too_large)
    if kept is None:
        return {"inputs": digest, "files": judgement_of(triage_of(files, too_large, unpacked))}
    old = json.loads(kept.read_text())
    if old["inputs"] != digest or sorted(old["files"]) != sorted(JUDGEMENT):
        raise SystemExit(f"{kept}: the triage kept there was made from other files or by another judge "
                         f"(inputs {old['inputs'][:12]}, here {digest[:12]})")
    return old


def same(root: Path, res: dict) -> list[str]:
    """The files of the extracted pack at `root` that this triage of it does not give."""
    return [f"{k}: the triage made here gives other bytes than the pack's" for k, text in judgement_of(res).items()
            if (root / k).read_bytes() != text.encode()]


ROW_LISTS = ("rows", "silent_rows")     # kept out of triage.json: a table of their own
SIL_COLS = ("graph", "entry", "tool", "how", "status")


def silences_tsv(res: dict) -> bytes:
    """Every (graph, entry, tool) without a value and without a declaration (fuzz/triage.py, Silence)."""
    rs = sorted(res["silent_rows"], key=lambda r: [r[c] for c in SIL_COLS])
    return ("\n".join(["\t".join(SIL_COLS), *("\t".join(r[c] for c in SIL_COLS) for r in rs)]) + "\n").encode()


DIS_COLS = ("graph", "entry", "a", "b", "outcome", "status", "class", "group", "detail")


def disagreements_tsv(res: dict) -> bytes:
    lines = ["\t".join(DIS_COLS)]
    for r in sorted(res["rows"], key=lambda r: (r["graph"], r["entry"], r["a"], r["b"])):
        lines.append("\t".join(str(r[c]).replace("\t", " ").replace("\n", " ") for c in DIS_COLS))
    return ("\n".join(lines) + "\n").encode()


def json_bytes(x) -> bytes:
    return (json.dumps(x, indent=1, sort_keys=True) + "\n").encode()


# ---------------------------------------------------------------- build

GRAPH_COLS = ("graph", "kind", "tier", "seed", "family", "params", "n", "m", "directed", "weighted", "tags")


def pack_name(seed: int, commit: str) -> str:
    s = str(seed)
    try:
        day = dt.datetime.strptime(s[:8], "%Y%m%d").date() if len(s) == 11 and s.endswith("000") else None
    except ValueError:
        day = None
    if day is None:
        day = dt.datetime.fromtimestamp(int(git("show", "-s", "--format=%ct", commit)), dt.timezone.utc).date()
    return f"fuzzpack-{day:%Y-%m-%d}-{seed}"


def check_group(gdir: Path) -> None:
    """A group's outputs must be exactly the files its FILES.sha256 lists (the
    runner writes it; fuzz/run.py write_listing): a pack is never built from a
    partly received group."""
    lst = gdir / "FILES.sha256"
    if not lst.exists():
        raise SystemExit(f"{gdir.name}: no FILES.sha256; the group's outputs cannot be checked")
    want = {}
    for line in lst.read_text().splitlines():
        if line.strip():
            d, rel = line.split("  ", 1)
            want[rel] = d
    have = {str(p.relative_to(gdir)).replace("\\", "/") for p in gdir.rglob("*")
            if p.is_file() and p.name != "FILES.sha256"}
    missing, extra = sorted(set(want) - have), sorted(have - set(want))
    bad = sorted(r for r in set(want) & have if hashlib.sha256((gdir / r).read_bytes()).hexdigest() != want[r])
    if missing or extra or bad:
        raise SystemExit(f"{gdir.name}: outputs differ from FILES.sha256: {len(missing)} missing, "
                         f"{len(extra)} unlisted, {len(bad)} changed (e.g. {(missing + extra + bad)[:3]})")


def build(stage: Path, commit: str, out: Path, keep: Path | None = None, kept: Path | None = None) -> dict:
    idx = json.loads((stage / "graphs.json").read_text())
    files = Files()
    for rel, b in load_dir(stage / "graphs").held():
        files[f"graphs/{rel}"] = b
    metas = graph_metas(files)
    lines = ["\t".join(GRAPH_COLS)]
    for r in sorted(idx["graphs"], key=lambda r: r["graph"]):
        tags = ",".join(metas[r["graph"]]["tags"])
        lines.append("\t".join(str(r[c]) if c != "tags" else tags for c in GRAPH_COLS))
    files["graphs.tsv"] = ("\n".join(lines) + "\n").encode()
    for rel, b in tree_files(commit, "harness/manifest").items():
        files[f"manifest/{rel}"] = b
    for rel, b in tree_files(commit, "fuzz/known").items():
        files[f"known/{rel}"] = b
    try:
        cases = tree_files(commit, "fuzz/cases")
    except subprocess.CalledProcessError:
        cases = {}
    for rel, b in cases.items():
        if rel.endswith("/case.json"):
            files[f"cases/{rel}"] = b
    scripts, conflicts, too_large, versions = {}, [], [], {}
    for gdir in sorted((stage / "groups").iterdir()):
        check_group(gdir)
        st = gdir / "status.json"
        if st.exists():
            s = json.loads(st.read_text())
            for name, rec in s["scripts"].items():
                scripts[name] = dict(rec, group=s["group"])
            too_large += s.get("too_large", [])
        vdir = gdir / "values"
        if not vdir.exists():
            continue
        for rel, p in load_dir(vdir).held():
            key = f"values/{rel}"
            if rel.endswith("/VERSION"):
                versions.setdefault(rel.split("/")[0], set()).add(p.read_bytes())
            if key in files and files[key] != p.read_bytes():
                if not rel.endswith("/VERSION"):
                    conflicts.append(rel)
                if p.read_bytes() < files[key]:
                    files[key] = p                # the same choice whatever the group order
                continue
            files[key] = p
    files["scripts.json"] = json_bytes(scripts)
    rs = rows(files)
    files["rows.tsv"] = rows_tsv(rs)
    res = judged(files, sorted(too_large), kept)
    if keep:
        keep.write_text(json.dumps(res) + "\n")
    for k in JUDGEMENT:
        files[k] = res["files"][k].encode()
    tri = json.loads(files["triage.json"])
    name = pack_name(idx["seed"], commit)
    gen = [r for r in idx["graphs"] if r["kind"] == "generated"]
    fam: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for r in gen:
        fam[r["family"]][r["tier"]] += 1
    keys_by = defaultdict(int)
    for k in tri["keys"]:
        keys_by[k["key_status"]] += 1
    import generators
    import triage
    meta = {"schema": PACK_SCHEMA, "kind": "fuzzpack", "name": name, "seed": idx["seed"],
            "plan": {k: idx[k] for k in ("small", "medium", "large", "cases")},
            "harness_commit": commit, "generator_salt": generators.IDENTITY,
            "tool_versions": {o: sorted(v.decode(errors="replace").strip() for v in vs)
                              for o, vs in sorted(versions.items())},
            "value_conflicts": sorted(conflicts), "too_large": sorted(too_large),
            "counts": {"graphs": len(idx["graphs"]), "generated": len(gen),
                       "cases": len(idx["graphs"]) - len(gen),
                       "families": {f: dict(sorted(t.items())) for f, t in sorted(fam.items())},
                       "value_files": sum(1 for k in files if k.startswith("values/") and k.endswith(".csv")),
                       "rows": len(rs), "rows_by_class": {c: sum(1 for r in rs if r["class"] == c) for c in CLASSES},
                       "pairs": tri["pairs"], "keys": dict(sorted(keys_by.items())),
                       "cases_reproduced": sum(1 for c in tri["cases"] if c["result"] == "reproduced"),
                       "cases_passed": sum(1 for c in tri["cases"] if triage.passed(c)),
                       "scripts": dict(sorted(_count(s["status"] for s in scripts.values()).items()))}}
    files["PACK.json"] = json_bytes(meta)
    files["FILES.sha256"] = files_sha256(files)
    mtime = int(git("show", "-s", "--format=%ct", commit))
    out.mkdir(parents=True, exist_ok=True)
    digest = write_tar_zst(out / f"{name}.tar.zst", files, mtime)
    return {"name": name, "sha256": digest, "commit": commit, "files": len(files), **meta["counts"]}


def _count(xs) -> dict:
    d: dict = defaultdict(int)
    for x in xs:
        d[x] += 1
    return d


# --------------------------------------------------------------- verify

def check_listing(files: Files) -> list[str]:
    errs, listed = [], {}
    for line in files.get("FILES.sha256", b"").decode().splitlines():
        d, p = line.split("  ", 1)
        listed[p] = d
    have = {p for p in files if p != "FILES.sha256"}
    for p in sorted(have ^ set(listed)):
        errs.append(f"{p} {'not listed in' if p in have else 'listed in, missing from'} FILES.sha256")
    for p in sorted(have & set(listed)):
        if sha(files[p]) != listed[p]:
            errs.append(f"{p}: sha256 differs from FILES.sha256")
    return errs


def regenerate(files: Files) -> list[str]:
    """Generated graphs regenerated from their seed, tier and family, byte for byte."""
    import run as fuzzrun
    from generators import draw
    errs = []
    gt = list(csv.DictReader(io.StringIO(files["graphs.tsv"].decode()), delimiter="\t"))
    with tempfile.TemporaryDirectory() as tmp:
        for r in gt:
            if r["kind"] != "generated":
                continue
            g = draw(int(r["seed"]), r["tier"], r["family"])
            fuzzrun.write_fixture(Path(tmp), r["graph"], g, f"fuzz {r['tier']} {r['seed']} {r['family']}")
            for f in ("edges.csv", "meta.json"):
                if (Path(tmp) / r["graph"] / f).read_bytes() != files.get(f"graphs/{r['graph']}/{f}"):
                    errs.append(f"graphs/{r['graph']}/{f}: not what seed {r['seed']} {r['tier']} draws")
    return errs


def verify(path: Path, commit: str | None, kept: Path | None = None) -> int:
    with tempfile.TemporaryDirectory() as tmp:
        return _verify(path, commit, Path(tmp), kept)


def _verify(path: Path, commit: str | None, tmp: Path, kept: Path | None = None) -> int:
    errs = []
    side = path.parent / (path.name + ".sha256")
    if side.exists() and side.read_text().split()[0] != file_sha(path):
        errs.append(f"{path.name}: sha256 differs from {side.name}")
    files = read_tar_zst(path, tmp)
    meta = json.loads(files["PACK.json"])
    if meta.get("schema") != PACK_SCHEMA or meta.get("kind") != "fuzzpack":
        errs.append(f"not a fuzz pack of schema {PACK_SCHEMA}")
    errs += check_listing(files)
    import generators
    if meta.get("generator_salt") != generators.IDENTITY:
        errs.append(f"generator salt {meta.get('generator_salt')!r} is not this checkout's; graphs not regenerated")
    else:
        errs += regenerate(files)
    if rows_tsv(rows(files)) != files["rows.tsv"]:
        errs.append("rows.tsv does not follow from the manifest, graphs and values of the pack")
    try:
        made = judged(files, meta["too_large"], kept, tmp)["files"]
        errs += [f"{k} does not follow from the pack's files" for k in JUDGEMENT if files.get(k) != made[k].encode()]
    except SystemExit as e:
        errs.append(str(e))
    if commit and commit != meta["harness_commit"]:
        errs.append(f"pack is of {meta['harness_commit']}, expected {commit}")
    gen = sum(1 for k in files if k.startswith("graphs/") and k.endswith("/meta.json"))
    for e in errs:
        print("ERROR", e)
    c = meta["counts"]
    print(("FAILED: " + str(len(errs)) + " problems") if errs else
          f"ok: {path.name}: {gen} graphs ({c['generated']} generated over {len(c['families'])} families, "
          f"{c['cases']} cases), {c['value_files']} value files, {c['rows']} rows, seed {meta['seed']}, "
          f"harness {meta['harness_commit'][:12]}")
    return 1 if errs else 0


# -------------------------------------------------------------- replay

def open_pack(src: Path, tmp: Path) -> Files:
    """The files of an extracted pack, or of an archive unpacked under `tmp`."""
    return load_dir(src) if src.is_dir() else read_tar_zst(src, tmp)


def cells(files: Files) -> list[tuple[str, str]]:
    """(graph, entry) with at least one oracle row that is compared."""
    return sorted({(r["graph"], r["entry"]) for r in read_rows_tsv(files["rows.tsv"]) if r["class"] != "undefined"})


def replay(files: Files, cand: Path) -> dict:
    from compare import between_of, compare, conditioned_of, read_edges, read_values
    import triage
    from runner import scaled
    with tempfile.TemporaryDirectory() as tmp:
        write_dir(files.held(("known",)), Path(tmp))
        known = triage.load_known(Path(tmp) / "known", bounded=False)
    man = manifest_of(files)
    out, counts = [], defaultdict(int)
    blocks: dict = {}
    for r in read_rows_tsv(files["rows.tsv"]):
        g, e, o = r["graph"], r["entry"], r["oracle"]
        rec = {"id": r["id"], "class": r["class"]}
        if r["class"] == "undefined":
            rec["outcome"] = "undefined"
        elif (cand / g / f"{e}.error").exists():
            rec["outcome"] = "candidate_error"
            rec["detail"] = (cand / g / f"{e}.error").read_text()[:300]
        elif not (cand / g / f"{e}.csv").exists():
            rec["outcome"] = "missing"
        else:
            ours = read_values(cand / g / f"{e}.csv")
            theirs = values_of(files[r["file"]])
            ospec = man[e]["oracles"][o] or {}
            between = None
            if man[e].get("between_components"):
                if g not in blocks:
                    meta = json.loads(files[f"graphs/{g}/meta.json"])
                    blocks[g] = between_of(man[e], meta["n"], read_edges(files[f"graphs/{g}/edges.csv"].decode()),
                                           meta["directed"])
                between = blocks[g]
            ok, detail = compare(ours, theirs, r["compare"], r["rel"], r["abs"], False,
                                 bool(ospec.get("partial")) and r["flags"] == "partial", ("candidate", o), between)
            if not ok and man[e].get("conditioned") and r["compare"] == "values":
                # a linear solve or an eigenvector: each side within its conditioned bound of the exact value
                ck = ("conditioned", g, e, o)
                if ck not in blocks:
                    meta = json.loads(files[f"graphs/{g}/meta.json"])
                    # the candidate is held to a dense solver's bound, the oracle to its own
                    blocks[ck] = conditioned_of(man[e], meta["n"], files[f"graphs/{g}/edges.csv"].decode(),
                                                meta["directed"], (None, ospec))
                if blocks[ck] is not None:
                    ok, detail = compare(ours, theirs, r["compare"], r["rel"], r["abs"], False,
                                         bool(ospec.get("partial")) and r["flags"] == "partial",
                                         ("candidate", o), None, blocks[ck])
            if ok and man[e].get("scaled"):         # 0 where the reference has a number, however light the ties that give it
                meta = json.loads(files[f"graphs/{g}/meta.json"])
                floor = scaled.least(man[e], [w for *_uv, w in triage.weighted_edges(files[f"graphs/{g}/edges.csv"].decode())]
                                     if meta["weighted"] else ())
                zero = scaled.zero_apart(man[e], ours, theirs, floor)
                ok, detail = not zero, zero or detail
            if ok:
                rec["outcome"] = "match"
            else:
                rec["outcome"] = "documented" if r["class"] == "documented" else "FAIL"
                rec["detail"] = detail
                if rec["outcome"] == "FAIL":
                    meta = json.loads(files[f"graphs/{g}/meta.json"])
                    tags = triage.tags_of(meta)
                    edges = triage.weighted_edges(files[f"graphs/{g}/edges.csv"].decode())
                    ks = [k for k in known.get((e, o), []) + known.get((e, triage.ANY), [])
                          if ("when" not in k or set(k["when"]) & tags) and all(triage.cmod.holds(
                              c, meta["n"], edges, bool(meta["directed"]), theirs, ours, r["rel"], r["abs"])
                              for c in triage.cause_names(k))]
                    if ks:
                        rec["tool_side"] = ",".join(sorted({k["class"] for k in ks}))
                        rec["group"] = ",".join(sorted({k["group"] for k in ks}))
        counts[rec["outcome"]] += 1
        out.append(rec)
    fails = [x for x in out if x["outcome"] == "FAIL"]
    return {"pack": json.loads(files["PACK.json"])["name"], "counts": dict(sorted(counts.items())),
            "fail_tool_side": sum(1 for x in fails if "tool_side" in x),
            "fail_unexplained": sum(1 for x in fails if "tool_side" not in x), "rows": out}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("stage")
    b.add_argument("--commit", default="HEAD")
    b.add_argument("--out", default="dist")
    k = b.add_mutually_exclusive_group()
    k.add_argument("--keep", type=Path, help="write the triage and the digest of its inputs to this file")
    k.add_argument("--judged", type=Path, help="take the triage kept in this file, if it was made from these inputs")
    v = sub.add_parser("verify")
    v.add_argument("pack")
    v.add_argument("--commit")
    v.add_argument("--judged", type=Path, help="hold the pack to the triage kept in this file instead of making it anew")
    sm = sub.add_parser("same")
    sm.add_argument("dir")
    sm.add_argument("triage", help="what fuzz/triage.py --out wrote of that directory")
    x = sub.add_parser("extract")
    x.add_argument("pack")
    x.add_argument("dest")
    cv = sub.add_parser("coverage")
    cv.add_argument("pack")
    c = sub.add_parser("cells")
    c.add_argument("pack")
    r = sub.add_parser("replay")
    r.add_argument("pack")
    r.add_argument("--candidate", required=True)
    r.add_argument("--out")
    a = ap.parse_args(argv)
    if a.cmd == "build":
        commit = git("rev-parse", "--verify", a.commit + "^{commit}")
        print(json.dumps(build(Path(a.stage), commit, Path(a.out), a.keep, a.judged), indent=1))
        peak()
        return 0
    if a.cmd == "verify":
        rc = verify(Path(a.pack), a.commit, a.judged)
        peak()
        return rc
    if a.cmd == "same":
        bad = same(Path(a.dir), json.loads(Path(a.triage).read_text()))
        print("\n".join(f"ERROR {x}" for x in bad) or "ok: this triage and the one in the pack are the same, byte for byte")
        return 1 if bad else 0
    if a.cmd == "extract":
        bad = check_listing(read_tar_zst(Path(a.pack), Path(a.dest)))
        if bad:
            sys.exit("; ".join(bad[:5]))
        return 0
    with tempfile.TemporaryDirectory() as tmp:
        return read(a, open_pack(Path(a.pack), Path(tmp)))


def peak() -> None:
    """The run's largest memory and what is left of the disk, in the job's log."""
    import resource
    print(f"peak memory {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024} MB, "
          f"disk free {shutil.disk_usage('.').free // 2**20} MB", file=sys.stderr)


def read(a, files: Files) -> int:
    if a.cmd == "coverage":
        meta = json.loads(files["PACK.json"])
        c = meta["counts"]
        print(f"\n### {meta['name']}\n\n| family | small | medium | large |\n|---|---:|---:|---:|")
        for f, t in c["families"].items():
            print(f"| {f} | {t.get('small', 0)} | {t.get('medium', 0)} | {t.get('large', 0)} |")
        print(f"\n{c['generated']} generated graphs over {len(c['families'])} families, {c['cases']} cases; "
              f"rows {c['rows']} ({', '.join(f'{k} {v}' for k, v in c['rows_by_class'].items())}); "
              f"scripts {', '.join(f'{k} {v}' for k, v in c['scripts'].items())}.\n")
        return 0
    if a.cmd == "cells":
        for g, e in cells(files):
            print(f"{g}\t{e}")
        return 0
    res = replay(files, Path(a.candidate))
    print(f"{res['pack']}: " + ", ".join(f"{k} {v}" for k, v in res["counts"].items())
          + f"; FAIL against a tool a known key blames {res['fail_tool_side']}, unexplained {res['fail_unexplained']}")
    if a.out:
        Path(a.out).write_text(json.dumps(res, indent=1, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
