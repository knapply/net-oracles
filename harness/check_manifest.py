#!/usr/bin/env python3
"""Check every manifest entry (manifest/*.yaml) for shape.

Each entry must have `params` (with `fn`), `applies_to`, `tolerance` (with
`rel` and `abs`), and at least one oracle with a `call`. An oracle entry
that declares a known convention difference (`differs_when`, `differs_on`)
needs a `reason`; one that declares fixtures without an answer
(`undefined_on`, `undefined_when`) needs an `undefined_reason`. Fixture
tags and names must exist (the sized tier's fixtures included), `compare`
must be a known mode, a key may appear in only one file and only once in a
mapping, and sizes/limits.yaml must name only functions some entry calls.
An oracle's own `tolerance` has the entry's shape ({rel, abs}, both at least
0): a misspelt key would otherwise read as an exact comparison or pass
unseen. A one-sided row (`compare: ge` or `le`) bounds one side only; the
judge reads `other_side: {abs, rel}` (entry or oracle) as the bound of the
open side, and a one-sided row without it accepts any finite value there.
The rows without it are listed in one_sided_open.tsv (entry, oracle), which
may only shrink: a new one-sided row states its `other_side`, and a listed
row that gained one (or is gone) leaves the list. An `other_side` that is the
quantity's range alone (a codelength is not negative, a modularity is at least
-1/2) keeps an impossible answer out and judges nothing on that side; the rows
whose other side a theorem bounds (an approximation ratio, an exhaustive
optimum) are listed in runner/catalog/bounds_proven.tsv, and only those are
reported as held on both sides. A block that writes no value on a fixture only
because its search is not run at that size is listed, per fixture, in
runner/catalog/not_computed.tsv: the measure has a value there, so the lanes
report the side as not computed, never as undefined. A side whose stated
domain leaves the graph out, where nothing shows the measure has no value, is
listed in runner/catalog/outside_domain.tsv with whose choice the domain is,
and is reported as outside the stated domain. The lists are held to
the manifest here (catalog_problems); they are not manifest keys because an
oracle script's inputs include its manifest blocks, and a note about a row is
no reason to run it again.
An oracle side marked `sampled: <why>` (a non-empty reason: it draws without a seed it controls)
keeps twice its tolerance when the `oracles` workflow reruns it; every other side is held to 1e-9
(scripts/oracle_jobs.py rerun_tolerance). A sampled side is not exact, so it declares no
`precision`. An exact side of an entry with a sampling tolerance declares one, `precision: {abs, rel}`:
beside another side it counts with that alone (scripts/agreement.py pair_tol, fuzz/triage.py
pair_tolerance), so that a wrong exact value does not hide in the room left for a candidate's draws. A
deterministic side whose tool's last digits follow the CPU declares `rerun: {abs,
rel}` (both keys, at most the side's tolerance) with `rerun_reason`, the measured cause; not with
`sampled`.
An entry with `uniqueness: hits` (HITS: runner/hits_spectrum.py) declares undefined, on every oracle,
exactly the fixtures whose leading singular value the classifier finds not simple (and beyond them
only fixtures without edges), read from hits_uniqueness.tsv, the classifier's evidence per fixture,
which must be current (recomputed here where NumPy is installed, and by runner/tests). An oracle of such an entry whose values follow another convention than the entry's (Gephi's
unit length, loops ignored) says so in `convention: {loops, scale}`, read when its own values are
checked against the leading singular subspace (scripts/oracle_jobs.py compare). Hubs and
authorities of one oracle must there be one answer, not only each valid; an oracle whose tool has no
call that returns both says `pair: separate`, with a note, and is judged vector by vector; one whose
call may return the two from blocks apart (a defect) says `pair: opposite_signs`, and its note names
the finding.
On an entry with `conditioned: hits`, a side that runs a power iteration (`power_step`, `power_tol`)
stops short of the exact vector by what its stopping rule leaves, which depends on the graph's
singular gap; its absolute tolerance is derived from that rule, not fitted to the differences seen:
it must lie between B and 2 B, B the largest element of the side's conditioned bound
(fuzz/compare.py conditioned_bound, computed from the graph and the side's rule alone) over the
fixtures where the side is a reference value and the bound exists (power_tolerance_problems;
recomputed where NumPy is installed).
A side declared undefined (`undefined_on`, `undefined_when`, outside `only_on`) says the measure
has no answer there. It is refused where its reference output holds a finite value and a side of
another lineage (agreement/lineage.toml) has a value on the same fixture: the row then has an
answer, and the tool's value either is it (no declaration is needed), differs from it by a
convention (`differs_on`/`differs_when`, the reason naming the value) or is a defect (a finding);
a tool with no answer writes none (undefined_valued, below).
The instrument knows no particular candidate, so no text beside a reference (the manifests, the
oracle scripts, their derived cases, agreement/*.toml) may explain a value, a tie rule or an option
by what "the candidate" does: every sentence that names the candidate says what is asked of any
candidate or judged of its answer (CANDIDATE_REQUIREMENT, candidate_problems, below).
A tool that answers and answers otherwise is not undefined: the script runs it there and the block
says so (`differs_when`/`differs_on`, `reason`). An `undefined_reason` that gives the difference
itself as the ground ("returns a different value", "no value is compared", "by the convention of
`reason`", "a defect, so it is not kept") is refused (left_out_problems). The words are all this
rule can read: a block that hides a difference under other words passes it, and is caught only where
undefined_valued finds the output, or by a reader.
A tolerance is derived from the method and the graph, or its row is in tolerance_unbounded.tsv
(entry, oracle or `*` for the entry's own, why), a list pinned at UNBOUNDED_ROWS that may only
shrink; prose that sets a tolerance by the largest difference seen is refused on any other row.
The prose names no tool under judgement (there is none: any tool may be judged) and cites only
documentation files that exist.
The `oracles` workflow runs it before any group.

    python3 check_manifest.py        # from harness/
"""

from __future__ import annotations

import functools
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (COMPARE_MODES, TAGS, fixture_names, golden_source,  # noqa: E402
                    load_manifest_by_area, manifest_files)

sys.path.insert(1, str(Path(__file__).resolve().parent.parent))
from runner import declared, scaled  # noqa: E402

APPLIES = {"any", "directed", "undirected"}
ORACLE_KEYS = {"call", "compare", "differs_when", "differs_on", "reason", "undefined_on",
               "undefined_when", "undefined_reason", "note", "only_on", "random_graphs", "partial",
               "tolerance", "precision", "tool_version", "pending_on", "pending_reason",
               "size_limit", "size_reason", "lines", "other_side", "exact_on", "sampled",
               "rerun", "rerun_reason", "convention", "power_tol", "power_step", "distance_offset",
               "expect", "witness", "everywhere", "pair", "seed_sample", "own_law", "held_on"}
SIZE_LIMIT_KEYS = {"nodes", "edges", "nm", "n_plus_m"}
ENTRY_KEYS = {"params", "applies_to", "requires_weights", "tolerance", "compare",
              "oracles", "note", "other_side", "object", "non_numbers", "randomized",
              "between_components", "uniqueness", "conditioned", "scaled", "most"}
# `between_components: exp`: an undirected node-by-node matrix (row i, element j for the pair i, j)
# compared by values, whose entries between connected components are exactly 0 (communicability,
# exp(A)); fuzz/compare.py judges those against 0 at the rounding scale of exp(A).
BETWEEN_COMPONENTS = {"exp"}
# `conditioned: <kind>`: the value solves a linear system of the graph (or is an eigenvector,
# a singular vector, or a difference of two large sums, or a sum of such differences), and a pair that differs under the
# tolerance is judged again within the per-element rounding bound a correct double-precision
# method may leave, from the graph's conditioning (fuzz/compare.py conditioned_bound). The kind
# names the system and must match the entry's function.
CONDITIONED = {"bonacich": ("bonacich",), "resistance": ("cx_resistance",), "kirchhoff": ("cx_effective_resistance",),
               "current_flow": ("cx_current_flow",), "second_order": ("cx_second_order",), "kemeny": ("cx_kemeny",),
               "closeness": ("cx_current_flow_closeness", "information_centrality"),
               "eigenvector": ("eigenvector",), "eigenpairs": ("graph_eigenvectors",),
               "eigenvector_centralization": ("centralization_eigenvector",), "pagerank": ("walks_ppr", "pagerank"),
               "hits": ("hits",), "group_endpoints": ("group",), "assortativity": ("assortativity_degree",),
               "reciprocal_mean": ("compactness", "dm_index"), "pair_correlation": ("reciprocity",),
               "nx_power": ("nxp_pagerank", "nxp_katz", "nxp_eigenvector", "nxp_hits"),
               "path_sums": ("harmonic", "closeness", "diameter", "mean_distance", "kpp_single", "compactness"),
               "modularity_matrix": ("gm_modularity", "matrix_operators"),
               "classical_scaling": ("classical_mds",), "spectrum": ("graph_spectrum",),
               "change_sums": ("ergm_change_sums",), "vitality": ("dm_closeness_vitality",)}
