#!/usr/bin/env python3
"""What no random graph reaches, from the code: the scripts the fuzz leaves out (fuzz/run.py LEFT_OUT), the
entries it does not ask a script for (ENTRIES_LEFT_OUT), the graphs above a size (MAX_NODES), and the manifest
entries that two tools or more give on the committed networks and fewer than two on a random graph.

    python3 fuzz/not_reached.py            # the text
    python3 fuzz/not_reached.py --write    # into fuzz.md, between BEGIN and END
    python3 fuzz/not_reached.py check      # exit 1 where fuzz.md holds another text

fuzz/tests/test_not_in_the_lane.py runs the check, so a skip cannot come in without a reader seeing it.
"""
from __future__ import annotations

import sys
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(HERE), str(ROOT / "scripts"), str(ROOT / "harness")]

import oracle_jobs  # noqa: E402
import run  # noqa: E402
import value_trail  # noqa: E402

BEGIN, END = "<!-- fuzz/not_reached.py: begin -->\n", "<!-- fuzz/not_reached.py: end -->\n"
PAGE = ROOT / "fuzz.md"
DIRECTIONS = {"any": {"directed", "undirected"}, "directed": {"directed"}, "undirected": {"undirected"}}


@lru_cache(maxsize=1)
def tree() -> tuple[dict, dict]:
    """({script: (its tools, its areas)}, {entry: its area})."""
    return value_trail.script_areas(ROOT), oracle_jobs.entry_areas()


def side_reason(entry: str, spec: dict, side: str, scripts: dict, areas: dict) -> str | None:
    """Why no random graph gets a value of the side, None where one does."""
    block = (spec.get("oracles") or {}).get(side) or {}
    if "only_on" in block and not block.get("random_graphs"):
        return "named networks only (`only_on`)"
    if DIRECTIONS[spec.get("applies_to", "any")] <= set(block.get("undefined_when") or []):
        return "no one value to compare on any graph (`undefined_when`): the tool returns one of several right answers, or its own form of one"
    mine = value_trail.scripts_of(side, entry, scripts, areas)
    why = [run.LEFT_OUT.get(s) or run.entries_left_out(s, [entry]).get(entry) for s in mine]
    return None if not why or None in why else why[0]


def entries_not_reached(manifest: dict | None = None, scripts: dict | None = None,
                        areas: dict | None = None) -> dict[str, dict[str, str]]:
    """{entry: {side: why}} of the entries with two sides or more of which fewer than two run on a random graph."""
    manifest = run.manifest_entries() if manifest is None else manifest
    scripts, areas = (tree()[0] if scripts is None else scripts), (tree()[1] if areas is None else areas)
    out = {}
    for e, spec in manifest.items():
        sides = [o for o in spec.get("oracles") or {} if "/" not in o]
        why = {o: side_reason(e, spec, o, scripts, areas) for o in sides}
        if len(sides) > 1 and sum(w is None for w in why.values()) < 2:
            out[e] = {o: w for o, w in why.items() if w}
    return out


def text() -> str:
    areas = tree()[1]
    out = ["Scripts that do not run:", ""]
    present = {s.name for scripts in oracle_jobs.groups().values() for s in scripts}
    out += [f"- `{s}`: {why}." for s, why in sorted(run.LEFT_OUT.items()) if s in present]
    out += ["", "Entries that a script which runs is not asked for:", ""]
    out += [f"- `{s}`, {', '.join(f'`{p}`' for p in pats)}: {why}."
            for s, w in sorted(run.ENTRIES_LEFT_OUT.items()) for why, pats in by_value(w).items()]
    out += ["", "Scripts that get graphs up to a size only:", ""]
    out += [f"- `{s}`: graphs of at most {n} nodes; {why}." for s, (n, why) in sorted(run.MAX_NODES.items())]
    lost = entries_not_reached()
    out += ["", f"Entries that two tools or more give on the committed networks and fewer than two on a random graph "
            f"({len(lost)} of {sum(len([o for o in s.get('oracles') or {} if '/' not in o]) > 1 for s in run.manifest_entries().values())} "
            "that have two), by the reason of the sides that are missing:", ""]
    groups = defaultdict(lambda: defaultdict(list))
    for e, why in lost.items():
        groups["; ".join(dict.fromkeys(why.values()))][areas[e]].append(e)
    for why, by_area in sorted(groups.items()):
        n = sum(map(len, by_area.values()))
        out.append(f"- {why} ({n}): " + "; ".join(f"{a}: " + ", ".join(f"`{e}`" for e in es)
                                                 for a, es in sorted(by_area.items())) + ".")
    return "\n".join(out) + "\n"


def by_value(d: dict) -> dict:
    out = defaultdict(list)
    for k, v in d.items():
        out[v].append(k)
    return out


def in_page(page: str) -> str:
    return page.split(BEGIN, 1)[1].split(END, 1)[0]


def main(argv: list[str]) -> int:
    new = text()
    if not argv:
        sys.stdout.write(new)
        return 0
    page = PAGE.read_text(encoding="utf-8")
    old = in_page(page)
    if argv == ["--write"]:
        PAGE.write_text(page.replace(BEGIN + old + END, BEGIN + new + END), encoding="utf-8")
        return 0
    if argv == ["check"]:
        if old != new:
            print("fuzz.md: the list of what no random graph reaches is not the one the code gives: "
                  "python3 fuzz/not_reached.py --write")
        return int(old != new)
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
