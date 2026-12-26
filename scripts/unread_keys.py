#!/usr/bin/env python3
"""Shows by running that a script's values do not depend on the manifest keys its input record leaves out.

    python3 scripts/unread_keys.py css_definition_oracle.py r_css.R      # scripts of harness/oracles/
    python3 scripts/unread_keys.py graphtool_centrality_oracle.py --python ENV/bin/python
    python3 scripts/unread_keys.py paths_networkx_oracle.py --networks karate weighted_dir

An input record (harness/run_oracles.py inputs_of) leaves out the keys of a manifest entry that say why a value
differs and how a difference is judged (JUDGED_KEYS), where harness/manifest_reads.py finds in the source that the
script does not ask for them. This is the second half of that proof. The script runs twice in a scratch copy of the
harness, on a few of the committed networks: once with the manifest as it is, once with one in which every key left out
says something else, at every entry and in every tool's block: another sentence, another tolerance, and declarations
turned round (a network or a kind of network they named is not named, every other one is). Both runs must write the same
files, byte for byte. Where they do not, the script runs once more with the manifest as it is: a tool that starts from a
drawn vector writes other last digits each time, and a value that moves so by itself must move no further than STEP with
the changed manifest. Such values are counted apart. Nothing in the repository is written.

Two R scripts were shown here with a stand-in for a package that could not be installed on the machine of the proof:
r_rem.R (every value) and r_resilience.R (the values of keyplayer only). For these the proof covers what the script
hands on to the package, not the package itself; the full hosted run at the lock computes both with the real tools.
"""
from __future__ import annotations

import argparse
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "harness"), str(ROOT / "scripts")]
import run_oracles as ro  # noqa: E402

# directed and undirected, weighted, loops and repeated edges, two-mode, one node, and two of the real networks, on
# which alone a declared pair is not run
NETWORKS = ("davis_twomode", "karate", "multi_loops_und", "real_small_bea_use71", "real_small_senate_month",
            "real_weights_dir", "repeated_arc_dir", "single_node", "weighted_dir")
STEP = 1e-9             # of the largest number of the file
SENTENCE = "Another sentence than the committed one."


def other(key: str, value, networks: tuple[str, ...]):
    """What `key` says instead of `value` (None: the entry does not have it)."""
    import common
    if key == "differs_on":
        return [n for n in networks if n not in (value or [])] or ["another_network"]
    if key == "differs_when":
        return sorted(common.TAGS - set(value or [])) or ["another_tag"]
    if key == "tolerance":
        return {"rel": 0.37, "abs": 0.11}
    if key == "expect":
        return [{"within": {"rel": 0.37, "abs": 0.11}}]
    if key == "witness":
        return ["another_network"]
    return SENTENCE


def scrambled(entries: dict, left: frozenset[str], networks: tuple[str, ...]) -> dict:
    """The entries of a manifest file with every key of `left` saying something else, also where it is absent."""
    def block(b):
        return {**(b or {}), **{k: other(k, (b or {}).get(k), networks) for k in sorted(left)}}
    return {key: {**block(spec), "oracles": {o: block(b) for o, b in spec["oracles"].items()}}
            for key, spec in entries.items()}


def step(a: bytes | None, b: bytes | None) -> float:
    """The largest difference of two value files, relative to their largest number; infinite where they do not match."""
    from runner import cells
    if a is None or b is None:
        return math.inf
    x, y = ([n for v in cells.parse_text(t.decode(), cells.FORMAT) for n in (v if isinstance(v, tuple) else (v,))] for t in (a, b))
    if len(x) != len(y):
        return math.inf
    pairs = [(p, q) for p, q in zip(x, y) if repr(p) != repr(q)]
    if not all(isinstance(n, (int, float)) and math.isfinite(n) for pair in pairs for n in pair):
        return math.inf
    top = max((abs(n) for n in x + y if isinstance(n, (int, float)) and math.isfinite(n)), default=0.0)
    return max((abs(p - q) for p, q in pairs), default=0.0) / top if top else 0.0


def copy_harness(to: Path) -> Path:
    """The harness without its reference files; the networks are linked, not copied."""
    big = {"golden", "golden-sized", "fixtures", "fixtures-extra", "fixtures-sized", "provenance", "platforms", "__pycache__"}
    shutil.copytree(ROOT / "harness", to / "harness",
                    ignore=lambda d, names: big & set(names) if Path(d) == ROOT / "harness" else {"__pycache__"} & set(names))
    shutil.copytree(ROOT / "runner", to / "runner", ignore=shutil.ignore_patterns("__pycache__", "tests"))
    (to / "harness" / "fixtures").symlink_to(ROOT / "harness" / "fixtures")
    return to / "harness"


