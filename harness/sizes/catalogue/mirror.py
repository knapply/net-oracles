#!/usr/bin/env python3
"""The mirror: one verified unit per pinned network, named <id>-<first 16 hex of sha256>.raw
(the file, or the bundle of its files), whatever hosts it.

    python3 mirror.py --out DIR [--evidence DIR ...] [--licences FILE]

Writes the unit of every pinned entry (catalogue.lock.json) to DIR, taking each source file
from, in order: a `catalogue-evidence` artifact given with --evidence (matched by URL and
sha256), the published mirror (`mirror:` in ../sources.yaml), the source's own URL. Every file
must hash to its pin and every unit to the lock; anything else is refused and the run fails.
--licences writes the attribution and licence notice of every pinned network.
"""
from __future__ import annotations

import hashlib
import json
import sys
import urllib.request
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from catalogue import bundle, entries as E  # noqa: E402
from catalogue.schema import source_unit  # noqa: E402
from catalogue.views import pinned  # noqa: E402

HERE = Path(__file__).resolve().parent


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "net-oracles-catalogue/1"})
    with urllib.request.urlopen(req, timeout=900) as r:
        return r.read()


def mirror_base() -> str:
    return (yaml.safe_load((HERE.parent / "sources.yaml").read_text()) or {}).get("mirror", "")


def evidence_index(dirs: list[Path]) -> dict[tuple[str, str], Path]:
    out = {}
    for d in dirs:
        for r in json.loads((d / "index.json").read_text()):
            if r.get("saved") and r.get("sha256"):
                out[(r["url"], r["sha256"])] = d / r["saved"]
    return out


def unit_for(e: dict, ev: dict, base: str) -> bytes:
    u = source_unit(e)
    if base:
        try:
            data = get(base + u["mirror"])
            if sha(data) == u["sha256"] and len(data) == u["bytes"]:
                return data
        except Exception:  # noqa: BLE001
            pass
    got = []
    for f in e["source"]["files"]:
        p = ev.get((f["url"], f["sha256"]))
        data = p.read_bytes() if p is not None else get(f["url"])
        if sha(data) != f["sha256"] or len(data) != f["bytes"]:
            raise RuntimeError(f"{e['id']}: {f['name']} is not the pinned file (the source changed?)")
        got.append((f["name"], data))
    data = got[0][1] if len(got) == 1 else bundle.make(got)
    if sha(data) != u["sha256"] or len(data) != u["bytes"]:
        raise RuntimeError(f"{e['id']}: the unit does not hash to its pin")
    return data


def licences_all(es: list[dict], header: list[str] | None = None) -> str:
    out = header if header is not None else [
        "Licences and attribution of the real networks of the catalogue.",
        "Each .raw file is a verbatim copy of what its source publishes, or, for a network of",
        "several files, an uncompressed tar archive of verbatim copies; each is checked against",
        "the sha256 of its pin before it is published or used.", ""]
    for e in sorted(es, key=lambda x: x["id"]):
        if not pinned(e):
            continue
        u = source_unit(e)
        lic = e["licence"]
        out += [e["id"], f"  data:      {e['title']}",
                f"  source:    {e['source']['landing_url']}" + (f" (doi:{e['source']['doi']})" if e["source"].get("doi") else ""),
                f"  files:     {', '.join(f['name'] for f in e['source']['files'][:5])}"
                + (f" and {len(e['source']['files']) - 5} more" if len(e["source"]["files"]) > 5 else ""),
                f"  licence:   {lic['statement']} ({lic['spdx']}; {lic['evidence_url']})",
                f"  cite:      {lic['attribution']}", f"  asset:     {u['mirror']}  sha256 {u['sha256']}"]
        for n in lic.get("notices") or []:
            out.append(f"  notice:    {n}")
        out.append("")
    return "\n".join(out)


def main(argv: list[str]) -> int:
    args = argv[1:]
    out, ev_dirs, lic_out = None, [], None
    it = iter(args)
    for a in it:
        if a == "--out":
            out = Path(next(it))
        elif a == "--evidence":
            ev_dirs.append(Path(next(it)))
        elif a == "--licences":
            lic_out = Path(next(it))
    es = E.load_all()
    if lic_out is not None:
        lic_out.write_text(licences_all(es))
    if out is None:
        return 0
    out.mkdir(parents=True, exist_ok=True)
    ev = evidence_index(ev_dirs)
    base = mirror_base()
    bad = 0
    for e in es:
        if not pinned(e):
            continue
        try:
            data = unit_for(e, ev, base)
        except Exception as exc:  # noqa: BLE001
            print(f"  {e['id']}: {exc}")
            bad += 1
            continue
        (out / source_unit(e)["mirror"]).write_bytes(data)
        print(f"  {source_unit(e)['mirror']}  {len(data)} bytes")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
