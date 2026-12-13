#!/usr/bin/env python3
"""Fetch the real networks of the sized tier and build their fixtures. The catalogue itself
(sources, pins, download, verification, parsers, licence notices) is catalogue.py and has no
oracle code; this script is the glue to gen.py.

    python3 sizes/fetch.py [NAME ...]
    python3 sizes/fetch.py --survey          # sizes of the candidate files
    python3 sizes/fetch.py --mirror-out DIR  # verified source files, named for the release

The networks are listed in sources.yaml, each with the licence under which
the source publishes the data and where that statement is made. For each
network this script

  1. downloads the file (the cache is fixtures-sized/_cache/): first the
     verified copy this repository publishes as a release asset (`mirror` in
     sources.yaml, MIRROR_NAME), then the source's own address,
  2. checks its SHA-256 against sources.lock.json (the first download
     records the hash: commit the lock file; a different hash later is an
     error, since the source changed; a source can republish a file under the
     same address, which is why the pinned copy is published here),
  3. turns it into a network with the parser of the entry's `kind`, and
  4. writes fixtures-sized/<name>/ like gen.py (edges.csv,
     meta.json with tags, `size`, source, licence, and `pinned_source`
     (the lock entry's name), `source_sha256` (the file's hash) and `graph_sha256`
     (the digest of the graph the reader made of it: n, direction, weights and the
     edge rows in order), which the judge's sized admission checks against the lock;
     a reader change that alters the graph is refused here and by the admission).

`--small --sources DIR [--out DIR2]` writes the small-tier fixtures (DIR2/<id>/, default
fixtures/) of the pinned small catalogue entries from their verified mirror units in DIR;
`--check-small --sources DIR` compares the committed ones with that build (fixture_sha256 is
checked on the way). A fixture enters the committed corpus only when the manifests and the
oracle scripts take it (admission); entries not committed are listed, not checked.

`--sources DIR` builds the fixtures from verified files in DIR only (named
as the release assets, NAME-<first 16 hex of the sha256>.raw), never from the
network; a file whose hash differs from the lock is refused (build_pinned).
`--licences-out FILE` writes the attribution and licence notices of the
networks. `--mirror-out DIR` writes the verified files.

Nothing downloaded is committed. Only data that its publisher releases into
the public domain or under an open licence is used (see sources.yaml for
each); SNAP data sets state no licence and Netzschleuder states none for
its data sets ("made available with the belief that this is permitted"), so
neither is used. A network that cannot be fetched (no network access) is
reported and left out; its goldens are then not compared. A file that was
fetched and is not the pinned one, or that the reader turns into another graph
than the pinned one, is not that case: it is the event the pin exists to catch,
and it stops the build (PinBroken) instead of leaving the network out quietly.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HARNESS = HERE.parent
sys.path.insert(0, str(HARNESS))
sys.path.insert(0, str(HERE))

import sized  # noqa: E402  (graph_digest)
import catalogue  # noqa: E402  (provenance, pins, parsers, download, verification: no oracle code)
from catalogue import (LOCK, PARSERS, get, licences_text, load_lock, mirror_name,  # noqa: E402,F401
                       parse_clickstream, sources, verify_bytes)


class PinBroken(RuntimeError):
    """The file at hand is not the pinned one, or it no longer reads as the pinned graph."""


def real_meta(s: dict, sha: str) -> dict:
    """The meta.json keys that tie a real fixture to its pinned source file."""
    return {"spec": f"{s['id']}:{sha}", "licence": s["licence"], "url": s["url"],
            "pinned_source": s["name"], "source_sha256": sha}


def write_real(s: dict, data: bytes, sha: str, out: Path, gen, pinned: dict | None = None):
    """Build the fixture of real network `s` from its source bytes and record its graph_sha256 in
    meta.json (sized.graph_digest: n, direction, weights and the edge rows as the reader made them).
    Given the lock entry, a graph other than the pinned one (a reader that numbers nodes or orders
    edges differently, a mis-parse that keeps the counts) is refused and nothing is left written."""
    types = None
    if s["kind"] in catalogue.LEGACY:
        labels, edges, weights, directed = PARSERS[s["kind"]](data, s)
    else:
        g = catalogue.network(s, data)
        labels, edges, directed, types = g.ids, g.edges, g.directed, g.types
        weights = [float(x) for x in g.weights] if g.weights is not None else None
    n = len(labels)
    source = f"{s['description']} ({s['url']}); licence: {s['licence']}; cite: {s['cite']}"
    meta = gen.write_fixture(out, s["name"], s["tier"], n, edges, directed, weights, types, source,
                             real_meta(s, sha))
    d = out / s["name"]
    meta["graph_sha256"] = sized.graph_digest(n, directed, weights is not None, (d / "edges.csv").read_bytes())
    want = (pinned or {}).get("graph_sha256")
    if pinned is not None and want and meta["graph_sha256"] != want:
        shutil.rmtree(d, ignore_errors=True)
        raise PinBroken(f"{s['name']}: the reader makes the graph {meta['graph_sha256']}, the lock's "
                        f"graph_sha256 is {want} (the reader or the source file changed the graph)")
    (d / "meta.json").write_text(json.dumps(meta, indent=2) + "\n", newline="")
    return meta, n, edges, weights, directed


def build_pinned(s: dict, data: bytes, pinned: dict | None, out: Path, gen) -> dict:
    """A real fixture from the bytes of its source file, only if the file is the pinned one:
    its sha256 and the network it parses to (n, m, directed, weighted) must equal the lock
    entry. Nothing is written otherwise."""
    sha = verify_bytes(s, data, pinned)
    if not pinned.get("graph_sha256"):
        raise RuntimeError(f"{s['name']}: the lock has no graph_sha256 (the digest of the graph the reader "
                           "makes of the file; fetch.py records it)")
    labels, edges, weights, directed = PARSERS[s["kind"]](data, s)
    got = (len(labels), len(edges), directed, weights is not None)
    want = (pinned["n"], pinned["m"], pinned["directed"], pinned["weighted"])
    if got != want:
        raise RuntimeError(f"{s['name']}: parses to (n, m, directed, weighted) {got}, the lock has {want}")
    return write_real(s, data, sha, out, gen, pinned)[0]


def fetch_one(s: dict, lock: dict, cache: Path, out: Path, gen) -> bool:
    name = s["name"]
    pinned = lock.get(name)
    data = catalogue.download(s, cache, pinned)
    sha = hashlib.sha256(data).hexdigest()
    if pinned and pinned["sha256"] != sha:
        raise PinBroken(f"{name}: hash {sha} differs from sources.lock.json ({pinned['sha256']}): the "
                        f"source changed, or the copy in {cache} is damaged (delete it to fetch again)")
    meta, n, edges, weights, directed = write_real(s, data, sha, out, gen, pinned)
    entry = dict(pinned or {})     # keeps a repin's record (previous_sha256, repinned, reason)
    entry.update({"sha256": sha, "bytes": len(data), "n": n, "m": len(edges),
                  "directed": directed, "weighted": weights is not None, "url": s["url"],
                  "licence": s["licence"], "graph_sha256": meta["graph_sha256"]})
    if entry != pinned:
        lock[name] = entry
        LOCK.write_text(json.dumps(lock, indent=1, sort_keys=True) + "\n")
    print(f"  {name}: n={n} m={len(edges)} directed={directed} "
          f"weighted={weights is not None} tags={','.join(meta['tags'])}")
    return True


def build_from_sources(src: Path, tier: str, out: Path, gen) -> tuple[list[str], dict[str, str]]:
    """The real fixtures of `tier` from verified files in `src` (mirror layout), no network:
    (names built, {name: why not}). A network without its file in `src` is reported, not
    guessed."""
    lock = load_lock()
    built, missing = [], {}
    for s in sources():
        if s["tier"] != tier:
            continue
        pinned = lock.get(s["name"])
        if not pinned:
            missing[s["name"]] = "not in sources.lock.json"
            continue
        f = src / mirror_name(s["name"], pinned["sha256"])
        if not f.is_file():
            missing[s["name"]] = f"no {f.name} in the sources directory"
            continue
        try:
            build_pinned(s, f.read_bytes(), pinned, out, gen)
        except RuntimeError as exc:
            missing[s["name"]] = str(exc)
            continue
        built.append(s["name"])
    return built, missing


def ensure(want: list[str], out: Path, only: list[str] | None, verbose: bool) -> list[str]:
    import gen
    lock = load_lock()
    names = []
    for s in sources():
        if s["tier"] not in want or (only and s["name"] not in only):
            continue
        name = s["name"]
        meta_path = out / name / "meta.json"
        try:
            hm = json.loads(meta_path.read_text()) if meta_path.exists() else {}
        except ValueError:
            hm = {}
        have = hm.get("spec") if hm.get("source_sha256") == lock.get(name, {}).get("sha256") else None
        if name in lock and have == f"{s['id']}:{lock[name]['sha256']}":
            names.append(name)
            continue
        try:
            if fetch_one(s, lock, out / "_cache", out, gen):
                names.append(name)
        except PinBroken:
            raise       # not "no network access": the pinned file or its graph changed
        except Exception as exc:  # noqa: BLE001
            print(f"  {name}: not available here ({type(exc).__name__}: {exc})")
    return names


# ------------------------------------------------------------------ small real networks

def small_fixture(e: dict, data: bytes) -> dict[str, bytes]:
    """The files of the small-tier fixture of catalogue entry `e` (edges.csv, meta.json, in the
    format of fixtures/), built from the bytes of its mirror unit, which must be its pin."""
    import csv as _csv
    import io as _io
    from common import structure_tags
    from catalogue import bundle, readers
    from catalogue.graph import fixture_sha256
    from catalogue.schema import source_unit
    unit = source_unit(e)
    if hashlib.sha256(data).hexdigest() != unit["sha256"] or len(data) != unit["bytes"]:
        raise RuntimeError(f"{e['id']}: not the pinned mirror unit")
    files = bundle.unpack(e["source"]["files"], data)
    der = e["derivation"]
    g = readers.read(der["converter"], files, der.get("params") or {})
    fx = fixture_sha256(g)
    if fx != der["fixture_sha256"]:
        raise RuntimeError(f"{e['id']}: fixture_sha256 {fx} is not the entry's {der['fixture_sha256']}")
    w = [float(x) for x in g.weights] if g.weights is not None else None
    buf = _io.StringIO()
    wr = _csv.writer(buf, lineterminator="\n")
    wr.writerow(["from", "to"] + (["weight"] if w is not None else []))
    for k, (a, b) in enumerate(g.edges):
        wr.writerow([a, b] + ([repr(w[k])] if w is not None else []))
    tags = structure_tags(g.n, g.edges, g.directed, w, g.types)
    lic = e["licence"]
    source = (f"{e['title']}; {lic['attribution']}; licence: {lic['statement']}"
              + (f"; {' '.join(lic['notices'])}" if lic.get("notices") else "")
              + f"; built from {', '.join(f['url'] for f in e['source']['files'][:1])}"
              + (f" and {len(e['source']['files']) - 1} more files" if len(e["source"]["files"]) > 1 else "")
              + f" (catalogue {e['id']}@{e['variant']})")
    meta = {"n": g.n, "directed": g.directed, "weighted": w is not None, "tags": sorted(tags), "source": source}
    if g.types is not None:
        meta["type"] = g.types
    meta.update({"catalogue": f"{e['id']}@{e['variant']}", "fixture_sha256": fx, "licence": lic["spdx"],
                 "source_sha256": unit["sha256"]})
    return {"edges.csv": buf.getvalue().encode(), "meta.json": (json.dumps(meta, indent=2) + "\n").encode()}


def small_entries() -> list[dict]:
    """The pinned small catalogue entries. Every one is `adopted`, so its licence is an open
    licence of the catalogue (schema.py OPEN_LICENCES); the data stays under that licence
    (THIRD_PARTY_DATA.md) and its notice is written beside the committed fixtures
    (LICENCES.txt, `small_licences_text`)."""
    from catalogue import entries as E
    from catalogue.views import pinned
    return [e for e in E.load_all() if e["tier"] == "small" and pinned(e)]


SMALL_LICENCES_HEADER = [
    "Licences and attribution of the real networks among the small fixtures (fixtures/real_small_*).",
    "Each fixture is built from a file its publisher released under the licence below and stays",
    "under that licence (THIRD_PARTY_DATA.md); a fixture built from share-alike data (ODbL) is",
    "made available under that licence, with its notice. Each fixture's meta.json names its",
    "catalogue entry, licence and source hash.", ""]


def small_licences_text(out: Path) -> str:
    """The notice committed next to the real small fixtures: the catalogue's own notice text
    (catalogue/mirror.py licences_all) for the pinned small entries whose fixture is in `out`."""
    from catalogue.mirror import licences_all
    return licences_all([e for e in small_entries() if (out / e["id"]).is_dir()],
                        header=SMALL_LICENCES_HEADER)


def build_small(src: Path, out: Path, check: bool) -> int:
    """Write (or, with check, compare) the small-tier fixtures of the pinned small catalogue
    entries from their mirror units in `src`. Returns the number of problems."""
    from catalogue import entries as E
    from catalogue.schema import source_unit
    bad = 0
    for e in small_entries():
        if check and not (out / e["id"]).exists():
            # admission to the small corpus is a separate step (the manifests' undefined_on lists
            # and the oracle scripts must take the fixture): an entry not in `out` is not checked
            print(f"  {e['id']}: not in {out} (not admitted to the corpus)")
            continue
        f = src / E.mirror_name(e["id"], source_unit(e)["sha256"])
        if not f.is_file():
            print(f"  {e['id']}: no {f.name} in {src}")
            bad += 1
            continue
        try:
            parts = small_fixture(e, f.read_bytes())
        except RuntimeError as exc:
            print(f"  {e['id']}: {exc}")
            bad += 1
            continue
        d = out / e["id"]
        for name, data in parts.items():
            if check:
                if not (d / name).is_file() or (d / name).read_bytes() != data:
                    print(f"  {e['id']}/{name}: differs from the build from its pinned source")
                    bad += 1
            else:
                d.mkdir(parents=True, exist_ok=True)
                (d / name).write_bytes(data)
        print(f"  {e['id']}: {'checked' if check else 'written'}")
    notice = out / "LICENCES.txt"
    if check:
        if not notice.is_file() or notice.read_text() != small_licences_text(out):
            print(f"  {notice}: differs from the catalogue's notice of the small networks")
            bad += 1
    else:
        notice.write_text(small_licences_text(out))
    return bad


def survey() -> int:
    """Edge counts of the clickstream candidates for several click floors,
    to choose `min_clicks` for sources.yaml."""
    for s in sources():
        if s["kind"] != "clickstream" or not s.get("survey"):
            continue
        data = get(s["url"])
        for floor in s["survey"]:
            labels, edges, _, _ = parse_clickstream(data, dict(s, min_clicks=floor))
            print(f"  {s['name']} min_clicks={floor}: n={len(labels)} m={len(edges)} "
                  f"({len(data) / 1e6:.0f} MB)")
    return 0


def main() -> int:
    args = sys.argv[1:]
    if {"-h", "--help"} & set(args):
        print(__doc__.strip())
        return 0
    if "--survey" in args:
        return survey()
    if "--small" in args or "--check-small" in args:
        src = Path(args[args.index("--sources") + 1])
        out = Path(args[args.index("--out") + 1]) if "--out" in args else HARNESS / "fixtures"
        return 1 if build_small(src, out, "--check-small" in args) else 0
    import gen
    if "--licences-out" in args:
        i = args.index("--licences-out")
        Path(args[i + 1]).write_text(licences_text())
        return 0
    if "--sources" in args:
        i = args.index("--sources")
        src = Path(args[i + 1])
        tier_arg = args[args.index("--tier") + 1] if "--tier" in args else "mid,large"
        built, missing = [], {}
        for t in tier_arg.split(","):
            b, m = build_from_sources(src, t, gen.OUT, gen)
            built += b
            missing.update(m)
        print(f"{len(built)} real networks built from {src}")
        for k, v in sorted(missing.items()):
            print(f"  {k}: not built ({v})")
        return 0 if not missing else 1
    out_dir = None
    if "--mirror-out" in args:
        i = args.index("--mirror-out")
        out_dir = Path(args[i + 1])
        args = args[:i] + args[i + 2:]
    names = ensure(["mid", "large"], gen.OUT, [a for a in args if not a.startswith("--")] or None,
                   True)
    print(f"{len(names)} real networks in {gen.OUT}")
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        lock = load_lock()
        for name in names:
            data = (gen.OUT / "_cache" / (name + ".raw")).read_bytes()
            sha = hashlib.sha256(data).hexdigest()
            if sha != lock[name]["sha256"]:
                print(f"  {name}: cache does not match the lock; not published")
                return 1
            (out_dir / mirror_name(name, sha)).write_bytes(data)
            print(f"  {mirror_name(name, sha)}  {sha}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
