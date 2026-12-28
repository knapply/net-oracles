#!/usr/bin/env python3
"""The sentences of data/definitions/*.json that say a tool showed no difference on a kind of input,
written from the committed reference outputs.

    python3 scripts/edge_agreements.py write     rewrite them
    python3 scripts/edge_agreements.py check     fail when one reads otherwise (scripts/tests/test_tool_columns.py runs it)

A sentence names the networks of its kind (draft_edge_tools.CASE_FIX) on which an entry of the
concept has the tool's output and another side's to hold it against, both counted as values by the
manifest (an output declared undefined is none). A network on which the manifest declares that the
tool differs, for any of those entries, is named as such and not as an agreement. Without any compared
network the statement is `not_recorded`: that a tool agrees elsewhere says nothing about this input.
Statements a person wrote (`differs`, `no_value`, `documented`) are left alone.
"""
from __future__ import annotations

import functools
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT, ROOT / "scripts", ROOT / "harness"):
    sys.path.insert(0, str(p))
import common  # noqa: E402
import unit  # noqa: E402
from runner import declared, references as refs, scaled  # noqa: E402
from draft_edge_tools import CASE_FIX  # noqa: E402

DEFINITIONS = ROOT / "data" / "definitions"
SOURCE = "harness/golden and harness/manifest (the outputs compared)"
NONE = "No comparison of this tool on this kind of input."


fixture = functools.lru_cache(maxsize=None)(common.load_fixture)


def declared_differs(block: dict, fx) -> bool:
    tags = set(fx.tags) | {"directed" if fx.directed else "undirected"}
    return fx.name in (block.get("differs_on") or []) or bool(tags & declared.difference_tags(block, fx.name))


def value(golden: Path, entry: str, side: str, block: dict, fx) -> bool:
    """The side has an output on the fixture that the manifest counts as its value there."""
    return not unit.declared_undefined(block, fx) and (golden / side / fx.name / f"{entry}.csv").exists()


def flat(golden: Path, side: str, g: str, entry: str, mode: str) -> list:
    return refs.mode_values(common.read_golden(golden / side / g / f"{entry}.csv"), mode)


def weights(g: str) -> list[float]:
    """The weights of a network."""
    return fixture(g).weights or []


def equal(golden: Path, a: tuple[str, str], b: tuple[str, str], g: str, manifest: dict) -> bool:
    """Whether two outputs, each (side, entry), are equal on a network as the first entry compares
    them: its `compare`, and the wider of the two sides' tolerances. This decides under a declared
    difference, whose tag may be wider than the difference."""
    spec = manifest[a[1]]
    x, y = (flat(golden, o, g, e, spec.get("compare", "values")) for o, e in (a, b))
    tols = [(manifest[e]["oracles"].get(o) or {}).get("tolerance") or manifest[e].get("tolerance") or {}
            for o, e in (a, b)]
    size = 1.0 if not spec.get("scaled") else max(scaled.size(spec, v, functools.partial(weights, g)) for v in (x, y))
    most, share = max(t.get("abs", 0) for t in tols) * size, max(t.get("rel", 0) for t in tols)
    return len(x) == len(y) and all(
        u == v or (u != u and v != v) or
        (not isinstance(u, str) and not isinstance(v, str) and math.isfinite(u) and math.isfinite(v)
         and abs(u - v) <= most + share * max(abs(u), abs(v))) for u, v in zip(x, y))


def compared(entries: list[str], tool: str, names: list[str], manifest: dict, golden: Path) -> tuple[list, dict]:
    """(the networks where the tool was compared, {network: [entries]} where it differs as declared)."""
    seen, differ = [], {}
    for g in names:
        fx = fixture(g)
        for e in entries:
            if manifest[e].get("compare") in ("ge", "le") or e.endswith("_valid"):
                continue                # a bound is not a value, and a check that says 1 everywhere no evidence
            blocks = {o: b or {} for o, b in manifest[e]["oracles"].items()}
            here = [o for o, b in blocks.items() if value(golden, e, o, b, fx)]
            mine = [o for o in here if o.split("/")[0] == tool]
            if not mine or len(mine) == len(here):
                continue
            if g not in seen:
                seen.append(g)
            other = "definition" if "definition" in here else next(o for o in here if o not in mine)
            if any(declared_differs(blocks[o], fx) and not equal(
                    golden, (o, e), (other, e), g, manifest) for o in mine):
                differ.setdefault(g, []).append(e)
    return seen, differ


