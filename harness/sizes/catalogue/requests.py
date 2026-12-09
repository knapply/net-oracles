#!/usr/bin/env python3
"""The fetch list of the `catalogue-evidence` workflow, from the catalogue's entries: every
licence evidence URL, and the source files of the tiers asked for.

    python3 requests.py [--raw-tiers small,mid] > requests.yaml
"""
from __future__ import annotations

import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from catalogue import entries  # noqa: E402


def requests(raw_tiers: set[str]) -> list[dict]:
    out, seen = [], set()

    def add(req: dict) -> None:
        if req["url"] not in seen:
            seen.add(req["url"])
            out.append(req)

    for e in entries.load_all():
        lic = e.get("licence") or {}
        for i, url in enumerate([lic.get("evidence_url")] + list(lic.get("more_evidence_urls") or [])):
            if url:
                add({"key": f"{e['id']}.licence.{i}", "url": url, "kind": "page"})
        if e.get("tier") in raw_tiers and e.get("status") in ("adopted", "gated"):
            for i, f in enumerate((e.get("source") or {}).get("files") or []):
                add({"key": f"{e['id']}.raw.{i}", "url": f["url"], "kind": "raw",
                     "max_bytes": 400_000_000, **({"accept": f["accept"]} if f.get("accept") else {})})
    return out


def main(argv: list[str]) -> int:
    tiers = set()
    if "--raw-tiers" in argv:
        tiers = {t for t in argv[argv.index("--raw-tiers") + 1].split(",") if t}
    sys.stdout.write(yaml.safe_dump(requests(tiers), sort_keys=False, allow_unicode=True))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
