"""Catalogue entries: one YAML file per network, entries/<id>.yaml (the schema is SCHEMA.md,
the checks schema.py). Loading and id rules only; nothing here touches the network."""
from __future__ import annotations

import re
from pathlib import Path

import yaml

DIR = Path(__file__).resolve().parent / "entries"

TIERS = ("small", "mid", "large", "xlarge")
ID_RE = re.compile(r"^(real|gen)_(small|mid|large|xlarge)_([a-z0-9_]{1,40})$")
VARIANT_RE = re.compile(r"^v[1-9][0-9]*$")


def parse_id(i: str) -> tuple[str, str, str] | None:
    """(origin prefix, tier, slug) of a well-formed id, else None."""
    m = ID_RE.match(i or "")
    return (m.group(1), m.group(2), m.group(3)) if m else None


def key(e: dict) -> str:
    """The fixture key of an entry: <id>@<variant>."""
    return f"{e['id']}@{e['variant']}"


def mirror_name(i: str, sha: str) -> str:
    """The host-independent name of a verified raw file: <id>-<first 16 hex of sha256>.raw."""
    return f"{i}-{sha[:16]}.raw"


def load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def paths() -> list[Path]:
    return sorted(DIR.glob("*.yaml"))


def load_all() -> list[dict]:
    return [load(p) for p in paths()]


def by_id() -> dict[str, dict]:
    return {e["id"]: e for e in load_all()}


def dump(e: dict) -> str:
    return yaml.safe_dump(e, sort_keys=False, allow_unicode=True, width=100)


def save(e: dict) -> None:
    (DIR / f"{e['id']}.yaml").write_text(dump(e), encoding="utf-8")