# `scaled`: how the numbers of the answer go with the weights (runner/scaled.py, which has the forms). The absolute part of the
# entry's tolerance is then taken times the size of the values, and never times more than 1: a bound of 1e-9 says nothing of
# distances near 1e-9. scripts/scaled_entries.py runs the definitions and holds that every such entry has it, and no other.
# An oracle's `power_tol: t` (on an entry of a sided kind of `conditioned`): the side runs a power
# iteration that stops when ||x_k - x_{k-1}||_1 < n t (eigenvector: x <- (A + I) x / ||(A + I) x||_2,
# NetworkX's and rustworkx's eigenvector_centrality; pagerank: NetworkX's pagerank, tol = t; its
# `power_step: t` there when tol is divided by the number of nodes, so that the step falls below t), and
# its conditioned bound is what that rule leaves instead of a dense solver's rounding.
# On kind hits (with `uniqueness: hits`): `power_tol: t` stops when the step's 1-norm falls below
# n t (graphblas-algorithms), `power_step: t` when it falls below t (NetworkX's and rustworkx's hits).
# On kind nx_power (the exact fixed points of NetworkX's power iterations): `power_tol: t` on the
# PageRank, Katz and eigenvector entries, `power_step: t` on the HITS entries, for the side that
# iterates at NetworkX's stopping rule.
# An oracle's `distance_offset: c` (kind path_sums): the side keeps c + d for every distance d and
# subtracts c again at the end, so its distances carry the rounding of numbers of the size of c.
# `seed_sample: ENTRY/ORACLE` (on a mean over seeds): the same tool's sample of single seeds. Where two
# such sides both have an undeclared sample of one entry, the laws of the samples judge them and the
# window on their means does not (runner/randomized.py seed_pair, harness/randomized.md).
# `own_law: F###` (on a side of a seeds entry, with differs_on): the finding that names why the tool
# follows a law of its own; there the laws, and not the window, judge its means too, as documented.
# The non-numbers a reference of the entry may hold (reference format 2, runner/cells.py); none
# without the key. scripts/golden_audit.py nonnumbers holds every reference to its entry's list.
NON_NUMBERS = ("nan", "inf", "-inf", "NA")
OBJECT_KEYS = {"check", "lines"}           # and, where the check cannot show the method: `proves`, what it does show
OPEN_SIDES = Path(__file__).resolve().parent / "one_sided_open.tsv"
OPEN_HEADER = "entry\toracle"
UNBOUNDED = Path(__file__).resolve().parent / "tolerance_unbounded.tsv"
UNBOUNDED_HEADER = "entry\toracle\twhy"
UNBOUNDED_ROWS = 5  # lower it when a bound is derived; never raise it
PROSE = ("reason", "undefined_reason", "note", "size_reason", "pending_reason", "rerun_reason", "sampled", "call")
# A tolerance set from the disagreement it judges. A published table's rounding is a derived bound
# (half a unit in the last place) and may report the difference seen beside it.
FITTED = re.compile(r"(?:twice|\d times|hence|about)\b[^.;]{0,60}\b(?:largest|widest|greatest)\b[^.;]{0,30}"
                    r"\b(?:difference|gap|spread|error|seen|observed)"
                    r"|\b(?:largest|widest|greatest)\s+(?:observed\s+)?(?:difference|gap|spread)\b[^.;]{0,40}"
                    r"\b(?:seen|observed|corpus)\b|\(largest\s+seen\)", re.I)
ROUNDING = re.compile(r"half a unit in the last place", re.I)
NAMED_CANDIDATE = re.compile(r"\b(?:the|this|our)\s+candidate(?:'s)?\b(?!\s+(?:pairs|node|set|cycle|value of|of largest))", re.I)
DOC_PATH = re.compile(r"(?<![\w/.])(docs/[\w./-]*\w)")


def bound_problem(value, keys: set[str], exact: bool) -> str:
    """Why `value` is not a mapping of non-negative numbers under `keys` (all of them when
    `exact`, at least one otherwise), or ""."""
    if not isinstance(value, dict) or not value or set(value) - keys or (exact and set(value) != keys):
        return "must be {" + ", ".join(f"{k}: ..." for k in sorted(keys)) + "}"
    for k, v in value.items():
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v or v < 0:
            return f"{k} must be a number, at least 0"
    return ""


def most_problems(every: dict, spec: dict) -> list[str]:
    """Problems of an entry's `most: ORACLE/ENTRY`: the output that holds the highest value there is (a proven
    optimum) of the quality the entry is a mean of; a mean above a side's window and not above it is no error."""
    oracle, _, entry = str(spec["most"]).partition("/")
    other = every.get(entry) or {}
    out = []
    side = (other.get("oracles") or {}).get(oracle)
    # an entry of proven optima, or the definition's side of a search for the most, which is the largest over every partition
    if side is None or not (entry.startswith("optimal_") or oracle == "definition" and (side or {}).get("compare") == "le"):
        out.append(f"{spec['most']!r} names no side of an entry of proven optima")
    mine, theirs = spec.get("params") or {}, other.get("params") or {}
    if spec.get("compare", "values") != "values" or "seeds" not in mine:
        out.append("on an entry that is no mean over seeds")
    if bool(mine.get("weighted")) != bool(theirs.get("weighted")) \
            or float(mine.get("resolution", 1)) != float(theirs.get("resolution", 1)) \
            or mine.get("objective", "modularity") != theirs.get("objective", "modularity"):
        out.append(f"{entry} is the optimum of another weighting, resolution or quality")
    return out


def seed_sample_problems(every: dict, spec: dict, link) -> list[str]:
    """Problems of an oracle side's `seed_sample: ENTRY/ORACLE`: the side is a mean over seeds, and that
    entry holds the same tool's seed sample of the same method."""
    key, _, oracle = str(link).partition("/")
    seeds = every.get(key) or {}
    if seeds.get("compare") != "distribution" or oracle not in (seeds.get("oracles") or {}):
        return [f"seed_sample {link!r} names no side of an entry compared as a distribution"]
    p, r, out = spec.get("params") or {}, seeds.get("randomized") or {}, []
    if not p.get("seeds"):
        out.append("seed_sample on an entry that is no mean over seeds")
    if "quality" not in (r.get("statistics") or []):
        out.append(f"seed_sample {link!r}: that sample holds no quality")
    mine = (p.get("objective", "modularity"), float(p.get("resolution", 1.0)), bool(p.get("weighted", False)))
    theirs = (r.get("objective"), float(r.get("resolution", 1.0)), bool(r.get("weighted", False)))
    if mine != theirs:
        out.append(f"seed_sample {link!r} is of another objective, resolution or weighting: {theirs}, not {mine}")
    return out


def own_law_problem(spec: dict, ospec: dict) -> str:
    """Why an oracle side may not carry its `own_law`, or ""."""
    if spec.get("compare") == "distribution" and ospec.get("differs_on") and re.fullmatch(
            r"F\d{3}", str(ospec["own_law"])):
        return ""
    return "own_law names a finding (F###), on a side of a seed sample with differs_on"


def load_open_sides(path: Path = OPEN_SIDES) -> set[tuple[str, str]]:
    out = set()
    if path.exists():
        for line in path.read_text().splitlines():
            if line.strip() and not line.startswith("#") and line != OPEN_HEADER:
                entry, oracle = (line.split("\t") + [""])[:2]
                out.add((entry, oracle))
    return out


def load_unbounded(path: Path = UNBOUNDED) -> list[tuple[str, str, str]]:
    return [tuple((line.split("\t") + ["", ""])[:3]) for line in path.read_text().splitlines()
            if line.strip() and not line.startswith("#") and line != UNBOUNDED_HEADER]


def unbounded_problems(every: dict, rows: list[tuple[str, str, str]], pin: int = UNBOUNDED_ROWS) -> list[str]:
    """Problems of the list of tolerances with no derived bound, and every other row whose prose
    fits its tolerance to the disagreement it judges."""
    out, name = [], UNBOUNDED.name
    listed = {(e, o) for e, o, _ in rows}
    if len(listed) != len(rows):
        out.append(f"{name}: a row is listed twice")
    if len(rows) != pin:
        out.append(f"{name}: {len(rows)} rows, pinned at {pin} (lower UNBOUNDED_ROWS when a bound is derived; "
                   "never raise it)")
    for e, o, why in rows:
        spec = every.get(e) or {}
        held = spec.get("tolerance") if o == "*" else ((spec.get("oracles") or {}).get(o) or {}).get("tolerance")
        if not held:
            out.append(f"{name}: {e} {o}: no such tolerance in the manifest; remove the line")
        if not why.strip():
            out.append(f"{name}: {e} {o}: says no reason")
    for e, spec in every.items():
        if not isinstance(spec, dict):
            continue
        for o, block in [("*", spec)] + list((spec.get("oracles") or {}).items()):
            note = " ".join(str((block or {}).get("note") or "").split())
            # An oracle's note may speak of its own tolerance or, when it has none, the entry's.
            if note and FITTED.search(note) and not ROUNDING.search(note) and not {(e, o), (e, "*")} & listed:
                out.append(f"{e}: oracle {o}: the note sets a tolerance by the largest difference seen; derive the "
                           f"bound from the method and the graph")
    return out


