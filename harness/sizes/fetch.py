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
     (the lock entry's name) and `source_sha256` (the file's hash), which the
     judge's sized admission checks against the lock).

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
reported and left out; its goldens are then not compared.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HARNESS = HERE.parent
sys.path.insert(0, str(HARNESS))
sys.path.insert(0, str(HERE))

import catalogue  # noqa: E402  (provenance, pins, parsers, download, verification: no oracle code)
from catalogue import (LOCK, PARSERS, get, licences_text, load_lock, mirror_name,  # noqa: E402,F401
                       parse_clickstream, sources, verify_bytes)


def real_meta(s: dict, sha: str) -> dict:
    """The meta.json keys that tie a real fixture to its pinned source file."""
    return {"spec": f"{s['id']}:{sha}", "licence": s["licence"], "url": s["url"],
            "pinned_source": s["name"], "source_sha256": sha}


def write_real(s: dict, data: bytes, sha: str, out: Path, gen):
    labels, edges, weights, directed = PARSERS[s["kind"]](data, s)
    n = len(labels)
    source = f"{s['description']} ({s['url']}); licence: {s['licence']}; cite: {s['cite']}"
    meta = gen.write_fixture(out, s["name"], s["tier"], n, edges, directed, weights, None, source,
                             real_meta(s, sha))
    return meta, n, edges, weights, directed


def build_pinned(s: dict, data: bytes, pinned: dict | None, out: Path, gen) -> dict:
    """A real fixture from the bytes of its source file, only if the file is the pinned one:
    its sha256 and the network it parses to (n, m, directed, weighted) must equal the lock
    entry. Nothing is written otherwise."""
    sha = verify_bytes(s, data, pinned)
    labels, edges, weights, directed = PARSERS[s["kind"]](data, s)
    got = (len(labels), len(edges), directed, weights is not None)
    want = (pinned["n"], pinned["m"], pinned["directed"], pinned["weighted"])
    if got != want:
        raise RuntimeError(f"{s['name']}: parses to (n, m, directed, weighted) {got}, the lock has {want}")
    return write_real(s, data, sha, out, gen)[0]


def fetch_one(s: dict, lock: dict, cache: Path, out: Path, gen) -> bool:
    name = s["name"]
    pinned = lock.get(name)
    data = catalogue.download(s, cache, pinned)
    sha = hashlib.sha256(data).hexdigest()
    if pinned and pinned["sha256"] != sha:
        raise RuntimeError(f"hash {sha} differs from sources.lock.json ({pinned['sha256']}): "
                           "the source changed")
    meta, n, edges, weights, directed = write_real(s, data, sha, out, gen)
    entry = dict(pinned or {})     # keeps a repin's record (previous_sha256, repinned, reason)
    entry.update({"sha256": sha, "bytes": len(data), "n": n, "m": len(edges),
                  "directed": directed, "weighted": weights is not None, "url": s["url"],
                  "licence": s["licence"]})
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
        except Exception as exc:  # noqa: BLE001
            print(f"  {name}: not available here ({type(exc).__name__}: {exc})")
    return names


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
