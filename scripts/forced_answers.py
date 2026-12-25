#!/usr/bin/env python3
"""The networks on which a method leaves no choice, held to the rules that find them (harness/forced.py).

The entries below carry the answer of a procedure with ties, draws or a free order. Where these cannot change the
answer, it is established: the definition block has the value there (`only_on`), and the tool's block is held to it
(`held_on`). Neither list is chosen: `check` runs the definition's own function on every network the entry applies to
and fails where a list and the rule disagree, in either direction.

    python3 scripts/forced_answers.py list [ENTRY ...]      # entry, network, "forced" or why the rule gives no answer
    python3 scripts/forced_answers.py check [ENTRY ...]     # only_on and held_on are the networks the rules find
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT, ROOT / "harness", ROOT / "harness" / "oracles"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
import common  # noqa: E402
import unit  # noqa: E402

ENTRIES = {
    "approximation": ("ap_nx_ramsey", "ap_tw_min_degree"),
    "bipartite_nx": ("nx_eppstein", "nx_hk_mates"),
    "community_nx": ("nx_greedy_modularity", "nx_greedy_modularity_res", "nx_kernighan_lin", "nx_label_propagation",
                     "nx_leiden_seeded", "nx_louvain_seeded", "nx_naive_greedy_exact", "nx_seeded_labels"),
    "planarity": ("pl_embedding", "pl_embedding_smallest"),
    "structure_nx": ("st_asteroidal", "st_chordal_order", "st_coloring", "st_embedding", "st_hampath", "st_junction",
                     "st_kfactor_edges", "st_mwm_pairs", "st_tsp"),
}
AREA = {e: a for a, es in ENTRIES.items() for e in es}


def answers(entry: str, spec: dict, names=None) -> dict:
    """{network: the forced answer, or the reason there is none} of the networks the entry applies to."""
    mod, out = __import__(AREA[entry] + "_definition_oracle"), {}
    for name in names or common.fixture_names():
        fx = common.load_fixture(name)
        if common.applies(spec, fx):
            try:
                out[name] = mod.cell(entry, spec, fx)
            except unit.Declined as e:
                out[name] = str(e)
    return out


def problems(entry: str, spec: dict, found: dict) -> list[str]:
    block, out = spec["oracles"]["definition"], []
    forced, listed = {g for g, v in found.items() if not isinstance(v, str)}, set(block.get("only_on") or [])
    for g in sorted(forced - listed):
        out.append(f"{entry}: the answer on {g} is forced, and only_on does not name it")
    for g in sorted(listed - forced):
        out.append(f"{entry}: only_on names {g}, where the rule gives no answer ({found.get(g, 'the entry does not apply')})")
    for o, b in spec["oracles"].items():
        if o != "definition" and (b or {}).get("differs_when"):
            named = {g for k in ("differs_on", "pending_on", "undefined_on") for g in b.get(k) or []}
            if set(b.get("held_on") or []) != forced - named:
                out.append(f"{entry}/{o}: held_on is not the networks with a forced answer that the block does not name "
                           f"otherwise: {sorted(set(b.get('held_on') or []) ^ (forced - named))}")
    return out


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in ("list", "check") or any(e not in AREA for e in argv[1:]):
        print(__doc__)
        return 2
    manifest, bad = common.load_manifest(), []
    for entry in argv[1:] or AREA:
        found = answers(entry, manifest[entry])
        if argv[0] == "list":
            for g, v in found.items():
                print(f"{entry}\t{g}\t{v if isinstance(v, str) else 'forced'}", flush=True)
        else:
            bad += problems(entry, manifest[entry], found)
    if argv[0] == "check":
        print("\n".join([*bad, "forced: " + (f"{len(bad)} problem(s)" if bad else "ok")]))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