def prose_problems(every: dict, files: dict[str, str], root: Path) -> list[str]:
    """Prose that names a tool under judgement, and citations of documentation that does not
    exist (in values and comments of the manifest files, `files`: name -> text)."""
    out = []
    for e, spec in every.items():
        if not isinstance(spec, dict):
            continue
        for o, block in [("*", spec)] + list((spec.get("oracles") or {}).items()):
            for k in PROSE:
                text = " ".join(str((block or {}).get(k) or "").split())
                m = NAMED_CANDIDATE.search(text)
                if m:
                    out.append(f"{e}: oracle {o}: {k} is stated relative to {m.group()!r}; state it relative to the "
                               "established answer and the tool it describes")
    for name, text in files.items():
        for m in DOC_PATH.finditer(text):
            if not (root / m.group(1)).exists():
                out.append(f"{name}:{text.count(chr(10), 0, m.start()) + 1}: cites {m.group(1)}, which does not exist")
    return out


def open_sides(every: dict) -> set[tuple[str, str]]:
    """(entry, oracle) of every one-sided row whose open side has no bound."""
    out = set()
    for key, spec in every.items():
        if not isinstance(spec, dict):
            continue
        for oracle, ospec in (spec.get("oracles") or {}).items():
            if not isinstance(ospec, dict):
                continue
            mode = ospec.get("compare") or spec.get("compare") or "values"
            if mode in ("ge", "le") and "other_side" not in ospec and "other_side" not in spec:
                out.add((key, oracle))
    return out


# What a text beside a reference may say of the candidate: a duty or a permission, that it is judged,
# or its own answer (the object that is judged). Anything else describes one candidate's behaviour.
CANDIDATE_REQUIREMENT = re.compile(
    r"the candidate (?:must|may|answers with|evaluates|is (?:judged|held|asked|given|checked))\b"
    r"|(?:asked of|checks? of|checked of|bound on|checks|judges|holds|limits) the candidate\b"
    r"|the candidate's (?:output|answer|arcs|edge flows"
    r"|own (?:[\w-]+ )?(?:output|partitions?|sample|generators|merging)"
    r"|(?:[\w-]+ ){0,3}(?:sets?|partitions?|colourings?|decomposition|tours?|junction tree|clique))\b"
    r"|the candidate's [\w ]{0,40}must\b", re.I)
CANDIDATE_TEXTS = ("harness/manifest/*.yaml", "harness/oracles/*.py", "harness/oracles/*.R",
                   "harness/derived/*.py", "agreement/*.toml")


def candidate_mentions(text: str) -> list[tuple[int, str, bool]]:
    """(line, the words around it, allowed) for each mention of `the candidate` or `this candidate`
    in `text`, line breaks and comment signs read as spaces."""
    flat, lines, line, i = [], [], 1, 0
    for m in re.finditer(r"\n[ \t]*(?:#+[ \t]*)?|[ \t]+|.", text):
        s = m.group(0)
        flat.append(" " if s[0] in "\n \t" else s)
        lines.append(line)
        line += s.count("\n")
    flat = "".join(flat)
    allowed = [m.span() for m in CANDIDATE_REQUIREMENT.finditer(flat)]
    out = []
    for m in re.finditer(r"\bth(?:e|is) candidate\b", flat, re.I):
        ok = any(a <= m.start() and m.end() <= b for a, b in allowed)
        out.append((lines[m.start()], flat[max(0, m.start() - 40):m.end() + 60].strip(), ok))
    return out


def candidate_problems(root: Path | None = None) -> list[str]:
    """Every sentence beside a reference that explains it by one candidate's behaviour."""
    root = root or Path(__file__).resolve().parent.parent
    out = []
    for pattern in CANDIDATE_TEXTS:
        for p in sorted(root.glob(pattern)):
            for line, words, ok in candidate_mentions(p.read_text(encoding="utf-8")):
                if not ok:
                    out.append(f"{p.relative_to(root)}:{line}: a reference is not explained by what a "
                               f"candidate does (say what is asked of any candidate, or give the "
                               f"definition's or the tool's reason): ... {words} ...")
    return out


def sized_names() -> set[str]:
    """Names of the sized tier's fixtures (sizes/gen.py, sizes/sources.yaml):
    an entry may declare a difference on one of them."""
    import yaml
    here = Path(__file__).resolve().parent / "sizes"
    names = set()
    for line in (here / "gen.py").read_text().splitlines():
        line = line.strip()
        if line.startswith('Spec("'):
            names.add(line.split('"')[1])
    names |= {s["name"] for s in (yaml.safe_load((here / "sources.yaml").read_text()) or {})
              .get("networks", [])}
    return names


def duplicate_keys() -> list[str]:
    """Keys repeated within one mapping of a manifest file. PyYAML keeps the
    last value silently (a repeated `undefined_reason` once hid an oracle's
    other keys), so a repeat is an error."""
    import yaml

    found: list[str] = []

    class Loader(yaml.SafeLoader):
        pass

    def mapping(loader, node, deep=False):
        seen = set()
        for key_node, _ in node.value:
            if key_node.tag == "tag:yaml.org,2002:merge":
                continue
            key = loader.construct_object(key_node, deep=deep)
            if key in seen:
                found.append(f"{Path(node.start_mark.name).name} line {key_node.start_mark.line + 1}: "
                             f"duplicate key {key!r}")
            seen.add(key)
        return yaml.SafeLoader.construct_mapping(loader, node, deep)

    Loader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, mapping)
    for path in sorted((Path(__file__).resolve().parent / "manifest").glob("*.yaml")):
        with open(path) as f:
            yaml.load(f, Loader=Loader)
    return found


def lines_problem(lines, source: str, gvariant: str, only_on=None) -> str:
    """Why an oracle block's `lines` (the lines of the reference output its row compares, counted
    from 0 after the header) cannot be read as written, or "": a list of distinct line numbers,
    none negative (Python would count a negative one from the end), each present in every
    committed file the row reads (those of `only_on` when the block has it)."""
    if (not isinstance(lines, list) or not lines
            or not all(isinstance(i, int) and not isinstance(i, bool) and i >= 0 for i in lines)):
        return "must be a non-empty list of line numbers, 0 or more"
    if len(set(lines)) != len(lines):
        return "names a line twice"
    import common
    for path in sorted(common.GOLDEN.glob(f"{source}/*/{gvariant}.csv")):
        if only_on is not None and path.parent.name not in only_on:
            continue
        n = sum(1 for _ in path.open()) - 1
        if max(lines) >= n:
            return f"asks for line {max(lines)} and {path.parent.name}/{path.name} has {n}"
    return ""


def object_problems(p: str, spec: dict) -> list[str]:
    """An `object` declaration (the candidate answers with its object, the runner computes the
    entry's checks from it: runner/objects.py) names a check the runner has and describes the
    lines; the object is read as given, so the entry compares by `values` on every side."""
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from runner import objects
    o = spec["object"]
    if not isinstance(o, dict) or set(o) - {"proves"} != OBJECT_KEYS:
        return [f"{p}: object takes {sorted(OBJECT_KEYS)} and may take 'proves'"]
    out = []
    if o["check"] not in objects.CHECKS:
        out.append(f"{p}: object check {o['check']!r} is not one of runner/objects.py CHECKS")
    if not isinstance(o["lines"], str) or len(o["lines"].split()) < 3:
        out.append(f"{p}: object lines must describe the candidate's lines")
    if "proves" in o and (not isinstance(o["proves"], str) or len(o["proves"].split()) < 3):
        out.append(f"{p}: object proves must say what the check shows of an answer")
    modes = {spec.get("compare", "values")} | {(s or {}).get("compare", spec.get("compare", "values"))
                                                for s in (spec.get("oracles") or {}).values()}
    if modes != {"values"}:
        out.append(f"{p}: an object entry compares by values (the object is read as given), not {sorted(modes)}")
    return out


UNIQUENESS_TABLE = Path(__file__).resolve().parent / "hits_uniqueness.tsv"
UNIQUENESS_KINDS = ("hits", "hits_pair", "leading_eigen", "eigenvector", "eigenpairs", "girvan_newman")   # runner/not_unique.py KINDS
UNIQUENESS_SCALES = ("max", "sum", "unit")   # runner/hits_spectrum.py SCALES


def uniqueness_table() -> dict:
    """(fixture, loops) -> class, as committed in hits_uniqueness.tsv (plain text: the check runs
    where only PyYAML is installed)."""
    out = {}
    with open(UNIQUENESS_TABLE, encoding="utf-8") as f:
        rows = [ln.split("\t") for ln in f.read().splitlines() if ln and not ln.startswith("#")]
    for r in rows[1:]:
        out[(r[0], r[1])] = r[2]
    return out


