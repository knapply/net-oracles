#!/usr/bin/env python3
"""Validator of the catalogue entries (SCHEMA.md is the schema in words; this is the same
schema as checks).

    python3 schema.py            # every entry; exit 1 on any problem

`problems(entry, path)` lists what is wrong with one entry; `catalogue_problems(entries)` adds
the checks across entries (ids unique, a file per id, retired variants kept).
"""
from __future__ import annotations

import datetime as _dt
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from catalogue import entries as E  # noqa: E402
from catalogue.readers import PLANNED, READERS  # noqa: E402
from catalogue.tags import TAG_NAMES  # noqa: E402

STATUSES = ("adopted", "gated", "excluded", "retired")
JUDGED = ("now", "after_lock", "never")
REFERENCES = ("oracle", "regression")
ORIGINS = {"real": ("real", "realistic_synthetic"), "gen": ("generated",)}
# Licences under which a network may enter a release: public domain, CC0, CC BY (any version,
# no NC / ND / SA), ODbL (share-alike on the database, with its notice), MIT.
OPEN_LICENCES = {"CC0-1.0", "CC-BY-4.0", "CC-BY-3.0", "LicenseRef-CC-BY-unversioned", "ODbL-1.0", "MIT",
                 "LicenseRef-US-Government-Work", "LicenseRef-Public-Domain"}
SHARE_ALIKE = {"ODbL-1.0"}
DOMAINS = {"social", "biological", "technological", "information", "transport", "economic", "linguistic",
           "ecological", "infrastructure", "political_geography", "political", "demography", "spatial",
           "engineering", "trade"}
HEX64 = re.compile(r"^[0-9a-f]{64}$")
# no field may name the hosting repository's layout or tooling (portability)
FORBIDDEN = re.compile(r"harness/|\.github/|/workflows?\b|golden|oracle_|net-oracles", re.I)
TOP = {"id", "variant", "status", "judged", "reference", "origin", "title", "domain", "tier", "tier_history",
       "source", "licence", "derivation", "graph", "coverage_cells", "exclusion_reason", "notes",
       "retired_by", "oracle_notes"}


def _date(v) -> bool:
    if isinstance(v, _dt.date):
        return True
    try:
        _dt.date.fromisoformat(str(v)[:10])
        return True
    except ValueError:
        return False


def _strings(x, path=""):
    if isinstance(x, str):
        yield path, x
    elif isinstance(x, dict):
        for k, v in x.items():
            yield from _strings(v, f"{path}.{k}")
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from _strings(v, f"{path}[{i}]")