def named(differ: dict) -> str:
    return "; ".join(f"{g}: {', '.join(es[:3])}{f' and {len(es) - 3} more' if len(es) > 3 else ''}"
                     for g, es in differ.items())


def statement(seen: list[str], differ: dict) -> dict:
    same = [g for g in seen if g not in differ]
    if same:
        text = f"No difference from the reference value on the compared inputs of this kind ({', '.join(same)})."
        if differ:
            text += f" It differs as the manifest declares on others ({named(differ)})."
        return {"status": "agrees", "behaviour": text, "source": SOURCE}
    if differ:
        return {"status": "differs", "behaviour": "It differs as the manifest declares on the compared inputs of "
                f"this kind ({named(differ)}).", "source": SOURCE}
    return {"status": "not_recorded", "behaviour": NONE, "source": SOURCE}


def written(x: dict) -> bool:
    """A statement this script writes (or one an older draft wrote for every agreeing tool)."""
    return x["status"] == "agrees" or x.get("source") == SOURCE


def restated(doc: dict, entries: dict, manifest: dict, golden: Path) -> dict:
    out = json.loads(json.dumps(doc))
    for concept, d in out["concepts"].items():
        for case in d.get("edge_cases", []):
            for tool, x in case.get("tools", {}).items():
                if written(x):
                    seen, differ = compared(entries.get((concept, tool), []), tool,
                                            CASE_FIX.get(case["case"], []), manifest, golden)
                    case["tools"][tool] = statement(seen, differ)
    return out


def entries_of(manifest: dict) -> dict:
    """{(concept, tool): [manifest entry]} by the records of data/conventions.json."""
    concept = {m["id"]: m["concept"] for m in json.loads((ROOT / "data/measures.json").read_text())}
    out: dict = {}
    for r in json.loads((ROOT / "data/conventions.json").read_text()):
        if r["variant"] in manifest and r["measure"] in concept:
            out.setdefault((concept[r["measure"]], r["tool"]), []).append(r["variant"])
    return out


def drafted(concept: str, tool: str, case: str) -> dict:
    manifest = common.load_manifest()
    return statement(*compared(entries_of(manifest).get((concept, tool), []), tool, CASE_FIX[case], manifest,
                               common.GOLDEN))


def stale(write: bool = False) -> list[str]:
    manifest = common.load_manifest()
    entries, bad = entries_of(manifest), []
    for p in sorted(DEFINITIONS.glob("[a-z]*.json")):
        old = json.loads(p.read_text())
        new = restated(old, entries, manifest, common.GOLDEN)
        if new == old:
            continue
        for c, d in new["concepts"].items():
            for a, b in zip(old["concepts"][c].get("edge_cases", []), d.get("edge_cases", [])):
                bad += [f"{p.name}: {c} / {b['case']} / {t}: {x['behaviour']}" for t, x in b.get("tools", {}).items()
                        if x != a["tools"][t]]
        if write:
            p.write_text(json.dumps(new, indent=1, ensure_ascii=False) + "\n" * p.read_text().endswith("\n"))
    return bad


def main(argv: list[str]) -> int:
    if argv not in (["write"], ["check"]):
        print(__doc__)
        return 2
    bad = stale(write=argv == ["write"])
    if argv == ["write"]:
        print(f"{len(bad)} statement(s) rewritten")
        return 0
    print("\n".join(bad[:30]) + ("\n" if bad else "") + f"{len(bad)} statement(s) differ from the outputs"
          + (" (run: python3 scripts/edge_agreements.py write)" if bad else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