def uniqueness_problems(p: str, spec: dict) -> list[str]:
    """An entry with `uniqueness: hits` (runner/hits_spectrum.py) reads A by its params (which,
    loops, scale), and every oracle of it declares undefined exactly the corpus fixtures whose
    leading singular value the classifier finds not simple: each of them (in undefined_on, or by a
    tag of undefined_when), and beyond them only fixtures without edges (no answer at all). A sized
    network has no verdict of the classifier here, so none may be named: a tool that gives nothing
    there has failed, and that is no property of the measure. The list
    is the classifier's, never a hand choice: a fixture added to the corpus, or a change of the
    classifier, shows up here. An entry with `uniqueness: leading_eigen` (runner/leading_eigen.py) reads
    the graph by its fn and is undirected; its list needs an eigensolver and is held to the classifier by
    runner/tests/test_leading_eigen.py. One with `uniqueness: girvan_newman` (runner/equal_divisions.py) keeps
    its references where several answers are right, so it has no list, and those
    with `eigenvector` or `eigenpairs` (runner/eigen_space.py) and `hits_pair` are held to its definition by runner/tests/test_eigen_space.py."""
    from common import fixture_names, load_fixture
    kind = spec["uniqueness"]
    if kind not in UNIQUENESS_KINDS:
        return [f"{p}: uniqueness must be one of {list(UNIQUENESS_KINDS)}"]
    params = spec.get("params") or {}
    if kind == "leading_eigen":
        return ([] if params.get("fn") == "leading_eigen" and spec.get("applies_to") == "undirected" else
                [f"{p}: uniqueness: leading_eigen needs fn leading_eigen on undirected graphs"])
    if kind == "eigenvector":
        fn = params.get("fn")
        return ([] if fn in ("eigenvector", "nxp_eigenvector", "centralization_eigenvector")
                or (fn == "twomode" and params.get("measure") == "eigenvector") else
                [f"{p}: uniqueness: eigenvector needs the leading eigenvector of the network or its centralization"])
    if kind == "eigenpairs":
        return ([] if params.get("fn") == "graph_eigenvectors" or (params.get("fn"), params.get("output")) == ("gm_fiedler", "vector")
                else [f"{p}: uniqueness: eigenpairs needs fn graph_eigenvectors, or gm_fiedler with output vector"])
    if kind == "hits_pair":
        return [] if params.get("fn") == "nxp_hits" else [f"{p}: uniqueness: hits_pair needs fn nxp_hits"]
    if kind == "girvan_newman":
        known = params in ({"fn": "girvan_newman", "output": "membership"}, {"fn": "girvan_newman"},
                           {"fn": "girvan_newman_cut", "groups": params.get("groups")})
        return ([] if known and spec.get("applies_to") == "undirected" else
                [f"{p}: uniqueness: girvan_newman needs fn girvan_newman (alone or with output membership) or "
                 "girvan_newman_cut, on undirected graphs"])
    if (params.get("which") not in ("hubs", "authorities") or params.get("loops", "twice") not in
            ("twice", "once", "ignore") or params.get("scale") not in UNIQUENESS_SCALES):
        return [f"{p}: uniqueness: hits needs params which (hubs, authorities), loops and scale "
                f"({', '.join(UNIQUENESS_SCALES)})"]
    table = uniqueness_table()
    out = []

    def classes(prm):
        nonunique, edgeless = set(), set()
        rule = prm.get("loops", "twice")
        for name in fixture_names():
            loops = rule + (", parallel once" if prm.get("parallel") == "once"
                            and "multi_edges" in load_fixture(name).tags else "")
            cls = table.get((name, loops))
            if cls is None:
                out.append(f"{p}: {UNIQUENESS_TABLE.name} has no row for {name} with loops {loops}: "
                           "regenerate it (python3 -m runner.hits_spectrum table harness/fixtures)")
            elif cls in ("not_unique", "unresolved"):
                nonunique.add(name)
            elif cls == "no_edges":
                edgeless.add(name)
        return nonunique, edgeless
    for oracle, ospec in (spec.get("oracles") or {}).items():
        if not isinstance(ospec, dict):
            continue
        if "pair" in ospec and (ospec["pair"] not in ("separate", "opposite_signs") or not ospec.get("note")
                                or ospec["pair"] == "opposite_signs" and not re.search(r"\bF\d{3}\b", ospec["note"])):
            out.append(f"{p}: oracle {oracle}: pair is `separate` (the tool has no call that returns hubs and "
                       "authorities together, so each is judged alone), with a note that says so, or "
                       "`opposite_signs` (its one call may return the two from blocks apart), with a note that "
                       "names the finding")
        conv = ospec.get("convention")
        if conv is not None and (not isinstance(conv, dict) or not conv or set(conv) - {"loops", "parallel", "scale"}
                                 or conv.get("loops", "twice") not in ("twice", "once", "ignore")
                                 or conv.get("parallel", "each") not in ("each", "once")
                                 or conv.get("scale", "max") not in UNIQUENESS_SCALES):
            out.append(f"{p}: oracle {oracle}: convention takes loops (twice, once, ignore), parallel (each, once) and scale "
                       f"({', '.join(UNIQUENESS_SCALES)}): the oracle's own, for the subspace check of its values")
        # the entry's value is what the oracle declares undefined, and the oracle's own convention
        # (loops, parallel) may join or split blocks: a fixture not unique under either is listed
        nonunique, edgeless = classes(params)
        if isinstance(conv, dict) and conv:
            more, _e = classes(dict(params, **conv))
            nonunique |= more
        listed = set(ospec.get("undefined_on") or [])
        when = set(ospec.get("undefined_when") or [])

        def covered(name):
            fx = load_fixture(name)
            return name in listed or bool(when & (set(fx.tags) | {"directed" if fx.directed else "undirected"}))
        missing = sorted(f for f in nonunique if not covered(f))
        extra = sorted(listed - nonunique - edgeless)
        if missing:
            out.append(f"{p}: oracle {oracle}: the leading singular value is not simple on {', '.join(missing)} "
                       "(runner/hits_spectrum.py): declare them in undefined_on")
        if extra:
            out.append(f"{p}: oracle {oracle}: undefined_on lists {', '.join(extra)}, where the leading singular "
                       "value is simple and the graph has edges: the value is unique there")
    return out


def randomized_problems(key, spec) -> list[str]:
    """The `randomized:` block's problems (harness/randomized.md), as runner/randomized.py reads it."""
    root = str(Path(__file__).resolve().parent.parent)
    if root not in sys.path:
        sys.path.insert(0, root)
    from runner import randomized
    return randomized.spec_problems(key, spec)


NOT_COMPUTED = re.compile(r"(?:^|[.:;] )(?:Not computed|Not enumerated|Too large)\b")


def not_computed_missing(every: dict, listed: dict) -> list[str]:
    """Blocks whose undefined_reason says that the search was not run ("Not computed: ...") with a
    fixture of undefined_on that not_computed.tsv leaves out: without the line the lanes report the
    fixture as one where the measure has no value."""
    out = []
    for key, spec in every.items():
        for oracle, ospec in ((spec or {}).get("oracles") or {}).items():
            why = " ".join(str((ospec or {}).get("undefined_reason") or "").split())
            left = set((ospec or {}).get("undefined_on") or []) - listed.get((key, oracle), set())
            if left and NOT_COMPUTED.search(why):
                out.append(f"not_computed.tsv: {key} / {oracle} says the search was not run, and "
                           f"{', '.join(sorted(left))} is not listed")
    return out