def problems(e: dict, path: Path | None = None) -> list[str]:
    out: list[str] = []
    i = e.get("id")
    p = E.parse_id(i)
    if p is None:
        return [f"{path}: id {i!r} is not <origin>_<tier>_<slug> (origin real|gen, tier small|mid|large|xlarge, slug [a-z0-9_]{{1,40}})"]
    prefix, id_tier, _ = p
    w = lambda msg: out.append(f"{i}: {msg}")  # noqa: E731
    if path is not None and path.name != f"{i}.yaml":
        w(f"file {path.name} is not {i}.yaml")
    for k in sorted(set(e) - TOP):
        w(f"unknown field {k!r}")
    if not E.VARIANT_RE.match(str(e.get("variant", ""))):
        w(f"variant {e.get('variant')!r} is not v<N>")
    st = e.get("status")
    if st not in STATUSES:
        w(f"status {st!r} not in {STATUSES}")
    if e.get("judged") not in JUDGED:
        w(f"judged {e.get('judged')!r} not in {JUDGED}")
    if e.get("reference") not in REFERENCES:
        w(f"reference {e.get('reference')!r} not in {REFERENCES}")
    if e.get("origin") not in ORIGINS[prefix]:
        w(f"origin {e.get('origin')!r} does not go with the id prefix {prefix!r}")
    tier = e.get("tier")
    if tier not in E.TIERS:
        w(f"tier {tier!r}")
    hist = e.get("tier_history") or []
    if tier != id_tier and not any(h.get("to") == tier for h in hist if isinstance(h, dict)):
        w(f"tier {tier!r} differs from the id's {id_tier!r} with no tier_history record")
    if not isinstance(e.get("title"), str) or not e["title"]:
        w("no title")
    for d in e.get("domain") or []:
        if d not in DOMAINS:
            w(f"domain {d!r} not in the vocabulary")
    if not e.get("domain"):
        w("no domain")
    if id_tier == "xlarge" and e.get("reference") != "regression":
        w("an xlarge entry holds regression values, not oracle-checked ones (reference: regression)")
    if id_tier in ("large", "xlarge") and e.get("judged") == "now" and e["id"] not in GRANDFATHERED_NOW:
        w("large and xlarge entries are judged after the lock")
    if st == "excluded":
        if not e.get("exclusion_reason"):
            w("excluded without exclusion_reason")
        if e.get("judged") != "never":
            w("an excluded entry is never judged (judged: never)")
    if st == "gated" and e.get("judged") == "now":
        w("a gated entry (licence not confirmed) cannot be judged now")
    for where, s in _strings(e):
        if FORBIDDEN.search(s):
            w(f"{where.lstrip('.')} names the hosting repository's layout or tooling ({s[:60]!r})")

    src = e.get("source") or {}
    lic = e.get("licence") or {}
    der = e.get("derivation") or {}
    for k in ("publisher", "landing_url", "files"):
        if k not in src:
            w(f"source.{k} missing")
    if src.get("doi") and not re.match(r"^10\.\d{4,}/\S+$", str(src["doi"])):
        w(f"source.doi {src['doi']!r} is not a DOI")
    for k in ("spdx", "statement", "evidence_url", "share_alike", "attribution", "citation_keys", "notices"):
        if k not in lic:
            w(f"licence.{k} missing")
    spdx = lic.get("spdx")
    if bool(lic.get("share_alike")) != (spdx in SHARE_ALIKE):
        w(f"licence.share_alike {lic.get('share_alike')!r} does not match {spdx}")
    if spdx in SHARE_ALIKE and not lic.get("notices"):
        w("a share-alike licence needs its notice in licence.notices")
    if spdx == "MIT" and not all(any(k in n for n in lic.get("notices") or []) for k in ("opyright line", "Permission is hereby granted")):
        w("the MIT licence asks for its copyright line and permission text with every copy: licence.notices gives both, "
          "or says that the copyright line is not known")
    for k in ("converter", "converter_version", "params", "steps", "fixture_sha256"):
        if k not in der:
            w(f"derivation.{k} missing")
    conv = der.get("converter")
    if conv not in READERS and conv not in PLANNED:
        w(f"derivation.converter {conv!r} is not a reader")
    for c in e.get("coverage_cells") or []:
        if c not in TAG_NAMES:
            w(f"coverage cell {c!r} is not a tag")

    if st == "adopted":
        if spdx not in OPEN_LICENCES:
            w(f"adopted under {spdx!r}, not an open licence of the catalogue")
        for k in ("evidence_quote", "evidence_sha256", "evidence_retrieved", "verified"):
            if not lic.get(k):
                w(f"adopted without licence.{k} (confirm the licence on its source page)")
        if lic.get("evidence_sha256") and not HEX64.match(str(lic["evidence_sha256"])):
            w("licence.evidence_sha256 is not a sha256")
        if lic.get("verified") and not _date(lic["verified"]):
            w("licence.verified is not a date")
        if not lic.get("attribution"):
            w("adopted without licence.attribution")

    pinned = st in ("adopted", "retired") and e.get("judged") == "now"
    files = src.get("files") or []
    if pinned:
        if not files:
            w("judged now without source files")
        if conv not in READERS:
            w(f"judged now with converter {conv!r}, which has no reader yet")
        elif der.get("converter_version") != READERS[conv][1]:
            w(f"derivation.converter_version {der.get('converter_version')!r} is not the reader's {READERS[conv][1]}"
              " (rebuild: a reader change needs a new variant when fixture_sha256 changes)")
        if not HEX64.match(str(der.get("fixture_sha256") or "")):
            w("judged now without derivation.fixture_sha256")
    names = set()
    for k, f in enumerate(files):
        for key in ("name", "url"):
            if not f.get(key):
                w(f"source.files[{k}].{key} missing")
        if f.get("name") in names:
            w(f"source.files[{k}].name {f.get('name')!r} repeated")
        names.add(f.get("name"))
        if "/" in str(f.get("name", "")) or "\t" in str(f.get("name", "")):
            w(f"source.files[{k}].name {f.get('name')!r} holds a slash or a tab")
        if pinned or f.get("sha256"):
            if not HEX64.match(str(f.get("sha256") or "")):
                w(f"source.files[{k}].sha256 missing or malformed")
            if not isinstance(f.get("bytes"), int) or f["bytes"] <= 0:
                w(f"source.files[{k}].bytes missing")
            if not _date(f.get("retrieved")):
                w(f"source.files[{k}].retrieved missing")
    unit = source_unit(e)
    if pinned and unit is not None:
        if not HEX64.match(str(unit.get("sha256") or "")):
            w("the mirror unit (bundle) has no sha256")
        elif unit.get("mirror") != E.mirror_name(i, unit["sha256"]):
            w(f"mirror name {unit.get('mirror')!r} is not {E.mirror_name(i, unit['sha256'])}")
    if len(files) > 1 and pinned and not src.get("bundle"):
        w("several source files and no source.bundle")

    g = e.get("graph")
    if pinned:
        if not isinstance(g, dict):
            w("judged now without the graph block")
        else:
            for k in ("nodes", "edge_rows", "directed", "weights", "layers", "modes", "node_attributes",
                      "id_kind", "tags"):
                if k not in g:
                    w(f"graph.{k} missing")
            tg = set(g.get("tags") or [])
            for t in sorted(tg - TAG_NAMES):
                w(f"graph.tags: unknown tag {t!r}")
            for c in e.get("coverage_cells") or []:
                if c not in tg:
                    w(f"coverage cell {c!r} is not among the computed tags")
            if f"size_{tier}" not in tg:
                w(f"graph.tags lacks size_{tier}")
    if st == "retired" and not e.get("retired_by"):
        w("retired without retired_by (the id@variant that replaces it)")
    return out


# entries already judged before the tier rule: the large clickstream fixtures of the first release
GRANDFATHERED_NOW = {"real_large_clickstream_ukwiki", "real_large_clickstream_plwiki",
                     "real_large_clickstream_svwiki"}


def source_unit(e: dict) -> dict | None:
    """What the mirror holds for an entry: the single source file, or the bundle of several."""
    src = e.get("source") or {}
    files = src.get("files") or []
    if len(files) == 1:
        f = files[0]
        return {"sha256": f.get("sha256"), "bytes": f.get("bytes"), "mirror": f.get("mirror")}
    if len(files) > 1:
        return src.get("bundle")
    return None


def catalogue_problems(items: list[tuple[Path, dict]]) -> list[str]:
    out = []
    seen = {}
    for path, e in items:
        out += problems(e, path)
        i = e.get("id")
        if i in seen:
            out.append(f"{i}: defined in {seen[i]} and {path}")
        seen[i] = path
    return out


def main() -> int:
    items = [(p, E.load(p)) for p in E.paths()]
    out = catalogue_problems(items)
    for line in out:
        print(line)
    print(f"{len(items)} entries, {len(out)} problems")
    return 1 if out else 0


if __name__ == "__main__":
    sys.exit(main())
