#!/usr/bin/env python3
"""Views generated from the catalogue entries; the entries are the only source.

    python3 views.py           # write the views
    python3 views.py --check   # exit 1 when a committed view differs from the entries

- ../sources.yaml: the sized networks (mid and large, adopted, judged now, pinned) in the shape
  the sized build reads (id = variant, name = catalogue id, kind = converter, url, description,
  licence, cite; params, files and notice where needed). Its `mirror:` line, the one place the
  base address of the verified copies is written, is kept as it is.
- ../sources.lock.json: the pin of each of those networks (sha256 and bytes of its mirror
  unit, n, m, directed, weighted, url, licence, and a repin's record), as the judge reads it.
  One key of it is not an entry's: `graph_sha256`, the digest of the graph the sized reader makes of
  the pinned file, which ../fetch.py records at the first build. It is kept for as long as the
  pinned file is the same (a view written without it would unbind every real network from its
  graph), and dropped with a repin, after which the next build records the new one.
- catalogue.lock.json: every pinned entry, id@variant -> mirror unit, source files and
  fixture_sha256 (what the sized-sources mirror publishes and verifies).
- CATALOGUE.md: the adopted list, tier by tier, with status, licence and what each is for.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from catalogue import entries as E  # noqa: E402
from catalogue.schema import source_unit  # noqa: E402

HERE = Path(__file__).resolve().parent
SIZES = HERE.parent
SOURCES = SIZES / "sources.yaml"
LOCK = SIZES / "sources.lock.json"
CAT_LOCK = HERE / "catalogue.lock.json"
LIST = HERE / "CATALOGUE.md"
SIZED_TIERS = ("mid", "large")
TIER_ORDER = {t: k for k, t in enumerate(E.TIERS)}
# the first five networks keep their place at the head of their tier in sources.yaml
LEGACY = ["real_mid_us_counties", "real_mid_openflights_routes", "real_large_clickstream_ukwiki",
          "real_large_clickstream_plwiki", "real_large_clickstream_svwiki"]
HEADER = """\
# Real networks of the sized tier, fetched by sizes/fetch.py.
# Each entry names the licence under which its source publishes the data
# (and where): only public-domain and open data are used. `id` changes when
# the entry's meaning changes (it is part of the fixture's identity); the
# file hash is pinned in sources.lock.json. `survey` lists click floors for
# `fetch.py --survey`, which prints the network sizes they give.
# Generated from the catalogue entries (sizes/catalogue/entries/, views.py):
# edit an entry, not this list. Only the `mirror:` line is kept from here.
# Verified copies of the pinned files, published as assets of the release
# `sized-sources` (workflow sized-sources): fetch.py reads them first, so a
# source that republishes a file under the same address cannot change a
# fixture. Asset names: NAME-<first 16 hex of the sha256>.raw.
"""


def pinned(e: dict) -> bool:
    u = source_unit(e)
    return (e["status"] == "adopted" and e["judged"] == "now" and u is not None and bool(u.get("sha256"))
            and bool(e["derivation"].get("fixture_sha256")))


def order(e: dict):
    return (TIER_ORDER[e["tier"]], LEGACY.index(e["id"]) if e["id"] in LEGACY else len(LEGACY), e["id"])


def sized(es: list[dict]) -> list[dict]:
    return sorted((e for e in es if e["tier"] in SIZED_TIERS and pinned(e)), key=order)


def url_of(e: dict) -> str:
    fl = e["source"]["files"]
    return fl[0]["url"] if len(fl) == 1 else e["source"]["landing_url"]


def _q(s: str) -> str:
    """A YAML scalar as the hand-written list wrote it: plain when safe, else quoted."""
    out = yaml.safe_dump(s, allow_unicode=True, width=10 ** 6).strip()
    return out[:-4].rstrip() if out.endswith("\n...") else out.removesuffix("...").rstrip()


def sources_yaml(es: list[dict]) -> str:
    mirror = (yaml.safe_load(SOURCES.read_text()) or {}).get("mirror", "")
    out = [HEADER + f"mirror: {mirror}", "networks:"]
    for e in sized(es):
        s = e["source"]
        lines = [f"  - id: {e['variant']}", f"    name: {e['id']}", f"    tier: {e['tier']}",
                 f"    kind: {e['derivation']['converter']}", f"    url: {_q(url_of(e))}",
                 f"    description: {_q(e['title'])}", f"    licence: {_q(e['licence']['statement'])}",
                 f"    cite: {_q(e['licence']['attribution'])}"]
        params = dict(e["derivation"].get("params") or {})
        survey = params.pop("survey", None)
        if survey:
            lines.append(f"    survey: {json.dumps(survey)}")
        if params:
            lines.append(f"    params: {json.dumps(params, ensure_ascii=False, sort_keys=True)}")
        if len(s["files"]) > 1:
            lines.append("    files:")
            for f in s["files"]:
                lines.append(f"      - {json.dumps({k: f[k] for k in ('name', 'url', 'sha256', 'bytes')}, ensure_ascii=False)}")
        if e["licence"].get("notices") and e["id"] not in LEGACY:   # the first networks' notices: fetch.NOTICES
            lines.append(f"    notice: {_q(' '.join(e['licence']['notices']))}")
        out.append("\n".join(lines))
    return "\n\n".join(out[:2]) .replace("\n\nnetworks:", "\nnetworks:") + "\n" + "\n\n".join(out[2:]) + "\n"


REPIN = ("previous_sha256", "repin_reason", "repinned")


def lock_json(es: list[dict], have: dict | None = None) -> str:
    """The lock; `have` is the lock as committed, whose graph_sha256 (recorded by ../fetch.py, not
    by an entry) stays with every network whose pinned file is still the same."""
    if have is None:
        have = json.loads(LOCK.read_text()) if LOCK.exists() else {}
    lock = {}
    for e in sized(es):
        u = source_unit(e)
        g = e["graph"]
        entry = {"bytes": u["bytes"], "directed": g["directed"], "licence": e["licence"]["statement"],
                 "m": g["edge_rows"], "n": g["nodes"], "sha256": u["sha256"], "url": url_of(e),
                 "weighted": g["weights"] is not None}
        f0 = e["source"]["files"][0] if len(e["source"]["files"]) == 1 else e["source"].get("bundle", {})
        for k in REPIN:
            if f0.get(k):
                entry[k] = f0[k]
        old = have.get(e["id"]) or {}
        if old.get("graph_sha256") and old.get("sha256") == entry["sha256"]:
            entry["graph_sha256"] = old["graph_sha256"]
        lock[e["id"]] = entry
    return json.dumps(lock, indent=1, sort_keys=True) + "\n"


def catalogue_lock(es: list[dict]) -> str:
    out = {}
    for e in sorted(es, key=order):
        if not pinned(e):
            continue
        u = source_unit(e)
        out[E.key(e)] = {"tier": e["tier"], "mirror": u["mirror"], "sha256": u["sha256"], "bytes": u["bytes"],
                         "files": [{k: f[k] for k in ("name", "sha256", "bytes")} for f in e["source"]["files"]],
                         "fixture_sha256": e["derivation"]["fixture_sha256"],
                         "spdx": e["licence"]["spdx"]}
    return json.dumps(out, indent=1, sort_keys=True, ensure_ascii=False) + "\n"


STATUS_WORDS = {
    ("adopted", "now"): "adopted, judged now",
    ("adopted", "after_lock"): "adopted, judged after the lock",
    ("gated", "after_lock"): "gated: licence to confirm, judged after the lock if confirmed",
    ("excluded", "never"): "excluded",
}


def catalogue_md(es: list[dict]) -> str:
    out = ["# The catalogue of real networks", "",
           "Generated by `views.py` from `entries/` (one file per network); do not edit. The schema is",
           "`SCHEMA.md`. Ids never change and are never reused; a change of meaning is a new variant.",
           "Large and xlarge entries are adopted now and judged after the lock; xlarge values are",
           "regression references (the candidate's earlier values and tools that can follow at that",
           "size), not oracle-checked values.", ""]
    for tier in E.TIERS:
        rows = [e for e in sorted(es, key=order) if e["tier"] == tier]
        out += [f"## {tier}", "", "| id | network | licence | status | n | m | coverage cells |",
                "|---|---|---|---|---|---|---|"]
        for e in rows:
            g = e.get("graph") or {}
            st = STATUS_WORDS.get((e["status"], e["judged"]), f"{e['status']}, {e['judged']}")
            if e["reference"] == "regression" and e["status"] == "adopted":
                st += "; regression values, not oracle-checked"
            if e["status"] == "excluded":
                st += f": {e.get('exclusion_reason', '')}"
            ver = " (confirmed " + str(e["licence"]["verified"]) + ")" if e["licence"].get("verified") else ""
            out.append(f"| `{e['id']}` | {e['title']} | {e['licence']['spdx']}{ver} | {st} | "
                       f"{g.get('nodes', '')} | {g.get('edge_rows', '')} | {', '.join(e.get('coverage_cells') or [])} |")
        out.append("")
    return "\n".join(out)


def render() -> dict[Path, str]:
    es = E.load_all()
    return {SOURCES: sources_yaml(es), LOCK: lock_json(es), CAT_LOCK: catalogue_lock(es), LIST: catalogue_md(es)}


def main(argv: list[str]) -> int:
    views = render()
    if "--check" in argv:
        bad = [p for p, text in views.items() if not p.exists() or p.read_text() != text]
        for p in bad:
            print(f"{p.name}: differs from the entries (run views.py)")
        return 1 if bad else 0
    for p, text in views.items():
        p.write_text(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