def catalog_problems(every: dict) -> list[str]:
    """Lines of runner/catalog/not_computed.tsv that name no fixture the block declares undefined
    (in its undefined_on, or carrying a tag of its undefined_when), and lines of
    runner/catalog/bounds_proven.tsv that name no one-sided block with an other_side."""
    root = str(Path(__file__).resolve().parent.parent)
    if root not in sys.path:
        sys.path.insert(0, root)
    from runner import verify
    import json
    out = []
    harness = Path(__file__).resolve().parent
    tags = {}
    for d in (harness / "fixtures").iterdir():
        if (d / "meta.json").exists():
            m = json.loads((d / "meta.json").read_text())
            tags[d.name] = set(m.get("tags", [])) | {"directed" if m["directed"] else "undirected"}
    listed = [("not_computed.tsv", k, set(v)) for k, v in sorted(verify.load_not_computed().items())]
    listed += [("outside_domain.tsv", k, set(v)) for k, v in sorted(verify.load_outside_domain().items())]
    for name, (key, oracle), fixtures in listed:
        ospec = ((every.get(key) or {}).get("oracles") or {}).get(oracle)
        if not isinstance(ospec, dict):
            out.append(f"{name}: {key} / {oracle} is no oracle block of the manifest")
            continue
        when = set(ospec.get("undefined_when") or [])
        loose = sorted(g for g in fixtures - set(ospec.get("undefined_on") or []) if not tags.get(g, set()) & when)
        if loose:
            out.append(f"{name}: {key} / {oracle}: {', '.join(loose)} not declared undefined by the block "
                       "(undefined_on, undefined_when)")
    out += not_computed_missing(every, verify.load_not_computed())
    both = {(k, g) for k, v in verify.load_not_computed().items() for g in v} & {
        (k, g) for k, v in verify.load_outside_domain().items() for g in v}
    out += [f"outside_domain.tsv: {k[0]} / {k[1]} on {g} is also in not_computed.tsv" for k, g in sorted(both)]
    out += [f"outside_domain.tsv: {k[0]} / {k[1]} on {g} does not say whose choice the domain is"
            for k, v in sorted(verify.load_outside_domain().items()) for g, w in sorted(v.items()) if not w.strip()]
    for (key, oracle), why in sorted(verify.load_bounds_proven().items()):
        spec = every.get(key) or {}
        ospec = (spec.get("oracles") or {}).get(oracle)
        if not isinstance(ospec, dict):
            out.append(f"bounds_proven.tsv: {key} / {oracle} is no oracle block of the manifest")
        elif (ospec.get("compare") or spec.get("compare")) not in ("ge", "le") or not (
                "other_side" in ospec or "other_side" in spec):
            out.append(f"bounds_proven.tsv: {key} / {oracle} is not a one-sided row with an other_side")
        elif not why.strip():
            out.append(f"bounds_proven.tsv: {key} / {oracle} names no theorem")
    return out


@functools.lru_cache(maxsize=1)
def fixture_tags() -> dict:
    """{network of the small corpus: its tags and direction}."""
    out = {}
    for p in sorted((Path(__file__).resolve().parent / "fixtures").glob("*/meta.json")):
        m = json.loads(p.read_text())
        out[p.parent.name] = set(m.get("tags", [])) | {"directed" if m["directed"] else "undirected"}
    return out


def bare_networks(ospec: dict, covered: set) -> list[str]:
    """What is left without a form where a `within` lists its networks (`only_on`): a network the difference covers that no
    list names, or the networks outside the corpus that carry a tag."""
    forms = [f for f in ospec["expect"] if isinstance(f, dict)] if isinstance(ospec["expect"], list) else []
    lists = [declared.networks(f, None) for f in forms]
    if not lists or None in lists:
        return []
    left = sorted(covered - {g for x in lists if isinstance(x, list) for g in x if isinstance(g, str)})
    if left:
        return [f"expect: no form holds on {', '.join(left)}, which the difference covers"]
    return ["expect: no form holds on a network outside the corpus with a tag of differs_when"] if ospec.get("differs_when") else []


def held_on_problems(spec: dict, oracle: str, ospec: dict) -> list[str]:
    """`held_on`: networks on which the tags of differs_when do not speak, because the method leaves no choice there
    and the definition gives the answer (harness/forced.py; the lists are recomputed by scripts/tests/test_forced.py).
    The definition has a value on each, and on each network it has a value on the side is held, declared apart by
    name, or without a value."""
    if "held_on" not in ospec:
        return []
    held, given = set(ospec["held_on"] or []), set(((spec["oracles"].get("definition") or {}).get("only_on")) or [])
    apart = set(ospec.get("differs_on") or []) | set(ospec.get("pending_on") or []) | set(ospec.get("undefined_on") or [])
    out = []
    if not held or not ospec.get("differs_when"):
        out.append("held_on names the networks that differs_when does not cover: it needs both")
    if held - given:
        out.append(f"held_on names networks the definition has no value on (only_on): {sorted(held - given)}")
    if held & apart:
        out.append(f"held_on names networks the side is declared apart on: {sorted(held & apart)}")
    if given - held - apart:
        out.append(f"the definition has a value on {sorted(given - held - apart)}: held_on, or declared by name")
    return out


def side_class(spec: dict, oracle: str, ospec: dict, fixture: str, tags: set) -> str:
    """undefined | documented | bound | value of one oracle side on one fixture, as the reference
    packs class it (scripts/refpack.py rows; scripts/tests/test_check_manifest.py holds the two equal)."""
    if (fixture in ospec.get("undefined_on", []) or tags & set(ospec.get("undefined_when", []))
            or ("only_on" in ospec and fixture not in ospec["only_on"])):
        return "undefined"
    if (fixture in ospec.get("pending_on", []) or fixture in ospec.get("differs_on", [])
            or tags & declared.difference_tags(ospec, fixture)):
        return "documented"
    return "bound" if ospec.get("compare", spec.get("compare", "values")) in ("ge", "le") else "value"


def load_lineages(root: Path):
    """oracle -> lineage for an entry of an area, by the rule of agreement/lineage.toml (the tool's
    library in data/tools.json, [[source]], [[wrapper]], [[shared]]); None where either file is not
    checked out."""
    import json
    import tomllib
    lin, tools = root / "agreement" / "lineage.toml", root / "data" / "tools.json"
    if not lin.exists() or not tools.exists():
        return None
    d = tomllib.loads(lin.read_text())
    library = {t["id"]: t["library"] for t in json.loads(tools.read_text())}
    library.update({s["id"]: s["lineage"] for s in d.get("source", [])})

    def covers(entries, e):
        return entries == "*" or e in entries

    def of(oracle: str, entry: str, area: str) -> str:
        tool = oracle.split("/", 1)[0]
        if tool == "definition":
            return next((s["lineage"] for s in d.get("shared", []) if s["area"] == area
                         and s["oracle"] == "definition" and covers(s["entries"], entry)), "definition")
        for w in d.get("wrapper", []):
            if w["tool"] == tool and covers(w["entries"], entry):
                return w["lineage"]
        return library.get(tool, tool)
    return of


LEFT_OUT = re.compile(
    r"\b(?:return|give|report|write|compute|answer)s? (?:a|an|its own|some)?\s*(?:different|other|another|wrong)"
    r" (?:value|number|answer|result)s?\b"
    r"|\bno value is compared|\bconvention of [`']?reason\b"
    r"|\b(?:defect|convention|differ\w*|wrong)\b[^.]*\b(?:so|and) (?:it|the value|the output|its value) is not"
    r" (?:kept|compared|run)\b", re.I)


def left_out_problems(every: dict) -> list[str]:
    """A tool's block that leaves inputs out because the tool's value differs there."""
    out = []
    for key, spec in every.items():
        for oracle, ospec in (spec.get("oracles") or {}).items():
            hit = LEFT_OUT.search(" ".join(str((ospec or {}).get("undefined_reason", "")).split()))
            if hit and oracle != "definition":
                out.append(f"{key}/{oracle}: undefined_reason leaves inputs out because the tool's value differs "
                           f"({hit.group(0)!r}): run the tool there and declare the difference "
                           "(differs_when or differs_on, with its cause in reason)")
    return out


def undefined_valued(areas: dict, harness: Path | None = None, lineage=None) -> list[tuple]:
    """(area, entry, oracle, fixture, other) for every side declared undefined whose reference output
    holds a finite value while `other`, a side of class value and of another lineage, has a reference
    output on the same fixture. `areas`: the manifest by area; the fixtures and reference outputs are
    those of `harness` (this directory)."""
    import json
    import math
    harness = harness or Path(__file__).resolve().parent
    root = str(harness.parent)
    if root not in sys.path:
        sys.path.insert(0, root)
    from runner import references as refs
    lineage = lineage or load_lineages(harness.parent) or (lambda oracle, _entry, _area: oracle.split("/", 1)[0])
    metas = {}
    for g in sorted(p.name for p in (harness / "fixtures").iterdir() if (p / "meta.json").exists()):
        m = json.loads((harness / "fixtures" / g / "meta.json").read_text())
        metas[g] = (m, set(m.get("tags", [])) | {"directed" if m["directed"] else "undirected"})
    cache = {}

    def values(oracle, entry, g, spec, ospec):
        src, var = golden_source(oracle, entry)
        path = str(harness / "golden" / src / g / f"{var}.csv")
        if path not in cache:
            cache[path] = refs.parse_golden(path)
        raw = cache[path]
        if raw is None:
            return None
        vals = refs.lines_of(raw, ospec["lines"]) if "lines" in ospec else raw
        return refs.mode_values(vals, spec.get("compare", "values"))

    out = []
    for area, entries in sorted(areas.items()):
        for key, spec in (entries or {}).items():
            if not isinstance(spec, dict) or not isinstance(spec.get("oracles"), dict):
                continue
            oracles = {o: (s or {}) for o, s in spec["oracles"].items()}
            if not any("undefined_on" in s or "undefined_when" in s or "only_on" in s for s in oracles.values()):
                continue
            for g, (meta, tags) in metas.items():
                kind = spec.get("applies_to", "any")
                if ((kind == "directed" and not meta["directed"]) or (kind == "undirected" and meta["directed"])
                        or (spec.get("requires_weights") and not meta["weighted"])):
                    continue
                live = {o: s for o, s in oracles.items() if "/" not in o or g in s.get("only_on", [])}
                klass = {o: side_class(spec, o, s, g, tags) for o, s in live.items()}
                for o in sorted(live):
                    if klass[o] != "undefined":
                        continue
                    v = values(o, key, g, spec, live[o])
                    if not v or not any(math.isfinite(x) for x in v):
                        continue
                    mine = lineage(o, key, area)
                    other = next((b for b in sorted(live) if klass[b] == "value" and lineage(b, key, area) != mine
                                  and values(b, key, g, spec, live[b]) is not None), None)
                    if other is not None:
                        out.append((area, key, o, g, other))
    return out


