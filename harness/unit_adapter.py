"""A tracked tool behind the adapter protocol: every unit of one tool (unit.py), served by
runner.adapters.host as a tool module.

    python -P -m runner.adapters.host --tool networkx --file harness/unit_adapter.py \
        --options '{"tool": "networkx"}'

    options   tool: the tool whose units are served; units: optional file names (oracles/NAME),
              to serve only those
    hello     the tool, the VERSION line its units write, and the versions of the packages loaded
    load      a fixture of the corpus or of a pack: `path` is its edges.csv, beside its meta.json.
              The load proof is of the parsed fixture (the edges every cell builds its graphs
              from), not of one graph object: a unit builds a different one per entry
    call      entry: a manifest key that lists the tool; settings.call, when given and not empty,
              must be the entry's params in this tree's manifest (a pack of another commit is
              refused, not answered with another commit's meaning). A cell without a value, an
              entry that does not apply to the fixture and a unit.Refused are `unsupported`
    fetch     the golden text of the cell (the one codec) when the driver offers `golden`, else
              its values in the entry's comparison mode, as the judge reads a stored golden
"""

from __future__ import annotations

import atexit
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import common  # noqa: E402
import unit  # noqa: E402

from runner import graphio, known, references  # noqa: E402

TOOL = None
UNITS: list = []
MANIFEST: dict = {}


class Unsupported(Exception):
    pass


def configure(options: dict) -> None:
    global TOOL, UNITS, MANIFEST
    TOOL = options["tool"]
    files = unit.unit_files().get(TOOL, [])
    if options.get("units"):
        files = [p for p in files if p.name in set(options["units"])]
    if not files:
        raise RuntimeError(f"no unit of {TOOL!r}")
    UNITS = [unit.load_unit(p) for p in files]
    MANIFEST = common.load_manifest()


def hello() -> dict:
    import importlib.metadata as md
    dists = md.packages_distributions()
    packages = {"python": sys.version.split()[0]}
    for name in sorted({m.split(".")[0] for m in sys.modules} - set(sys.stdlib_module_names)):
        for d in dists.get(name, []):
            packages[d] = md.version(d)
    versions = sorted({u.version() for u in UNITS})
    if len(versions) != 1:
        raise RuntimeError(f"the units of {TOOL} name different versions: {versions}")
    return {"tool": TOOL, "version": versions[0], "packages": packages}


def prepare(graph: dict):
    if "path" not in graph:
        raise Unsupported("a unit computes on fixture directories only")
    d = Path(graph["path"]).resolve().parent
    common.FIXTURES = d.parent
    return common.load_fixture(d.name)


def load_report(fx) -> dict:
    """The proof of the parsed fixture, in the verify lane's digests (runner.verify.corpus)."""
    edges = list(zip(fx.src, fx.tgt))
    held = list(zip(fx.src, fx.tgt, fx.weights)) if fx.weighted else edges
    return {"loaded_n": fx.n, "loaded_m": len(edges), "degree_digest": known.degree_digest(fx.n, edges),
            "edge_digest": graphio.edge_digest(held, fx.directed, fx.weighted)}


def _covers(mod, area_of: str) -> bool:
    area = getattr(mod, "AREA", None)
    return area is None or area_of == area or (not isinstance(area, str) and area_of in area)


_AREAS: dict = {}


def _area(entry: str) -> str:
    if not _AREAS:
        for a, entries in common.load_manifest_by_area().items():
            for k in entries:
                _AREAS[k] = a
    return _AREAS[entry]


def measure(entry: str, settings: dict, fx):
    spec = MANIFEST.get(entry)
    if spec is None or TOOL not in spec.get("oracles", {}):
        raise Unsupported(f"the manifest does not list {TOOL} for {entry!r}")
    call = (settings or {}).get("call")
    if call and call != spec.get("params"):
        raise Unsupported(f"{entry}: the call is not this manifest's params")
    if not common.applies(spec, fx):
        raise Unsupported(f"{entry} does not apply to {fx.name}")
    if common.declared_skip(spec, TOOL, fx):
        # as unit.emit: on the real small networks a declared pair is not run (it can fail or not end)
        if common.size_skip(spec, TOOL, fx):
            raise Unsupported(f"over its size_limit on {fx.name}: "
                              f"{spec['oracles'][TOOL].get('size_reason', '')}"[:240])
        raise Unsupported(f"declared undefined on {fx.name}: "
                          f"{spec['oracles'][TOOL].get('undefined_reason', '')}"[:240])
    area = _area(entry)
    text = None
    for mod in UNITS:
        if not _covers(mod, area):
            continue
        if hasattr(mod, "batch"):
            got = _batch_text(mod, fx.name, entry)
        else:
            try:
                got = unit.answer(mod, entry, spec, fx)
            except unit.Refused as exc:
                raise Unsupported(f"refused: {exc}"[:240])
            except unit.Declined as exc:
                raise Unsupported(f"no value: {exc}"[:240])
            got = None if got is None else unit.golden_text(got)
        if got is not None:
            if text is not None:
                raise RuntimeError(f"two units of {TOOL} answer {entry}")
            text = got
    if text is None:
        raise Unsupported("no value")
    return {"text": text, "mode": (settings or {}).get("mode", spec.get("compare", "values"))}


_BATCH: dict = {}        # (unit, fixture) -> the directory its driver wrote for that fixture


def _batch_text(mod, fixture: str, entry: str):
    """The file a batch unit's driver wrote for (fixture, entry), or None. The driver runs once
    per fixture, on a directory that holds that fixture only."""
    key = (mod.__name__, fixture)
    if key not in _BATCH:
        tmp = Path(tempfile.mkdtemp(prefix="unit-batch-"))
        atexit.register(shutil.rmtree, tmp, ignore_errors=True)
        (tmp / "fixtures").mkdir()
        (tmp / "fixtures" / fixture).symlink_to(common.FIXTURES / fixture, target_is_directory=True)
        mod.batch(tmp / "fixtures", tmp / "golden")
        _BATCH[key] = tmp / "golden" / fixture
    f = _BATCH[key] / f"{entry}.csv"
    return f.read_text(newline="") if f.is_file() else None


def golden(entry: str, native, fx) -> str:
    return native["text"]


def values(entry: str, native, fx) -> list[float]:
    return references.mode_values(references.parse_golden_text(native["text"]), native["mode"])
