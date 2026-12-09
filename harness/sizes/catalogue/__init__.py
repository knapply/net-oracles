"""The catalogue of the real networks of the sized tier: what each is, where it comes from, under
which licence, how its file is verified, and how the file is read into a network. No oracle and no
judging code is here (nothing imports gen, sized or the manifest), so this module, sources.yaml and
sources.lock.json can move to a data repository of their own.

- sources.yaml: one entry per network (id, name, tier, kind, url, description, licence, cite) and
  `mirror:`, the only place the base address of the verified copies is written;
- sources.lock.json: the pin of each network (sha256, bytes, n, m, directed, weighted, url, licence);
- raw copies are named <name>-<first 16 hex of the sha256>.raw: the name and the hash do not depend
  on where the copies are hosted, so moving them changes `mirror:` only;
- download() reads a copy from the mirror first and the source's own address second, and
  verify_bytes() refuses a file that is not the pinned one.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import urllib.request
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent.parent     # harness/sizes: sources.yaml and the lock
CATALOGUE = Path(__file__).resolve().parent      # this package: entries, schema, readers

LOCK = HERE / "sources.lock.json"



def get(url: str, timeout: int = 900) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "net-oracles-sizes"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


# ------------------------------------------------------------------- parsers
# Each returns (labels, edges over label indices, weights or None, directed).

def index_of(pairs):
    """Nodes numbered by sorted label."""
    labels = sorted({x for p in pairs for x in p})
    pos = {x: i for i, x in enumerate(labels)}
    return labels, [(pos[a], pos[b]) for a, b in pairs]


def parse_census_adjacency(data: bytes, s: dict):
    """US Census Bureau county adjacency file: tab separated, quoted names,
    a county's neighbours on following lines with the first two fields
    empty; every county lists itself first. One undirected edge per
    adjacent pair."""
    pairs, current = set(), None
    for row in csv.reader(io.StringIO(data.decode("utf-8", "replace")), delimiter="\t"):
        if len(row) < 4:
            continue
        if row[1].strip():
            current = row[1].strip()
        nbr = row[3].strip()
        if current and nbr and nbr != current:
            pairs.add((min(current, nbr), max(current, nbr)))
    labels, edges = index_of(sorted(pairs))
    return labels, edges, None, False


def parse_openflights_routes(data: bytes, s: dict):
    """OpenFlights routes.dat: airline, airline id, source airport, source
    id, destination airport, destination id, codeshare, stops, equipment.
    One directed edge per route row (airlines flying the same pair give
    parallel edges), airports by code."""
    pairs = []
    for row in csv.reader(io.StringIO(data.decode("utf-8", "replace"))):
        if len(row) >= 6 and row[2] and row[4] and row[2] != "\\N" and row[4] != "\\N":
            pairs.append((row[2], row[4]))
    labels, edges = index_of(pairs)
    return labels, edges, None, True


def parse_clickstream(data: bytes, s: dict):
    """Wikimedia Clickstream: prev, curr, type, n (the data set lists
    pairs with at least 10 clicks). Directed edges from article to article
    (type "link") with at least `min_clicks` clicks (default 1), weighted by
    the number of clicks."""
    pairs, weights = [], []
    floor = int(s.get("min_clicks", 1))
    with gzip.open(io.BytesIO(data), "rt", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            parts = line.rstrip("\n").split("\t")
            if len(parts) == 4 and parts[2] == "link" and int(parts[3]) >= floor:
                pairs.append((parts[0], parts[1]))
                weights.append(float(parts[3]))
    labels, edges = index_of(pairs)
    return labels, edges, weights, True


PARSERS = {"census_adjacency": parse_census_adjacency,
           "openflights_routes": parse_openflights_routes,
           "clickstream": parse_clickstream}


# ------------------------------------------------------------------- driver

def load_lock() -> dict:
    try:
        return json.loads(LOCK.read_text())
    except (OSError, ValueError):
        return {}


def sources() -> list[dict]:
    return (yaml.safe_load((HERE / "sources.yaml").read_text()) or {}).get("networks", [])


def mirror_name(name: str, sha: str) -> str:
    """The release asset that holds the verified copy of a source file."""
    return f"{name}-{sha[:16]}.raw"


def mirror() -> str:
    return (yaml.safe_load((HERE / "sources.yaml").read_text()) or {}).get("mirror", "")


def download(s: dict, cache: Path, pinned: dict | None = None) -> bytes:
    cache.mkdir(parents=True, exist_ok=True)
    path = cache / (s["name"] + ".raw")
    if not path.exists():
        data = None
        if pinned and mirror():
            try:
                data = get(mirror() + mirror_name(s["name"], pinned["sha256"]))
                if hashlib.sha256(data).hexdigest() != pinned["sha256"]:
                    print(f"  {s['name']}: the published copy does not match the lock; trying the source")
                    data = None
            except Exception as exc:  # noqa: BLE001
                print(f"  {s['name']}: no published copy ({type(exc).__name__}); trying the source")
                data = None
        path.write_bytes(data if data is not None else get(s["url"]))
    return path.read_bytes()

def verify_bytes(s: dict, data: bytes, pinned: dict | None) -> str:
    """The sha256 of `data` when it is the pinned file of network `s` (its hash and size), else
    RuntimeError."""
    if not pinned:
        raise RuntimeError(f"{s['name']}: not in sources.lock.json")
    sha = hashlib.sha256(data).hexdigest()
    if sha != pinned["sha256"] or len(data) != pinned["bytes"]:
        raise RuntimeError(f"{s['name']}: sha256 {sha} is not the pinned {pinned['sha256']}")
    return sha


NOTICES = {
    "openflights_routes": (
        "Contains information from the OpenFlights.org route database, which is made available "
        "under the Open Database License 1.0 (https://opendatacommons.org/licenses/odbl/1-0/). "
        "Any rights in individual contents of the database are licensed under the Database "
        "Contents License 1.0 (https://opendatacommons.org/licenses/dbcl/1-0/). The file is an "
        "unmodified copy of routes.dat; a fixture derived from it is a derivative database and "
        "stays under the same terms (share-alike), with this attribution."),
    "census_adjacency": (
        "A work of the US Government (17 U.S.C. 105): no copyright in the United States. "
        "Source: US Census Bureau. The file is an unmodified copy."),
    "clickstream": (
        "Released under CC0 1.0 (https://creativecommons.org/publicdomain/zero/1.0/) by the "
        "Wikimedia Foundation. The file is an unmodified copy."),
}


def licences_text(only: list[str] | None = None) -> str:
    """Attribution and licence notices of the real networks (LICENCES.txt of the mirror release
    and of a sized asset that holds them)."""
    lock = load_lock()
    out = ["Licences and attribution of the real networks of the net-oracles sized tier.",
           "Each file is a verbatim copy of what its source publishes, checked against the",
           "sha256 in harness/sizes/sources.lock.json before it is published or used.", ""]
    for s in sources():
        if only is not None and s["name"] not in only:
            continue
        out += [f"{s['name']}", f"  data:      {s['description']}", f"  source:    {s['url']}",
                f"  licence:   {s['licence']}", f"  cite:      {s['cite']}",
                f"  sha256:    {lock.get(s['name'], {}).get('sha256', '(not pinned)')}",
                f"  notice:    {NOTICES[s['kind']]}", ""]
    return "\n".join(out)