def undefined_valued_problems(areas: dict, harness: Path | None = None, lineage=None) -> list[str]:
    by = {}
    for area, key, o, g, other in undefined_valued(areas, harness, lineage):
        by.setdefault((area, key, o), []).append((g, other))
    return [f"manifest/{area}.yaml: {key}: oracle {o}: declared undefined on {', '.join(g for g, _b in hits)}, "
            f"where its reference output holds a finite value and another lineage has a value "
            f"({', '.join(sorted({b for _g, b in hits}))}): the row has an answer, so declare the tool's value a "
            f"convention (differs_on or differs_when, the reason naming the value), report it as a finding, or "
            f"have the oracle write no value there"
            for (area, key, o), hits in sorted(by.items())]


_POWER_BOUNDS: dict = {}


def power_bounds(areas: dict, harness: Path | None = None) -> dict:
    """{(area, entry, oracle): (B, fixture)} for every power-iteration side (`power_step` or
    `power_tol`) of an entry with `conditioned: hits`: B is the largest element of the side's
    conditioned bound over the fixtures where the side is of class value and the graph has a bound,
    and `fixture` the one that reaches it. The bound is what the side's stopping rule can leave on
    that graph (fuzz/compare.py _hits_bound): nothing of the reference outputs enters it."""
    import json
    harness = harness or Path(__file__).resolve().parent
    for d in (harness.parent, harness.parent / "fuzz"):
        if str(d) not in sys.path:
            sys.path.insert(0, str(d))
    import compare as fuzz_compare
    out = {}
    graphs = {}
    for area, entries in sorted(areas.items()):
        for key, spec in (entries or {}).items():
            if not isinstance(spec, dict) or spec.get("conditioned") != "hits":
                continue
            for oracle, ospec in (spec.get("oracles") or {}).items():
                ospec = ospec or {}
                if "power_step" not in ospec and "power_tol" not in ospec:
                    continue
                best = (0.0, None)
                for g in sorted(p.name for p in (harness / "fixtures").iterdir() if (p / "meta.json").exists()):
                    if g not in graphs:
                        meta = json.loads((harness / "fixtures" / g / "meta.json").read_text())
                        graphs[g] = (meta, set(meta.get("tags", [])) | {"directed" if meta["directed"] else "undirected"},
                                     fuzz_compare.weighted_edges((harness / "fixtures" / g / "edges.csv").read_text()))
                    meta, tags, edges = graphs[g]
                    kind = spec.get("applies_to", "any")
                    if ((kind == "directed" and not meta["directed"]) or (kind == "undirected" and meta["directed"])
                            or (spec.get("requires_weights") and not meta["weighted"])
                            or side_class(spec, oracle, ospec, g, tags) != "value"):
                        continue
                    params = dict(spec.get("params") or {}, **(ospec.get("convention") or {}))
                    rule = (fuzz_compare.power_tol_of(ospec), fuzz_compare.power_step_of(ospec))
                    memo = (str(harness), g, repr(sorted(params.items())), rule)
                    if memo not in _POWER_BOUNDS:      # a function of the graph and the rule alone
                        b = fuzz_compare.conditioned_bound("hits", meta["n"], edges, meta["directed"], params,
                                                           rule[0], False, rule[1])
                        _POWER_BOUNDS[memo] = max(b) if b else None
                    if _POWER_BOUNDS[memo] is not None and _POWER_BOUNDS[memo] > best[0]:
                        best = (_POWER_BOUNDS[memo], g)
                out[(area, key, oracle)] = best
    return out


def scaled_problems(spec: dict) -> list[str]:
    """`scaled`: how the numbers go with the weights (runner/scaled.py; scripts/scaled_entries.py runs the definitions and holds
    each mark to what it finds). The places where a verdict is given take a side's tolerance times the size of its values, and no
    other bound with an absolute part, so such an entry has none."""
    out = [x for x in [scaled.problem(spec["scaled"])] if x]
    for name, block in [("the entry", spec), *((f"oracle {o}", b or {}) for o, b in (spec.get("oracles") or {}).items())]:
        out += [f"{name}: {k} with an absolute part, which is not taken times the size of the values" for k in ("precision", "other_side", "rerun")
                if isinstance(block.get(k), dict) and float(block[k].get("abs") or 0) > 0]
    return out


def power_tolerance_problems(areas: dict, harness: Path | None = None) -> list[str]:
    """A power-iteration side of a `conditioned: hits` entry declares the absolute tolerance its
    stopping rule leaves: between B and 2 B (power_bounds)."""
    out = []
    for (area, key, oracle), (bound, g) in sorted(power_bounds(areas, harness).items()):
        spec = areas[area][key]
        tol = (spec["oracles"][oracle] or {}).get("tolerance", spec.get("tolerance")) or {}
        try:
            have = float(tol.get("abs", 0))
        except (TypeError, ValueError, AttributeError):
            continue                 # its shape is reported by the tolerance check
        if g is not None and not bound <= have <= 2 * bound:
            out.append(f"manifest/{area}.yaml: {key}: oracle {oracle}: tolerance abs {have:g} is not what its stopping "
                       f"rule leaves: the conditioned bound reaches {bound:.3g} on {g}, so abs must lie between "
                       f"{bound:.3g} and {2 * bound:.3g} (derived from the graph and the rule, not fitted)")
    return out


