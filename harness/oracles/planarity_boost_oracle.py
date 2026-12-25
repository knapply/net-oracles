#!/usr/bin/env python3
"""Golden values from the Boost Graph Library (Siek, Lee and Lumsdaine 2002)
for the planarity measures, run as a black box through a small C++ driver
(system/boost/planarity.cpp): boyer_myrvold_planarity_test (planarity, the
rotation system, the Kuratowski subgraph) and chrobak_payne_straight_line_
drawing after make_connected, make_biconnected_planar and make_maximal_planar.
The driver writes raw results; the checks of ../planarity_check.py turn them
into validity values (Boost's embeddings, certificates and drawings are
checked, never compared coordinate by coordinate). Whether a returned
subgraph is planar is decided by the path addition of
structure_nx_definition_oracle.py, no other tool's test. Needs the private tool
prefix (tools/oracle_env.sh: Boost headers); without it the script is
skipped and the committed goldens stay. Inputs and encodings:
the area's definition oracle.

    python3 oracles/planarity_boost_oracle.py
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import planarity_check as C  # noqa: E402
import system_run as sr  # noqa: E402
from common import NA, fixture_names, load_fixture  # noqa: E402
import unit  # noqa: E402
from structure_nx_definition_oracle import kuratowski_by_deletion  # noqa: E402

ORACLE = "boost"
AREA = "planarity"
ORACLE_INPUTS = ["fixtures", "oracles/system/boost/planarity.cpp",
                 "oracles/system_run.py", "oracles/planarity_boost_oracle.py",
                 "oracles/structure_nx_definition_oracle.py",
                 "planarity_check.py"]


def parse(text):
    out, cur = {}, None
    for line in text.splitlines():
        parts = line.split()
        if not parts:
            continue
        if parts[0] == "fixture":
            cur = out.setdefault(parts[1], {"ring": {}, "drawn": {}, "point": {}, "kur": [], "error": None})
        elif parts[0] == "planar":
            cur["planar"] = int(parts[1])
        elif parts[0] in ("ring", "drawn"):
            cur[parts[0]][int(parts[1])] = [int(x) for x in parts[3:]]
        elif parts[0] == "point":
            cur["point"][int(parts[1])] = (int(parts[2]), int(parts[3]))
        elif parts[0] == "kuratowski":
            cur["kur"].append((int(parts[1]), int(parts[2])))
        elif parts[0] == "error":
            cur["error"] = line
    return out


_RUN = {}       # "version", "results": the driver's output for every fixture, once it has run
_VALUES = {}    # fixture -> {fn: values}


def _results() -> dict:
    """The driver's answers for every fixture of the corpus, from one run."""
    if not _RUN:
        gxx = sr.which("g++")
        if not gxx or not (sr.ENV / "include" / "boost" / "graph").exists():
            sr.skip("g++ or Boost headers not found (run tools/oracle_env.sh)")
        src = sr.ROOT / "oracles" / "system" / "boost" / "planarity.cpp"
        fixtures = {name: load_fixture(name) for name in fixture_names()}
        with tempfile.TemporaryDirectory() as tmp:
            inp, raw = Path(tmp) / "in.txt", Path(tmp) / "out.txt"
            lines = [str(len(fixtures))]
            for name, fx in fixtures.items():
                pairs = C.simple_pairs(fx.src, fx.tgt)
                lines.append(f"{name} {fx.n} {len(pairs)}")
                lines += [f"{a} {b}" for a, b in pairs]
            inp.write_text("\n".join(lines) + "\n")
            with sr.built("planarity", lambda d: sr.run([gxx, "-std=c++17", "-O1", f"-isystem{sr.ENV}/include",
                                                         str(src), "-o", str(d / "planarity")])) as d:
                _RUN["version"] = sr.run([str(d / "planarity"), str(inp), str(raw)]).stdout.strip()
            _RUN["results"] = parse(raw.read_text())
    return _RUN["results"]


def version() -> str:
    _results()
    return _RUN["version"]


def drawing_values(n, pairs, res) -> list:
    """check_drawing on Boost's points, against the embedding Boost drew: it embeds the graph again
    after each round of added edges, so that rotation (the added edges left out), not the first one,
    is what the drawing has to show. A rotation that is no embedding of the graph fails the last check."""
    near = [{b if a == v else a for a, b in pairs if v in (a, b)} for v in range(n)]
    rings = [[w for w in res["drawn"][v] if w in near[v]] for v in range(n)]
    got = C.check_drawing(n, [res["point"][v] for v in range(n)], pairs, rings)
    return got[:3] + [int(got[3] and C.check_simple_embedding(n, pairs, rings))]


def contained_values(n, pairs, edges) -> list:
    """[the returned edges are distinct input edges, the subgraph they form holds a subdivision of K5 or
    K3,3]: the edges are deleted one by one while what is left stays non-planar."""
    k = kuratowski_by_deletion(n, sorted({(min(a, b), max(a, b)) for a, b in edges}))
    return [C.distinct_input_edges(pairs, edges), int(k is not None and C.certificate_kind(k) in (5, 33))]


def _values(fx) -> dict:
    """fn -> the values of every planarity entry on this fixture."""
    name = fx.name
    if name in _VALUES:
        return _VALUES[name]
    res = _results()[name]
    pairs = C.simple_pairs(fx.src, fx.tgt)
    values = {}
    if res["error"] is None or "planar" in res:
        planar = res.get("planar")
        values["pl_planar"] = [planar]
        if planar == 1:
            rings = [res["ring"][v] for v in range(fx.n)]
            values["pl_embedding_valid"] = [C.check_simple_embedding(fx.n, pairs, rings)]
            if len(res["point"]) == fx.n and fx.n >= 3:
                values["pl_layout_valid"] = drawing_values(fx.n, pairs, res)
            elif fx.n >= 3:
                print(f"   {name}: no drawing ({res['error']})", file=sys.stderr)
            values["pl_kuratowski_contained"] = [NA]
        else:
            values["pl_embedding_valid"] = [NA]
            values["pl_layout_valid"] = [NA]
            values["pl_kuratowski_contained"] = contained_values(fx.n, pairs, res["kur"])
    _VALUES[name] = values
    return values


def cell(variant, v, fx):
    return _values(fx).get(v["params"]["fn"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