def written(script: Path, cmd: list[str], harness: Path, networks: Path, golden: Path) -> tuple[dict[str, bytes], int, str]:
    env = {**os.environ, **ro.SCRIPT_ENV, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0",
           "NETORACLES_FIXTURES_DIR": str(networks), "NETORACLES_GOLDEN_DIR": str(golden)}
    golden.mkdir()
    p = subprocess.run([*cmd, str(harness / "oracles" / script.name)], cwd=harness, env=env, capture_output=True, text=True)
    return ({f.relative_to(golden).as_posix(): f.read_bytes() for f in sorted(golden.rglob("*")) if f.is_file()},
            p.returncode, p.stdout[-600:] + p.stderr[-600:])


def entries_of(script: Path) -> set[str]:
    """The entries whose values the script writes: those of its area that list its tool."""
    from value_trail import script_areas
    tools, areas = script_areas(ROOT)[script.name]
    return {k for p in (ROOT / "harness" / "manifest").glob("*.yaml") if p.stem != "presets" and (areas is None or p.stem in areas)
            for k, spec in ro._parsed(p.read_text()).items() if set(tools) & set(spec["oracles"])}


def shown(script: Path, networks: tuple[str, ...] = NETWORKS, cmd: list[str] | None = None,
          left: frozenset[str] | None = None) -> tuple[list[str], str]:
    """(what speaks against leaving the keys out, a line on what ran). `left`: other keys than the script's own."""
    import yaml
    if left is None:
        left = ro.left_out(script)
        if not left:
            return [], "its whole entries are inputs: nothing is left out"
    if cmd is None:
        cmd, why = ro.interpreter(script)
        if cmd is None:
            return [f"not run: {why}"], ""
    with tempfile.TemporaryDirectory(prefix="unread-") as tmp:
        base = Path(tmp)
        harness = copy_harness(base)
        if not (harness / "oracles" / script.name).exists():        # a script from elsewhere (the planted one)
            shutil.copy(script, harness / "oracles" / script.name)
        (base / "networks").mkdir()
        for n in networks:
            (base / "networks" / n).symlink_to(ROOT / "harness" / "fixtures" / n)
        plain = {f: f.read_bytes() for f in (harness / "manifest").glob("*.yaml")}
        as_is, code, said = written(script, cmd, harness, base / "networks", base / "as-is")
        for f in sorted((harness / "manifest").glob("*.yaml")):
            f.write_text(yaml.safe_dump(scrambled(yaml.safe_load(f.read_text()) or {}, left, networks),
                                        sort_keys=False, allow_unicode=True, width=10**6))
        changed, code2, said2 = written(script, cmd, harness, base / "networks", base / "changed")
        again = as_is
        if as_is != changed:
            for f, text in plain.items():
                f.write_bytes(text)
            again = written(script, cmd, harness, base / "networks", base / "again")[0]
    values = [f for f in as_is if f.endswith(".csv")]
    bad = []
    if not values:
        bad.append(f"no value was written, so nothing is shown: {said.strip()[-300:]}")
    if code != code2:
        bad.append(f"ends with status {code2} instead of {code}: {said2.strip()[-300:]}")
    bad += [f"{f}: " + ("only with the changed manifest" if f not in as_is else "only with the committed manifest"
                        if f not in changed else "other bytes")
            for f in sorted(set(as_is) | set(changed)) if as_is.get(f) != changed.get(f)
            and not (as_is.get(f) != again.get(f) and step(as_is.get(f), changed.get(f)) <= STEP)]
    own = [f for f in values if f in changed and as_is[f] != changed[f] and as_is[f] != again.get(f)]
    ran = {f.split("/")[-1][:-4] for f in values}
    every = entries_of(script) | ran if script.parent == ro.ORACLES else ran
    of, none = f" of {len(every)}", ", ".join(sorted(every - ran))
    return bad, (f"{len(values)} values of {len(ran)}{of} entries on "
                 f"{len({f.split('/')[1] for f in values})} networks the same with other text under {', '.join(sorted(left))}"
                 + (f"; {len(own)} of them move from run to run by themselves, here by at most "
                    f"{max(step(as_is[f], changed[f]) for f in own):.1g}" if own else "")
                 + (f"; no value on these networks: {none}" if none else ""))


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("scripts", nargs="+")
    p.add_argument("--networks", nargs="+", default=list(NETWORKS))
    p.add_argument("--python", help="the interpreter of the script's environment")
    a = p.parse_args(argv)
    failed = 0
    for name in a.scripts:
        script = ro.ORACLES / Path(name).name
        if not script.is_file():
            p.error(f"no script {name} in harness/oracles/")
        bad, what = shown(script, tuple(a.networks), [a.python] if a.python and script.suffix == ".py" else None)
        failed += bool(bad)
        print(f"{script.name}: {'FAILS' if bad else what}", flush=True)
        for line in bad[:20]:
            print(f"  {line}")
        if len(bad) > 20:
            print(f"  and {len(bad) - 20} more")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