def check(allowed_open: set[tuple[str, str]] | None = None) -> list[str]:
    problems = duplicate_keys()
    fixtures = set(fixture_names()) | sized_names()
    try:
        areas = load_manifest_by_area(include_presets=True)
    except ValueError as e:
        return [str(e)]
    every = {k: v for entries in areas.values() for k, v in entries.items()}
    problems += unbounded_problems(every, load_unbounded())
    problems += prose_problems(every, {f"manifest/{p.name}": p.read_text() for p in manifest_files()},
                               Path(__file__).resolve().parents[1])

    for area, entries in areas.items():
        where = f"manifest/{area}.yaml"
        if not isinstance(entries, dict):
            problems.append(f"{where}: not a mapping of measures")
            continue
        for key, spec in entries.items():
            p = f"{where}: {key}"
            if not isinstance(spec, dict):
                problems.append(f"{p}: not a mapping")
                continue
            for k in spec:
                if k not in ENTRY_KEYS:
                    problems.append(f"{p}: unknown key {k!r}")
            params = spec.get("params")
            if not isinstance(params, dict) or "fn" not in params:
                problems.append(f"{p}: needs params: {{fn: ...}}")
            if "object" in spec:
                problems += object_problems(p, spec)
            if "uniqueness" in spec:
                problems += uniqueness_problems(p, spec)
            if "randomized" in spec or spec.get("compare") == "distribution":
                problems += [f"{where}: {x}" for x in randomized_problems(key, spec)]
            if spec.get("applies_to") not in APPLIES:
                problems.append(f"{p}: applies_to must be one of {sorted(APPLIES)}")
            tol = spec.get("tolerance")
            if not isinstance(tol, dict) or {"rel", "abs"} - set(tol):
                problems.append(f"{p}: needs tolerance: {{rel: ..., abs: ...}}")
            else:
                for k in ("rel", "abs"):
                    try:
                        if float(tol[k]) < 0:
                            problems.append(f"{p}: tolerance.{k} is negative")
                    except (TypeError, ValueError):
                        problems.append(f"{p}: tolerance.{k} is not a number")
            if "most" in spec:
                problems += [f"{p}: most: {x}" for x in most_problems(every, spec)]
            if "scaled" in spec:
                problems += [f"{p}: scaled: {x}" for x in scaled_problems(spec)]
            if "non_numbers" in spec:
                nn = spec["non_numbers"]
                if (not isinstance(nn, list) or not nn or len(set(map(str, nn))) != len(nn)
                        or any(x not in NON_NUMBERS for x in nn)):
                    problems.append(f"{p}: non_numbers is a non-empty list of distinct tokens of {list(NON_NUMBERS)}")
                elif nn != [x for x in NON_NUMBERS if x in nn]:
                    problems.append(f"{p}: non_numbers in the order {list(NON_NUMBERS)}")
            if "between_components" in spec and (
                    spec["between_components"] not in BETWEEN_COMPONENTS
                    or spec.get("applies_to") != "undirected" or spec.get("compare", "values") != "values"
                    or any("compare" in (o or {}) or (o or {}).get("partial")
                           for o in (spec.get("oracles") or {}).values())):
                problems.append(f"{p}: between_components must be one of {sorted(BETWEEN_COMPONENTS)}, on an "
                                "undirected entry compared by values on every side, none partial")
            if spec.get("uniqueness") != "hits" and any("pair" in (o or {})
                                                        for o in (spec.get("oracles") or {}).values()):
                problems.append(f"{p}: an oracle's pair belongs on an entry with uniqueness: hits")
            if "conditioned" in spec:
                kind = spec["conditioned"]
                params = spec.get("params") or {}
                if params.get("fn") == "reading":          # the measure is the one it reads
                    params = (every.get(params.get("of")) or {}).get("params") or {}
                if (kind not in CONDITIONED or params.get("fn") not in CONDITIONED[kind]
                        or spec.get("compare", "values") != "values"
                        or (kind == "bonacich" and ("exponent" not in params or params.get("weighted")))
                        or (kind == "eigenpairs" and params.get("kind") not in ("adjacency", "laplacian",
                                                                                 "signless_laplacian"))
                        or (kind == "eigenvector" and (params.get("simple") or params.get("symmetrize")))
                        or (kind in ("resistance", "kirchhoff", "current_flow", "second_order", "kemeny") and spec.get("applies_to") != "undirected")
                        or (kind == "hits" and spec.get("uniqueness") != "hits")
                        or (kind == "group_endpoints" and (params.get("measure") != "betweenness"
                                                           or params.get("weighted")))
                        or (kind == "assortativity" and (params.get("weighted")
                                                         or not params.get("normalized", True)))
                        or (kind == "path_sums" and (not params.get("weighted")
                                                     or params.get("unreachable", "ignore") != "ignore"
                                                     or (params.get("fn") == "kpp_single"
                                                         and params.get("measure") != "distance_fragmentation")))
                        or (kind == "modularity_matrix" and (not params.get("weighted")
                                                             or params.get("kind", "modularity") != "modularity"))
                        or (kind == "spectrum" and (params.get("kind") != "laplacian" or not params.get("weighted")
                                                    or spec.get("applies_to") != "undirected"))
                        or (kind == "vitality" and not params.get("weighted"))
                        or (kind == "classical_scaling" and (params.get("output") not in ("points", "stress", "eigenvalues") or params.get("weighted")))
                        or (kind == "pair_correlation" and (params.get("mode") != "correlation" or spec.get("applies_to") != "directed"))
                        or any("compare" in (o or {}) for o in (spec.get("oracles") or {}).values())):
                    problems.append(f"{p}: conditioned must be one of {sorted(CONDITIONED)} on an entry of its "
                                    "function compared by values (bonacich: an unweighted exponent; the "
                                    "Laplacian kinds: undirected; eigenpairs: the adjacency, Laplacian or "
                                    "signless Laplacian; eigenvector: not simple or symmetrized; hits: with "
                                    "uniqueness hits; group_endpoints: unweighted group betweenness; assortativity: "
                                    "unweighted and normalized; path_sums: weighted, unreachable nodes ignored, of the key players the distance fragmentation; "
                                    "modularity_matrix: weighted; classical_scaling: the points of the hop distances, their stress and the eigenvalues; "
                                    "vitality: weighted; pair_correlation: reciprocity as a correlation, directed)")
            for oracle, ospec in (spec.get("oracles") or {}).items():
                t = (ospec or {}).get("power_tol")
                if t is not None and (spec.get("conditioned") not in ("eigenvector", "eigenpairs", "pagerank", "hits",
                                                                      "nx_power")
                                      or (spec.get("conditioned") == "nx_power"
                                          and (spec.get("params") or {}).get("fn") == "nxp_hits")
                                      or isinstance(t, bool) or not isinstance(t, (int, float)) or not 0 < t < 1):
                    problems.append(f"{p}: oracle {oracle}: power_tol must be a number in (0, 1) on an entry "
                                    "whose conditioned kind is eigenvector, eigenpairs, pagerank, hits or "
                                    "nx_power (there not on HITS, which takes power_step)")
                t = (ospec or {}).get("distance_offset")
                if t is not None and (spec.get("conditioned") != "path_sums" or isinstance(t, bool)
                                      or not isinstance(t, (int, float)) or not 0 < t < float("inf")):
                    problems.append(f"{p}: oracle {oracle}: distance_offset must be a positive number on an entry "
                                    "whose conditioned kind is path_sums")
                t = (ospec or {}).get("power_step")
                if t is not None and (not (spec.get("conditioned") in ("hits", "pagerank")
                                           or (spec.get("conditioned") == "nx_power"
                                               and (spec.get("params") or {}).get("fn") == "nxp_hits"))
                                      or "power_tol" in (ospec or {})
                                      or isinstance(t, bool) or not isinstance(t, (int, float)) or not 0 < t < 1):
                    problems.append(f"{p}: oracle {oracle}: power_step must be a number in (0, 1), without "
                                    "power_tol, on an entry whose conditioned kind is hits or pagerank (or nx_power, on HITS)")
            if spec.get("compare", "values") not in COMPARE_MODES:
                problems.append(f"{p}: compare must be one of {sorted(COMPARE_MODES)}")
            if "other_side" in spec:
                why = bound_problem(spec["other_side"], {"rel", "abs"}, False)
                if why:
                    problems.append(f"{p}: other_side {why}")
            oracles = spec.get("oracles")
            if not isinstance(oracles, dict) or not oracles:
                problems.append(f"{p}: needs at least one oracle")
                continue
            for oracle, ospec in oracles.items():
                q = f"{p}: oracle {oracle}"
                if not isinstance(ospec, dict) or "call" not in ospec:
                    problems.append(f"{q}: needs call")
                    continue
                if "precision" in ospec:
                    pr = ospec["precision"]
                    if (not isinstance(pr, dict) or set(pr) != {"rel", "abs"}
                            or not all(isinstance(pr[k], (int, float)) and pr[k] >= 0 for k in pr)):
                        problems.append(f"{q}: precision must be {{rel: ..., abs: ...}}, both at least 0")
                if "sampled" in ospec:
                    if not isinstance(ospec["sampled"], str) or not ospec["sampled"].strip():
                        problems.append(f"{q}: sampled must say why the side cannot reproduce (a non-empty reason)")
                    elif "precision" in ospec:
                        problems.append(f"{q}: a sampled side declares no precision (precision is an exact side's)")
                if "rerun" in ospec or "rerun_reason" in ospec:
                    why = bound_problem(ospec.get("rerun"), {"rel", "abs"}, True)
                    side = ospec.get("tolerance") or spec.get("tolerance") or {}
                    if why:
                        problems.append(f"{q}: rerun {why}")
                    elif not isinstance(ospec.get("rerun_reason"), str) or not ospec["rerun_reason"].strip():
                        problems.append(f"{q}: rerun needs rerun_reason (the measured cause)")
                    elif "sampled" in ospec:
                        problems.append(f"{q}: rerun and sampled together (a sampled side keeps its tolerance)")
                    elif any(float(ospec["rerun"][k]) > float(side.get(k, 0)) for k in ("abs", "rel")):
                        problems.append(f"{q}: rerun is wider than the side's tolerance")
                if "tolerance" in ospec:
                    why = bound_problem(ospec["tolerance"], {"rel", "abs"}, True)
                    if why:
                        problems.append(f"{q}: tolerance {why}")
                if "other_side" in ospec:
                    why = bound_problem(ospec["other_side"], {"rel", "abs"}, False)
                    mode = ospec.get("compare") or spec.get("compare") or "values"
                    if why:
                        problems.append(f"{q}: other_side {why}")
                    elif mode not in ("ge", "le"):
                        problems.append(f"{q}: other_side on a row that is not one-sided (compare: {mode})")
                source, gvariant = golden_source(oracle, key)
                if "lines" in ospec:
                    why = lines_problem(ospec["lines"], source, gvariant, ospec.get("only_on"))
                    if why:
                        problems.append(f"{q}: lines {why}")
                if source != oracle:
                    # A convention check reads another entry's golden files:
                    # that entry must list the oracle, and the check must say
                    # on which fixtures it runs.
                    if source not in every.get(gvariant, {}).get("oracles", {}):
                        problems.append(f"{q}: no entry {gvariant!r} with oracle {source!r}")
                    if "only_on" not in ospec:
                        problems.append(f"{q}: a convention check needs only_on")
                if "seed_sample" in ospec:
                    problems += [f"{q}: {p}" for p in seed_sample_problems(every, spec, ospec["seed_sample"])]
                if "own_law" in ospec and own_law_problem(spec, ospec):
                    problems.append(f"{q}: {own_law_problem(spec, ospec)}")
                for k in ospec:
                    if k not in ORACLE_KEYS:
                        problems.append(f"{q}: unknown key {k!r}")
                if "convention" in ospec and "uniqueness" not in spec:
                    problems.append(f"{q}: convention is read only on an entry with uniqueness")
                if ("differs_when" in ospec or "differs_on" in ospec) and not ospec.get("reason"):
                    problems.append(f"{q}: differs_when/differs_on needs a reason")
                if "reason" in ospec and "differs_when" not in ospec and "differs_on" not in ospec:
                    problems.append(f"{q}: reason without differs_when or differs_on")
                # expect: what the tool returns under its convention, in a form the judges test
                # (runner/declared.py, harness/declared.md); held to the reference outputs by
                # scripts/declared.py check
                if "expect" in ospec:
                    if "differs_when" not in ospec and "differs_on" not in ospec:
                        problems.append(f"{q}: expect without differs_when or differs_on")
                    covered = {g for g, t in fixture_tags().items()
                               if g in (ospec.get("differs_on") or []) or t & declared.difference_tags(ospec, g)}
                    for why in declared.problems(ospec["expect"], set(spec["oracles"]),
                                                 spec.get("compare", "values"), covered):
                        problems.append(f"{q}: {why}")
                    problems += [f"{q}: {p}" for p in bare_networks(ospec, covered)]
                    for nm in declared.same_as(ospec["expect"]) if isinstance(ospec["expect"], list) else []:
                        if not isinstance(nm, str):
                            continue
                        src, var = golden_source(nm, key)
                        if nm == oracle or src not in every.get(var, {}).get("oracles", {}):
                            problems.append(f"{q}: expect same_as {nm!r}: no other oracle {src!r} of entry {var!r}")
                if "witness" in ospec and not (
                        isinstance(ospec["witness"], list) and ospec["witness"]
                        and all(isinstance(w, str) and w for w in ospec["witness"])):
                    problems.append(f"{q}: witness is a non-empty list of fuzz/cases/ names")
                problems += [f"{q}: {p}" for p in held_on_problems(spec, oracle, ospec)]
                if "everywhere" in ospec and not (isinstance(ospec["everywhere"], str)
                                                  and len(ospec["everywhere"].split()) >= 4):
                    problems.append(f"{q}: everywhere is a sentence saying why every fixture is covered")
                if (("undefined_on" in ospec or "undefined_when" in ospec)
                        and not ospec.get("undefined_reason")):
                    problems.append(f"{q}: undefined_on/undefined_when needs an undefined_reason")
                if ("undefined_reason" in ospec and "undefined_on" not in ospec
                        and "undefined_when" not in ospec and "only_on" not in ospec):
                    problems.append(f"{q}: undefined_reason without undefined_on or undefined_when")
                if "compare" in ospec and not (
                        ospec["compare"] in ("values", "ge", "le")
                        and spec.get("compare", "values") in ("values", "ge", "le")):
                    problems.append(f"{q}: an oracle's compare must be values, ge or le, "
                                    "on an entry compared by value")
                for k in ("differs_when", "undefined_when"):
                    for tag in ospec.get(k) or []:
                        if tag not in TAGS:
                            problems.append(f"{q}: unknown fixture tag {tag!r} in {k}")
                if "only_on" in ospec and not ospec.get("undefined_reason"):
                    problems.append(f"{q}: only_on needs an undefined_reason")
                if "random_graphs" in ospec:
                    want = ospec["random_graphs"]
                    if "only_on" not in ospec or "/" in oracle:
                        problems.append(f"{q}: random_graphs says which random graphs a side with only_on answers too")
                    if not isinstance(want, list) or not want or set(want) - TAGS - {"small"}:
                        problems.append(f"{q}: random_graphs is no list of fixture tags (or `small`)")
                if "size_limit" in ospec:
                    sl = ospec["size_limit"]
                    if not isinstance(sl, dict) or not sl or set(sl) - SIZE_LIMIT_KEYS:
                        problems.append(f"{q}: size_limit takes {sorted(SIZE_LIMIT_KEYS)}")
                    if not ospec.get("size_reason"):
                        problems.append(f"{q}: size_limit needs a size_reason")
                if "size_reason" in ospec and "size_limit" not in ospec:
                    problems.append(f"{q}: size_reason without size_limit")
                if "pending_on" in ospec and not ospec.get("pending_reason"):
                    problems.append(f"{q}: pending_on needs a pending_reason naming the finding")
                if "pending_reason" in ospec and "pending_on" not in ospec:
                    problems.append(f"{q}: pending_reason without pending_on")
                # exact_on: fixtures where the tool's value comes from an exact method of the
                # tool in place of the one `call` names (ergm's enumeration for an MCMC fit); the
                # call says which, and the fixtures are ones the side runs on.
                if "exact_on" in ospec:
                    bad = set(ospec["exact_on"] or []) & set(ospec.get("undefined_on") or [])
                    if bad or ("only_on" in ospec and set(ospec["exact_on"] or []) - set(ospec["only_on"])):
                        problems.append(f"{q}: exact_on names a fixture the side does not run on")
                    if "exact" not in str(ospec.get("call", "")):
                        problems.append(f"{q}: exact_on needs a call that says what the exact method is")
                for k in ("differs_on", "undefined_on", "only_on", "pending_on", "exact_on", "held_on"):
                    for name in ospec.get(k) or []:
                        if name not in fixtures:
                            problems.append(f"{q}: unknown fixture {name!r} in {k}")
    for key, spec in every.items():
        if isinstance(spec, dict) and "other_side" in spec and not any(
                (o.get("compare") or spec.get("compare")) in ("ge", "le")
                for o in (spec.get("oracles") or {}).values() if isinstance(o, dict)):
            problems.append(f"{key}: other_side on an entry with no one-sided row")
    if any(isinstance(s, dict) and "uniqueness" in s for s in every.values()):
        root = str(Path(__file__).resolve().parent.parent)
        if root not in sys.path:
            sys.path.insert(0, root)
        try:
            import numpy  # noqa: F401  (hits_spectrum imports it where it computes)
            from runner import hits_spectrum
        except ImportError as e:      # the workflow's plan job installs PyYAML alone
            print(f"note: {UNIQUENESS_TABLE.name} not recomputed here ({e}); runner/tests/test_hits_spectrum.py "
                  "holds it current, and the entries are checked against it as committed")
        else:
            from common import FIXTURES
            problems += hits_spectrum.table_problems(FIXTURES, UNIQUENESS_TABLE)
            try:
                problems += power_tolerance_problems(areas)
            except ImportError as e:  # a checkout without fuzz/
                print(f"note: the power-iteration tolerances are not recomputed here ({e}); "
                      "scripts/tests/test_check_manifest.py holds them")
    allowed = load_open_sides() if allowed_open is None else allowed_open
    found = open_sides(every)
    for key, oracle in sorted(found - allowed):
        problems.append(f"{key}: oracle {oracle}: a one-sided row needs other_side: {{abs: ..., rel: ...}}, "
                        f"the bound of its open side (it is not in {OPEN_SIDES.name})")
    for key, oracle in sorted(allowed - found):
        problems.append(f"{OPEN_SIDES.name}: {key} / {oracle} is not a one-sided row without other_side "
                        "any more; remove the line")
    problems += undefined_valued_problems(areas)
    problems += left_out_problems(every)
    problems += check_sizes(every)
    problems += catalog_problems(every)
    problems += candidate_problems()
    return problems


