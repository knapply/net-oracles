#!/usr/bin/env python3
"""What data/conventions.json says of a tool's side follows from the side's block in harness/manifest/.

    python3 scripts/conventions.py write     # after a change of the manifest
    python3 scripts/conventions.py check     # nothing written; fails on a row that does not follow

A row (variant, tool) names the outcome of the comparison and where it holds. The pages print it and other programs read
it, and while it was kept by hand, 57 rows said `agrees` where the block declares a difference. Now:

- outcome: `differs` where the block declares a difference (differs_when, differs_on, expect); else
  `no-value-on-some-inputs` where it declares inputs without a value (undefined_when, undefined_on, only_on,
  pending_on); else `agrees`. A side that both differs and has no value somewhere differs, and the row's lists say where.
- differs_when, undefined_when, only_on are the block's; differs_on_inputs is its differs_on and no_value_on_inputs its
  undefined_on, left out where empty.
- bound: `at least` or `at most` where the two sides are compared by a limit (compare: ge or le), left out elsewhere: the
  tool's value is held on that side of the reference value and nothing is judged on the other.
- note: a row whose outcome changes takes the block's reason (`reason` of a difference, `undefined_reason` of a missing
  value, `note`); any other keeps its own. A row that differs has a note.

A row about an entry or a side that the manifest no longer has is a problem, and `write` drops it. Rows of outcome
`documented` were read in a tool's documentation and never run: they have no block and are left alone.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness"))
from common import load_manifest  # noqa: E402

FILE = ROOT / "data" / "conventions.json"
LISTS = {"differs_when": "differs_when", "undefined_when": "undefined_when", "only_on": "only_on"}
BOUNDS = {"ge": "at least", "le": "at most"}
INPUTS = {"differs_on_inputs": "differs_on", "no_value_on_inputs": "undefined_on"}


def outcome(block: dict) -> str:
    if any(block.get(k) for k in ("differs_when", "differs_on", "expect")):
        return "differs"
    if any(block.get(k) for k in ("undefined_when", "undefined_on", "only_on", "pending_on")):
        return "no-value-on-some-inputs"
    return "agrees"


def block_of(row: dict, manifest: dict) -> dict | None:
    return (manifest.get(row["variant"]) or {}).get("oracles", {}).get(row["tool"])


def bound_of(row: dict, manifest: dict) -> str | None:
    spec = manifest.get(row["variant"]) or {}
    sides = spec.get("oracles", {})
    how = next((b["compare"] for b in (sides.get(row["tool"]) or {}, spec, sides.get("definition") or {}) if "compare" in b), None)
    return BOUNDS.get(how)


def due(row: dict, manifest: dict) -> dict:
    """The row as its block has it."""
    block, bound = block_of(row, manifest), bound_of(row, manifest)
    out = dict(row, outcome=outcome(block), **{k: list(block.get(b) or []) for k, b in LISTS.items()})
    for k, b in INPUTS.items():
        out.pop(k, None)
        if block.get(b):
            out[k] = list(block[b])
    out.pop("bound", None)
    if bound:
        out["bound"] = bound
    if out["outcome"] != row["outcome"] or out["outcome"] == "differs" and not row["note"]:
        said = {"differs": ("reason", "note"), "no-value-on-some-inputs": ("undefined_reason", "note"), "agrees": ("note",)}
        out["note"] = next((" ".join(str(block[k]).split()) for k in said[out["outcome"]] if block.get(k)), "")
    return out


def problems(rows: list[dict], manifest: dict) -> list[str]:
    out = []
    for r in rows:
        name, block = f"{r['variant']}/{r['tool']}", block_of(r, manifest)
        if r["outcome"] == "documented":
            continue
        if block is None:
            out.append(f"{name}: the manifest has no such side")
            continue
        want = due(r, manifest)
        out += [f"{name}: {k} is {json.dumps(r.get(k))}, by its block {json.dumps(want.get(k))}"
                for k in ("outcome", "bound", *LISTS, *INPUTS) if r.get(k) != want.get(k)]
        if want["outcome"] == "differs" and not want["note"]:
            out.append(f"{name}: differs, and neither the row nor the block says why")
    return out


def main(argv: list[str]) -> int:
    if argv not in (["write"], ["check"]):
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    text, manifest = FILE.read_text(encoding="utf-8"), load_manifest()
    rows = json.loads(text)
    if argv == ["write"]:
        new = [r if r["outcome"] == "documented" else due(r, manifest) for r in rows
               if r["outcome"] == "documented" or block_of(r, manifest) is not None]
        plain = text == json.dumps(rows, indent=1) + "\n"
        FILE.write_text(json.dumps(new, indent=1, ensure_ascii=plain) + "\n", encoding="utf-8")
        print(f"{sum(a not in rows for a in new)} rows changed, {len(rows) - len(new)} dropped")
        rows = new
    bad = problems(rows, manifest)
    print("\n".join(bad[:40]) + ("\n" if bad else "") + f"{len(rows)} rows of data/conventions.json, {len(bad)} problems")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
