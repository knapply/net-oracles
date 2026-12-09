#!/usr/bin/env python3
"""Pin and build catalogue entries from fetched files; check them.

    python3 pin.py --evidence DIR [--evidence DIR ...] [--mirror-out DIR] [ID ...]
        Record what a `catalogue-evidence` run fetched (DIR holds its index.json and files/):
        the licence evidence (page sha256, retrieval date, and `verified` when the entry's
        quote is on the page), and, for entries judged now, each source file's sha256, bytes
        and retrieval date (a file already pinned must hash to its pin: a different file is an
        error, the source changed). Then build each fully pinned entry: the bundle of several
        files, the reader's Graph, fixture_sha256 and the graph block (counts, kinds, tags).
        --mirror-out writes the verified mirror units (<id>-<sha16>.raw) to DIR.

    python3 pin.py --check DIR [ID ...]
        Rebuild every pinned entry whose mirror unit is in DIR (mirror layout) and compare the
        result with the entry (fixture_sha256 and the graph block); exit 1 on a difference.

No oracle or judging code: only this package.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from catalogue import bundle, entries as E, licence, readers  # noqa: E402
from catalogue.graph import fixture_sha256  # noqa: E402
from catalogue.schema import source_unit  # noqa: E402
from catalogue.tags import tags  # noqa: E402


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def load_evidence(dirs: list[Path]) -> dict[str, tuple[dict, Path]]:
    """URL -> (record, its evidence directory), the last successful record of each URL."""
    out = {}
    for d in dirs:
        for r in json.loads((d / "index.json").read_text()):
            if r.get("status") == 200 and r.get("saved"):
                out[r["url"]] = (r, d)
    return out


def graph_block(e: dict, g) -> dict:
    w = None
    if g.weights is not None:
        ints = all(isinstance(x, int) or float(x).is_integer() for x in g.weights)
        w = {"name": g.weight_name, "type": "integer" if ints else "real",
             "min": min(g.weights) if g.weights else None, "max": max(g.weights) if g.weights else None,
             "zeros": sum(1 for x in g.weights if x == 0), "negatives": sum(1 for x in g.weights if x < 0)}
    layers = sorted(set(g.edge_columns["layer"]), key=str) if "layer" in g.edge_columns else None
    modes = None
    if g.types is not None:
        modes = {"sizes": [g.types.count(0), g.types.count(1)], "hyperedge_mode": g.hyperedge_mode}
    id_kind = "integer" if g.ids and all(x.isascii() and x.lstrip("-").isdigit() for x in g.ids) else "string"
    return {"nodes": g.n, "edge_rows": g.m, "directed": g.directed, "weights": w, "layers": layers,
            "modes": modes, "node_attributes": sorted(g.node_columns),
            "edge_attributes": sorted(c for c in g.edge_columns if c != "layer"), "id_kind": id_kind,
            "tags": tags(g, e["tier"])}


def build(e: dict, files: dict[str, bytes]):
    der = e["derivation"]
    g = readers.read(der["converter"], files, der.get("params") or {})
    return g, fixture_sha256(g), graph_block(e, g)


def unit_bytes(e: dict, files: dict[str, bytes]) -> bytes:
    fl = e["source"]["files"]
    if len(fl) == 1:
        return files[fl[0]["name"]]
    return bundle.make([(f["name"], files[f["name"]]) for f in fl])


def pin(e: dict, ev: dict, mirror_out: Path | None) -> list[str]:
    notes = []
    lic = e["licence"]
    rec = ev.get(lic.get("evidence_url") or "")
    if rec:
        r, d = rec
        page = (d / r["saved"]).read_bytes()
        if sha(page) != r["sha256"]:
            raise RuntimeError(f"{e['id']}: stored evidence page does not hash to its record")
        if lic.get("evidence_quote") and licence.quote_found(page, lic["evidence_quote"]):
            lic["evidence_sha256"] = r["sha256"]
            lic["evidence_retrieved"] = r["retrieved"]
            lic["verified"] = r["retrieved"][:10]
        else:
            notes.append(f"licence quote not found on {lic['evidence_url']}")
    elif lic.get("evidence_url"):
        notes.append("no evidence page fetched")
    if not (e["status"] == "adopted" and e["judged"] == "now"):
        return notes
    files = {}
    for f in e["source"]["files"]:
        rec = ev.get(f["url"])
        if not rec:
            notes.append(f"{f['name']}: not fetched")
            continue
        r, d = rec
        data = (d / r["saved"]).read_bytes()
        if sha(data) != r["sha256"]:
            raise RuntimeError(f"{e['id']}: stored {f['name']} does not hash to its record")
        if f.get("sha256") and f["sha256"] != r["sha256"]:
            notes.append(f"{f['name']}: fetched sha256 {r['sha256'][:16]} is not the pinned {f['sha256'][:16]} (source changed; pin kept)")
            continue
        if not f.get("sha256"):
            f.update(sha256=r["sha256"], bytes=r["bytes"], retrieved=r["retrieved"][:10])
        files[f["name"]] = data
    if len(files) != len(e["source"]["files"]):
        return notes
    finish(e, files, mirror_out)
    return notes


def finish(e: dict, files: dict[str, bytes], mirror_out: Path | None) -> None:
    fl = e["source"]["files"]
    unit = unit_bytes(e, files)
    if len(fl) == 1:
        fl[0]["mirror"] = E.mirror_name(e["id"], fl[0]["sha256"])
    else:
        b = {"format": "ustar, verbatim members in file order, mode 0644, owner 0, mtime 0",
             "sha256": sha(unit), "bytes": len(unit)}
        old = e["source"].get("bundle")
        if old and old.get("sha256") and old["sha256"] != b["sha256"]:
            raise RuntimeError(f"{e['id']}: bundle sha256 changed")
        b["mirror"] = E.mirror_name(e["id"], b["sha256"])
        e["source"]["bundle"] = b
    g, fx, gb = build(e, files)
    der = e["derivation"]
    der["converter_version"] = readers.READERS[der["converter"]][1]
    der["fixture_sha256"] = fx
    e["graph"] = gb
    if mirror_out is not None:
        mirror_out.mkdir(parents=True, exist_ok=True)
        (mirror_out / E.mirror_name(e["id"], sha(unit))).write_bytes(unit)


def check(e: dict, src: Path) -> list[str]:
    """Differences between an entry and a rebuild from its mirror unit in `src`."""
    unit = source_unit(e)
    if not unit or not unit.get("sha256"):
        return []
    p = src / E.mirror_name(e["id"], unit["sha256"])
    if not p.is_file():
        return [f"{e['id']}: no {p.name} in {src}"]
    data = p.read_bytes()
    if sha(data) != unit["sha256"] or len(data) != unit["bytes"]:
        return [f"{e['id']}: {p.name} is not the pinned file"]
    files = bundle.unpack(e["source"]["files"], data)
    g, fx, gb = build(e, files)
    out = []
    if fx != e["derivation"].get("fixture_sha256"):
        out.append(f"{e['id']}: fixture_sha256 {fx} is not the entry's {e['derivation'].get('fixture_sha256')}")
    if gb != e.get("graph"):
        diff = sorted(k for k in gb if gb[k] != (e.get("graph") or {}).get(k))
        out.append(f"{e['id']}: graph block differs in {diff}")
    return out


def main(argv: list[str]) -> int:
    args = argv[1:]
    ev_dirs, mirror_out, check_dir, ids = [], None, None, []
    it = iter(args)
    for a in it:
        if a == "--evidence":
            ev_dirs.append(Path(next(it)))
        elif a == "--mirror-out":
            mirror_out = Path(next(it))
        elif a == "--check":
            check_dir = Path(next(it))
        else:
            ids.append(a)
    if check_dir is not None:
        out = []
        for e in E.load_all():
            if (not ids or e["id"] in ids) and e["status"] in ("adopted", "retired") and e["judged"] == "now":
                out += check(e, check_dir)
        for line in out:
            print(line)
        return 1 if out else 0
    ev = load_evidence(ev_dirs)
    for e in E.load_all():
        if ids and e["id"] not in ids:
            continue
        try:
            notes = pin(e, ev, mirror_out)
        except Exception as exc:  # noqa: BLE001
            notes = [f"not built: {type(exc).__name__}: {exc}"]
        E.save(e)
        g = e.get("graph") or {}
        print(f"{e['id']:<40} {e['status']:<8} verified={e['licence'].get('verified')} "
              f"n={g.get('nodes')} m={g.get('edge_rows')} " + "; ".join(notes))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