def check_sizes(every: dict) -> list[str]:
    """sizes/limits.yaml: classes and oracles are consistent, and
    every function it names is one the manifest runs."""
    import yaml
    lim = yaml.safe_load((Path(__file__).resolve().parent / "sizes" / "limits.yaml").read_text())
    problems = []
    classes = set(lim["classes"])
    fns = {s["params"]["fn"] for s in every.values() if isinstance(s.get("params"), dict)}
    for fn, cls in lim["fns"].items():
        if cls not in classes:
            problems.append(f"sizes/limits.yaml: fn {fn!r} has unknown class {cls!r}")
        if fn not in fns:
            problems.append(f"sizes/limits.yaml: fn {fn!r} is in no manifest entry")
    for v in lim.get("variants", []):
        used = any(all(s["params"].get(k) == val for k, val in v["match"].items())
                   for s in every.values() if isinstance(s.get("params"), dict))
        if (v["class"] is not None and v["class"] not in classes) or not v["match"] or not used:
            problems.append(f"sizes/limits.yaml: bad variant {v}")
    for o, cfg in lim["oracles"].items():
        if set(cfg["budget"]) != classes or not set(cfg["tiers"]) <= {"mid", "large"}:
            problems.append(f"sizes/limits.yaml: oracle {o!r}: budget needs {sorted(classes)}, "
                            "tiers mid and large")
    return problems


def main() -> int:
    problems = check()
    for p in problems:
        print(p)
    try:
        n = sum(len(v) for v in load_manifest_by_area(include_presets=True).values())
    except ValueError:
        n = 0  # already reported above
    print(f"{n} manifest entries, {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__.strip())
        sys.exit(0)
    sys.exit(main())
