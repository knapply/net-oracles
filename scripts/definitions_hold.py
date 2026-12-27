#!/usr/bin/env python3
"""The definitions of the tree give the values of the tree: every definition script runs again on the smallest
networks, and what it answers is held to its committed reference outputs.

    python3 scripts/definitions_hold.py check [--only SCRIPT ...]

The reference outputs come only from the hosted run (harness/provenance/), so a definition edited without that run
leaves the old values standing, and every tool goes on being judged by a definition nobody can read any more. The
provenance check sees that the bytes of a script changed; this one sees that its answers did, on every push and with
no waiver but a line of harness/definitions_waiting.tsv: `script`, `entry`, `network`, `since`, `why`, a value the next
hosted run brings. A listed cell that agrees again is refused, so the list empties with that run.

A cell is held by the rule of a rerun (scripts/oracle_jobs.py compare_bytes): 1e-9, integers exactly, what an entry
marks sampled within its band, and never further than the entry's own tolerance. On the networks below the definitions take seconds; they hold loops, parallel edges,
both directions and two components. A script that cannot be imported, a cell that raises and a committed
output the script no longer writes are problems as well. Plants: scripts/tests/test_definitions_hold.py."""
import argparse
import contextlib
import io
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "harness"), str(ROOT / "harness" / "oracles")]
import common  # noqa: E402
import oracle_jobs  # noqa: E402
import unit  # noqa: E402

NETWORKS = ("pair", "kite", "multi_loops_und", "multi_loops_dir", "two_triangles_isolate", "complete5_dir")
MORE = {"backbone_definition_oracle.py": ("weighted_und",)}       # entries that need weights
# Cells that take longer than all others of their script together; the same entry is held on the other networks.
SLOW = {("optimal_modularity_resolution", "kite"), ("leiden_modularity", "kite"), ("gt_fas_size", "multi_loops_dir"),
        ("ergm_fit_mcmle_gwesp_directed", "multi_loops_dir"), ("ergm_terms_change_sums_directed", "multi_loops_dir"),
        ("ergm_terms_change_sums_directed_as_ergm", "multi_loops_dir"), ("epi_sis_continuous", "multi_loops_und"),
        ("epi_sir_continuous", "multi_loops_und"), ("lr_qap_exact", "two_triangles_isolate")}
WAITING = "harness/definitions_waiting.tsv"
HEADER = ("script", "entry", "network", "since", "why")
KEPT = ("identical", "within tolerance", "bound", "subspace")


def scripts() -> list[Path]:
    return unit.unit_files()["definition"]


def cells(mod, networks=NETWORKS):
    """(entry, network, bytes or None, the error or "") of every cell the script answers for, as unit.emit runs them."""
    manifest = unit.manifest_of(mod)
    for name in networks:
        fx = common.load_fixture(name)
        for entry, spec in manifest.items():
            if mod.ORACLE not in spec["oracles"] or not common.applies(spec, fx) or common.declared_skip(spec, mod.ORACLE, fx):
                continue
            if (entry, name) in SLOW:
                continue
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    rows = mod.cell(entry, spec, fx)
            except (unit.Refused, unit.Declined):
                rows = None
            except Exception as e:      # noqa: BLE001 (whatever the script raised is its answer here)
                yield entry, name, None, f"{type(e).__name__}: {' '.join(str(e).split())[:160]}"
                continue
            yield entry, name, None if rows is None else unit.golden_text(rows).encode(), ""


def outcome(entry: str, name: str, new: bytes | None, error: str = "", golden: Path = common.GOLDEN) -> str:
    """"" where the committed output stands, else what is wrong with a value or an error."""
    f = golden / "definition" / name / f"{entry}.csv"
    old = f.read_bytes() if f.exists() else None
    if error:
        return f"raises {error}"
    if old is None:
        return "a value the tree does not hold"
    said = oracle_jobs.compare_bytes(old, new, f"harness/golden/definition/{name}/{entry}.csv")
    return "" if said in KEPT or said == "documented input" else "another value than the tree's"


def read_waiting(path: Path) -> tuple[set[tuple[str, str, str]], list[str]]:
    rows, bad = set(), []
    lines = [ln.split("\t") for ln in path.read_text().splitlines() if ln and not ln.startswith("#")]
    if not lines or tuple(lines[0]) != HEADER:
        return rows, [f"{WAITING}: the header is {' '.join(HEADER)}"]
    for r in lines[1:]:
        if len(r) != len(HEADER) or not all(x.strip() for x in r) or not re.fullmatch(r"20\d\d-\d\d-\d\d", r[3]):
            bad.append(f"{WAITING}: every column of a line is filled, the date as YYYY-MM-DD: {' '.join(r)[:120]}")
        elif tuple(r[:3]) in rows:
            bad.append(f"{WAITING}: {r[1]} on {r[2]} is listed twice")
        else:
            rows.add(tuple(r[:3]))
    return rows, bad


def judge(found: dict[tuple[str, str, str], str], waiting: set[tuple[str, str, str]], ran: set[str]) -> list[str]:
    """The problems. `found`: {(script, entry, network): what is wrong, "" for a cell that stands}; `ran`: the scripts run."""
    out = [f"{s}: {e} on {n}: {why}" for (s, e, n), why in found.items() if why and (s, e, n) not in waiting]
    for s, e, n in sorted(waiting):
        if s in ran and not found.get((s, e, n)):
            out.append(f"{WAITING}: {s}: {e} on {n} agrees with the tree, or is no cell of the check: drop the line")
    return out


def check(only: list[str] | None = None, root: Path = ROOT) -> tuple[list[str], int, int]:
    waiting, bad = read_waiting(root / WAITING)
    found, ran, asked = {}, set(), {}
    todo = scripts()
    if only:
        todo = [p for p in todo if p.name in only]
        bad += [f"no definition script is called {x}" for x in only if x not in {p.name for p in todo}]
    else:
        bad += [f"{WAITING}: no definition script is called {s}" for s in sorted({w[0] for w in waiting} - {p.name for p in todo})]
    for p in todo:
        ran.add(p.name)
        try:
            mod = unit.load_unit(p)
        except Exception as e:          # noqa: BLE001
            bad.append(f"{p.name}: cannot be imported: {type(e).__name__}: {e}")
            continue
        held = len(found)
        for entry, name, new, error in cells(mod, NETWORKS + MORE.get(p.name, ())):
            asked.setdefault((entry, name), p.name)
            if new is not None or error:                # no value: another script of the entry may give it
                found[(p.name, entry, name)] = outcome(entry, name, new, error)
        if len(found) == held:
            bad.append(f"{p.name}: gives no value on {', '.join(NETWORKS + MORE.get(p.name, ()))}: add a network to MORE")
    if not only:
        given = {(e, n) for _s, e, n in found}
        for (entry, name), script in asked.items():
            if (entry, name) not in given and (common.GOLDEN / "definition" / name / f"{entry}.csv").exists():
                found[(script, entry, name)] = "no script gives the value any more that the tree holds"
    return bad + judge(found, waiting, ran), len(found), len(ran)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=("check",))
    ap.add_argument("--only", nargs="+", metavar="SCRIPT")
    a = ap.parse_args(argv)
    bad, n, ran = check(a.only)
    for b in bad:
        print(f"PROBLEM {b}")
    print(f"{n} values of {ran} definition scripts computed again on {len(NETWORKS)} networks, {len(bad)} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
