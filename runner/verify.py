"""`python3 -m runner verify --candidate DIR`: a candidate's values on the small corpus (the
graphs of the reference pack's fixtures/) for every manifest entry it implements, judged against
the pack's goldens.

    refs      a reference directory: an extracted pack (--pack FILE --pack-sha256 HEX, checked
              and extracted here) or a harness/ directory (--refs DIR; not in gate mode)
    plan      one subject cell per (fixture, entry) the candidate's entries.toml maps, one
              judgement per (fixture, entry, oracle) the manifest compares; references imported
              as records; the candidate's optional overlay.yaml adds rows beyond the public manifest
              (references.load_overlay), counted apart in expect/rows.toml ([overlay.<fixture>])
    run       a child process per (candidate, graph) speaks the adapter protocol (hello, load, then
              one call and fetch per cell); a cell that crashes, stalls or times out ends that
              child and the next cell starts a new one
    judge     runner.judge on every row; the ordered modes (ge, le) and `partial` tables are judged
              here with the same tolerance rule, because the judge compares for equality only
    sized     with --sized FILE (a sized asset, runner.sized, held to pin.toml [sized.<tier>]) or
              --sized-dir DIR (not in gate mode), rows on the tier's fixtures where the admission rule
              admits them (build_sized); a summary golden is judged by runner.sized.summary_agree, a
              row the reference skipped or over the candidate's entries.toml [sized] budget is
              size_limited (planned, not run, capped by the budget), and the rows are counted apart
              in rows.toml ([sized.<fixture>]); with such rows one more canary (SIZED_CANARY) lands
              on the first sized row the run passed

"required N, judged N" is printed and enforced over the planned rows (the canaries apart), and
canaries (CANARIES) plant faults in real candidate cells of each kind the judge treats
differently (through runner.adapters.fault_proxy): each must come out at the outcome it was
planted for, or the run fails as harness_hole. With overlay rows in the plan one more canary
(OVERLAY_CANARY) lands on the first overlay row the run passed, so every run proves the overlay
path live; with rows whose value is not unique, one more (SUBSPACE_CANARY) does the same there, and with checked objects one more
(OBJECT_CANARY) changes one number of such an object so that it is a wrong one; a check that refuses none of the changes tried is a hole. The
verdict line of a gate names how many rows were compared by value and how many were not, and why:
a candidate's own declarations (expect/documented.toml, expect/budget.toml) are among the latter.

The candidate never sees the reference tree: every input it loads is a copy under an opaque
temporary path (stage_inputs), so the path it is handed leads to no golden. And every run with
canaries renames the nodes of up to RELABEL_FIXTURES fixtures by a permutation drawn from the run's
seed (--relabel-seed, else fresh; printed and in summary.json) and asks the candidate again
(run_relabel): an entry whose definition follows the numbering (runner/catalog/renaming.tsv, measured by
scripts/renaming.py) must give the reference as it is for the renamed nodes (runner/renamed.py), one whose
definition does not change under it the same values, and the object of an object entry must pass the runner's checks on the
renamed graph. Beyond those fixtures more are renamed until every such measure of the candidate has been
asked again once. No call names a graph, the first no more than the second (run.call_request,
run.load_request: an id drawn from the opaque path, no checksum), and the renamed input has its rows
shuffled (and the ends of an undirected row), so neither name, file nor order leads back to the fixture. A
candidate that looks its answers up by any of them fails; the rows are written to relabel.jsonl and a
failure is a problem of the run. What it does not show: only value-checked rows (class match) of the listed
entries and checked objects are asked again, a value of the whole graph is the same either way, so that a
table kept by the counts of nodes and edges, or by the degrees, still holds there, and so does one that matches the
graph to a public one by its structure.

Those fail on the networks the run makes itself (run_fresh, runner/fresh.py): up to four small plain ones drawn from a seed of
their own, which the system gives after the renamed inputs were asked, which no option sets and which is told only once the
candidate has answered, unlike every fixture in their degrees, on which the candidate is asked each measure of the same list, and each object, that it had
right against the definition on a corpus network of the same kind (directed or not, weighted or not). The definition scripts of
harness/oracles compute what is due there only after the candidate has answered. A wrong answer or none is a
problem of the run; the rows are written to fresh.jsonl, the networks to fresh/ (to ask them again), and the measures not asked so are counted by reason (no definition was
compared, the candidate or the definition itself has no one answer on ordinary networks, no definition scripts beside this runner,
as in the runner asset). Up to eleven more are drawn for the few entries on which a cheaper method is right on the whole corpus
(fresh.PARTING, parting_asked): there colour refinement does not give the orbits, a loop alone parts two nodes, the degrees of two networks that are
not isomorphic agree, and an undirected network has a closed walk over every edge. Together the two show that the candidate has code that computes the measures asked. They do not show that
every answer came from it: a candidate that looks up the public networks and computes on any other passes, and but for those few entries no network here has
loops, isolates or more than 12 nodes; none has parallel edges.

`--gate` is the form a release gate runs: it reads a pack only, held to the candidate's pin.toml
(the archive's sha256, PACK.json's tag and harness commit; a pack without PACK.json and
FILES.sha256 is refused), refuses filters (--fixtures, --entries, --no-canaries, --refs), writes
(--pin, --write-expect) and a non-empty --out, requires every canary to be planted, and fails
when the plan's rows differ from the candidate's expect/rows.toml (per fixture, a row count and a
digest of the row ids). rows.toml binds the plan of the pinned pack, so it is regenerated by
`--write-expect` on that pack (--pack, and --sized for the pinned tiers) when the pin moves or the
entry map changes on purpose, not when the working tree's manifest does. `--tree-plan DIR` holds a
working tree to the pinned plan instead: it may add rows (they join rows.toml at the next pin bump)
but fails when it drops one, so a lost entry, oracle or fixture fails at the change that makes it. `--build ID` requires the adapter's hello to report that build.
`--base DIR` (required) is a protected copy of the candidate's pin.toml, entries.toml, overlay.yaml
and expect/:
they are read from there and the gate fails, naming each file, when the candidate's copies
differ; `--accept-expect-change` prints the diff for a human to review and gates on the
candidate's own. expect/budget.toml caps the rows of each class that is not value-checked
(waiver_counts). References are judged from the values parsed before any candidate process
started, held in memory; a blob read from disk is checked against its digest.

Classes reported beside the outcomes: match (value-checked: equal within tolerance at every
index), match_summary (a sized row whose long reference is kept as a summary: equal in every number of it, and not held at
every index; the detail and `reach` in rows.jsonl say how large an error of one value can pass; several errors
made to cancel in the sums pass with far larger ones), match_constant (a match on an entry whose every reference output is one constant, on every
fixture and from every oracle, refs.constant_references: a candidate that returns the constant
without computing anything matches it, so it is not value-checked), object_checked (an entry that
declares an `object` check: the candidate answers with its object, the runner computes the entry's
checks from it on the fixture, runner/objects.py, and those match and settle the answer), valid_only (those
checks match and prove nothing, because an object that takes no work passes them too and no optimum or bound
tells the two apart, runner/standing.py), undecided (the runner's own check stopped before it could tell),
check_failed (the runner's own check broke, or its process could not be started: the run fails as the runner's
error, exit 2, and the row says nothing of the candidate), one_sided (a ge/le row within its bound: a bound, not a value; both sides must be finite,
and the manifest's `other_side: {abs, rel}`, where given, bounds the open side), partial (a
partial table: its published entries compared, the rest held by the pin), vacuous (nothing to
compare: empty against empty, or a partial table with no published entry), undefined (declared
undefined by the manifest), documented (a waived difference), waived_match (a cell the manifest
waives that matched when pinned), bounded (a ge/le row whose other side a theorem bounds,
runner/catalog/bounds_proven.tsv: the value lies in a proven interval; every other one-sided row is
"not judged" on its open side), cannot_tell (a match on a row whose tolerance exceeds its
reference's spread: a constant matches it too, judge.cannot_tell), cannot_fail (a match on a row whose
waiver accepts every answer), own_tested, own_unlisted and
own_untested (a row the candidate's own expect/documented.toml waives: with a `reading` that holds and that
the manifest knows for the measure, listed_reading; with one that holds and that nobody else documents; or on
its author's word alone, load_declared), and the failing outcomes (drift, unpinned, stale_waiver,
unexplained, stale_reason among them).

What a run says of itself (verdict_line): the rows that agreed with the established answer (checked by
value: AGREED), those that agree in part (IN_PART: partial, match_constant, bounded), those that repeat the value of
a tool where the manifest documents that it departs (repeats: waived_match, which is no agreement with anything established), those
that differ as the manifest documents (documented_fit: held to the established value of the cell), those that differ by the candidate's own tested
declaration,those unverified by its author's word, and those not judged, each with its number. A run in which no
row failed is not called a pass, and exits 3, past a limit of not_a_pass, which no file of a
candidate moves: a row on its author's word, more than OWN_SHARE of the rows held to a value explained by the
candidate's own readings, no agreed row, or more than DECLINED_SHARE of the rows declined (exit_code: 0
passes, 1 fails, 2 could not be run or the runner's own check broke, 3 no row failed and it is no pass). The cells, one per (fixture, measure), are counted by
what holds them (cell_states): a cell that no row holds to a value is not judged, by its reason
(only_on: the side belongs to other fixtures; undefined: the measure or the tool has no answer;
not_computed: the value exists and the search was not run, runner/catalog/not_computed.tsv;
outside_domain: the stated domain leaves the graph out and nothing shows the measure has no value
there, runner/catalog/outside_domain.tsv;
one_sided; cannot_tell; a declaration held by its pin). A cell of which no source has a value at all (every row only_on,
not_computed or outside_domain, and no reference kept: silent) is not asked: no answer could be judged there, and it is
counted with what the manifest lists and the plan leaves out (summary.json `not_asked`). What an entry's params say of a
network by its name, which no candidate is told, goes into the call (settings.given, runner/told.py). Beside it the run prints the share of the
manifest the candidate maps, by area (mapped_share), and the budget, pins, declarations and base it
is held to with their sha256 and whose they are (held_to).

Rows that are not value-checked are pinned (the candidate's expect/pins.tsv holds the vector,
compared at the row's tolerance: same_as_pin; a long vector, more than PIN_MAX_VALUES values or
PIN_MAX_BYTES bytes written out, is held by the sha256 of its exact encoding and its length, so any
change to it is drift): `python3 -m runner verify --candidate DIR --pin` rewrites the pins from a
whole run, after the drift it reports has been looked at.

`--mutate` runs the candidate behind a fault that changes every finite value v to v * 1.5 + 7 and
NaN to 1 (`all`), or one value per vector (`one`), with no canaries, and lists the rows that
still pass (survivors.jsonl): what the judge cannot see. Only one-sided bound rows, rows whose
vector is empty (or all infinite) and objects that are still valid after the change (by a check that refuses another change of
them, valid_changed) should survive, and every row must have been judged on a value
(a blocked or missing row fails the mutation run).
"""
import argparse
import concurrent.futures
import csv
import functools
import hashlib
import json
import math
import os
import random
import secrets
import shutil
import sys
import tempfile
import time
import tomllib

from runner import hits_spectrum as hsmod  # noqa: E402
from runner import not_unique as numod  # noqa: E402
from runner import equal_divisions as eqmod  # noqa: E402
from runner import estimates as estmod  # noqa: E402
from runner import spread as spreadmod  # noqa: E402
from runner import drawn as drawnmod  # noqa: E402
from runner import standing as standingmod  # noqa: E402
from runner import eigen_space as espace  # noqa: E402
from runner import candidate as candmod, cells, config, declared as declmod, declined as declinedmod, guarded, judge as judgemod, objects as objmod, plan as planmod, \
    randomized, ranges, references as refs, portable, run as runmod, schema, sized as sizedmod
from runner import lineage as linmod  # noqa: E402
from runner import readings as readmod  # noqa: E402
from runner import renamed  # noqa: E402
from runner import proven, words  # noqa: E402
from runner import emit as emitmod  # noqa: E402
from runner import cancels, scaled  # noqa: E402
from runner import told as toldmod  # noqa: E402
from runner.schema import Outcome, Status

# Each canary plants one fault in a real candidate cell of one kind of row and names the outcome the
# lane must give it; any other outcome, a pass included, is a harness hole. (pid, row kind, outcome)
CANARIES = (
    ("P1", "plain", Outcome.mismatch_value),      # a value 2 x its row's tolerance away, where rel dominates
    ("P1H", "plain", Outcome.match),              # the same value half its tolerance away: must match
    ("P1A", "plain", Outcome.mismatch_value),     # a value 2 x its row's tolerance away, where abs dominates
    ("P1AH", "plain", Outcome.match),             # the same value half its tolerance away: must match
    ("P3", "plain", Outcome.mismatch_shape),      # last value dropped
    ("P5", "plain", "blocked:wrong_input"),       # the load report loses a node
    ("P5M", "plain", "blocked:wrong_input"),      # the load report loses an edge
    ("P5D", "plain", "blocked:wrong_input"),      # the load report's degree digest differs
    ("ORD", "ordered", Outcome.mismatch_value),   # a ge/le value moved past its bound by more than the slack
    ("INF", "ordered", Outcome.mismatch_value),   # an infinity in a ge/le row (one-sided rows need finite values)
    ("PART", "partial", Outcome.mismatch_value),  # a published entry of a partial table changed
    ("DOC", "documented", "drift"),               # a waived row's candidate value changed (expect/pins.tsv)
    ("UND", "undefined", "drift"),                # a declared-undefined row's candidate value changed
)
# With overlay rows in the plan (the candidate's overlay.yaml), one more canary lands on the first
# overlay row the run passed, so every run proves the overlay path live: its last value dropped,
# a mismatch.shape (or drift, for a row a declaration holds to its pin). See _pick_overlay.
OVERLAY_CANARY = "OVL"
# With sized rows that have a reference in the plan (build_sized), one more canary lands on the first
# value-checked sized row the run passed whose vector is plain: one value at a position the summary
# samples (index 0 of a full golden) moved far past the row's tolerance, a mismatch.value, so every
# run proves the sized comparison live. See _pick_sized.
SIZED_CANARY = "SZ"
# With rows whose value is not unique in the plan (decl "subspace"), one more canary lands on the
# first such row the run passed: its first value moved far past the scale of the vector, which
# leaves the subspace or the scale, a mismatch.value. See _pick_subspace.
SUBSPACE_CANARY = "SUB"
# With rows the candidate declines in the plan (runner.declined), one more canary lands on a matched
# plain row judged as if the candidate had declined it: the value it gives must fail, so every run
# proves that a declared refusal is held to.
DECLINED_CANARY = "DEC"
# With object rows in the plan, one more canary lands on a checked object the run passed: one number of it changed so that the
# runner's check has to refuse it (refused_change). Where the check lets every change that was tried pass, that is a harness
# hole: a check that refuses nothing shows nothing.
OBJECT_CANARY = "OBJ"
# The mutation faults (runner.adapters.fault_proxy): every value of every vector, or one per vector.
MUTATIONS = {"all": "MUT", "one": "MUT1"}
GROUP_STATUSES = (Status.missing_tool, Status.input_unavailable, Status.wrong_input)
SUBJECT = "candidate"


# ------------------------------------------------------------------ corpus

def _sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def read_fixture(refs_dir, name, sub="fixtures"):
    """(meta, edge rows) of one fixture, parsed here: each row is (from, to[, weight])."""
    d = os.path.join(refs_dir, sub, name)
    with open(os.path.join(d, "meta.json")) as f:
        meta = json.load(f)
    rows = []
    with open(os.path.join(d, "edges.csv")) as f:
        f.readline()
        for line in f:
            if line.strip():
                p = line.strip().split(",")
                rows.append((int(p[0]), int(p[1])) + ((float(p[2]),) if meta["weighted"] else ()))
    return meta, rows


def corpus(refs_dir, sub="fixtures"):
    """{id: graph} for every fixture of the reference directory (its files are checked by the pack's
    FILES.sha256 before this runs); `sub` fixtures-sized/ for a sized directory."""
    from runner import known
    out = {}
    base = os.path.join(refs_dir, sub)
    for name in refs.fixture_names(refs_dir, sub):
        meta, rows = read_fixture(refs_dir, name, sub)
        edges = [(r[0], r[1]) for r in rows]
        out[name] = {
            "path": os.path.join(base, name, "edges.csv"), "format": "edges_csv",
            "sha256": _sha(os.path.join(base, name, "edges.csv")),
            "meta_sha256": _sha(os.path.join(base, name, "meta.json")),
            "n": meta["n"], "m": len(rows), "directed": bool(meta["directed"]), "weighted": bool(meta["weighted"]),
            "degree_digest": known.degree_digest(meta["n"], edges),
            "edge_digest": runmod.graphio.edge_digest(rows, bool(meta["directed"]), bool(meta["weighted"])),
            "tags": sorted(meta.get("tags", []))}
        if meta.get("type") is not None:
            out[name]["type"] = meta["type"]          # 0 or 1 a node: which mode it is of, on a two-mode network
        if sub != "fixtures":
            out[name]["tier"] = meta.get("size")
    return out


# --------------------------------------------------------------------- the plan

NOT_DEFINED_FOR = "the measure is not for that kind of graph"


def applies(spec, g):
    kind = spec.get("applies_to", "any")
    if kind == "directed" and not g["directed"]:
        return False
    if kind == "undirected" and g["directed"]:
        return False
    return not (spec.get("requires_weights") and not g["weighted"])


class Built:
    """Everything planned for one run."""

    def __init__(self):
        self.spec = {"tools": {}, "graphs": {}, "rows": []}
        self.refs = {}            # key -> record (golden records, including unavailable ones)
        self.flats = {}           # key -> the flat values of a golden record
        self.meta = {}            # row id -> {fixture, entry, oracle, ref_key, decl, special, tol, ...}
        self.counts = {}
        self.cand = None
        self.declared = {}
        self.declared_problems = []
        self.declined = []        # the entries of expect/declined.toml (runner.declined)
        self.manifest = []
        self.by_seeds = []        # rows not built: the randomized lane judges the seeds themselves
        self.not_asked = []       # cells (fixture/entry) not asked: no source has a value there (silent)
        self.unplanned = {}       # {why: number} of what the manifest lists and the plan leaves out (leave_out)
        self.size_limited = []    # sized rows planned but not run: {id, graph, entry, oracle, detail}
        self.sized_refused = []   # goldens of pairs the admission rule does not admit (never compared)
        self.sized_labels = []
        self.sized_stale = []     # every golden of the sized assets the admission rule refuses (any candidate)
        self.sized_graphs = set()  # the fixtures of the sized directories (their sessions: SessionExecutor.sized_jobs)
        self.sized_tiers = set()   # the tiers of the sized directories loaded (stale_pins: which pins the run can judge)
        self.constant = {}         # golden name -> (body, files): a constant reference (refs.constant_references)
        self.object_graphs = {}    # fixture -> objects.Graph, read once for the object checks
        self.object_answers = {}   # (fixture, entry, digest of the answer) -> what object_checks found
        self.reaches = {}          # (digest of the answer, fixture, entry, oracle, tolerance) -> runner/sized.py `held`
        self.sources = {}          # fixture -> its file in the reference tree, once the candidate's copy is staged

    def leave_out(self, why, n=1):
        """Count `n` (fixture, measure, oracle) triples of the manifest that are given no row: nothing is
        dropped from a plan without a number (summary.json `unplanned`, and a line of the run)."""
        self.unplanned[why] = self.unplanned.get(why, 0) + n


def tools_spec(cand, canaries=None, build=None, mutate=False):
    """The candidate, and one tool per canary: {pid: fault options} (runner.adapters.fault_proxy).
    With `mutate` ("all" or "one") the candidate itself runs behind the mutation fault."""
    if mutate is True:
        mutate = "all"
    t = {SUBJECT: cand.fault_tool({"fault": MUTATIONS[mutate]}, build) if mutate else cand.tool(build)}
    for pid, opts in (canaries or {}).items():
        t["canary_" + pid] = cand.fault_tool(opts, build)
    return t


class Declaration(str):
    """One entry of a candidate's expect/documented.toml: its reason (the text itself) and its
    `reading`, the difference in a form the runner tests (None: the author's word alone)."""
    reading = None


# The forms a candidate may state on its own word: a factor, or another source's output. Any other
# form (permutation, values, within, ge, le, instead) is open to a candidate only where the manifest
# already documents it for a tool of the same entry (own_reading_problems).
OWN_FORMS = ("scale", "same_as")


def load_declared(path):
    """{(fixture, measure, oracle): Declaration} of expect/documented.toml. An entry reads

        [[documented]]
        fixture = "karate"
        measure = "betweenness"
        oracle = "definition"
        reason = "ordered pairs are counted"
        reading = [{scale = 2}]

    An entry without `fixture` and `oracle` speaks of the measure on every network: it takes the rows on which the value is
    neither the reference nor otherwise explained and one form of its reading holds, tested on each (settle_wide), and
    leaves every other row as it is. It is kept under ("", measure, ""). A factor may be a count of the network
    (`scale = "n"`, declared.SIZES).

    `reading` is a list of the forms of a manifest `expect` (runner/declared.py): the candidate's
    value on the row must equal the reference or fit it (settle), so the declaration is tested on
    every run. Without `reading` the row is held by its pin alone and is reported as unverified, by
    its author's word (OWN_UNTESTED): allowed, counted apart, never among the rows that passed. So is
    a reading that holds but that no oracle of the measure documents (OWN_UNLISTED)."""
    if not os.path.exists(path):
        return {}
    out = {}
    with candmod.reading(path), open(path, "rb") as f:
        for r in tomllib.load(f).get("documented", []):
            d = Declaration(r["reason"])
            d.reading = r.get("reading")
            whole = "fixture" not in r and "oracle" not in r
            key = ("", r["measure"], "") if whole else (r["fixture"], r["measure"], r["oracle"])
            if key in out:
                raise ValueError(f"two entries for {name_of(key)}")
            out[key] = d
    return out


def name_of(key):
    """How an entry of a per-cell file is named in a report: the row's id, or the measure alone."""
    return "/".join(key) if key[0] or key[2] else f"{key[1]} (the whole measure)"


def declared_on(declared, key, g):
    """The declaration `key` with its reading as it is on the network `g` (declared.on_network), or None."""
    d = declared.get(key)
    if d is None or d.reading is None:
        return d
    out = Declaration(d)
    out.reading = declmod.on_network(d.reading, int(g["n"]), int(g["m"]))
    return out


def own_reading_problems(declared, manifest, catalog=None):
    """Readings of expect/documented.toml that are malformed, or that use a form neither open to a
    candidate (OWN_FORMS) nor documented by the manifest for a tool of the same entry."""
    specs = {key: spec for _a, key, spec in manifest}
    out = []
    for (fx, key, oracle), d in sorted(declared.items()):
        reading, rid = getattr(d, "reading", None), name_of((fx, key, oracle))
        if reading is None and not fx and not oracle:
            out.append(f"{rid}: an entry for every network needs a reading, which says what the value is")
        if reading is None or key not in specs:
            continue
        spec, g = specs[key], (catalog or {}).get(fx) or {"n": 7, "m": 11}
        asked, reading = reading, declmod.on_network(reading, int(g["n"]), int(g["m"]))
        if isinstance(asked, list) and len(reading) < len(asked):
            out.append(f"{rid}: reading: a factor of {declmod.text(asked)} is 0 or 1 on this network and says nothing there")
            continue
        words_ = [f["scale"] for f in reading if isinstance(f, dict) and isinstance(f.get("scale"), str)] if isinstance(reading, list) else []
        if words_:
            out.append(f"{rid}: reading: scale {words_[0]!r} is no number and none of the counts {', '.join(declmod.SIZES)}")
            continue
        bad = declmod.problems(reading, tuple(spec.get("oracles") or {}), spec.get("compare", "values"))
        if bad:
            out += [f"{rid}: reading: {x}" for x in bad]
            continue
        known = [f for o in (spec.get("oracles") or {}).values() for f in map(declmod.bare, o.get("expect") or [])]
        for f in reading:
            k = next(iter(f))
            if k not in OWN_FORMS and f not in known:
                out.append(f"{rid}: reading: the form {declmod.text([f])!r} is not one a candidate may state "
                           f"({', '.join(OWN_FORMS)}) and no oracle of {key} documents it in the manifest")
    return out


def declared_problems(declared, manifest, catalog):
    """Entries of a per-cell file (expect/documented.toml) that name no fixture, measure or oracle."""
    specs = {key: spec for _a, key, spec in manifest}
    out = []
    for fx, key, oracle in sorted(declared):
        if not fx and not oracle:
            if key not in specs:
                out.append(f"{name_of((fx, key, oracle))}: names no manifest measure")
        elif fx not in catalog:
            out.append(f"{fx}/{key}/{oracle}: names no fixture of the corpus")
        elif key not in specs:
            out.append(f"{fx}/{key}/{oracle}: names no manifest measure")
        elif oracle not in (specs[key].get("oracles") or {}):
            out.append(f"{fx}/{key}/{oracle}: names no oracle of {key}")
    return out


def stale_declarations(declared, rows, planned, whole=False):
    """Entries of expect/documented.toml that no longer waive anything: the row now matches, or
    another declaration (undefined, pending) takes the row first. Rows outside this run's plan
    (filters) are not judged, nor is an entry for a whole measure unless the run is `whole`."""
    by = {r["id"]: r for r in rows if not r.get("canary")}
    out = []
    for fx, key, oracle in sorted(declared):
        rid = f"{fx}/{key}/{oracle}"
        if not fx and not oracle and whole and any(r.get("entry") == key for r in by.values()) and not any(
                r.get("entry") == key and r.get("wide") for r in by.values()):
            out.append(f"{name_of((fx, key, oracle))}: declared in expect/documented.toml, and its reading holds on no row of this run")
        if rid not in planned:
            continue
        r = by.get(rid)
        if r is None or r.get("waiver") != "file":
            out.append(f"{rid}: declared in expect/documented.toml, but the row is "
                       + ("not judged" if r is None else f"declared {r.get('decl')} elsewhere first"))
        elif r["outcome"] == Outcome.match:
            out.append(f"{rid}: declared in expect/documented.toml, but the candidate now matches the reference")
    return out


# ----------------------------------------------------------- the plan's shape (--gate)

def plan_shape(rows):
    """{fixture: {rows, ids}}: the planned row count and a digest of the sorted row ids per fixture;
    the rows of the candidate's overlay.yaml are counted apart, under `overlay.<fixture>`, and the
    rows of the sized tier (size_limited ones included) under `sized.<fixture>`."""
    by = {}
    for r in rows:
        head = "overlay." if r.get("overlay") else "sized." if r.get("sized") else ""
        by.setdefault(head + r["graph"], []).append(r["id"])
    return {g: {"rows": len(ids), "ids": hashlib.sha256("\n".join(sorted(ids)).encode()).hexdigest()[:16]}
            for g, ids in sorted(by.items())}


def shape_text(shape):
    lines = ["# The verify lane's plan per fixture: the number of (fixture, measure, oracle) rows and a",
             "# digest of their ids. `--gate` fails when the plan differs, so a filter, a lost manifest",
             "# entry or a fixture that stops applying cannot shrink `required` silently.",
             "# Generated by `python3 -m runner verify --write-expect`; do not edit.", ""]
    for g, v in shape.items():
        lines += [f"[{g}]", f"rows = {v['rows']}", f"ids = \"{v['ids']}\"", ""]
    return "\n".join(lines)


def parse_shape(text):
    """rows.toml as plan_shape's {fixture, overlay.<fixture> or sized.<fixture>: {rows, ids}}."""
    out = {}
    for k, v in tomllib.loads(text).items():
        if k in ("overlay", "sized") and isinstance(v, dict) and "rows" not in v:
            out.update({f"{k}.{g}": w for g, w in v.items()})
        else:
            out[k] = v
    return out


def shape_problems(expected, actual):
    out = []
    for g in sorted(set(expected) | set(actual)):
        e, a = expected.get(g), actual.get(g)
        if e is None:
            out.append(f"{g}: planned ({a['rows']} rows) but not in expect/rows.toml")
        elif a is None:
            out.append(f"{g}: {e['rows']} rows expected, none planned")
        elif e != a:
            out.append(f"{g}: {e['rows']} rows expected (ids {e['ids']}), {a['rows']} planned (ids {a['ids']})")
    return out


def plan_ids(rows):
    """{group: set of row ids}, grouped as plan_shape groups them."""
    by = {}
    for r in rows:
        head = "overlay." if r.get("overlay") else "sized." if r.get("sized") else ""
        by.setdefault(head + r["graph"], set()).add(r["id"])
    return by


def tree_plan_problems(pinned, tree):
    """(problems, added) for the plan against a working tree held to the plan against the pinned pack
    (both plan_ids). expect/rows.toml binds the plan the gate runs, the pinned pack's, so a manifest
    change that adds rows to the candidate's plan waits for the next pin bump (and its --write-expect);
    a change that drops a planned row (a lost entry or oracle, a fixture that stops applying) is a
    problem at the change that makes it, not at the next bump."""
    problems, added = [], {}
    for g in sorted(set(pinned) | set(tree)):
        p, t = pinned.get(g, set()), tree.get(g, set())
        lost = sorted(p - t)
        if lost:
            more = f" and {len(lost) - 3} more" if len(lost) > 3 else ""
            problems.append(f"{g}: {len(lost)} rows of the pinned plan are not planned by the tree "
                            f"({', '.join(lost[:3])}{more})")
        if t - p:
            added[g] = len(t - p)
    return problems, added


def build(cand, refs_dir, pin, host, run, fixtures=None, entries=None, emit=print, build_id=None, mutate=False,
          sized=None, read=None, refused=None):
    """Plan the verify lane. `refused`: references.load_overlay. `read`: a dictionary kept between plans on the same reference directory within
    one process (runner/garbage.py plans twice): what the files hold is read and digested once. `host` and `run` fill the reference records. `sized`: directories of the
    sized tier (extracted sized assets, or a harness/ directory with fixtures-sized/ built), whose rows
    are planned by build_sized."""
    import re
    read = {} if read is None else read
    if "catalog" not in read:
        read["catalog"] = corpus(refs_dir)
    catalog = read["catalog"]
    manifest = refs.load_manifest(refs_dir, cand.verify_entries, getattr(cand, "overlay", None), refused)
    if getattr(cand, "overlay", None) and os.path.exists(cand.overlay):
        listed = {k for k, _s in refs.load_overlay(refs_dir, cand.overlay, set(), None if refused is None else [])}
        missing = sorted(listed - set(cand.verify_entries))
        if missing:
            raise refs.ReferenceError_("overlay.yaml: entry " + ", ".join(repr(k) for k in missing)
                                       + " has no call in entries.toml [verify]")
    sel = re.compile(entries) if entries else None
    b = Built()
    b.cand = cand
    b.catalog = catalog
    b.spec["tools"] = tools_spec(cand, build=build_id, mutate=mutate)
    for gid, g in catalog.items():
        if fixtures and gid not in fixtures:
            continue
        b.spec["graphs"][gid] = {k: v for k, v in g.items() if k not in ("meta_sha256", "tags")}
    golden_cache, vectors = read.setdefault("goldens", {}), read.setdefault("vectors", {})
    sampling, totals, estimated, rounded = load_sampling(), load_totals(), estmod.load(), estmod.load_rounded()
    promised = load_promised()
    try:
        own_draws = estmod.declared(getattr(cand, "estimates", None), estimated, cand.verify_entries)
    except estmod.EstimateError as e:
        raise refs.ReferenceError_(str(e)) from None
    sampled, whole = set(getattr(cand, "randomized_entries", {}) or {}), None
    n_unavail = 0
    declared = load_declared(cand.expect_path("documented.toml"))
    # a reading nobody can test declares nothing: the row is judged as if it were not there, and the run fails with the reason
    unreadable = own_reading_problems(declared, manifest, b.catalog)
    declared = {k: d for k, d in declared.items() if not any(x.startswith(name_of(k) + ": ") for x in unreadable)}
    b.declared = declared
    b.manifest = manifest
    b.own_documented = cand.expect_path("documented.toml")
    # the golden names whose every reference output is one constant (refs.constant_references), over
    # the whole reference directory whatever the filters: their rows are no value check
    names = sorted({refs.golden_source(o, k)[1] for _a, k, sp in manifest for o in (sp.get("oracles") or {})})
    if read.get("constant", (None,))[0] != names:
        read["constant"] = names, refs.classed_constant(refs_dir, names)
    b.constant = read["constant"][1]
    manifest_entries = {key: spec for _area, key, spec in manifest}
    for area, key, spec in manifest:
        if sel and not sel.search(key):
            continue
        mode = spec.get("compare", "values")
        if mode == "distribution":
            # a seed sample: judged by the randomized lane (runner/randomized.py), from the
            # candidate's [randomized] call, never value by value
            raise refs.ReferenceError_(f"entries.toml [verify]: {key} is a seed sample (compare: distribution); "
                                       "map it under [randomized]")
        if mode not in refs.MODES:
            raise ValueError(f"{key}: unknown comparison mode {mode!r}")
        call = cand.verify_entries[key]
        tol = spec.get("tolerance", {})
        for gid, g in catalog.items():
            if gid not in b.spec["graphs"]:
                continue
            exact_sides = [o for o, x in spec["oracles"].items() if exact_side(estimated.get(key), o, x, g)]
            if not applies(spec, g) or not spec["oracles"]:
                b.leave_out(NOT_DEFINED_FOR, len(spec["oracles"] or ()))
                continue
            first_row = len(b.spec["rows"])
            # what the entry's params say of this network by its name, which no candidate is told (runner/told.py)
            given = toldmod.given(spec.get("params"), gid, catalog)
            tags = set(g["tags"]) | {"directed" if g["directed"] else "undirected"}
            for oracle, os_ in spec["oracles"].items():
                if "/" in oracle and gid not in os_["only_on"]:
                    b.leave_out("another entry's output, compared on other fixtures")
                    continue
                if (os_ or {}).get("seed_sample") and os_["seed_sample"].split("/")[0] in sampled:
                    # a mean over seeds of a tool whose seed sample judges the candidate on this fixture
                    # in the randomized lane, by the law: no window on the mean is judged besides it
                    whole = whole or {k: s for _a, k, s in refs.load_manifest(refs_dir)}
                    law = randomized.seeds_entry(refs_dir, whole, os_, gid, tags)
                    if law:
                        b.by_seeds.append(f"{gid}/{key}/{oracle}")
                        continue
                if gid.startswith("real_small_") and sizedmod.over_size_limit(os_.get("size_limit"), g["n"], g["m"]):
                    # the scripts do not run an oracle over its size_limit on a real small network
                    # (harness/common.py size_skip): it gives no reference there, and the row is not built
                    b.leave_out("the reference tool is not run at that size")
                    continue
                decl, reason = None, ""
                if (gid in os_.get("undefined_on", []) or tags & set(os_.get("undefined_when", []))
                        or ("only_on" in os_ and gid not in os_["only_on"])):
                    decl, reason = "undefined", os_.get("undefined_reason", "")
                subspace = numod.find(spec, os.path.dirname(g["path"])) if (
                    decl == "undefined" and spec.get("uniqueness") not in numod.BESIDE) else None
                if subspace is not None:
                    # the value is not unique (runner/not_unique.py): no golden is compared, the
                    # candidate's value is judged by the kind's own check (settle)
                    decl, reason = "subspace", "not uniquely defined: " + subspace.summary()
                src, gvar = refs.golden_source(oracle, key)
                path = refs.golden_path(refs_dir, src, gid, gvar)
                if path not in golden_cache:
                    golden_cache[path] = refs.read_reference(path, manifest_entries.get(gvar))
                raw, refused = golden_cache[path]
                omode = os_.get("compare", mode)
                otol = os_.get("tolerance", tol)
                rel, abs_ = float(otol.get("rel", 0)), float(otol.get("abs", 0))
                if spec.get("scaled"):
                    whole_raw = raw if raw is None or "lines" not in os_ else refs.lines_of(raw, os_["lines"])
                    abs_ *= scaled.size(spec, whole_raw, functools.partial(weights_of, g["path"]))
                more = left_by_cancelling(spec, g, len(refs.mode_values(raw, mode))) if raw is not None and decl is None else {}
                est, room = None, None
                if key in estimated:
                    n_own, behind = own_draws.get(key, 0), estmod.draws_behind(estimated[key], src, g["n"], g["directed"])
                    if oracle in exact_sides and not n_own:
                        # an exact side and an answer that is said to be exact: the side's own precision
                        room = {"rel": rel, "abs": abs_}
                        rel, abs_ = (float((os_.get("precision") or estmod.EXACT)[k]) for k in ("rel", "abs"))
                    else:
                        est = dict(estimated[key], draws=n_own, reference=behind, exact_side=bool(exact_sides))
                        if est["kind"] == "mean":
                            k = estmod.scale(estimated[key], n_own, behind)
                            rel, abs_ = rel * k, abs_ * k
                        elif exact_sides and n_own and behind and raw is not None:
                            # the exact side of the cell decides; two finite samples are held to the noise of both
                            abs_ = max(abs_, estmod.widest(estimated[key], n_own, behind, refs.mode_values(raw, mode)))
                special = None
                if omode in ("ge", "le"):
                    special = omode
                elif os_.get("partial") and mode == "values":
                    special = "partial"
                rid = f"{gid}/{key}/{oracle}"
                documented, waiver = None, None
                known_tags = tags & declmod.difference_tags(os_, gid)
                if gid in os_.get("differs_on", []):
                    known_tags = known_tags | {"listed"}
                if decl == "undefined":
                    documented = "declared undefined: " + reason
                elif decl == "subspace":
                    documented = reason
                elif gid in os_.get("pending_on", []):
                    decl, documented, waiver = "pending", "pending review: " + str(os_.get("pending_reason", "")), "cell"
                elif (gid, key, oracle) in declared:
                    decl, documented, waiver = ("differs", "declared in expect/documented.toml: "
                                                + declared[(gid, key, oracle)], "file")
                elif known_tags:
                    decl, documented = "differs", "convention difference (" + ", ".join(sorted(known_tags)) + ")"
                    waiver = "cell" if "listed" in known_tags else "tag"
                ref = None
                if refused:
                    rk = schema.digest_of(["ref-refused", pin, src, gid, gvar])
                    if rk not in b.refs:
                        b.refs[rk] = unavailable_record(rk, src, gid, gvar, b.spec["graphs"][gid], pin, host, run, path,
                                                        refs_dir, status="garbage", detail=refused)
                    ref = {"cell": rk}
                elif raw is None:
                    if decl in ("undefined", "subspace"):
                        ref = {"value": []}
                    else:
                        rk = schema.digest_of(["ref-unavailable", pin, src, gid, gvar])
                        if rk not in b.refs:
                            b.refs[rk] = unavailable_record(rk, src, gid, gvar, b.spec["graphs"][gid], pin, host, run, path, refs_dir)
                            n_unavail += 1
                        ref = {"cell": rk}
                else:
                    vkey = path, mode, repr(os_.get("lines"))
                    if vkey not in vectors:
                        flat = refs.mode_values(refs.lines_of(raw, os_["lines"]) if "lines" in os_ else raw, mode)
                        vectors[vkey] = flat, refs.file_digest(path), schema.values_digest(flat)
                    flat, fsha, digest = vectors[vkey]
                    rk = refs.reference_key(src, gid + ":" + g["sha256"], gvar, fsha, mode, os_.get("lines"), pin)
                    if rk not in b.refs:
                        b.flats[rk] = flat
                        b.refs[rk] = refs.reference_record(
                            key=rk, oracle=src, version=refs.oracle_version(refs_dir, src), pin=pin,
                            graph=dict(b.spec["graphs"][gid], id=gid), variant=gvar,
                            path_rel=os.path.relpath(path, refs_dir).replace(os.sep, "/"), file_sha=fsha, mode=mode,
                            lines=os_.get("lines"), flat=flat, blob=digest, run=run, host=host)
                    ref = {"cell": rk}
                golden_cell = None
                if decl == "subspace":
                    # judged by the subspace check alone: the golden is kept aside (a replay may answer
                    # with it), never compared
                    golden_cell = ref.get("cell") if raw is not None and not refused else None
                    ref = {"value": []}
                b.spec["rows"].append({
                    "id": rid, "tool": SUBJECT, "graph": gid, "entry": key,
                    "settings": {"call": call, "mode": mode, "fixture": gid, "fixture_meta": g["meta_sha256"],
                                 **({"given": given} if given else {})},
                    "lane": "verify", "judge": "verify", "overlay": area == refs.OVERLAY_AREA,
                    "tol": {"abs": abs_, "rel": rel, **more}, "documented": documented, "undefined": decl == "undefined",
                    "limits": {"wall_s": wall_for("small")}})
                other = os_.get("other_side", spec.get("other_side")) if special in ("ge", "le") else None
                named_here = functools.partial(named_at, refs_dir, key, gid, manifest_entries, golden_cache, mode)
                b.meta[rid] = {"fixture": gid, "entry": key, "oracle": oracle, "ref": ref, "decl": decl,
                               "decl_reason": reason if decl == "undefined" else "",
                               # why the side gives nothing here (undefined_why): the measure has no
                               # value, the search was not run, or the side belongs to other fixtures
                               "why": undefined_why(os_, gid, key, oracle) if decl == "undefined" else None,
                               "other_proven": other is not None and (key, oracle) in load_bounds_proven(),
                               "special": special, "area": area, "mode": mode, "waiver": waiver,
                               "spread": spreadmod.lines_for(load_spread(), key, oracle, gid) if special in ("ge", "le") else None,
                               # a mean over drawn networks: each value has the room of its own draws (runner/drawn.py)
                               "drawn": load_drawn().get((key, gid)) if special is None and mode == "values" else None,
                               "most": None if "most" not in spec or not proven_on(manifest_entries, spec["most"], gid) else named_output(
                                   refs_dir, spec["most"], key, gid, manifest_entries, golden_cache, mode),
                               **held_forms(spec, os_, key, gid, declared_on(declared, (gid, key, oracle), g), decl, waiver, special,
                                            tags, g, named_here),
                               "wide_held": wide_forms(spec, os_, key, gid, declared_on(declared, ("", key, ""), g), decl, waiver,
                                                       special, tags, g, named_here),
                               "overlay": area == refs.OVERLAY_AREA,
                               "has_golden": raw is not None, "pin_id": rid,
                               "one_source": None if area == refs.OVERLAY_AREA else load_one_source().get((key, gid)),
                               "constant": gvar in b.constant, "object": spec.get("object"),
                               "params": spec.get("params") or {}, "given": given,
                               "sampled_reference": sampling_of(sampling, gvar, src), "total": gvar in totals,
                               "promised": promised.get((key, oracle)),
                               "estimate": est, "exact_room": room,
                               "coarse": coarse_side(rounded.get((key, oracle)), otol, tol, est, special) or next(
                                   (f"the entry asks for an estimate within {x:g} of the exact value"
                                    for (e, _side), x in promised.items() if e == key and special is None), ""),
                               "subspace": None if decl != "subspace" and not (decl is None and spec.get("uniqueness") in numod.BESIDE) else {
                                   "dir": os.path.dirname(g["path"]), "uniqueness": spec["uniqueness"],
                                   "rel": rel, "abs": abs_, "golden_cell": golden_cell},
                               "other_side": None if other is None else {"abs": float(other.get("abs", 0)),
                                                                         "rel": float(other.get("rel", 0))}}
            rows = b.spec["rows"][first_row:]
            if any(m["oracle"] == "definition" and m["decl"] == "undefined" and m["why"] == "undefined"
                   for m in (b.meta[x["id"]] for x in rows)):
                for x in rows:              # the definition says that the measure has no value here (settle, NONE_AS_DEFINITION)
                    b.meta[x["id"]]["definition_none"] = True
            if rows and all(silent(b.meta[x["id"]]) for x in rows):
                # no source has a value on this network: whatever the candidate answered, no row could say anything of it
                del b.spec["rows"][first_row:]
                for x in rows:
                    del b.meta[x["id"]]
                b.leave_out(NOT_ASKED, len(rows))
                b.not_asked.append(f"{gid}/{key}")
    if fixtures:
        have = set(catalog)
        for sdir in sized or ():
            d = os.path.join(sdir, "fixtures-sized")
            have |= set(os.listdir(d)) if os.path.isdir(d) else set()
        refs.unknown_fixtures(fixtures, have)
    if sel and not any(sel.search(k) for k in cand.verify_entries):
        raise refs.ReferenceError_(f"--entries {entries!r} selects none of the candidate's {len(cand.verify_entries)} "
                                   "entries (entries.toml [verify])")
    known_keys = {k for _a, k, _s in manifest}
    sized_specs = {}
    for sdir in sized or ():
        n_unavail += build_sized(b, cand, sdir, pin, host, run, fixtures, sel, declared, sized_specs)
        known_keys |= set(sized_specs)
    every = manifest + [("sized", k, v) for k, v in sized_specs.items() if k not in {x for _a, x, _s in manifest}]
    b.declared_problems = declared_problems(declared, every, b.catalog) + [
        "expect/documented.toml: " + x for x in unreadable + own_reading_problems(declared, every, b.catalog)]
    b.counts = {"rows": len(b.spec["rows"]), "refs": len(b.refs), "unavailable_refs": n_unavail,
                "entries_not_in_manifest": sorted(set(cand.verify_entries) - known_keys),
                "sized_rows": sum(1 for r in b.spec["rows"] if r.get("sized")),
                "size_limited": len(b.size_limited)}
    return b


NOT_COMPUTED = "not_computed"
ONLY_ON = "only_on"
OUTSIDE_DOMAIN = "outside_domain"


NOT_ASKED = "no source has a value on that network, so the measure is not asked there"


def silent(meta):
    """Whether a row can say nothing of any answer: its source has no value on the network because it was not run there
    (a check of other networks, a search not made at that size, an input outside the stated domain), and no reference
    is kept. A source that says the measure has no value there is not silent: an answer of "none" is held to it. A cell
    whose every row is silent is not asked (build), and the summary counts it (`not_asked`)."""
    return (meta["decl"] == "undefined" and meta["why"] in (NOT_COMPUTED, ONLY_ON, OUTSIDE_DOMAIN) and not meta["has_golden"]
            and meta["ref"] == {"value": []} and not meta["overlay"])


CATALOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "catalog")
_TABLES = {}


def _table(name):
    """The rows of a tab-separated file of runner/catalog (comment lines apart), read once."""
    if name not in _TABLES:
        with open(os.path.join(CATALOG, name), encoding="utf-8") as f:
            _TABLES[name] = [line.rstrip("\n").split("\t") for line in f if line.strip() and not line.startswith("#")]
    return _TABLES[name]


def load_not_computed():
    """{(entry, oracle): {fixture}} of runner/catalog/not_computed.tsv: the sides that write no value
    on a fixture where the measure has one: the search is not run at that size, or the tool does not
    take the input."""
    if "not_computed" not in _TABLES:
        out = _TABLES["not_computed"] = {}
        for entry, oracle, fixture in _table("not_computed.tsv"):
            out.setdefault((entry, oracle), set()).add(fixture)
    return _TABLES["not_computed"]


def load_outside_domain():
    """{(entry, oracle): {fixture: whose choice}} of runner/catalog/outside_domain.tsv: the sides that
    write no value on a fixture because the stated domain leaves the graph out, where nothing shows
    that the measure has no value there."""
    out = {}
    for entry, oracle, fixture, whose in _table("outside_domain.tsv"):
        out.setdefault((entry, oracle), {})[fixture] = whose
    return out


def load_one_source():
    if "one_source" not in _TABLES:
        _TABLES["one_source"] = refs.one_source()
    return _TABLES["one_source"]


def load_bounds_proven():
    """{(entry, oracle): theorem} of runner/catalog/bounds_proven.tsv: the one-sided rows whose other
    side a theorem about the answer bounds."""
    return {(entry, oracle): why for entry, oracle, why in _table("bounds_proven.tsv")}


def load_spread():
    """The draws of the tools' own seeded searches (runner/spread.py), read once."""
    if "spread" not in _TABLES:
        _TABLES["spread"] = spreadmod.load()
    return _TABLES["spread"]


def load_drawn():
    if "drawn" not in _TABLES:
        _TABLES["drawn"] = drawnmod.load()
    return _TABLES["drawn"]


def undefined_why(os_, gid, key=None, oracle=None):
    """Why an oracle block declared undefined on fixture `gid` gives no reference there:

        only_on        the side is a check on other fixtures (`only_on`): it says nothing here
        not_computed   the value exists, and the side does not give it: its search is not run at
                       this size, or the tool does not take the input
                       (runner/catalog/not_computed.tsv)
        outside_domain the stated domain of the measure leaves the graph out, and nothing shows
                       that the measure has no value here (runner/catalog/outside_domain.tsv)
        undefined      the block says the measure has no answer here
    """
    if gid in load_not_computed().get((key, oracle), ()):
        return NOT_COMPUTED
    if gid in load_outside_domain().get((key, oracle), ()):
        return OUTSIDE_DOMAIN
    if "only_on" in os_ and gid not in os_["only_on"]:
        return ONLY_ON
    return "undefined"


def named_output(refs_dir, name, key, gid, specs, cache, mode, tags=None):
    """The flat vector of the output a same_as form names on fixture `gid`: an oracle of the entry, or
    `oracle/entry` (runner/declared.py). None where the pack holds none, where the form cannot hold and
    the row stays untested; with `tags` (a candidate's own reading) also where the output's block says it
    is no value on such a graph."""
    src, var = refs.golden_source(name, key)
    path = refs.golden_path(refs_dir, src, gid, var)
    o = ((specs.get(var if "/" in name else key) or {}).get("oracles") or {}).get(src if "/" in name else name) or {}
    if tags is not None and (gid in o.get("undefined_on", ()) or tags & set(o.get("undefined_when", ())) or o.get("partial")
                             or gid in o.get("pending_on", ()) or "only_on" in o and gid not in o["only_on"]):
        return None
    if path not in cache:
        cache[path] = refs.read_reference(path, specs.get(var))
    raw = cache[path][0]
    if raw is not None and "lines" in o and "/" not in name:
        raw = refs.lines_of(raw, o["lines"])
    return None if raw is None else refs.mode_values(raw, mode)


def proven_on(specs, name, gid) -> bool:
    """Whether the side that an entry's `most` names (ORACLE/ENTRY) holds a proven optimum on the network: not where the
    side is declared to hold none there, whatever file lies in the pack."""
    oracle, _, entry = str(name).partition("/")
    o = ((specs.get(entry) or {}).get("oracles") or {}).get(oracle) or {}
    return not (gid in o.get("undefined_on", ()) or "only_on" in o and gid not in o["only_on"])


def named_at(refs_dir, key, gid, specs, cache, mode, name, tags=None):
    """named_output of one row's cell, for held_forms."""
    return named_output(refs_dir, name, key, gid, specs, cache, mode, tags)


def wide_forms(spec, os_, key, gid, declaration, decl, waiver, special, tags, g, named):
    """held_forms of a declaration for the whole measure on this row, one per form and the forms the manifest knows first, or
    None where there is none or the row takes none: one that is waived already by its author, has no value, or is a bound."""
    if declaration is None or special not in (None, "partial") or decl not in (None, "differs") or waiver == "file":
        return None
    out = []
    for f in sorted(declaration.reading, key=lambda f: not listed_reading(f, spec)):
        one = Declaration(declaration)
        one.reading = [f]
        out.append(held_forms(spec, os_, key, gid, one, "differs", "file", special, tags, g, named))
    return out


def listed_reading(form, spec):
    """Whether the public manifest knows a candidate's form for the measure: an oracle of the entry
    documents it (`expect`), or it names, without a factor, an oracle of the entry or an output that one
    of its blocks names. Any other form can be tested and is still its author's own convention."""
    blocks = spec.get("oracles") or {}
    known = [f for o in blocks.values() for f in map(declmod.bare, (o or {}).get("expect") or [])]
    return form in known or form.get("same_as") in set(blocks) | set(declmod.same_as(known))


@functools.lru_cache(maxsize=8)
def _weights_of(path, _digest):
    return ranges.file_weights(path)


def _weights(path):
    """ranges.file_weights, kept for the last files by their contents."""
    return _weights_of(path, refs.file_digest(path))


def held_forms(spec, os_, key, gid, declaration, decl, waiver, special, tags, g, named):
    """What a waived row is held to (settle): the manifest block's `expect` (what the tool returns
    where it differs), or the candidate's own `reading` (expect/documented.toml) and those of its forms
    the manifest knows (listed_reading), with the outputs the same_as forms name and the measure's range
    where a form is read with it. `value_side`: the reference is an established value of the measure, no
    documented difference, whatever the candidate declares."""
    expect = declmod.forms_on(os_.get("expect"), gid) if waiver in ("tag", "cell") and decl == "differs" else None
    own = getattr(declaration, "reading", None) if waiver == "file" else None
    forms = [f for f in own or expect or [] if isinstance(f, dict)]
    return {"expect": expect, "own_reading": own, "own_listed": [f for f in forms if listed_reading(f, spec)] if own else None,
            "named": {n: named(n, tags) if own else named(n) for n in declmod.same_as(forms)} if forms else None,
            "range": ranges.of(key, int(g["n"]), _weights(g["path"])) if declmod.ranged(forms) else None,
            "value_side": special is None and not os_.get("partial") and (decl is None or waiver == "file"
                          and not tags & declmod.difference_tags(os_, gid) and gid not in os_.get("differs_on", ()))}


def sized_output(sdir, name, key, gid, packs, mode):
    """named_output on a sized fixture: a full golden of the asset, None for a summary or none at all."""
    src, var = refs.golden_source(name, key)
    if (src, gid) not in packs:
        packs[(src, gid)] = sizedmod.read_pack(sdir, src, gid)
    rec = sizedmod.lookup(packs[(src, gid)], var)
    return refs.mode_values(rec[1], mode) if rec is not None and rec[0] not in ("skipped", "summary") else None


def _declaration(gid, key, oracle, os_, tags, declared):
    """(decl, documented, waiver) of a row that is not declared undefined: pending, a file waiver, a
    convention difference by tag or listed cell, or none."""
    known_tags = tags & declmod.difference_tags(os_, gid)
    if gid in os_.get("differs_on", []):
        known_tags = known_tags | {"listed"}
    if gid in os_.get("pending_on", []):
        return "pending", "pending review: " + str(os_.get("pending_reason", "")), "cell"
    if (gid, key, oracle) in declared:
        return "differs", "declared in expect/documented.toml: " + declared[(gid, key, oracle)], "file"
    if known_tags:
        return ("differs", "convention difference (" + ", ".join(sorted(known_tags)) + ")",
                "cell" if "listed" in known_tags else "tag")
    return None, None, None


def sized_record(sdir, limits, packs, spec, key, gid, g, oracle, tags):
    """What one side holds of an entry on a large network: (state, record, the size rule's words). `left`: a partial, derived
    or line-wise side; `undefined`; `refused` by the admission rule; else `open`, with the lookup of its golden or None."""
    os_ = spec["oracles"][oracle] or {}
    if "/" in oracle or "lines" in os_ or os_.get("partial"):
        return "left", None, None
    if (gid in os_.get("undefined_on", []) or tags & set(os_.get("undefined_when", []))
            or ("only_on" in os_ and gid not in os_["only_on"])):
        return "undefined", None, None
    if (oracle, gid) not in packs:
        packs[(oracle, gid)] = sizedmod.read_pack(sdir, oracle, gid)
    rec = sizedmod.lookup(packs[(oracle, gid)], key)
    why = sizedmod.admission(limits, oracle, spec, os_, g["n"], g["m"], g["tier"])
    return "open" if why is None else "refused", rec, why


def side_tolerance(spec, os_, rec, g):
    """(rel, abs) of one side of a large network: its own tolerance, the absolute part at the size of its values."""
    otol = os_.get("tolerance", spec.get("tolerance", {}))
    rel, abs_ = float(otol.get("rel", 0)), float(otol.get("abs", 0))
    if spec.get("scaled"):
        abs_ *= scaled.size(spec, rec[1] if rec is not None and rec[0] in ("full", "summary") else None,
                            functools.partial(weights_of, g["path"]))
    return rel, abs_


def sized_sources(sdir, limits, packs, area, spec, key, gid, g, tags):
    """What stands behind one cell of a large network: None where two independent sources agree on its value, else the names
    of the sources that give one. No definition runs there, so nothing else could establish it. Sources of one lineage
    (runner/lineage.py) are one, two are compared with the sum of their tolerances as scripts/sized_agreement.py does, and two
    that the manifest documents to depart from the established value do not make one by agreeing with each other."""
    if "lineage" not in _TABLES:
        _TABLES["lineage"] = linmod.load()
    mode, sides = spec.get("compare", "values"), []
    for oracle, os_ in spec["oracles"].items():
        os_ = os_ or {}
        state, rec, _why = sized_record(sdir, limits, packs, spec, key, gid, g, oracle, tags)
        if state != "open" or rec is None or rec[0] == "skipped" or os_.get("compare", mode) in ("ge", "le"):
            continue
        rel, abs_ = side_tolerance(spec, os_, rec, g)
        own = os_.get("precision")                      # an exact side counts with what it is exact to
        if isinstance(own, dict):
            rel, abs_ = float(own.get("rel", 0)), float(own.get("abs", 0))
        sides.append((linmod.lineage_of(_TABLES["lineage"], oracle, key, area, gid, os_), rec, rel, abs_,
                      _declaration(gid, key, oracle, os_, tags, {})[0] is None))
    for i, (la, ra, rel_a, abs_a, plain_a) in enumerate(sides):
        for lb, rb, rel_b, abs_b, plain_b in sides[i + 1:]:
            if la != lb and (plain_a or plain_b) and records_agree(ra, rb, mode, {"rel": rel_a + rel_b, "abs": abs_a + abs_b}):
                return None
    return ";".join(sorted({s[0] for s in sides})) or None


def records_agree(a, b, mode, tol):
    """Whether two packed goldens are one answer within `tol`."""
    if a[0] != b[0]:
        return False                                    # one is over sized.FULL_MAX values and the other is not
    if a[0] == "summary":
        return sizedmod.summaries_agree(a[1], b[1], tol, mode)[0]
    x, y = (refs.mode_values(r[1], mode) for r in (a, b))
    return judgemod.compare(x, y, [], dict(judgemod.DEFAULT_TOL, **tol))[0] == Outcome.match


def build_sized(b, cand, sdir, pin, host, run, fixtures, sel, declared, specs_out):
    """Plan the rows of one sized directory into `b`: for each fixture of fixtures-sized/, each entry
    of the candidate in that directory's manifest, and each plain oracle (not `<tool>/<entry>`, no
    `lines`, no `partial`) that the admission rule (runner.sized.admission, sizes/limits.yaml)
    admits there and that does not declare the cell undefined:

        a full or summary golden      a sized row (counted under [sized.<fixture>] in rows.toml),
                                      judged by the verify rules; a summary by summary_agree
        a skipped golden              size_limited (the oracle timed out or declined): not run
        over the candidate's budget   size_limited (entries.toml [sized]): not run
        no golden at all              a gap: the row's reference is unavailable (blocked)

    A golden recorded for a pair the rule does not admit is refused: never compared, listed in
    b.sized_refused. Returns the number of unavailable references."""
    limits = sizedmod.load_limits(sdir)
    manifest = refs.load_manifest(sdir, cand.verify_entries)
    for _a, key, spec in manifest:
        specs_out.setdefault(key, spec)
    catalog = corpus(sdir, sizedmod.FIXTURES)
    label = sizedmod.label(sdir)
    b.sized_labels.append(label)
    own = sizedmod.asset_meta(sdir)
    if own:
        b.sized_tiers.add(own["tier"])           # the asset's own tier, whatever its fixtures say
    b.sized_stale += [f"{label}: {x}" for x in sizedmod.inadmissible_goldens(sdir, limits, refs.load_manifest(sdir))]
    caps = getattr(cand, "sized_caps", None)
    n_unavail = 0
    for gid, g in catalog.items():
        if gid in b.catalog:
            raise refs.ReferenceError_(f"sized fixture {gid!r} is also a fixture of the corpus ({label})")
        b.catalog[gid] = g
        b.sized_tiers.add(g.get("tier"))
        if fixtures and gid not in fixtures:
            continue
        b.spec["graphs"][gid] = {k: v for k, v in g.items() if k not in ("meta_sha256", "tags", "tier")}
        b.sized_graphs.add(gid)
    packs = {}
    estimated, rounded = estmod.load(), estmod.load_rounded()
    for area, key, spec in manifest:
        if sel and not sel.search(key):
            continue
        mode = spec.get("compare", "values")
        if mode == "distribution":
            # a seed sample: judged by the randomized lane (runner/randomized.py), from the
            # candidate's [randomized] call, never value by value
            raise refs.ReferenceError_(f"entries.toml [verify]: {key} is a seed sample (compare: distribution); "
                                       "map it under [randomized]")
        if mode not in refs.MODES:
            raise ValueError(f"{key}: unknown comparison mode {mode!r}")
        call = cand.verify_entries[key]
        tol = spec.get("tolerance", {})
        for gid, g in catalog.items():
            if gid not in b.spec["graphs"]:
                continue
            if not applies(spec, g) or not spec.get("oracles"):
                b.leave_out(NOT_DEFINED_FOR, len(spec.get("oracles") or ()))
                continue
            tags = set(g["tags"]) | {"directed" if g["directed"] else "undirected"}
            # the entry as a whole (no small network has two sources that agree), and this cell
            one_source = load_one_source().get((key, "*")) or sized_sources(sdir, limits, packs, area, spec, key, gid, g, tags)
            for oracle, os_ in spec["oracles"].items():
                os_ = os_ or {}
                state, rec, why = sized_record(sdir, limits, packs, spec, key, gid, g, oracle, tags)
                if state == "left":
                    b.leave_out("sized fixture: a partial, derived or line-wise source")
                    continue
                if state == "undefined":
                    b.leave_out("sized fixture: declared undefined there")
                    continue
                rid = f"{gid}/{key}/{oracle}"
                if state == "refused":
                    b.leave_out("sized fixture: the admission rule refuses the source at that size")
                    if rec is not None:
                        b.sized_refused.append(f"{rid}: a {rec[0]} golden for a pair the admission rule refuses "
                                               f"({why}); not compared")
                    continue
                omode = os_.get("compare", mode)
                otol = os_.get("tolerance", tol)
                rel, abs_ = side_tolerance(spec, os_, rec, g)
                special = omode if omode in ("ge", "le") else None
                decl, documented, waiver = _declaration(gid, key, oracle, os_, tags, declared)
                limited = None
                if rec is not None and rec[0] == "skipped":
                    limited = f"size-limited by the reference: {oracle} {rec[1]}"
                else:
                    mine = sizedmod.candidate_admission(caps, limits, spec, g["n"], g["m"])
                    if mine is not None:
                        limited = f"{OWN_LIMIT} {mine}"
                if limited is not None:
                    b.size_limited.append({"id": rid, "graph": gid, "entry": key, "oracle": oracle, "sized": True,
                                           "detail": limited})
                    continue
                path = sizedmod.pack_path(sdir, oracle, gid)
                summary = None
                if rec is None or rec[0] == "summary" and special and not sizedmod.whole(rec[1]):
                    rk = schema.digest_of(["ref-unavailable", pin, label, oracle, gid, key])
                    if rk not in b.refs:
                        b.refs[rk] = unavailable_record(rk, oracle, gid, key, b.spec["graphs"][gid], pin, host, run,
                                                        path, sdir)
                        b.refs[rk]["detail"] = f"no sized golden of {oracle} for {key} on {gid} (a gap)" if rec is None else UNREAD
                        n_unavail += 1
                    ref = {"cell": rk}
                elif rec[0] == "summary":
                    summary = rec[1]
                    ref = {"value": []}
                else:
                    flat = refs.mode_values(rec[1], mode)
                    fsha = refs.file_digest(path)
                    rk = refs.reference_key(oracle, gid + ":" + g["sha256"], key, fsha, mode, None, pin)
                    if rk not in b.refs:
                        b.flats[rk] = flat
                        b.refs[rk] = refs.reference_record(
                            key=rk, oracle=oracle, version=(packs[(oracle, gid)] or {}).get("version"), pin=pin,
                            graph=dict(b.spec["graphs"][gid], id=gid), variant=key,
                            path_rel=os.path.relpath(path, sdir).replace(os.sep, "/") + "#" + key, file_sha=fsha, mode=mode,
                            lines=None, flat=flat, blob=schema.values_digest(flat), run=run, host=host)
                    ref = {"cell": rk}
                b.spec["rows"].append({
                    "id": rid, "tool": SUBJECT, "graph": gid, "entry": key,
                    "settings": {"call": call, "mode": mode, "fixture": gid, "fixture_meta": g["meta_sha256"]},
                    "lane": "verify", "judge": "verify", "overlay": False, "sized": True,
                    "tol": {"abs": abs_, "rel": rel}, "documented": documented, "undefined": False,
                    "limits": {"wall_s": wall_for(g["tier"])}})
                other = os_.get("other_side", spec.get("other_side")) if special else None
                named_here = lambda name, _tags=None, key=key, gid=gid, mode=mode: sized_output(sdir, name, key, gid, packs, mode)
                b.meta[rid] = {"fixture": gid, "entry": key, "oracle": oracle, "ref": ref, "decl": decl,
                               "special": special, "area": area, "mode": mode, "waiver": waiver,
                               # a large network is beyond every exact side of these entries
                               "estimate": None if key not in estimated else dict(
                                   estimated[key], draws=0, reference=estmod.draws_behind(estimated[key], oracle, g["n"], g["directed"]),
                                   exact_side=False),
                               "coarse": coarse_side(rounded.get((key, oracle)), otol, tol,
                                                     estimated.get(key), special),
                               "overlay": False, "sized": True, "tier": g["tier"], "sized_source": label,
                               "summary": summary, "exact": sizedmod.is_exact(mode, otol),
                               "non_numbers": tuple(spec.get("non_numbers") or ()),
                               "other_proven": other is not None and (key, oracle) in load_bounds_proven(),
                               **held_forms(spec, os_, key, gid, declared_on(declared, (gid, key, oracle), g), decl, waiver, special,
                                            tags, g, named_here),
                               "wide_held": wide_forms(spec, os_, key, gid, declared_on(declared, ("", key, ""), g), decl, waiver,
                                                       special, tags, g, named_here),
                               "has_golden": rec is not None, "pin_id": rid,
                               "one_source": one_source,
                               "constant": key in b.constant, "object": spec.get("object"),
                               "params": spec.get("params") or {},
                               "other_side": None if other is None else {"abs": float(other.get("abs", 0)),
                                                                         "rel": float(other.get("rel", 0))}}
    return n_unavail


# A limit holds at every index; a summary keeps 256 of the values and what it says of the others is held on two sides only.
UNREAD = "a one-sided row held to a summary, which keeps too few values to bound every one"


def unavailable_record(key, oracle, gid, variant, graph, pin, host, run, path, refs_dir, status="input_unavailable",
                       detail=None):
    """The record of a reference that cannot be judged against: absent, or refused (`status`
    garbage, `detail` the reason: a cell no reference format spells, or a non-number the entry does
    not declare)."""
    rel = os.path.relpath(path, refs_dir).replace(os.sep, "/")
    return {
        "v": schema.SCHEMA_VERSION, "key": key, "lane": "golden", "status": status,
        "detail": (f"{rel}: {detail}" if detail else "golden file absent: " + rel)[:300],
        "subject": {"tool": oracle, "version": None, "adapter_rev": pin[:40]},
        "graph": {"id": gid, "sha256": graph["sha256"], "n": graph["n"], "m": graph["m"],
                  "loaded_n": None, "loaded_m": None, "loaded_proof": None},
        "measure": {"entry": variant, "fn": "golden-file", "settings": {}, "work": {}},
        "value": None, "ref": None, "timing": None, "memory": None, "host": host, "run": run,
        "log_tail": []}


def make_plan(b, host_ctx):
    plan = planmod.expand(b.spec, host_ctx)
    for j in plan.judgements:
        m = b.meta.get(j.id)
        if m is not None:
            j.ref = m["ref"]
    return plan


# The wall limit of one candidate cell, by the tier of its fixture: the small corpus and the mid
# tier keep 600 s; a large-tier fixture (up to 1,000,000 nodes, sizes/limits.yaml) gets 1800 s, the
# limit of the comparison step this runner replaced (repeated-trial community quality on a 40,000-node
# fixture takes about 10 minutes). It is set here from the fixture's tier, never by the candidate (its
# files have no say in limits), and is bounded: an unknown tier is refused. A cell past it is
# `timeout`, a named failure, as before.
WALL_S = {"small": 600.0, "mid": 600.0, "large": 1800.0}


def wall_for(tier):
    if tier not in WALL_S:
        raise ValueError(f"no wall limit for tier {tier!r}")
    return WALL_S[tier]


# pool.sized_jobs "auto": sessions on sized fixtures at once from the memory the run may use. A
# candidate process on a mid fixture holds up to about 2 GB; 2.5 GB is kept for the runner, the
# small corpus beside them and the references. 1 to 3 (3 measured on a 14 GB cgroup: 10.3 GB at
# most). A 7.0 GB container gets 2. Linux reads the cgroup and MemTotal; macOS and Windows, which
# have neither, the machine's memory (run_memory_limit_mb). Where no limit can be read at all, one
# session at a time (portable.SIZED_JOBS_SAFE): memory nobody can read is not assumed to be there.
SIZED_JOB_MB, SIZED_RESERVE_MB, SIZED_JOBS_MAX = 2048, 2560, 3
SIZED_JOBS_UNLIMITED = portable.SIZED_JOBS_SAFE


def _read_ascii(path):
    """The stripped text of a small file when it is ASCII, else None (unreadable or not ASCII)."""
    try:
        with open(path, "rb") as f:
            raw = f.read(1 << 16)
    except OSError:
        return None
    return raw.decode("ascii").strip() if raw.isascii() else None


def _whole_number(text):
    return int(text) if text is not None and text.isascii() and text.isdigit() else None


def memory_limit_mb(fs="/sys/fs/cgroup", proc="/proc/self/cgroup", meminfo="/proc/meminfo"):
    """The tightest memory limit, in MB, of the machine (MemTotal) and of this process's cgroup
    and its ancestors (cgroup v2 memory.max, or v1 memory.limit_in_bytes), or None where none
    can be read. A file that is not ASCII or not a whole number is no limit."""
    limits = []
    for line in (_read_ascii(meminfo) or "").splitlines():
        key, _, rest = line.partition(":")
        fields = rest.split()
        if key == "MemTotal" and len(fields) == 2 and fields[1] == "kB" and _whole_number(fields[0]) is not None:
            limits.append(_whole_number(fields[0]) // 1024)
    files = []
    for line in (_read_ascii(proc) or "").splitlines():
        parts = line.split(":", 2)
        if len(parts) != 3:
            continue
        _hid, ctrl, path = parts
        if "memory" in ctrl.split(","):
            files.append((os.path.join(fs, "memory"), path, "memory.limit_in_bytes"))
        elif ctrl == "":
            files.append((fs, path, "memory.max"))
    for base, path, name in files:
        parts = [p for p in path.split("/") if p and p not in (".", "..")]
        for i in range(len(parts) + 1):
            n = _whole_number(_read_ascii(os.path.join(base, *parts[:i], name)))
            if n is not None and n < 1 << 60:
                limits.append(n // (1024 * 1024))
    return min(limits) if limits else None


def run_memory_limit_mb():
    """memory_limit_mb, or on a system without /proc (macOS, Windows) the machine's memory."""
    limit = memory_limit_mb()
    if limit is None and not portable.HAS_PROC:
        limit = portable.machine_memory_mb()
    return limit


def resolve_sized_jobs(value, limit_mb):
    """{sized_jobs, from}: pool.sized_jobs, a whole number of at least 1 taken as given, or "auto"
    from the memory limit (MB, or None). Anything else is a ValueError (pool_problems)."""
    if value != "auto":
        if type(value) is not int or value < 1:
            raise ValueError(f"pool.sized_jobs is {value!r}: \"auto\" or a whole number of at least 1")
        return {"sized_jobs": value, "from": "pool.sized_jobs"}
    if limit_mb is None:
        return {"sized_jobs": SIZED_JOBS_UNLIMITED, "from": "auto: no memory limit readable (the safe value)"}
    n = min(SIZED_JOBS_MAX, max(1, (limit_mb - SIZED_RESERVE_MB) // SIZED_JOB_MB))
    return {"sized_jobs": n, "from": f"auto: memory limit {limit_mb} MB"}


def pool_problems(cfg):
    """The configuration's pool.sized_jobs checked once, before a run: [] or one message."""
    try:
        resolve_sized_jobs(cfg["pool"].get("sized_jobs", "auto"), None)
    except ValueError as e:
        return [str(e)]
    return []


# ------------------------------------------------------- what the candidate is handed

def stage_inputs(graphs, dest):
    """Copy every graph file of the plan into `dest` under an opaque name and point the plan at the
    copies: the path a candidate is handed then says nothing of the reference tree (no fixture name,
    no golden/ beside it). Returns {graph id: the file in the reference tree}. The copy is held to
    the catalog's sha256 when its session opens (SessionExecutor._open), like the original was."""
    sources = {}
    for gid in sorted(graphs):
        g = graphs[gid]
        if not g.get("path"):
            continue
        new = runmod.staged_path(dest)
        shutil.copyfile(g["path"], new)
        os.chmod(new, 0o444)
        sources[gid] = g["path"]
        g["path"] = new
    return sources


RELABEL_CATALOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "catalog", "relabel.toml")
RENAMING = os.path.join(os.path.dirname(os.path.abspath(__file__)), "catalog", "renaming.tsv")
RELABEL_FIXTURES = 3          # fixtures renamed per run, each with all its rows; then more until every measure was asked
RELABEL_TRIES = 64            # permutations drawn until one moves a node-indexed reference or makes an object wrong
RELABEL_PASSED = (Outcome.match, Outcome.valid_only, Outcome.undecided)


def load_relabel(path=RELABEL_CATALOG, renaming=RENAMING):
    with open(renaming) as f:
        kinds = dict(line.rstrip("\n").split("\t") for line in f if line.strip() and line[0] != "#")
    kinds.pop("entry")
    with open(path, "rb") as f:
        t = tomllib.load(f)
    return {"kinds": kinds,
            "edge_group_checks": frozenset(t["object"]["edge_group_checks"]),
            "excluded_checks": frozenset(t["object"]["excluded_checks"]),
            "excluded_params": frozenset(t["rules"]["excluded_params"]),
            "excluded_entries": frozenset(t["rules"]["excluded_entries"])}


def asks_again(rules, r, m):
    """Whether the measure of a row can be asked on a network with other nodes, as far as the row itself says: a planned row of the
    small corpus, no parameter that names nodes, and an entry of runner/catalog/renaming.tsv or an object whose check does not
    read the numbering. The one rule of both probes: the renamed inputs (relabel_kind) and the networks made in the run (fresh_asked)."""
    return not (m.get("overlay") or r.canary or m.get("sized") or set(m.get("params") or {}) & rules["excluded_params"] or m.get("given")
                or (m["object"]["check"] in rules["excluded_checks"] if m.get("object") else m["entry"] not in rules["kinds"]))


def relabel_kind(rules, r, m, g, ours, ref, tol):
    """"object" or a kind of runner/renamed.py when the row can be asked again on a renamed input, else None. "object":
    the runner checked the candidate's object and passed it (agreed or valid only), and the check is none of
    those that read the numbering. Else a plain value-checked row (no declaration, no special rule, not a constant
    reference). Both can be asked again at all (asks_again), and the vectors have the shape of its kind, and whose tolerance can absorb another
    summation order (a zero tolerance is kept only for whole numbers)."""
    if not asks_again(rules, r, m):
        return None
    if m.get("object"):
        passed = r.info.get("class") in (OBJECT_CHECKED, VALID_ONLY) and m["special"] is None and m["decl"] is None
        return "object" if passed and ours and ref is not None and g["n"] >= 3 else None
    if not _plain(r, m) or m.get("constant") or m["entry"] in rules["excluded_entries"]:
        return None
    kind = rules["kinds"][m["entry"]]
    if ours is None or ref is None or len(ours) != len(ref):
        return None
    if g["n"] < 3 or not ref or len(ref) == 1 and ref[0] != ref[0]:
        return None
    if tol["abs"] == 0 and tol["rel"] == 0 and not all(v != v or math.isinf(v) or float(v).is_integer() for v in ref):
        return None
    return kind


def renamed_edge_groups(vals, edges, perm):
    """The groups `vals` of the simple graph's `edges` (u, v), u < v, in increasing order, after node i is renamed
    perm[i]: in the order of the renamed edges, the groups numbered as they are met."""
    if len(vals) != len(edges):
        return list(vals)
    new = sorted((tuple(sorted((perm[u], perm[v]))), x) for (u, v), x in zip(sorted(edges), vals))
    return refs.mode_values([x for _e, x in new], "partition")


def write_renamed(src, dest, perm, rng, directed, order=None):
    """The edge list `src` with both endpoints of every row renamed by `perm`, the rows in an order `rng`
    draws (or `order`: row k is the old row order[k]) and, on an undirected graph, the two ends of each row in either order, so that no row says which
    it was; every other column as it stands. Returns the rows as (from, to[, weight text])."""
    with open(src, newline="") as f:
        head, *lines = f.read().split()
    rows = [line.split(",") for line in lines]
    order = rng.sample(range(len(rows)), len(rows)) if order is None else order
    rows = [rows[k] for k in order]
    for p in rows:
        p[:2] = [str(perm[int(x)]) for x in p[:2]]
        if not directed and rng.random() < 0.5:
            p[:2] = p[1::-1]
    with open(dest, "w", newline="") as out:
        out.write("\n".join([head] + [",".join(p) for p in rows]) + "\n")
    os.chmod(dest, 0o444)
    return rows


def object_on(b, m, gid, graph, ours, ref, tol):
    """(outcome, detail) of an object answered for the network `gid`, which the run itself made, as settle_rows would say it."""
    if not objmod.to_check(m["object"], ours):              # a refusal, no object
        return judgemod.compare(ours, ref, [], tol)
    b.object_graphs[gid] = graph
    found = object_checks(b, dict(m, fixture=gid), ours)
    if "refused" in found:
        return Outcome.mismatch_shape, found["refused"]
    if "broken" in found:
        return Outcome.check_failed, found["broken"]
    if "undecided" in found:
        return Outcome.undecided, found["undecided"]
    outcome, detail = judgemod.compare(found["values"], ref, [], tol)
    if outcome == Outcome.match and found["only"]:
        return Outcome.valid_only, "valid only: " + found["only"]
    return outcome, detail


def run_relabel(cfg, ex, plan, records, blobs, verdict, b, stage, seed, gate=False, build_id=None):
    """Ask the candidate again on renamed inputs (module doc). Returns (items, info, problems): one
    item per probed row with its outcome against the renamed reference at the row's own tolerance (an
    object: what the runner's checks find of it on the renamed graph, against the same reference); info counts
    them (`moved`: rows whose renamed reference differs from the reference and object rows whose
    first answer is wrong on the renamed graph, the rows a looked-up answer cannot pass); a failing row is a
    problem, and so is, under --gate, a plan with such rows none of which could be probed. An object that is
    valid only, or that the runner cannot decide on, is no failure, as in the run itself."""
    from runner import known
    rules = load_relabel()
    rng = random.Random("relabel:" + seed)
    jmap = {j.id: j for j in plan.judgements}
    spec_rows = {x["id"]: x for x in b.spec["rows"]}
    by_fx = {}
    for r in verdict.rows:
        m = b.meta.get(r.id)
        if m is None or r.id not in jmap or r.id not in spec_rows:
            continue
        g = b.spec["graphs"][m["fixture"]]
        if r.info.get("class") not in ("match", OBJECT_CHECKED, VALID_ONLY):
            continue
        j, ours, ref = _vectors(r, jmap, records, blobs)
        tol = dict(judgemod.DEFAULT_TOL, **_tol(j.tol))
        kind = relabel_kind(rules, r, m, g, ours, ref, tol)
        if kind:
            by_fx.setdefault(m["fixture"], []).append((r, kind, ref, tol, ours if kind == "object" else None))

    orders = {}         # fixture -> the old rows of the edge list in the order of the renamed file

    def want(m, kind, ref, perm):
        """The reference on the renamed graph, or None where it has not the shape its entry's kind says."""
        edges = read(m["fixture"]).edges
        if kind != "object":
            if m["fixture"] not in orders:
                orders[m["fixture"]] = rng.sample(range(len(edges)), len(edges))
            return renamed.of(kind, ref, m["mode"], renamed.Renaming(
                perm, orders[m["fixture"]], [(a, c) for a, c, _w in edges], b.spec["graphs"][m["fixture"]]["directed"]))
        if m["object"]["check"] in rules["edge_group_checks"]:
            return renamed_edge_groups(ref, {(min(a, c), max(a, c)) for a, c, _w in edges if a != c}, perm)
        return list(ref)

    @functools.lru_cache(maxsize=None)
    def read(gid):
        g = b.spec["graphs"][gid]
        return objmod.Graph.from_csv(b.sources.get(gid, g["path"]), g["n"], g["directed"], g["weighted"])

    def moves(rows, perm):
        return [r.id for r, kind, ref, tol, _ours in rows if kind not in ("graph", "object")
                and not judgemod._same(want(b.meta[r.id], kind, ref, perm), ref, tol)]

    for gid, rows in by_fx.items():         # a reference without the shape of its kind says nothing here
        same = list(range(b.spec["graphs"][gid]["n"]))
        by_fx[gid] = [x for x in rows if want(b.meta[x[0].id], x[1], x[2], same) is not None]
    by_fx = {gid: rows for gid, rows in by_fx.items() if rows}

    object_outcome = functools.partial(object_on, b)

    def stale_objects(gid, perm, all_of_them):
        """The object rows (all, or the first found) whose answer on `gid` is wrong once the nodes are renamed."""
        g, out = b.spec["graphs"][gid], []
        graph = objmod.Graph(g["n"], g["directed"], [(perm[a], perm[c], w) for a, c, w in read(gid).edges], g["weighted"])
        for r, kind, ref, tol, ours in by_fx[gid]:
            m = b.meta[r.id]
            if kind == "object" and object_outcome(m, f"{gid}~{perm}", graph, ours, want(m, kind, ref, perm),
                                                   tol)[0].startswith("mismatch"):
                out.append(r.id)
                if not all_of_them:
                    break
        return out

    # a fixture can be renamed usefully when some permutation moves one of its node-indexed references or
    # makes the object answered for it a wrong one, or when all that is asked of it is of the whole graph
    chosen, unasked = [], {b.meta[r.id]["entry"] for rows in by_fx.values() for r, *_x in rows}
    for gid in rng.sample(sorted(by_fx), len(by_fx)):
        if len(chosen) >= RELABEL_FIXTURES:                 # further ones for the measures the first do not have
            by_fx[gid] = [x for x in by_fx[gid] if b.meta[x[0].id]["entry"] in unasked]
            if not by_fx[gid]:
                continue
        n = b.spec["graphs"][gid]["n"]
        perm = list(range(n))
        whole = {r.id for r, kind, *_x in by_fx[gid] if kind == "graph"}
        for _ in range(RELABEL_TRIES if len(whole) < len(by_fx[gid]) else 1):
            rng.shuffle(perm)
            if moves(by_fx[gid], perm) or stale_objects(gid, perm, False):
                break
        moved = set(moves(by_fx[gid], perm) + stale_objects(gid, perm, True))
        if moved or whole and len(chosen) >= RELABEL_FIXTURES or len(whole) == len(by_fx[gid]):
            chosen.append((gid, list(perm), moved))
            unasked -= {b.meta[i]["entry"] for i in moved | whole}
    graphs, rows_spec, expect = {}, [], {}
    for gid, perm, moved in chosen:
        g = b.spec["graphs"][gid]
        new = runmod.staged_path(stage)
        rows = write_renamed(b.sources.get(gid, g["path"]), new, perm, rng, g["directed"], orders.get(gid))
        edges = [(int(p[0]), int(p[1])) + ((float(p[2]),) if g["weighted"] else ()) for p in rows]
        rid_g = "g" + secrets.token_hex(8)              # a graph the candidate has never been told of
        graphs[rid_g] = dict(g, path=new, sha256=_sha(new),
                             degree_digest=known.degree_digest(g["n"], [e[:2] for e in edges]),
                             edge_digest=runmod.graphio.edge_digest(edges, g["directed"], g["weighted"]))
        if g.get("type") is not None:
            graphs[rid_g]["type"] = renamed.of_nodes(g["type"], perm)
        on_renamed = objmod.Graph(g["n"], g["directed"], [e if len(e) == 3 else e + (1.0,) for e in edges], g["weighted"])
        for r, kind, ref, tol, _ours in by_fx[gid]:
            pid = "relabel/" + r.id
            m = b.meta[r.id]
            expect[pid] = {"orig": r.id, "kind": kind, "tol": tol, "moved": r.id in moved, "fixture": gid,
                           "entry": m["entry"], "oracle": m["oracle"], "graph": (rid_g, on_renamed),
                           "want": want(m, kind, ref, perm)}
            row = spec_rows[r.id]
            rows_spec.append(dict(row, id=pid, graph=rid_g, lane="plant", settings=dict(
                row["settings"], fixture=rid_g, fixture_meta=graphs[rid_g]["sha256"])))
    items, problems = [], []
    if rows_spec:
        cspec = {"tools": tools_spec(b.cand, None, build_id), "graphs": graphs, "rows": rows_spec}
        cplan = planmod.expand(cspec, planmod.host_context(cfg))
        crecs = ex.run_cells(cplan.cells)
        records.update(crecs)
        for j in cplan.judgements:
            e = expect[j.id]
            rec = crecs.get(j.subject)
            if rec is None or rec["status"] != Status.ok:
                outcome = Outcome.missing if rec is None else schema.blocked(rec["status"])
                detail = "" if rec is None else str(rec.get("detail", ""))[:200]
            else:
                ours = judgemod._values(rec, blobs)
                if ours is None:
                    outcome, detail = schema.blocked(Status.garbage), "value blob missing or corrupt"
                elif e["kind"] == "object":
                    outcome, detail = object_outcome(b.meta[e["orig"]], *e["graph"], ours, e["want"], e["tol"])
                else:
                    outcome, detail = judgemod.compare(ours, e["want"], [], e["tol"])
            items.append({"id": j.id, "row": e["orig"], "fixture": e["fixture"], "entry": e["entry"],
                          "oracle": e["oracle"], "kind": e["kind"], "moved": e["moved"],
                          "outcome": str(outcome), "detail": detail[:300]})
            if outcome not in RELABEL_PASSED:
                what = {"graph": "the same value is the answer", "object": "an object of the renamed graph is due"}.get(
                    e["kind"], "the reference for the renamed nodes is the answer")
                problems.append(f"relabel: {e['orig']}: {detail}" if outcome == Outcome.check_failed else
                                f"relabel: {e['orig']}: {outcome} on the input with its nodes renamed, where "
                                f"{what}" + (f" ({detail[:160]})" if detail else ""))
    n_moved = sum(1 for it in items if it["moved"])
    info = {"seed": seed, "fixtures": [gid for gid, _p, _m in chosen],
            "permutations": {gid: perm for gid, perm, _m in chosen if len(perm) <= 64}, "rows": len(items),
            **{f"{k}_rows": sum(1 for it in items if it["kind"] == k) for k in renamed.KINDS},
            "entries": len({it["entry"] for it in items}), "not_asked": sorted(unasked),
            "object_rows": sum(1 for it in items if it["kind"] == "object"), "moved": n_moved,
            "failed": [it["row"] for it in items if it["outcome"] not in RELABEL_PASSED],
            "eligible_fixtures": len(by_fx)}
    if gate and not n_moved and any(kind != "graph" for rows in by_fx.values() for _r, kind, *_x in rows):
        problems.append("relabel: the plan has rows that follow the numbering, but no renamed input could be asked "
                        "(no permutation moved a reference or made an object wrong)")
    return items, info, problems


PLAIN_NOT = {"loops", "multi_edges", "zero_weights", "negative_weights", "negative_cycle", "disconnected", "isolates",
             "edge_case", "edgeless", "twomode", "not_strongly_connected"}


def fresh_text(fr):
    """The line of a run about the networks it made itself."""
    left = "; not asked so: " + ", ".join(f"{len(ks)} where {w}" for w, ks in sorted(fr["not_asked"].items())) if fr["not_asked"] else ""
    return (f"networks made in this run (seed {fr['seed']}): {fr['entries']} measures asked on {len(fr['networks'])} networks that "
            f"stood in no file before ({fr['rows']} answers, held to definitions computed after the candidate had answered), "
            f"{len(fr['failed'])} failed" + left)


def fresh_asked(verdict, b, refs_dir):
    """({(entry, directed, weighted): the row it is taken from}, {why: entries not asked}): what a run asks on the networks it
    makes itself (runner/fresh.py). An entry counts when it can be asked on other nodes at all (asks_again, the rule of the renamed inputs too) and a row holds
    it to its definition on a network of the same kind, unless the candidate's answers are a documented difference from that
    definition on a network without any of PLAIN_NOT (there its answer is another one on the new networks too), or the manifest names
    such a network as one where the measure has no value or more than one: whether a new network is another is not known."""
    from runner import fresh
    rules, asked, why = load_relabel(), {}, {}
    specs = {k: (a, x) for a, k, x in b.manifest}
    here = {k: x for _a, k, x in refs.load_manifest(fresh.HARNESS)} if os.path.isdir(fresh.ORACLES) else {}
    other, seen, elsewhere, loose, single = set(), set(), set(), set(), set()
    for r in verdict.rows:
        m = b.meta.get(r.id)
        if m is None or not asks_again(rules, r, m):
            continue
        key, g = m["entry"], b.catalog[m["fixture"]]        # the plan's own graphs carry no tags: no candidate is told them
        object_, cls = bool(m.get("object")), r.info.get("class")
        if m["oracle"] != "definition":
            if cls in ("match", OBJECT_CHECKED, VALID_ONLY):
                elsewhere.add(key)
            continue
        if m["special"] or m.get("constant") and not object_ or m.get("estimate"):
            continue
        seen.add(key)
        if cls in ("match", OBJECT_CHECKED, VALID_ONLY):
            asked.setdefault((key, bool(g["directed"]), bool(g["weighted"])), r)
        elif not set(g["tags"]) & PLAIN_NOT:
            by_tag = set(g["tags"]) & set((specs[key][1]["oracles"]["definition"] or {}).get("undefined_when") or ())
            if cls == ONE_SOURCE:
                single.add(key)
            elif m["decl"] not in ("undefined", "subspace"):
                other.add(key)
            elif not by_tag and m.get("why") in (None, "undefined"):
                loose.add(key)
    for key in sorted(seen | elsewhere):
        area, spec = specs.get(key, (None, None))
        reason = ("no definition was compared" if key not in seen else
                  "the candidate differs from the definition" if key in other else
                  "the measure has no value, or more than one, on some ordinary network" if key in loose else
                  "the value rests on one source on some ordinary network" if key in single else
                  "no script of the definition stands beside this runner" if area is None or not fresh.script(area) else
                  "the measure stands otherwise in this tree than in the references" if any(
                      (here.get(key) or {}).get(x) != spec.get(x) for x in ("params", "compare", "object")) else None)
        if reason or not any(k[0] == key for k in asked):
            why.setdefault(reason or "no row was held to the definition", []).append(key)
            asked = {k: r for k, r in asked.items() if k[0] != key}
    return asked, why


def parting_asked(verdict, b):
    """({kind: {entry: the row it is taken from}}, {why: entries not asked}) for the networks of fresh.PARTING: an entry a kind names,
    held to its definition with success on a network of the same direction. Not where the candidate's answer is a documented difference
    from that definition on a corpus network without any of PLAIN_NOT, or on one that shares one of them with the new network
    (`disconnected`, `loops`): there its answer may be another one here too. A row whose value rests on one source is neither. These entries may ask of node numbers (the first and the last), so the
    rule of the renamed inputs says nothing of them."""
    from runner import fresh
    named = {k for *_x, keys in fresh.PARTING for k in keys}
    held, apart = {}, {}
    for r in verdict.rows:
        m = b.meta.get(r.id)
        if (m is None or m["entry"] not in named or m["oracle"] != "definition" or m.get("overlay") or r.canary or m.get("sized")
                or m["special"]):
            continue
        g = b.catalog[m["fixture"]]
        if r.info.get("class") in ("match", OBJECT_CHECKED, VALID_ONLY):
            held.setdefault((m["entry"], bool(g["directed"])), r)
        elif r.info.get("class") != ONE_SOURCE and m["decl"] not in ("undefined", "subspace"):
            apart.setdefault(m["entry"], []).append(set(g["tags"]) & PLAIN_NOT)
    got, why = {}, {}
    here = {k: x for _a, k, x in refs.load_manifest(fresh.HARNESS)} if os.path.isdir(fresh.ORACLES) else {}
    areas = {k: (a, x) for a, k, x in b.manifest}
    for name, directed, _how, keys in fresh.PARTING:
        for key in keys:
            row = held.get((key, directed))
            if row is None:
                continue
            area, spec = areas[key]
            reason = ("no script of the definition stands beside this runner" if not fresh.script(area) or key not in here else
                      "the measure stands otherwise in this tree than in the references" if any(
                          here[key].get(x) != spec.get(x) for x in ("params", "compare", "object")) else
                      "the candidate differs from the definition" if any(not t or t & fresh.MARKS[name] for t in apart.get(key, ())) else None)
            if reason:
                why.setdefault(reason, []).append(key)
            else:
                got.setdefault(name, {})[key] = row
    return got, why


def run_fresh(cfg, ex, records, blobs, verdict, b, stage, refs_dir, build_id=None):
    """Ask the candidate on networks made now (runner/fresh.py), and only then have the definitions answer there: nothing with
    those answers exists while the candidate runs. The seed is drawn here and nowhere else, whatever seed the renamed inputs have:
    one that could be given would let a table be made for it beforehand. It is in no file, line or call before the candidate has
    answered. Returns (items, info, problems) as run_relabel does. A measure
    that a definition declines there, or is not done with in time, is counted and named, and no failure of the candidate."""
    from runner import fresh, known, scaled
    asked, why = fresh_asked(verdict, b, refs_dir)
    parted, not_parted = parting_asked(verdict, b)
    for w, ks in not_parted.items():
        why.setdefault(w, []).extend(ks)
    seed = secrets.token_hex(16)
    rng = random.Random("fresh:" + seed)
    taken = {(g["n"], g.get("degree_digest")) for g in b.spec["graphs"].values()}
    areas, specs = {k: a for a, k, _x in b.manifest}, {k: x for _a, k, x in b.manifest}
    nets, graphs, rows_spec, expect = {}, {}, [], {}
    spec_rows = {x["id"]: x for x in b.spec["rows"]}
    kinds = [(name, directed, weighted, {k: r for (k, d, w), r in asked.items() if d == directed and w == weighted},
              functools.partial(fresh.network, rng, directed, weighted)) for name, directed, weighted in fresh.KINDS]
    kinds += [(name, directed, False, parted.get(name), functools.partial(fresh.parting, rng, directed, how))
              for name, directed, how, _keys in fresh.PARTING]
    for name, directed, weighted, mine, draw in kinds:
        if not mine:
            continue
        while True:
            net = draw()
            degrees = known.degree_digest(net["n"], [e[:2] for e in net["edges"]])
            if (net["n"], degrees) not in taken:        # no network of the corpus, whatever its nodes are called
                break
        path = runmod.staged_path(stage)
        fresh.write_edges(path, net)
        gid = "g" + secrets.token_hex(8)
        g = {"path": path, "n": net["n"], "m": len(net["edges"]), "directed": directed, "weighted": weighted,
             "tags": net["tags"], "sha256": _sha(path), "degree_digest": degrees,
             "edge_digest": runmod.graphio.edge_digest(net["edges"], directed, weighted)}
        like = b.spec["graphs"][b.meta[next(iter(mine.values())).id]["fixture"]]
        nets[name], graphs[gid] = net, {k: g[k] if k in g else like[k] for k in like}
        on = objmod.Graph(net["n"], directed, [e if len(e) == 3 else e + (1.0,) for e in net["edges"]], weighted)
        for key, r in sorted(mine.items()):
            pid = f"fresh/{name}/{key}"
            row = spec_rows[r.id]
            rows_spec.append(dict(row, id=pid, graph=gid, lane="plant", ref={"value": []}, documented=None, undefined=False,
                                  settings=dict(row["settings"], fixture=gid, fixture_meta=g["sha256"])))
            expect[pid] = (name, key, r.id, gid, on)
    answers, items, problems = {}, [], []
    if rows_spec:
        cplan = planmod.expand({"tools": tools_spec(b.cand, None, build_id), "graphs": graphs, "rows": rows_spec},
                               planmod.host_context(cfg))
        crecs = ex.run_cells(cplan.cells)
        records.update(crecs)
        answers = {j.id: crecs.get(j.subject) for j in cplan.judgements}
        with tempfile.TemporaryDirectory(prefix="verify-fresh-") as tmp:
            due, notes = {}, {"broken": [], "late": []}
            for sub, names, keys in (("plain", nets.keys() - parted.keys(), {k for k, _d, _w in asked}),
                                     ("parting", nets.keys() & parted.keys(), {k for ks in parted.values() for k in ks})):
                if names and keys:
                    got, more = fresh.definitions(os.path.join(tmp, sub), {x: nets[x] for x in nets if x in names},
                                                  {a: sorted(k for k in keys if areas[k] == a) for a in {areas[k] for k in keys}},
                                                  jobs=int(cfg["pool"]["jobs"]))
                    due.update(got)
                    for x in notes:
                        notes[x] += more[x]
        problems += [f"fresh: {x}, an error of the harness and not of the candidate" for x in notes["broken"]]
    late = {k for a in (notes["late"] if rows_spec else ()) for k, x in areas.items() if x == a}
    for pid, (name, key, orig, gid, on) in expect.items():
        m, spec = b.meta[orig], specs[key]
        raw = due.get((name, key))
        oracle = (spec["oracles"].get("definition") or {})
        tags = set(nets[name]["tags"]) | {"directed" if on.directed else "undirected", "small"}
        if raw is None or tags & set(oracle.get("undefined_when") or ()) or tags & declmod.difference_tags(oracle, name):
            why.setdefault("the definition was not done in time" if key in late else
                           "the definition gives nothing on such a network", []).append(key)
            continue
        ref, side = refs.mode_values(raw, m["mode"]), oracle.get("tolerance") or spec.get("tolerance") or {}
        tol = {x: float(side.get(x, 0)) for x in ("abs", "rel")}
        if spec.get("scaled"):
            tol["abs"] *= scaled.size(spec, raw, lambda on=on: [e[2] for e in on.edges])
        more = cancels.room(spec, on.n, lambda on=on: on.edges, on.directed, len(ref))
        tol = dict(judgemod.DEFAULT_TOL, **tol, **({"more": more} if more else {}))
        rec = answers.get(pid)
        if rec is None or rec["status"] != Status.ok:
            outcome = Outcome.missing if rec is None else schema.blocked(rec["status"])
            detail = "" if rec is None else str(rec.get("detail", ""))[:200]
        elif (ours := judgemod._values(rec, blobs)) is None:
            outcome, detail = schema.blocked(Status.garbage), "value blob missing or corrupt"
        elif m.get("object"):
            outcome, detail = object_on(b, m, gid, on, ours, ref, tol)
        else:
            outcome, detail = judgemod.compare(ours, ref, [], tol)
        items.append({"id": pid, "network": name, "entry": key, "row": orig, "object": bool(m.get("object")),
                      "outcome": str(outcome), "detail": detail[:300]})
        if outcome not in RELABEL_PASSED:
            problems.append(f"fresh: {key}: {detail}" if outcome == Outcome.check_failed else
                            f"fresh: {key}: {outcome} on a network made in this run (fresh/{name}.csv), where its definition "
                            f"was computed after the candidate had answered" + (f" ({detail[:160]})" if detail else ""))
    done = {it["entry"] for it in items}
    why = {w: left for w, ks in why.items() if (left := sorted(set(ks) - done))}
    info = {"seed": seed, "networks": {k: {"n": v["n"], "directed": v["directed"], "weighted": v["weighted"], "edges": v["edges"]}
                                       for k, v in nets.items()},
            "rows": len(items), "entries": len(done), "not_asked": why,
            "failed": [it["id"] for it in items if it["outcome"] not in RELABEL_PASSED]}
    return items, info, problems


# ----------------------------------------------------------------- the executor

class SessionExecutor(runmod.Executor):
    """The executor of run.py with the protocol's grain: one child process per (tool, graph)
    answering many cells, instead of one child per cell. Limits, sampling, statuses and records
    are the executor's own (Child, failure_of, check_shape, _values, _record).

    Sessions on a sized fixture (`sized_graphs`) run at most `sized_jobs` at once (config
    pool.sized_jobs, verify --sized-jobs), on their own share of the `jobs` workers, started first:
    a candidate process on a mid or large fixture can hold gigabytes (up to 2 GB on the 5,000-node
    mid fixtures), and every sized session at once does not fit the memory a check job has. The
    small corpus runs on the rest of the workers meanwhile. Which session runs when never changes
    a record."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self._seq = 0
        self._last_beat = time.monotonic()
        self.done = 0
        self.total = 0
        self.sized_graphs = set()

    def run_cells(self, cells):
        groups = {}
        for c in cells:
            groups.setdefault((c.tool["name"], c.graph["id"]), []).append(c)
        order = sorted(groups.values(), key=lambda g: -len(g))
        sized = [g for g in order if g[0].graph["id"] in self.sized_graphs]
        small = [g for g in order if g[0].graph["id"] not in self.sized_graphs]
        jobs = max(1, int(self.cfg["pool"]["jobs"]))
        value = self.cfg["pool"].get("sized_jobs", "auto")
        self.sized_jobs_chosen = resolve_sized_jobs(value, run_memory_limit_mb() if str(value) == "auto" else None)
        sized_jobs = self.sized_jobs_chosen["sized_jobs"]
        if sized and small and jobs > 1:
            pools = [(sized, min(sized_jobs, jobs - 1)), (small, jobs - min(sized_jobs, jobs - 1))]
        else:
            pools = [(sized + small, min(sized_jobs, jobs) if sized and not small else jobs)]
        self.total, self.done = len(cells), 0
        self.emit(f"[plan] {self.total} cells in {len(order)} sessions, jobs={self.cfg['pool']['jobs']}"
                  + (f" (sized sessions {len(sized)}, at most {pools[0][1]} at once; sized_jobs "
                     f"{sized_jobs}, {self.sized_jobs_chosen['from']})" if sized else ""))
        recs = {}
        execs = [concurrent.futures.ThreadPoolExecutor(max_workers=n) for _groups, n in pools]
        try:
            runs = [ex.map(self.run_group, groups) for ex, (groups, _n) in zip(execs, pools)]
            for run in runs:
                for out in run:
                    recs.update(out)
        finally:
            for ex in execs:
                ex.shutdown(wait=True)
        return recs

    def _beat(self, cell):
        now = time.monotonic()
        with self._emit_lock:
            if now - self._last_beat < float(self.cfg["progress"]["heartbeat_s"]):
                return
            self._last_beat = now
        self.emit(f"[progress] {self.done}/{self.total} cells done; last {cell.id}")

    def _open(self, cell, parts, lim, t0):
        with self._emit_lock:
            self._seq += 1
            log_path = os.path.join(self.out_dir, "logs", f"{cell.tool['name']}-{cell.graph['id']}-{self._seq}.err")
        child = self._spawn(cell, log_path, lim, t0, parts)
        resp, _, _ = child.rpc({"op": "hello"}, before_hello=True)
        if resp["ok"] is False:
            raise runmod.failure_of("hello", resp) if resp.get("missing_tool") else runmod.CellFail(
                Status.missing_tool, str(resp.get("error", "hello failed"))[:250])
        runmod.check_shape("hello", resp)
        pin = cell.tool.get("version")
        if pin is not None and resp["version"] != pin:
            raise runmod.CellFail(Status.missing_tool, f"version {resp['version']!r} differs from the pin {pin!r}")
        build = cell.tool.get("build")
        if build is not None and str(resp.get("build")) != str(build):
            raise runmod.CellFail(Status.missing_tool, f"build {resp.get('build')!r} is not the required {build!r}")
        g = cell.graph
        try:
            actual = runmod.graphio.sha256_file(g["path"])
        except OSError as e:
            raise runmod.CellFail(Status.input_unavailable, f"graph file {g['path']}: {e.strerror or e}")
        if actual != g["sha256"]:
            raise runmod.CellFail(Status.input_unavailable,
                                  f"graph checksum {actual[:12]} differs from catalog {g['sha256'][:12]}")
        lresp, _, _ = child.rpc(runmod.load_request(g))
        if lresp["ok"] is False:
            raise runmod.failure_of("load", lresp)
        runmod.check_shape("load", lresp)
        try:
            runmod.check_load(lresp, g, g.get("degree_digest"), g.get("edge_digest"))
        except runmod.CellFail:
            parts["load"], parts["tool"] = lresp, resp
            raise
        return child, resp, lresp, log_path

    def run_group(self, cells):
        out = {}
        child = hello = load = None
        group_fail = None
        log_path = None
        for cell in cells:
            t0 = time.monotonic()
            parts = {"tool": {}, "load": {}, "timing": None, "value": None, "calib": {}, "mem": None, "fn": None}
            status, detail = Status.ok, ""
            lim = self.limits_for(cell)
            self.running[cell.id] = [t0, 0.0]
            try:
                if group_fail is not None:
                    raise group_fail
                if child is None:
                    try:
                        child, hello, load, log_path = self._open(cell, parts, lim, t0)
                    except runmod.CellFail as f:
                        if f.status in GROUP_STATUSES:
                            group_fail = f
                        raise
                    finally:
                        if child is None and parts.get("child") is not None:
                            parts["child"].kill()
                child.t0 = t0
                child.limits = lim
                parts["tool"], parts["load"] = hello, load
                parts["child"] = child
                self._call(child, cell, parts, lim)
            except runmod.CellFail as f:
                status, detail = f.status, f.detail
            except Exception as e:                                   # never lose a cell
                status, detail = Status.crash, f"executor exception: {type(e).__name__}: {e}"
            if status not in (Status.ok, Status.error, Status.unsupported) and child is not None:
                if parts["mem"] is None:
                    parts["mem"] = {"base_kb": None, "peak_kb": child.peak_kb or None, "method": portable.MEM_METHOD}
                child.kill()                                         # the next cell starts a new child
                child = None
            elif parts.get("child") is None and child is not None:
                pass
            if status != Status.ok and parts["mem"] is None and parts.get("child") is not None:
                parts["mem"] = {"base_kb": None, "peak_kb": parts["child"].peak_kb or None, "method": portable.MEM_METHOD}
            rec = self._record(cell, status, detail, parts, log_path or "")
            out[cell.key] = rec
            self.running.pop(cell.id, None)
            self.done += 1
            self._beat(cell)
        if child is not None:
            try:
                child.proc.stdin.close()
                child.proc.wait(timeout=float(self.cfg["limits"]["shutdown_s"]))
            except Exception:
                pass
            child.kill()
        return out

    def _call(self, child, cell, parts, lim):
        resp, outer, cpu = child.rpc(runmod.call_request(cell))
        if resp["ok"] is False:
            raise runmod.failure_of("call", resp)
        runmod.check_shape("call", resp)
        inner = [float(sum(resp["inner_s"]))]
        token, fn = resp["token"], resp.get("fn")
        child.t0 = time.monotonic()
        # the side file is offered as run.py offers it: a long vector travels as 8 bytes a value
        # instead of a JSON line (an adapter may still answer inline; the runner reads only this path)
        fdir = os.path.join(self.out_dir, "fetch")
        os.makedirs(fdir, exist_ok=True)
        fpath = os.path.join(fdir, cell.key[:16] + ".bin")
        try:
            resp, fetch_s, _ = child.rpc({"op": "fetch", "token": token, "file": fpath})
            if resp["ok"] is False:
                raise runmod.failure_of("fetch", resp)
            runmod.check_shape("fetch", resp)
            values = self._values(resp, fpath)
            mode = cell.settings.get("mode")
            if mode in refs.OWN_FORM and not candmod.is_planted(cell.tool):
                values = refs.received(values, mode, cell.graph.get("directed"))        # (the fault proxy plants on this form itself)
        finally:
            runmod.clear_offered(fpath)
        parts["timing"] = {"inner_s": inner, "outer_s": [outer], "cpu_s": [cpu], "fetch_s": fetch_s,
                           "loops": cell.loops, "noop_s": None}
        parts["fn"] = fn
        parts["values"] = values
        parts["mem"] = {"base_kb": None, "peak_kb": child.peak_kb or None, "method": portable.MEM_METHOD}


# ------------------------------------------------------------------- judging

def _tol(row_tol):
    """The tolerance a row is settled by: with the room beside each number that cancelling leaves (left_by_cancelling), where it has one."""
    return {k: row_tol[k] for k in ("abs", "rel", "more") if k in row_tol}


def ordered_outcome(mode, ours, ref, tol, other=None):
    """ge: the candidate's value is at least the reference's within the slack; le: at most. A
    one-sided row checks a bound, not a value, so it asks more of the values it is given: both
    sides must be finite at every index (an infinity or a NaN on either side is a mismatch; a
    relative slack of an infinity would be infinite or NaN), but where the reference says that there is
    no value (NaN or NA) the same word is the answer and no other is; and where the manifest gives the row's
    other side (`other_side: {abs, rel}`) the candidate's value must also lie within that distance
    of the reference on the side the bound leaves open."""
    if len(ours) != len(ref):
        return Outcome.mismatch_shape, f"length {len(ours)} against {len(ref)}"
    for i, (a, b) in enumerate(zip(ours, ref)):
        if a != a and b != b and cells.is_na(a) == cells.is_na(b):
            continue
        if not (math.isfinite(a) and math.isfinite(b)):
            return Outcome.mismatch_value, f"index {i}: {a!r} against {b!r} (a one-sided row needs finite values)"
        slack = tol["abs"] + tol["rel"] * max(abs(a), abs(b))
        if (mode == "ge" and a < b - slack) or (mode == "le" and a > b + slack):
            return Outcome.mismatch_value, f"index {i}: {a!r} is not {mode} {b!r}"
        if other is not None:
            reach = other["abs"] + other["rel"] * abs(b) + slack
            if (mode == "ge" and a > b + reach) or (mode == "le" and a < b - reach):
                return Outcome.mismatch_value, (f"index {i}: {a!r} is past the other side of the bound "
                                                f"({b!r} {'+' if mode == 'ge' else '-'} {reach:g})")
    return Outcome.match, ""


def better(ours, ref, most):
    """Whether one quality is above the reference's, a mean over the seeds of a heuristic search, and not above
    the highest there is (`most`: a proven optimum of the network). A search that finds more than another is
    not wrong for it. Without a proven optimum, and below the reference, the entry's window stays."""
    if not most or len(ours) != 1 or len(ref) != 1 or len(most) != 1:
        return False
    x, y, top = ours[0], ref[0], most[0]
    return all(map(math.isfinite, (x, y, top))) and y < x <= top + 1e-9


def partial_outcome(ours, ref, tol):
    """A published table may cover only some entries (NA, no value = not published; NaN in a
    format-1 table): compare the entries it gives (the others are held by the row's pin, needs_pin)."""
    if len(ours) == len(ref):
        keep = [i for i, b in enumerate(ref) if b == b]
        ours, ref = [ours[i] for i in keep], [ref[i] for i in keep]
        if tol.get("more"):
            tol = dict(tol, more=[tol["more"][i] for i in keep])
    return judgemod.compare(ours, ref, [], dict(judgemod.DEFAULT_TOL, **tol))


def raw_outcome(special, ours, ref, tol, other=None, spread=None):
    """The comparison of the two vectors by the row's rule, before any declaration. `spread`: the lines of draws behind
    the row's bound (spread.lines_for: the tool's own search on this network, and a program written from the statement);
    the candidate is held to what they reach, not to the one draw committed."""
    if special == "partial":
        return partial_outcome(ours, ref, tol)
    if special in ("ge", "le"):
        out = ordered_outcome(special, ours, ref, tol, other)
        if (spread and out[0] == Outcome.mismatch_value and len(ref) == 1 and spreadmod.holds(spread[0], ref[0])
                and ordered_outcome(special, ours, ref, tol)[0] == Outcome.mismatch_value):
            # worse than the committed draw: held to what the draws reach instead (the open side lies behind the reference)
            most = spreadmod.loosest(special, spread)
            again = ordered_outcome(special, ours, [max(ref[0], most) if special == "le" else min(ref[0], most)], tol)
            who = "the tool's own search" + (" and of a program written from the statement" if len(spread) > 1 else "")
            return again if again[0] == Outcome.match else (
                out[0], f"{again[1]}, the bound of {spread[0]['draws']} draws of {who} (runner/spread.py)")
        return out
    return judgemod.compare(ours, ref, [], dict(judgemod.DEFAULT_TOL, **tol))


def sized_outcome(meta, ours, tol):
    """A sized row against a summary golden (runner.sized.summary_agree): length, counts, sum,
    extremes, order statistics, top values and a seeded sample within the row's tolerance; the
    sha256 of the canonical text where the comparison is exact (zero tolerance, partition, sets).
    One-sided rows compare the sample on their side and, like every one-sided row, need finite
    values; where the sample is not the whole vector there is nothing to pass (UNREAD). NA, no value, is another answer
    than NaN, as on a plain row: where an older summary cannot tell them the row is not judged (sized.na_apart)."""
    if meta.get("special") in ("ge", "le") and not sizedmod.whole(meta["summary"]):
        return Outcome.undecided, UNREAD
    mode = meta.get("special") or meta.get("mode", "values")
    if meta.get("special") in ("ge", "le") and not all(math.isfinite(v) for v in ours):
        i = next(k for k, v in enumerate(ours) if not math.isfinite(v))
        return Outcome.mismatch_value, f"index {i}: {ours[i]!r} (a one-sided row needs finite values)"
    ok, detail, shape = sizedmod.summary_agree(sizedmod.unflatten(ours, meta.get("mode", "values")),
                                               meta["summary"], tol["rel"], tol["abs"], mode, meta.get("exact", False),
                                               meta.get("non_numbers"))
    if ok:
        return Outcome.match, ""               # what the summary can miss: by_summary
    if ok is None:
        return Outcome.undecided, detail       # NA beside a summary that does not tell it from NaN (sized.na_apart)
    return (Outcome.mismatch_shape if shape else Outcome.mismatch_value), detail


def row_raw(meta, ours, ref, tol):
    """The comparison of a row's two vectors by its rule (a summary golden: sized_outcome)."""
    if meta.get("summary") is not None:
        out = sized_outcome(meta, ours, tol)
        s = meta["summary"]
        lo, hi = (s.get("min"), s.get("max")) if s.get("kind") != "tuple" else (None, None)
    else:
        out = raw_outcome(meta["special"], ours, ref, tol, meta.get("other_side"), meta.get("spread"))
        if meta.get("drawn") and meta["special"] is None and len(ours) == len(ref) == len(meta["drawn"]):
            # the row's tolerance is that of an exact value; what two right draws leave is said value by value
            why = drawnmod.unlike(ours, ref, meta["drawn"])
            out = (Outcome.mismatch_value, why) if why else (Outcome.match, "")
        if out[0] == Outcome.mismatch_value and meta["special"] is None and better(ours, ref, meta.get("most")):
            out = Outcome.match, ""
        if out[0] == Outcome.match and meta["special"] in ("ge", "le") and meta.get("graph") is not None:
            # inside a bound that leaves room: the value must still be one that some division into groups has
            said = words.one_sided(meta.get("entry"), meta.get("oracle"), meta["graph"], ours)
            if said:
                out = Outcome.mismatch_value, f"within the bound, and no answer of the method: {said}"
        fin = [v for v in ref if math.isfinite(v)]
        lo, hi = (min(fin), max(fin)) if fin else (None, None)
    if out[0] == Outcome.match and meta["special"] is None and meta.get("mode", "values") in ("values", "sorted"):
        # a match of a vector with no variation against a reference with variation is no match
        noise = max(reference_noise(meta.get("sampled_reference"), ref), 2.0 * (meta.get("promised") or 0.0))
        why = judgemod.flat_against_varied(ours, lo, hi, noise, tol)
        if not why and meta.get("total") and meta.get("summary") is None:
            why = other_total(ours, ref)
        if not why and (meta.get("estimate") or {}).get("kind") == "share" and meta.get("summary") is None:
            why = estmod.unlike(ours, ref, meta["estimate"])
        if why:
            return Outcome.mismatch_value, why
    room = meta.get("exact_room")
    if (out[0] in (Outcome.mismatch_value, Outcome.mismatch_permuted) and room and meta["special"] is None
            and raw_outcome(None, ours, ref, room)[0] == Outcome.match):
        return out[0], (f"{out[1]} (this side is exact, and the value is within the room left for an estimate from draws: a "
                        "tool that draws says so in entries.toml [estimates])")
    return out


def exact_side(rec, oracle, os_, g):
    """Whether an oracle's value of an entry of runner/catalog/sampling.toml is exact on the network: it
    declares its `precision`, or the source enumerates networks of that size."""
    if rec is None or "/" in oracle:
        return False
    return bool((os_ or {}).get("precision")) or (
        max(rec["exact_nodes"].get(oracle, -1), rec["exact_dyads"].get(oracle, -1)) >= 0
        and estmod.draws_behind(dict(rec, references={oracle: 1}), oracle, g["n"], g["directed"]) == 0)


# A side's own tolerance above the entry's from which a match says less than the entry asks
COARSE_FROM = 1e-6


def left_by_cancelling(spec, g, count):
    """{"more": the room beside the tolerance of each number} of an entry that is a difference of two large numbers, else {}."""
    if spec.get("conditioned") not in cancels.KINDS:
        return {}

    def edges():
        with open(g["path"], newline="") as f:
            return [(int(r["from"]), int(r["to"]), float(r.get("weight") or 1)) for r in csv.DictReader(f)]
    more = cancels.room(spec, g["n"], edges, bool(g["directed"]), count)
    return {"more": more} if more else {}


def weights_of(path: str) -> list[float]:
    """The weights of the network in an edges.csv, none where it has none."""
    with open(path, newline="") as f:
        return [float(r["weight"]) for r in csv.DictReader(f) if "weight" in r]


def coarse_side(decimals, otol, tol, est, special):
    """Why a match with a side is no agreement at the entry's own tolerance, or "": the tool rounds its
    answer, or stops its iteration early, and the manifest gives that side a wider tolerance of its own."""
    if est is not None or special is not None:
        return ""
    wide = {k: float(otol.get(k, 0)) for k in ("abs", "rel") if float(otol.get(k, 0)) >= COARSE_FROM
            and float(otol.get(k, 0)) > float(tol.get(k, 0))}
    if decimals is None and not wide:
        return ""
    how = f"the reference is rounded to {decimals} decimals" if decimals is not None else "the reference is coarser than the entry"
    return how + (" (" + ", ".join(f"{k} {v:g} where the entry asks for {float(tol.get(k, 0)):g}" for k, v in wide.items()) + ")"
                  if wide else "")


SAMPLING_CATALOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "catalog", "sampling.toml")


def load_sampling(path=SAMPLING_CATALOG):
    """{(entry, source): {"draws", "reference", "z"}} of runner/catalog/sampling.toml: the candidate's
    draws and the draws behind the source (0: exact) of every row whose statistic is a share."""
    with open(path, "rb") as f:
        t = tomllib.load(f)
    out = {}
    for block in t["share"]:
        for e in block["entries"]:
            if (e, None) in out:
                raise ValueError(f"{path}: {e} is listed twice")
            draws = int(block["draws"] / block.get("factor", 1))         # independent draws of the same variance
            out[(e, None)] = {"draws": draws, "reference": 0, "z": float(t["z"])}
            for src, n in block["references"].items():
                out[(e, src)] = {"draws": draws, "reference": int(n), "z": float(t["z"])}
    return out


def load_promised(path=SAMPLING_CATALOG):
    """{(entry, source): the largest error the source's method states} of the estimates that are no shares."""
    with open(path, "rb") as f:
        return {(e, b["source"]): float(b["error"]) for b in tomllib.load(f).get("promised", []) for e in b["entries"]}


def load_totals(path=SAMPLING_CATALOG):
    """The entries whose shares have one sum, the same for every estimate and for the exact value."""
    with open(path, "rb") as f:
        return {e for block in tomllib.load(f)["total"] for e in block["entries"]}


TOTAL_WITHIN = 1e-9


def other_total(ours, ref):
    """Why the shares of an entry of load_totals are no estimate, or "": their sum is not the reference's."""
    a, b = math.fsum(ours), math.fsum(ref)
    if a == b or abs(a - b) <= TOTAL_WITHIN * max(1.0, abs(b)) < math.inf:
        return ""
    return (f"the {len(ours)} shares sum to {a!r} and the reference's to {b!r}: each value is within the sampling "
            "tolerance, and every estimate from draws has the sum exactly")


def sampling_of(catalog, entry, source):
    """The catalog's record of one row (a source it does not name is exact), or None."""
    return catalog.get((entry, source), catalog.get((entry, None)))


def derived_tolerance(rec):
    """z worst-case standard errors of the difference of two shares, rounded up to three decimals."""
    var = 1.0 / rec["draws"] + (1.0 / rec["reference"] if rec["reference"] else 0.0)
    return math.ceil(rec["z"] * 0.5 * math.sqrt(var) * 1000 - 1e-9) / 1000


def reference_noise(rec, ref):
    """The spread that the sampling error of a reference estimated from rec["reference"] draws can
    produce where the truth is flat: 2 z sqrt(v / N), v the largest p (1 - p) + 1/N over its values
    (0.0 for an exact reference or a row the catalog does not hold)."""
    if not rec or not rec["reference"] or not ref:
        return 0.0
    n = rec["reference"]
    v = max((min(max(p, 0.0), 1.0) * (1.0 - min(max(p, 0.0), 1.0)) for p in ref if math.isfinite(p)), default=0.25)
    return 2.0 * rec["z"] * math.sqrt((v + 1.0 / n) / n)


def is_vacuous(special, ours, ref):
    """Nothing is compared: both vectors empty, or a partial table that publishes no entry."""
    if not ours and not ref:
        return True
    return special == "partial" and len(ours) == len(ref) and all(b != b for b in ref)


# ------------------------------------------------------------ pinned cells
#
# A cell whose candidate value is not checked against a reference (declared undefined, waived, or a
# partial table that publishes no entry) would accept any candidate value. Its value is pinned instead:
# the candidate's expect/pins.tsv holds, per row, the relation of the candidate's vector to the
# reference and a digest of the vector, written by `python3 -m runner verify --pin`. A row whose
# digest or relation differs from its pin fails as drift; a cell waived for itself (per-cell
# waiver) that now matches fails as a stale waiver. A declared-undefined cell that differs from
# an existing golden is explained by the reference side: the manifest's `undefined_reason` says why
# that tool's value is not the answer there, once for every candidate. expect/reasons.toml is for a
# reason of the candidate's own (it is asked for only where the manifest gives none).

DRIFT = "drift"                # the candidate's value (or its relation to the reference) left its pin
STALE_WAIVER = "stale_waiver"  # a cell waived for itself now matches its reference
UNPINNED = "unpinned"          # a cell that needs a pin has none
UNEXPLAINED = "unexplained"    # declared undefined, differs from its golden, no reason on either side
STALE_REASON = "stale_reason"  # a reason for a declared-undefined cell that no longer differs


def exact_digest(vals):
    """sha256 (64 hex digits) of the canonical encoding of a vector: its length, then each value's
    exact bits as float.hex, NaN, NA (no value), inf and -inf spelt out and -0.0 written as 0 (the
    judge holds -0.0 equal to 0 and every NaN equal to NaN, NA to NA), separated by spaces. A long pin is this digest."""
    parts = [str(len(vals))]
    for v in vals:
        if v != v:
            parts.append("NA" if cells.is_na(v) else "nan")
        elif math.isinf(v):
            parts.append("inf" if v > 0 else "-inf")
        elif v == 0:
            parts.append("0")
        else:
            parts.append(float.hex(float(v)))
    return hashlib.sha256(" ".join(parts).encode()).hexdigest()


def value_digest(vals, tol):
    """16 hex digits of sha256 over the exact bits of the vector (float.hex; NaN, inf and -inf
    spelt out, -0.0 written as 0): a label for a pinned vector in messages. Drift of a short pin is
    not decided by a digest (same_as_pin compares the pinned vector itself at the row's tolerance)."""
    parts = [str(len(vals))]
    for v in vals:
        if v != v:
            parts.append("NA" if cells.is_na(v) else "nan")
        elif math.isinf(v):
            parts.append("inf" if v > 0 else "-inf")
        elif v == 0:
            parts.append("0")
        else:
            parts.append(float.hex(float(v)))
    return hashlib.sha256(" ".join(parts).encode()).hexdigest()[:16]


def same_as_pin(ours, pinned, tol):
    """(True, "") when the candidate's vector equals the pinned one at the row's own tolerance (the
    judge's _eq: the resolution a value-checked row is judged at, so a change the judge would call a
    difference is drift, and a last-bit difference within the tolerance is not), else (False, where)."""
    if len(ours) != len(pinned):
        return False, f"length {len(ours)}, pinned {len(pinned)}"
    for i, (a, p) in enumerate(zip(ours, pinned)):
        if not judgemod._eq(a, p, tol):
            return False, f"index {i}: {a!r}, pinned {p!r}"
    return True, ""


def needs_pin(meta, ours, ref):
    """A row whose value is not (wholly) checked against a reference: declared undefined, waived,
    or a partial table with an unpublished entry (its published entries are compared, the rest is
    held by the pin)."""
    if meta["decl"] in ("undefined", "differs", "pending"):
        return True
    return meta["special"] == "partial" and bool(ours) and len(ours) == len(ref) and any(b != b for b in ref)


def relation(meta, ours, ref, raw):
    """How the candidate's vector stands to the reference: noref (declared undefined, no golden), nan
    (declared undefined, the candidate answers NaN), vacuous, agrees or differs."""
    if meta["decl"] == "undefined" and not meta["has_golden"]:
        return "noref"
    if meta["decl"] == "undefined" and ours and all(v != v for v in ours):
        return "nan"
    if raw == Outcome.match:
        return "vacuous" if is_vacuous(meta["special"], ours, ref) else "agrees"
    return "differs"


PIN_HEADER = "# id\trelation\tvalues|sha256\tvector or length:digest"

# A pin holds the vector itself up to PIN_MAX_VALUES values and PIN_MAX_BYTES bytes of text (the
# values line of pins.tsv), and above either the sha256 of its exact encoding and its length. The
# values held are a reviewable record, and a tolerance comparison lets a last-bit difference
# through; a vector of thousands of values (an enumeration of cliques, k-plexes or cycles, megabytes
# written out) is reviewed by its source, not by its numbers, and the file stays small: drift is
# then any change at all, stricter than the row's tolerance. 4096 values are about 80 KB written
# at full precision, so the byte cap usually decides first for floats and the count for small
# integers.
PIN_MAX_VALUES = 4096
PIN_MAX_BYTES = 64 * 1024


def _pin_values_text(vals):
    return " ".join("NA" if cells.is_na(float(v)) else repr(float(v)) for v in vals)


def pin_is_long(vals):
    """A vector pinned by digest (pin_digest) rather than by its values."""
    return len(vals) > PIN_MAX_VALUES or len(_pin_values_text(vals)) > PIN_MAX_BYTES


def pin_digest(pin):
    """(length, exact_digest) a pin holds the row to, or None for a pin compared by its values."""
    if pin.get("digest") is not None:
        return pin["length"], pin["digest"]
    if pin.get("values") is not None and pin_is_long(pin["values"]):
        return len(pin["values"]), exact_digest(pin["values"])
    return None


def _pin_in_scope(rid, catalog, loaded_tiers, pinned_tiers):
    """Whether a run can tell a pin is needed: its fixture is one the run loaded (catalog: the corpus
    and the sized directories given), or every sized tier the candidate pins was loaded, so a fixture
    in no catalog is in no tier. A run given no --sized asset of a pinned tier cannot judge the
    pins of that tier's rows."""
    return rid.split("/", 1)[0] in catalog or set(pinned_tiers) <= set(loaded_tiers)


def stale_pins(pins, needing, catalog, loaded_tiers, pinned_tiers):
    """(stale, unchecked) of a whole-plan run, each sorted: the pins no row of the run needs among
    those the run can judge (_pin_in_scope), and the pins the run cannot judge."""
    stale, unchecked = [], []
    for k in sorted(set(pins) - set(needing)):
        (stale if _pin_in_scope(k, catalog, loaded_tiers, pinned_tiers) else unchecked).append(k)
    return stale, unchecked


def kept_pins(pins, planned, held, whole, catalog, loaded_tiers, pinned_tiers):
    """The pins --pin keeps besides those the run writes: a held pin (its row is blocked), and a pin
    of a row the run did not plan, unless the run is the whole plan and can judge that pin."""
    return {k: v for k, v in pins.items() if k in held or (k not in planned and not (
        whole and _pin_in_scope(k, catalog, loaded_tiers, pinned_tiers)))}


def load_pins(path):
    """{row id: {relation, values}} from expect/pins.tsv; a long pin loads as {relation, values None,
    length, digest}. A line in an older form (a short digest and no values) loads with values None
    and no digest, and fails as unpinned until it is re-pinned."""
    out = {}
    try:
        with candmod.reading(path), open(path) as f:
            for line in f:
                if line.startswith("#") or not line.strip():
                    continue
                parts = line.rstrip("\n").split("\t")
                if len(parts) == 4 and parts[2] == "values":
                    rid, rel, _tag, text = parts
                    out[rid] = {"relation": rel, "values": [cells.NA if x == "NA" else float(x) for x in text.split()]}
                elif len(parts) == 4 and parts[2] == "sha256":
                    rid, rel, _tag, text = parts
                    n, digest = text.split(":", 1)
                    out[rid] = {"relation": rel, "values": None, "length": int(n), "digest": digest}
                else:
                    out[parts[0]] = {"relation": parts[1] if len(parts) > 1 else "", "values": None}
    except FileNotFoundError:
        pass
    return out


def write_pins(path, pins):
    lines = ["# The candidate's value of every verify row that is not value-checked (declared undefined,",
             "# waived, or a partial table with an unpublished entry): its relation to the reference",
             "# (noref, nan, vacuous, agrees, differs) and the vector itself (repr of each value), held",
             "# at the row's tolerance; a vector of more than 4096 values or 64 KiB written out is held",
             "# by its length and the sha256 of its exact encoding instead (sha256 LENGTH:DIGEST), and any",
             "# change to it is drift. Generated by `python3 -m runner verify --pin`; do not edit. A row",
             "# whose value or relation changes fails as drift until it is looked at and re-pinned.",
             PIN_HEADER]
    for rid, p in sorted(pins.items()):
        long = pin_digest(p)
        if long is not None:
            lines.append(f"{rid}\t{p['relation']}\tsha256\t{long[0]}:{long[1]}")
        else:
            lines.append(f"{rid}\t{p['relation']}\tvalues\t{_pin_values_text(p['values'])}")
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        f.write("\n".join(lines) + "\n")
    os.replace(tmp, path)


def load_reasons(path):
    """{(fixture, measure, oracle): reason} for declared-undefined cells that differ from their golden."""
    try:
        with candmod.reading(path), open(path, "rb") as f:
            return {(fx, r["measure"], r["oracle"]): r["reason"] for r in tomllib.load(f).get("reason", []) for fx in r["fixtures"]}
    except FileNotFoundError:
        return {}


VALUE_CLASSES = ("match",)                 # equality within tolerance at every index
# a match of a sized row whose reference is kept as a summary that does not hold every index (runner/sized.py `held`): every
# statistic, every sampled value and every weighted sum agree, and an error of one value as large as the row says can pass
BY_SUMMARY = "match_summary"
ONE_SIDED = "one_sided"                    # a ge/le row within its bound: a bound, not a value
OWN_LIMIT = "size-limited by the candidate:"      # how the detail of such a row begins where the candidate's own [sized] leaves it out
SIZE_LIMITED = "size_limited"              # a sized row not run: the reference or the candidate is size-limited
# a match on an entry whose every reference output is one constant (refs.constant_references): a
# candidate that returns the constant without computing anything matches it, so it is no value check
MATCH_CONSTANT = "match_constant"
# a match of the checks the runner computed from the candidate's returned object (runner/objects.py,
# the entry's `object` declaration): the candidate's object was checked, not its claim. It is a
# valid answer with the property the entry states; where that does not show the method the entry is named after, the
# entry says so (`object.proves`), and so does the row
OBJECT_CHECKED = "object_checked"
# such a match that proves nothing of the answer: the object has the property every answer has, and so has one that
# takes no work (runner/standing.py says which, and why the optimum is not established)
VALID_ONLY = "valid_only"
# the runner's own check stopped before it could tell (objects.NotDecided, or a limit of runner/guarded.py)
UNDECIDED = "undecided"
# the runner's own check broke on the answer (guarded.FAILED): the run fails, and says nothing against the candidate
CHECK_FAILED = "check_failed"
# a match of a value that is not unique (the entry's `uniqueness`, runner/not_unique.py): the
# candidate's vector lies in the leading singular subspace with the convention's sign and scale (HITS),
# or its partition is one the free nodes allow (leading eigenvector), a check of the value itself, never a comparison with one tool's choice
SUBSPACE_CHECKED = "subspace_checked"
# a ge/le row within its bound whose open side the manifest's `other_side` bounds by a theorem
# (runner/catalog/bounds_proven.tsv: an approximation ratio, an exact optimum): a proven interval
BOUNDED = "bounded"
# a match on a row that cannot tell an answer from a constant: the reference's values vary, and all of
# them lie within the row's tolerance of one number (judge.cannot_tell). The mean of the reference
# with any jitter, and the reference reversed, match such a row as well as the reference does
CANNOT_TELL = "cannot_tell"
# a match on a waived row where no answer at all could have failed: its tag waives any difference, and the
# block states no form, or none that a wrong answer breaks here (cannot_fail). A value that differs there is
# documented or not judged, so the one that agrees was not put to a test either
CANNOT_FAIL = "cannot_fail"
# a match on a row where an estimate from random draws stands on one side or on both (runner/estimates.py): it is
# as near as the draws allow, and a wrong value as near as that passes too
WITHIN_SAMPLING = "within_sampling"
# a match with a side that is coarser than the entry asks (coarse_side): a value the tool rounded, or an iterate
COARSE = "coarse"
# a row the candidate's own expect/documented.toml waives: with a `reading` the value fits (tested on
# every run), without one the row is held by its pin on its author's word alone
OWN_TESTED = "own_tested"
OWN_UNLISTED = "own_unlisted"              # the reading holds, and the manifest knows no such convention of the measure
OWN_UNTESTED = "own_untested"
# a row whose cell has one source, or several of which no two agree (refs.one_source): nothing establishes an answer
# there, so the candidate's value is neither agreed nor wrong. The class says whether it is that source's or another
ONE_SOURCE, ONE_SOURCE_DIFFERS = "one_source", "one_source_differs"
NOT_VALUE_CHECKED = ("one_sided", "partial", "vacuous", "undefined", "documented", "waived_match", SIZE_LIMITED,
                     MATCH_CONSTANT, VALID_ONLY, UNDECIDED, CANNOT_TELL, CANNOT_FAIL, WITHIN_SAMPLING, COARSE, OWN_TESTED, OWN_UNLISTED, OWN_UNTESTED, declinedmod.DECLINED,
                     ONE_SOURCE, ONE_SOURCE_DIFFERS)


def bound_class(meta, ref=None):
    """one_sided, or bounded where the manifest proves the row's other side. The proven sides are
    factors of a non-negative quantity (a length, a weight, a count of errors): a reference below
    zero is a marker of "no such object" or lies outside the theorem, the factor says nothing about
    it, and the row is one_sided there (not judged on its open side)."""
    if not (meta.get("other_side") and meta.get("other_proven")):
        return ONE_SIDED
    if ref is not None and any(isinstance(v, (int, float)) and v < 0 for v in ref):
        return ONE_SIDED
    return BOUNDED


def own_fit(meta, ours, ref, tol):
    """own_fit_to the row's reference, or where that is a tool's value under its documented difference, to the established
    value of the cell (meta["known_values"], settle_rows): a reading says what the candidate's value is of the measure's."""
    got = own_fit_to(meta, ours, ref, tol)
    for oracle, vec, its_tol in meta.get("known_values") or () if not got[0] and meta["special"] is None and meta.get("summary") is None else ():
        fits, why, cls = own_fit_to(meta, ours, vec, its_tol)
        if fits:
            return fits, f"against the established value ({oracle}), from which this source departs" + (f"; {why}" if why else ""), cls
    return got


def own_fit_to(meta, ours, ref, tol):
    """(fits, why, class) of a row the candidate waives, by its own reading. Only a form that holds the
    value (declared.holding) tests it: a constant or a direction does not, and the row is then its
    author's word. OWN_UNLISTED: the value fits, and only by a form the manifest does not know for the
    measure (listed_reading)."""
    reading = meta.get("own_reading")
    kept = readmod.published(ref, ours) if reading and meta["special"] == "partial" else None
    if kept:
        # a partial table tests the reading at the entries it holds
        named = {k: v and (readmod.published(ref, v) or (None,))[0] for k, v in (meta.get("named") or {}).items()}
        return own_fit_to(dict(meta, special=None, named=named), *kept, tol)
    if not reading or meta.get("summary") is None and judgemod._same(ours, ref, dict(judgemod.DEFAULT_TOL, **tol)):
        return None, "a constant within the tolerance" if reading else "it names no reading", None
    forms = declmod.holding(reading, "tool", ref, meta.get("range"))
    if meta.get("summary") is not None:
        # a summary holds no vector to scale: the answer over the factor is held to it, never more widely
        forms = [f for f in forms if "scale" in f]
        def held(fs):
            ks = [float(f["scale"]) for f in fs]
            return any(sized_outcome(meta, [v / k for v in ours], dict(tol, abs=tol["abs"] / max(1.0, abs(k))))[0]
                       == Outcome.match for k in ks) or (None if len(reading) > len(fs) else False), "against the summary"
    elif meta["special"] is not None:
        return None, "a reading is not tested on a one-sided or partial row", None
    else:
        def held(fs):
            return declmod.holds_for_row(fs, ours, ref, tol, meta.get("named"), meta.get("mode", "values"),
                                         meta.get("graph"), meta.get("params"), meta.get("range"))
    known = meta.get("own_listed")
    for fs, cls in ((forms if known is None else [f for f in forms if f in known], OWN_TESTED), (forms, OWN_UNLISTED)):
        fits, why = held(fs) if fs else (None, "")
        if fits:
            return True, why, cls
    if meta.get("summary") is None:
        fits, why = held(reading)
    return (False, why, None) if fits is False else (None, why if fits is None and why else
                                                     "its reading takes in answers without testing them", None)


IN_WINDOW = "differs by no more than declared"       # that of one of which no more is known: the distance is wide (runner/words.py WIDE)
AS_DECLARED = "differs as declared"                # the detail of a documented row that was tested
BY_DIRECTION = "within the declared direction"     # a one-sided form alone: every value on its side passes
HAS_PROPERTY = "has the declared property"         # a necessary condition of a right answer, no more
NOT_READ = "untested, value held by its pin"       # no form read the candidate's value
IN_WORDS = "documented in words alone"


NONE_AS_DEFINITION = "no value given, and the definition gives none on this network: not held to the form of the tool's own answer there"


def words_fit(meta, v):
    """What the rule of a block that states its difference in words (runner/words.py) says of an answer: "", what
    is wrong with it, or None: no rule, or not decided."""
    key = (meta.get("entry"), meta.get("oracle"))
    if key not in words.OWN or meta.get("graph") is None or meta.get("expect") or meta.get("mode") == "distribution":
        return None
    rows = emitmod.unflatten(v) if list(v[:1]) == [-math.inf] else list(v)
    return words.told(*key, meta["graph"], rows, {"differs_on": [meta.get("fixture")] if meta.get("waiver") == "cell" else []},
                         meta.get("fixture"))


def by_words(meta, ours, ref):
    """documented_fit of a block that states no form, on a row whose cell has no established value. The rule is of the tool's own
    answer, and a candidate can be right by the definition instead: it is refused where the rule refuses it, and the
    second computation of the definition (runner/again.py) does not find it right or stop before it can tell."""
    why = words_fit(meta, ours)
    if why is None:
        return None, f"{IN_WORDS}, and no rule judges this answer; value held by its pin"
    if not why:
        return None, f"{AS_DECLARED}: an answer that the words of the block allow"
    again_ = proven.AGAIN.get(meta["entry"])
    if again_ is not None:
        said = again_(meta["graph"], ours)
        if not said:
            return None, f"{IN_WORDS}, value held by its pin: not what the words of the block say ({why}), and " + (
                "right by the definition" if said == "" else "the definition is not decided here")
    return False, f"fits neither the reference nor the words of its declared difference: {why}"


def documented_fit(meta, ours, ref, tol):
    """(False, why) or (None, what the detail says of the test) of a row on which the reference is a
    tool's value under its documented difference and the candidate's is another. The candidate is right
    where it carries the established value: that of a side of the same cell that documents no difference
    (meta["established"], settle_rows), or where there is none, a value in the declared relation to the
    tool's. A form that reads the tool's output alone (a constant, a marker, another output) says nothing
    of the candidate, and the row is untested."""
    expect, named = meta.get("expect"), meta.get("named")
    say = declmod.text(expect)
    known = meta.get("established")
    if known is not None and not known[0]:
        return False, (f"fits neither the reference nor its declared difference ({say or 'documented in words'}): "
                       f"it is not the established value ({known[1]})")
    plain = (meta["special"] is None and meta.get("summary") is None
             and not judgemod._same(ours, ref, dict(judgemod.DEFAULT_TOL, **tol)))
    mode, rng = meta.get("mode", "values"), meta.get("range")
    test = lambda forms: declmod.holds_for_row(forms, ref, ours, tol, named, mode, meta.get("graph"), meta.get("params"), rng)
    fits, why = test(expect) if expect and plain else (None, "the block states no form" if not expect else "a bound, a "
                                                       "partial table, a summary or a constant within the tolerance")
    if known is not None and not expect and plain:
        said = words_fit(meta, ref)                 # the tool's answer: the candidate's is the established one
        if said is not None:
            fits, why = said == "", said and f"the tool's own value is not what its words say ({said})"
    if known is not None:
        return (None, f"{AS_DECLARED}: the candidate has the established value ({known[1]})" + (f"; {why}" if why else "")
                if fits else f"{NOT_READ}: the established value ({known[1]}), and the tool's difference is not shown: {why}")
    if not expect:
        return by_words(meta, ours, ref) if plain else (None, "")
    check = declmod.property_of(expect)
    if check and plain and meta.get("graph") is not None:
        ok, why = declmod.has_property(check, meta["graph"], meta.get("params"), ours)
        if ok is False:
            return False, f"fits neither the reference nor its declared difference ({say}): {why}"
        return None, f"{HAS_PROPERTY if ok else NOT_READ}: {why}"
    if fits is False and any(k not in ("same_as", "property") for f in expect for k in f):
        return False, f"fits neither the reference nor its declared difference ({say}): {why}"
    if fits:
        tests = declmod.holding(expect, "value", ref, rng)
        if mode in declmod.GROUPS:
            tests += [f for f in expect if set(f) & set(declmod.ONE_SIDED)]
        if tests and test(tests)[0]:
            asked = words.width(tests, ref) > words.WIDE and mode in ("values", "sorted")
            verdict, said = words.within(meta.get("entry"), meta.get("oracle"), meta.get("graph"), list(ours), tests) if asked else ("", "")
            if verdict:
                return False, f"lies {words.WINDOW} ({say}) and is no answer of the method: {said}"
            return None, f"{AS_DECLARED if verdict == '' else IN_WINDOW}: {said or why}"
        tests += declmod.bounding(expect, ref, rng)
        if tests and test(tests)[0]:
            return None, f"{BY_DIRECTION}: {why}"
    return None, f"{NOT_READ}: {why if not fits else 'the form reads the tool alone'} ({say})"


def wrong_answers(ref):
    """Vectors of the reference's length that are wrong for nearly every measure: all zero, all NaN, a different
    number at every index, and the reference scaled and moved up and down."""
    n = len(ref)
    base = [v if math.isfinite(v) else 1.0 for v in ref]
    return ([0.0] * n, [math.nan] * n, [i + 0.375 for i in range(n)], [7.25 + 1.5 * v for v in base],
            [-7.25 - 1.5 * v for v in base])


def cannot_fail(meta, ref, tol):
    """Whether a waived row accepts every wrong answer (wrong_answers): none of those that differ from the
    reference breaks what the block states (documented_fit). Asked of the rule itself, so a block that gains
    or loses a form moves its rows without a list to keep. Where another side holds the cell's established value,
    a wrong answer fails for that; a bound is no value, and an answer on its open side passes it."""
    if meta.get("established") is not None and not meta.get("only_bounds"):
        return False
    meta = dict(meta, established=None)
    for w in wrong_answers(ref):
        if row_raw(meta, w, ref, tol)[0] != Outcome.match and documented_fit(meta, w, ref, tol)[0] is False:
            return False
    return True


def settle(meta, ours, ref, tol, pin, reason):
    """(outcome, detail, class) of one row from the candidate's and the reference's vectors. A row
    that needs a pin (needs_pin) is held to `pin` ({relation, values} or None); `reason` is the
    expect/reasons.toml text of a declared-undefined row, or None (the manifest's own reason,
    meta["decl_reason"], explains such a row for every candidate). A row with no declaration fails
    on its own comparison first (the published entries of a partial table included); only then is
    the rest of it held to its pin."""
    special, decl = meta["special"], meta["decl"]
    if decl == "subspace":
        return subspace_outcome(meta, ours)
    raw, detail = row_raw(meta, ours, ref, tol)
    if decl is None and raw in (Outcome.mismatch_value, Outcome.mismatch_shape) and meta.get("subspace"):
        return beside(meta, ours, ref, tol, raw, detail)
    if decl is None and raw != Outcome.match:
        return raw, detail, str(raw)
    if needs_pin(meta, ours, ref):
        rel = relation(meta, ours, ref, raw)
        now = f"now {rel} {value_digest(ours, tol)}"
        if pin is None:
            return UNPINNED, f"no pin for this row (python3 -m runner verify --pin); {now}", UNPINNED
        long = pin_digest(pin)
        if long is None and pin.get("values") is None:
            return UNPINNED, f"the pin holds no vector (an older pin form): re-pin; {now}", UNPINNED
        if long is not None:
            # a long pin: the exact encoding, any change is drift
            have = (len(ours), exact_digest(ours))
            same = have == long
            where = (f"length {have[0]}, pinned {long[0]}" if have[0] != long[0]
                     else f"sha256 {have[1][:16]}, pinned {long[1][:16]} (exact)")
            label = long[1][:16]
        else:
            same, where = same_as_pin(ours, pin["values"], tol)
            label = value_digest(pin["values"], tol)
        if not same:
            return DRIFT, (f"the candidate's value changed without a re-pin ({where}): pinned {pin['relation']} "
                           f"{label}, {now}"
                           + (f"; against the reference: {raw} {detail}" if detail else "")), DRIFT
        if pin["relation"] != rel:
            if decl in ("differs", "pending") and pin["relation"] == "differs" and rel in ("agrees", "vacuous"):
                return STALE_WAIVER, ("the waived cell now matches its reference (pinned differs): drop the waiver "
                                      "or re-pin"), STALE_WAIVER
            return DRIFT, f"the relation to the reference changed: pinned {pin['relation']}, now {rel}", DRIFT
        if decl == "undefined":
            why = meta.get("decl_reason") or ""
            if rel == "differs" and not reason and not why:
                return UNEXPLAINED, ("declared undefined and differs from the golden "
                                     f"({raw} {detail}); the manifest gives no undefined_reason and "
                                     "expect/reasons.toml none"), UNEXPLAINED
            if rel != "differs" and reason:
                return STALE_REASON, f"expect/reasons.toml gives a reason, but the row is {rel}", STALE_REASON
            said = "; ".join(x for x in (why and f"manifest: {why}", reason and f"candidate: {reason}") if x)
            return Outcome.undefined, f"declared undefined ({rel})" + (f": {said}" if said else ""), "undefined"
        if decl in ("differs", "pending"):
            if rel in ("agrees", "vacuous"):
                if meta["waiver"] == "file":
                    return STALE_WAIVER, ("declared in expect/documented.toml, but the candidate matches the "
                                          "reference: drop the entry"), STALE_WAIVER
                if meta["waiver"] == "cell":
                    # a differs_on / pending_on cell of the pinned net-oracles manifest that matched when
                    # it was pinned: reported for the manifest's owner, held by its pin meanwhile
                    return Outcome.match, "the manifest documents that the tool departs here, and the candidate repeats its value (pinned)", "waived_match"
                if rel == "vacuous" or special in ("ge", "le", "partial"):
                    return Outcome.match, "", "vacuous" if rel == "vacuous" else (
                        "partial" if special == "partial" else bound_class(meta, ref))
                if cannot_fail(meta, ref, tol):
                    return Outcome.match, ("matches where the manifest waives any difference: no answer within the "
                                           "cell's bounds could have failed this row"), CANNOT_FAIL
                return Outcome.match, "", "match"
            if meta["waiver"] == "file":
                # the candidate's own declaration: tested where it names a reading, and otherwise
                # its author's word, which is counted apart and never among the rows that passed
                fits, why, cls = own_fit(meta, ours, ref, tol)
                reading = declmod.text(meta.get("own_reading"))
                if fits is False:
                    return Outcome.mismatch_value, (f"fits neither the reference nor the reading its author declared "
                                                    f"({reading}): {why}"), str(Outcome.mismatch_value)
                if fits:
                    return Outcome.documented, (f"{raw} ({detail}); differs by the candidate's own declaration, "
                                                f"tested ({reading}): {why}"), cls
                return Outcome.documented, (f"{raw} ({detail}); unverified, by its author's word ({why}); "
                                            "value held by its pin"), OWN_UNTESTED
            fits, why = documented_fit(meta, ours, ref, tol)
            if fits is False and meta.get("definition_none") and ours and all(v != v for v in ours):
                # the tool's answer here is its documented departure, and the definition gives none: an answer of no
                # value is the definition's, and is not held to the form of the tool's
                return Outcome.documented, f"{raw} ({detail}); {NONE_AS_DEFINITION}", "documented"
            if fits is False:
                return Outcome.mismatch_value, why, str(Outcome.mismatch_value)
            if why:
                return Outcome.documented, f"{raw} ({detail}); {why}", "documented"
            return Outcome.documented, f"{raw} ({detail}); value held by its pin", "documented"
        if rel == "vacuous":
            return Outcome.match, "no published entry; value held by its pin", "vacuous"
        return Outcome.match, "published entries match; the unpublished ones are held by the pin", "partial"
    if decl == "undefined" and reason:
        return STALE_REASON, "expect/reasons.toml gives a reason for a row with no pin", STALE_REASON
    if raw == Outcome.match:
        if is_vacuous(special, ours, ref):
            return Outcome.match, "nothing to compare", "vacuous"
        if special in ("ge", "le"):
            return Outcome.match, ("" if bound_class(meta, ref) == BOUNDED else
                                   "within its bound; not judged " + ("above" if special == "ge" else "below")
                                   + " it (the other side is no proven bound: the value is no worse than this source's, and that "
                                   "one so good is possible is not shown; not counted as agreed)"), bound_class(meta, ref)
        why = no_information(meta, ref, tol)
        if why:
            return Outcome.match, why, CANNOT_TELL
        return Outcome.match, "", "match"
    return raw, detail, str(raw)


def no_information(meta, ref, tol):
    """Why a plain row (values or sorted, no declaration) cannot tell an answer from a constant, or
    "": judge.cannot_tell on the reference's finite range (a summary golden: its min and max)."""
    if meta["special"] is not None or meta.get("mode", "values") not in ("values", "sorted"):
        return ""
    if meta.get("summary") is not None:
        s = meta["summary"]
        if s.get("kind") == "tuple":
            return ""
        lo, hi, n = s.get("min"), s.get("max"), int(s.get("n") or 0)
    else:
        fin = [v for v in ref if math.isfinite(v)]
        if not fin:
            return ""
        lo, hi, n = min(fin), max(fin), len(fin)
    return judgemod.cannot_tell(lo, hi, dict(judgemod.DEFAULT_TOL, **tol), n)


# the kinds of runner/not_unique.py whose entries say in words that there is no answer where several fit
# (harness/statements: "no value ... where several vectors that are not multiples of each other fit", "several such pairs and no answer")
NONE_SAID = (espace.KIND, numod.PAIR)
ONE_NUMBER = ("centralization_eigenvector",)      # one number of the vector, which its entry does not say to be without a value there
NONE_GIVEN = "no value given, which is what the entry says where several fit"


def subspace_outcome(meta, ours):
    """(outcome, detail, class) of a row whose value is not unique (decl "subspace": the entry's
    `uniqueness`, runner/not_unique.py): the candidate's value must be one of the valid answers. A HITS
    vector must lie in the leading singular subspace, nonnegative and with the entry's scale, within the
    row's tolerance; a leading-eigenvector partition must be one the free nodes allow. No golden is
    compared and no pin is needed: the check is a check of the value itself. NaN at every index (a
    refusal) is no answer where the entry says that any of the vectors will do (hits). Where it says that
    there is no answer when several fit (NONE_SAID: the eigenvector of a repeated largest eigenvalue, hubs
    with authorities), no value is what is written, and its definition gives none there either: `None`
    alone, or no number at any index, is right too."""
    s, p = meta["subspace"], meta["params"]
    spec = {"uniqueness": s["uniqueness"], "params": p}
    sp = numod.find(spec, s["dir"])
    if (s["uniqueness"] in NONE_SAID and p.get("fn") not in ONE_NUMBER and ours and all(v != v for v in ours)
            and len(ours) in (1, numod.length(spec, sp))):
        return Outcome.match, "not uniquely defined: " + NONE_GIVEN, SUBSPACE_CHECKED
    if len(ours) != numod.length(spec, sp):
        return (Outcome.mismatch_shape, f"length {len(ours)}, the graph has {sp.n} nodes",
                str(Outcome.mismatch_shape))
    ok, why = numod.check(spec, sp, ours, s["rel"], s["abs"])
    if ok:
        return Outcome.match, "not uniquely defined: " + numod.PASSED[s["uniqueness"]], SUBSPACE_CHECKED
    return Outcome.mismatch_value, why + f" (not uniquely defined: {sp.summary()})", str(Outcome.mismatch_value)


def beside(meta, ours, ref, tol, raw, detail):
    """(outcome, detail, class) of a value that differs from a reference which is one of several valid answers
    (runner/not_unique.py BESIDE): right when it is another of them, undecided where they cannot be followed."""
    s = meta["subspace"]
    sp = numod.find({"uniqueness": s["uniqueness"], "params": meta["params"]}, s["dir"])
    if s["uniqueness"] == espace.PAIRS:
        return raw_or_vector(meta, ours, ref, tol, sp, raw, detail)
    if raw != Outcome.mismatch_value:
        return raw, detail, str(raw)
    if s["uniqueness"] == eqmod.KIND and sp is not None:
        ok, why = sp.settle(ours)
        if ok is None:
            return Outcome.undecided, f"not the reference's, and {why}", UNDECIDED
        return (Outcome.match, "not uniquely defined: " + numod.PASSED[eqmod.KIND], SUBSPACE_CHECKED) if ok else (
            raw, f"{detail}; {why}", str(raw))
    return raw, detail, str(raw)


def raw_or_vector(meta, ours, ref, tol, sp, raw, detail):
    """beside, where the reference writes NA for the vector of a repeated eigenvalue (runner/eigen_space.py `written`):
    the candidate's vectors that lie in the space of theirs count as that NA, and the rest is compared as ever."""
    if sp is None:
        return raw, detail, str(raw)
    s = meta["subspace"]
    got, proved, why = espace.written(sp, ours, s["rel"], s["abs"])
    now, left = row_raw(meta, got, ref, tol) if got != ours else (raw, detail)
    if now != Outcome.match:
        return now, "; ".join(x for x in (left, why) if x), str(now)
    if not proved:
        return Outcome.undecided, ("a vector where the reference has none: its eigenvalue is computed as repeated, and "
                                   "whether it is could not be proved here"), UNDECIDED
    return Outcome.match, "not uniquely defined: " + numod.PASSED[s["uniqueness"]], SUBSPACE_CHECKED


def value_class(meta, cls, ref=()):
    """The class of a settled row: a match is object_checked when the runner computed the checks
    from the candidate's object, match_constant when the entry's reference is one constant on every
    fixture (no value check), and match otherwise: also on a row of such an entry whose reference
    is a marker alone (-1, nan or NA), which the constant does not match."""
    if cls != "match":
        return cls
    if meta.get("object"):
        return OBJECT_CHECKED
    if meta.get("estimate"):
        return WITHIN_SAMPLING
    if meta.get("coarse"):
        return COARSE
    return MATCH_CONSTANT if meta.get("constant") and not (ref and refs.marker_row(ref)) else cls


def estimate_says(est, ref=None, tol=None, drawn=None):
    """What a match beside an estimate says, with the error of one value that can pass."""
    whose = estmod.said(est) or "a mean over random runs on each side"
    if drawn and ref and len(drawn) == len(ref):
        off = drawnmod.reach(ref, drawn)
        whose = f"the mean of {drawn[0]['per']} draws on each side, each value with the room of its own draws"
    else:
        off = estmod.reach(ref, est, tol) if ref and tol is not None else None
    return (f"within the sampling error of an estimate ({whose}): no value is held"
            + (f", and one that is off by {off:.2g} can pass" if off is not None else "")
            + ("" if est["exact_side"] else "; no side of the measure is exact here"))


def graph_of(b, gid):
    """The graph of a fixture, read once, from the reference tree and never from the candidate's copy."""
    if gid not in b.object_graphs:
        spec = b.spec["graphs"][gid]
        b.object_graphs[gid] = objmod.Graph.from_csv(b.sources.get(gid, spec["path"]), spec["n"], spec["directed"],
                                                     spec["weighted"])
    return b.object_graphs[gid]


def below_the_method(m, quality, table=None) -> str:
    """Why a search's object that has every property asked is still no answer of the method: its quality is below what the
    method reaches, by the draws of the tools and of a program written from the statement (runner/spread.py: the
    loosest of their bounds). "" where it is not, or where nothing was drawn for the entry on the network: one group of
    all nodes has the properties of a Louvain partition wherever its modularity is that of every node alone."""
    if quality is None:
        return ""
    table = load_spread() if table is None else table
    recs = [r for (e, _o, n), r in sorted(table.items()) if (e, n) == (m["entry"], m["fixture"])]
    if not recs:
        return ""
    least = spreadmod.loosest("ge", recs)
    if quality >= least - 1e-9 * (1.0 + abs(least)):
        return ""
    return (f"the object has the properties asked and is worse than what the method reaches: its quality {quality!r} is below "
            f"{least!r}, the bound of {recs[0]['draws']} draws of each of {len(recs)} programs (runner/spread.py)")


def with_network(b, m):
    """The network, for a row that holds a search's result from one side and has a rule of what such a result can be at all
    (runner/words.py one_sided)."""
    if m["special"] in ("ge", "le") and (m["entry"], m["oracle"]) in words.WITHIN:
        m["graph"] = graph_of(b, m["fixture"])


def object_checks(b, meta, ours):
    """What the runner finds of the candidate's object (runner/objects.py judged_and_told), in a process of its own with
    a limit on time and memory (runner/guarded.py): {"values": the checks as a flat vector in the entry's
    mode, "only": why they prove nothing, or "", "told": what the check says of this answer, or ""}, {"refused": why the object cannot be read},
    {"undecided": why the runner cannot tell} or {"broken": how the check itself failed}. Kept per answer: the entry's rows ask it once."""
    gid = meta["fixture"]
    key = (gid, meta["entry"], exact_digest(ours))
    if key in b.object_answers:
        return b.object_answers[key]
    name = meta["object"].get("check")
    how, got = guarded.call(objmod.judged_and_told, meta["object"], graph_of(b, gid), meta.get("params"), ours,
                            known=(objmod.NotDecided, objmod.TooLarge, objmod.ObjectError))
    if how == guarded.OK:
        out = {"values": refs.mode_values(got[0], meta["mode"]), "only": got[1], "told": got[2]}
        if meta["object"].get("check") in standingmod.QUALITY and all(x != 0.0 for x in out["values"]):
            out["quality"] = standingmod.quality(meta["object"], graph_of(b, gid), meta.get("params"), objmod.lines_of(ours))
    elif how == "NotDecided":
        out = {"undecided": f"the runner's check cannot decide this answer ({name}): {got}"}
    elif how == guarded.STOPPED:
        out = {"undecided": f"the runner's check was stopped at its limit on this answer ({name}): {got}"}
    elif how == "TooLarge":
        out = {"refused": f"refused: {got} ({name})"}
    elif how == "ObjectError":
        out = {"refused": f"the candidate's object cannot be read ({name}): {got}"}
    else:
        out = {"broken": f"the runner's own check failed ({name}), an error of the runner and not of the answer: {got}"}
    b.object_answers[key] = out
    return out


# A check of a sample too small to tell a wrong law that is near the right one, and the entry whose sample tells it:
# (check, weighted) -> entry (harness/manifest/trees_random.yaml says which laws pass the one and fail the other).
MORE_DRAWS = {("spanning_trees_valid", False): "rst_edge_freq", ("spanning_trees_valid", True): "rst_edge_freq_weighted"}


def with_more_draws(b, meta, told):
    """`told` of a passed sample with the name of the entry that asks more draws of the same law, and whether this run asks it."""
    params = meta.get("params") or {}
    more = MORE_DRAWS.get((meta["object"].get("check"), bool(params.get("weighted"))))
    if not told or more is None:
        return told
    draws = next(((x.get("params") or {}).get("draws") for _a, k, x in b.manifest if k == more), None)
    here = any(m.get("entry") == more for m in b.meta.values())
    return f"{told}; {more} ({draws:,} draws{'' if here else ', not asked here'}) refuses laws that pass here" if draws else told


def judge_all(plan, records, blobs, cfg, b, pins=None, reasons=None):
    """judge.judge for the statuses (blocked, missing, garbage), then every row with two vectors
    is settled here by its own rule (settle)."""
    v = judgemod.judge(plan, records, blobs, cfg)
    settle_rows(v.rows, plan, records, blobs, b, pins, reasons)
    return v


def first_look(meta, ours, ref, tol, reason):
    """A row without a pin, outside a gate run: settled as if its pin held the candidate's own value, so
    whatever can be tested without one still is. A value that fits neither the reference nor the
    declared difference fails, one that matches or fits a stated form says so, and a row on its
    author's word stays that. What is left has nothing to be held to: it is `not_judged` (class
    `unpinned`), neither a failure nor a row that agreed. The gate fails such a row as `unpinned`."""
    raw, _ = row_raw(meta, ours, ref, tol)
    out, detail, cls = settle(meta, ours, ref, tol, {"relation": relation(meta, ours, ref, raw), "values": list(ours)},
                              reason)
    if cls == "partial":
        detail = "published entries match; the unpublished ones have no pin"
    held = (schema.classify(out) != "pass" or (out == Outcome.match and cls != "vacuous") or meta.get("waiver") == "file"
            or (cls == "documented" and (any(
                x in detail for x in (AS_DECLARED, IN_WINDOW, BY_DIRECTION, HAS_PROPERTY)) or meta.get("established"))))
    if held:
        return out, detail, cls
    why = meta["unpinned_why"] = _row_group(cls, dict(meta, unpinned_why=None), detail)[1].replace("pinned", UNPINNED)
    said = f" ({meta['decl_reason']})" if meta["decl"] == "undefined" and meta.get("decl_reason") else ""
    return Outcome.not_judged, (f"no value to hold this row to: {readmod.WHY_LOOSE.get(why, why)}{said}; and no pin "
                                "(python3 -m runner verify --pin)"), UNPINNED


def settle_rows(rows, plan, records, blobs, b, pins=None, reasons=None, overlay=None):
    """Settle every row with two vectors; a row that needs a pin also gets info["pin_now"], its
    current {relation, values} (what --pin writes). `overlay`: pins by pin id that take precedence
    (the synthetic canaries')."""
    pins, reasons = pins or {}, reasons or {}
    jmap = {j.id: j for j in plan.judgements}
    hits_sides, sides = {}, {}
    for r in rows:
        m = b.meta.get(r.id) or {}
        if m.get("value_side") and m.get("has_golden") and r.id in jmap:
            sides.setdefault((m["fixture"], m["entry"]), []).append((m, jmap[r.id]))
    for r in rows:
        m = b.meta.get(r.id)
        r.info["class"] = str(r.outcome)
        if m and m.get("declined") and r.outcome != Outcome.missing:
            subj = records[jmap[r.id].subject]
            declinedmod.settle(r, m["declined"], subj["status"], r.detail)
            continue
        if not m or r.outcome.startswith("blocked:") or r.outcome == Outcome.missing:
            continue
        j = jmap[r.id]
        ours = judgemod._values(records[j.subject], blobs)
        ref = j.ref["value"] if "value" in j.ref else judgemod._values(records[j.ref["cell"]], blobs)
        if ours is None or ref is None:
            # never keep the first pass's outcome for a row whose vectors cannot be read
            r.outcome = schema.blocked(Status.garbage)
            r.detail = "value blob missing or corrupt" + (" (reference)" if ref is None else "")
            r.info["class"] = str(r.outcome)
            continue
        tol = _tol(j.tol)
        only = told = ""
        if m.get("object") and objmod.to_check(m["object"], ours, m["decl"] == "undefined"):
            found = object_checks(b, m, ours)
            if "refused" in found:
                r.outcome, r.detail = Outcome.mismatch_shape, found["refused"]
                r.info["class"] = str(r.outcome)
                continue
            if "broken" in found:
                r.outcome, r.detail, r.info["class"] = Outcome.check_failed, found["broken"], CHECK_FAILED
                continue
            if "undecided" in found:
                # what the manifest says of the cell is read first: a value declared undefined is not
                # waiting for a decision
                if m["decl"] == "undefined":
                    r.outcome, r.info["class"] = Outcome.undefined, "undefined"
                    r.detail = "declared undefined" + (f": manifest: {m['decl_reason']}" if m.get("decl_reason") else "")
                else:
                    r.outcome, r.detail, r.info["class"] = Outcome.undecided, found["undecided"], UNDECIDED
                continue
            worse = below_the_method(m, found.get("quality"))
            if worse:
                r.outcome, r.detail, r.info["class"] = Outcome.mismatch_value, worse, str(Outcome.mismatch_value)
                continue
            ours, only, told = found["values"], found["only"], found.get("told", "")
            if m["decl"] == "undefined" and m["object"]["check"] in objmod.ALWAYS_AN_ANSWER and 0.0 in ours:
                r.outcome = Outcome.mismatch_value
                r.detail = "no reference here, and the runner's check finds the answer wrong whatever it would be"
                r.info["class"] = str(r.outcome)
                continue
            if m["decl"] == "undefined" and m["object"]["check"] in objmod.READS_NO_NETWORK and ours and all(v == v for v in ours):   # and no 0, above
                r.outcome, r.info["class"] = Outcome.undefined, "undefined"
                r.detail = "the reference stands on another network, and the entry's cases use none: the runner's check finds this answer right"
                continue
        if m.get("waiver"):
            m["established"] = None if m["waiver"] == "file" or m.get("one_source") else established(
                sides.get((m["fixture"], m["entry"]), ()), ours, records, blobs)
            m["only_bounds"] = all(s["special"] in ("ge", "le") for s, _j in sides.get((m["fixture"], m["entry"]), ()))
            if declmod.reads_network(m.get("own_reading") or m.get("expect")) or not m.get("own_reading") and not m.get("expect") \
                    and m["waiver"] != "file" and (m["entry"], m["oracle"]) in words.OWN:
                m["graph"] = graph_of(b, m["fixture"])
        with_network(b, m)
        if m.get("waiver") == "file" or m.get("wide_held"):
            m["known_values"] = () if m.get("value_side") or m.get("object") else known_values(
                sides.get((m["fixture"], m["entry"]), ()), records, blobs)
        key = (m["fixture"], m["entry"], m["oracle"])
        pin = (overlay or {}).get(m["pin_id"], pins.get(m["pin_id"]))
        try:
            looks = getattr(b, "first_look", False) and not r.id.startswith("canary-")
            out, detail, cls = settle(m, ours, ref, tol, pin, reasons.get(key))
            if out == UNPINNED and looks:
                out, detail, cls = first_look(m, ours, ref, tol, reasons.get(key))
            if m.get("wide_held") and out in (Outcome.mismatch_value, Outcome.mismatch_shape) and not (
                    by_one_source(m) or m.get("object") or m.get("estimate") or r.id.startswith("canary-")):
                if settle_wide(m, ours, ref, tol):
                    out, detail, cls = settle(m, ours, ref, tol, pin, reasons.get(key))
                    if out == UNPINNED and looks:
                        out, detail, cls = first_look(m, ours, ref, tol, reasons.get(key))
                else:
                    detail += "; the reading its author declared for the measure does not hold here either"
        except declmod.CheckFailed as e:                     # of a declared property: the runner's error
            r.outcome, r.detail, r.info["class"] = Outcome.check_failed, str(e), CHECK_FAILED
            continue
        except Exception as e:                               # a rule that breaks on one answer ends that row, not the run
            r.outcome, r.info["class"] = Outcome.check_failed, CHECK_FAILED
            r.detail = f"the runner's own rule broke on this answer, an error of the runner: {type(e).__name__}: {e}"
            continue
        r.outcome, r.detail, r.info["class"] = out, detail, value_class(m, cls, ref)
        if only and r.info["class"] == OBJECT_CHECKED:
            r.outcome, r.detail, r.info["class"] = Outcome.valid_only, "valid only: " + only, VALID_ONLY
        elif r.info["class"] == OBJECT_CHECKED:
            r.detail = "; ".join(x for x in (m["object"].get("proves") and "shows " + m["object"]["proves"], with_more_draws(b, m, told)) if x)
        elif told and r.klass != "pass":
            r.detail = f"{told} ({r.detail})"
        elif r.info["class"] == WITHIN_SAMPLING:
            r.detail = estimate_says(m["estimate"], ref, _tol(j.tol), m.get("drawn"))
        elif r.info["class"] == COARSE:
            r.detail = m["coarse"]
        elif r.info["class"] == OWN_TESTED:
            r.detail += own_note(b, m)
        by_summary(r, m, ours, tol, b)
        if r.outcome == Outcome.mismatch_shape and m["decl"] != "subspace" and not m.get("object") and m.get("summary") is None:
            r.detail = readmod.told_shape(ours, ref, b.spec["graphs"][m["fixture"]]["n"])
        if m.get("one_source") and not r.id.startswith("canary-"):
            not_established(r, m)
        if needs_pin(m, ours, ref):
            raw, _ = row_raw(m, ours, ref, tol)
            r.info["pin_now"] = {"relation": relation(m, ours, ref, raw), "values": list(ours)}
        if m.get("decl") == "subspace" and r.info["class"] == SUBSPACE_CHECKED and m["subspace"]["uniqueness"] == "hits":
            p = m["params"]
            side = (m["fixture"], m["oracle"], tuple(sorted((k, str(x)) for k, x in p.items() if k != "which")))
            hits_sides.setdefault(side, {})[p["which"]] = (r, m, ours)
    for sides in hits_sides.values():
        if set(sides) == {"hubs", "authorities"}:
            hits_pair(sides["hubs"], sides["authorities"])


def known_values(sides, records, blobs):
    """[(oracle, flat vector, tolerance)] of the sides of a cell that document no difference: the definition's alone where it is there."""
    out = []
    for m, j in sorted(sides, key=lambda x: x[0]["oracle"] != "definition"):
        ref = j.ref["value"] if "value" in j.ref else judgemod._values(records[j.ref["cell"]], blobs)
        if ref is not None and m.get("summary") is None and not (out and out[0][0] == "definition"):
            out.append((m["oracle"], ref, _tol(j.tol)))
    return out


def settle_wide(m, ours, ref, tol):
    """Whether a form that the candidate declares for the whole measure holds this value, which is not the reference. The row is
    from then on one the candidate waives, as if expect/documented.toml named it: tested, pinned and counted the same."""
    for held in m["wide_held"]:
        now = dict(m, **held, decl="differs", waiver="file")
        if own_fit(now, ours, ref, tol)[0]:
            m.update(held, decl="differs", waiver="file", wide=True)
            return True
    return False


def by_summary(r, m, ours, tol, b):
    """A row that agrees with a summary: BY_SUMMARY, with what it can miss in its detail and in info["reach"], unless the
    summary holds every index (runner/sized.py `held`). A row that is counted as less than a match anyway is told the same."""
    if m.get("summary") is None or m.get("object") or m.get("special") or r.info["class"] not in ("match", COARSE):
        return
    key = (exact_digest(ours), m["fixture"], m["entry"], m["oracle"], tol["rel"], tol["abs"])
    if key not in b.reaches:
        b.reaches[key] = sizedmod.held(sizedmod.unflatten(ours, m.get("mode", "values")), m["summary"], tol["rel"], tol["abs"],
                                       m.get("exact", False))
    every, found = b.reaches[key]
    if every:
        return
    r.info["reach"] = found
    r.detail = "; ".join(x for x in (r.detail, sizedmod.reach_text(found)) if x)
    if r.info["class"] == "match":
        r.info["class"] = BY_SUMMARY


def own_note(b, m):
    """What the manifest says of the tools that a tested reading of the candidate names, on this network: why they
    differ, or how they stop (readings.tool_note)."""
    if not hasattr(b, "blocks_of"):
        b.blocks_of = {k: s.get("oracles") or {} for _a, k, s in b.manifest}
    out = []
    for name in declmod.same_as(m.get("own_reading")):
        if name in b.blocks_of.get(m["entry"], {}):
            said = readmod.tool_note(b.blocks_of[m["entry"]][name], b.meta.get(f"{m['fixture']}/{m['entry']}/{name}"), m["fixture"])
            out += [f"; the manifest of {name}: {said}"] if said else []
    return "".join(out)


def by_one_source(m) -> bool:
    """Whether the row compares with the value of its cell's one source, and so is not judged."""
    return bool(m.get("one_source")) and not (m.get("special") in ("ge", "le") or m.get("object") or m.get("decl") == "subspace")


def not_established(r, m):
    """A row of a cell with one source (ONE_SOURCE): what compares the candidate's value with that source's is not
    judged. What holds without it stays: a bound, a check of the candidate's own object or of a value that is not
    unique, a pin, and an answer that is none (blocked, garbage). The source's values in another order are as little wrong as other values:
    where its answer hangs on the numbers of the nodes, that is what the same method gives with the nodes numbered otherwise."""
    if not by_one_source(m):
        return
    cls, src = r.info["class"], m["one_source"].replace(";", ", ")
    if cls in ("match", BY_SUMMARY):
        r.info["class"], r.detail = ONE_SOURCE, f"equals the only source ({src}), which establishes no answer"
    elif r.outcome in (Outcome.mismatch_value, Outcome.mismatch_shape, Outcome.mismatch_permuted):
        r.outcome, r.info["class"] = Outcome.not_judged, ONE_SOURCE_DIFFERS
        r.detail = f"differs from {m['oracle']} ({r.detail}), and no two sources agree on a value here ({src})"


def established(sides, ours, records, blobs):
    """(whether `ours` is it, whose it is) of the established value of a cell, or None where no side of
    it gives one without a documented difference. `sides`: [(meta, judgement)] of those that do; the
    definition's stands alone, else any of them, each compared by its own row's rule and tolerance."""
    known = []
    for m, j in sorted(sides, key=lambda x: x[0]["oracle"] != "definition"):
        ref = j.ref["value"] if "value" in j.ref else judgemod._values(records[j.ref["cell"]], blobs)
        if ref is None or known and known[0][1] == "definition":
            continue
        known.append((row_raw(m, ours, ref, _tol(j.tol))[0] == Outcome.match, m["oracle"]))
    return next((k for k in known if k[0]), (False, ", ".join(o for _ok, o in known))) if known else None


def hits_pair(hubs, authorities):
    """Hub and authority rows of one graph and one reference whose values are not unique, each passed
    by the subspace check: the two vectors must also be one answer (runner/hits_spectrum.py
    pair_check). Where they are not, both rows are a mismatch: neither vector is wrong alone."""
    (rh, mh, h), (ra, ma, a) = hubs, authorities
    s = mh["subspace"]
    sp = numod.find({"uniqueness": s["uniqueness"], "params": mh["params"]}, s["dir"])
    ok, why = hsmod.pair_check(sp, h, a, max(s["rel"], ma["subspace"]["rel"]),
                                       max(s["abs"], ma["subspace"]["abs"]))
    if not ok:
        for r in (rh, ra):
            r.outcome, r.detail = Outcome.mismatch_value, why + " (hubs and authorities judged as a pair)"
            r.info["class"] = str(Outcome.mismatch_value)


# ------------------------------------------------------------------- the run

def _preview(vals, n=6):
    if vals is None:
        return None
    s = ", ".join(f"{x:.9g}" for x in vals[:n])
    return "[" + s + (f", ... ({len(vals)})" if len(vals) > n else "") + "]"


def _write_jsonl(path, items):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        for it in items:
            f.write(json.dumps(it, sort_keys=True) + "\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def run_verify(cfg, cand, refs_dir, out_dir, fixtures=None, entries=None, canaries=True, emit=print,
               gate=False, pin_mode=False, build_id=None, mutate=False, sized=None, relabel_seed=None,
               held_by=None):
    """Plan, run and judge. Returns (verdict, rows, summary dict). The verdict's `required` counts
    the planned rows (size_limited sized rows included); the canaries are rows of the verdict but
    are counted apart (summary). `sized`: the sized directories (build_sized). The candidate loads
    opaque copies of the inputs (stage_inputs); with canaries it is also asked again on renamed
    inputs (run_relabel; `relabel_seed` repeats a run's permutations, and nothing of the networks run_fresh makes)."""
    from runner import fresh
    t_start = time.time()
    bad = refs.check_dir(refs_dir)
    if bad:
        raise RuntimeError("references: " + "; ".join(bad[:5]))
    pin = refs.label(refs_dir)
    os.makedirs(out_dir, exist_ok=True)
    ex = SessionExecutor(cfg, None, out_dir=out_dir, emit=lambda s: print(s, file=sys.stderr, flush=True))
    stage = tempfile.mkdtemp(prefix="runner-in-")
    try:
        # the vectors held on disk (out_dir/held) are removed however the run ends
        run = {"id": ex.run_id, "commit": ex.commit, "started": runmod._now_iso(), "cache": "miss", "origin_run": None}
        b = build(cand, refs_dir, pin, dict(ex.host, calib=None), run, fixtures, entries, build_id=build_id,
                  mutate=mutate, sized=sized)
        b.first_look = not gate and not mutate
        b.declined = declinedmod.load(cand.expect_path(declinedmod.FILE))
        declined_bad = declinedmod.problems(b.declined, set(cand.verify_entries))
        declinedmod.mark(b)
        b.sources = stage_inputs(b.spec["graphs"], stage)
        ex.sized_graphs = set(b.sized_graphs)
        plan = make_plan(b, planmod.host_context(cfg))
        emit(f"[verify] references {pin}; {len(b.spec['graphs'])} graphs, {len(plan.cells)} candidate cells, "
             f"{plan.required} judgements, {b.counts['refs']} reference records "
             f"({b.counts['unavailable_refs']} unavailable)")
        # the references are judged from the values parsed before any candidate process started, held
        # by the executor (keep_blob: in memory, or a long vector in its own file checked against the
        # sha256 of its bytes, run.HOLD_VALUES); the JSON copies written to out_dir are for reading,
        # never read back
        for rk, rec in b.refs.items():
            if rec["value"] is not None:
                if ex.keep_blob(b.flats[rk]) != rec["value"]["digest"]:
                    raise RuntimeError(f"reference record {rk[:12]}: its digest is not its values'")
        # the candidate's own files are read before anything of it runs: one that cannot be read costs its author no run
        pins_path, budget = cand.expect_path("pins.tsv"), candmod.load_budget(cand)
        pins, reasons = load_pins(pins_path), load_reasons(cand.expect_path("reasons.toml"))
        records = ex.run_cells(plan.cells)
        for rk, rec in b.refs.items():
            records[rk] = rec
            if rec["value"] is not None:
                ex._blob(b.flats[rk], rec["value"]["digest"])
        blobs = ex.blob_getter()
        verdict = judge_all(plan, records, blobs, cfg, b, pins, reasons)
        planned = {r["id"] for r in b.spec["rows"]}
        pinned_tiers = set(((cand.pin or {}).get("sized") or {}))
        unchecked_pins = []
        if pin_mode:
            # the rows of this run replace their pins; pins of rows outside the run stay unless the run
            # is the whole plan, where a pin with no row needing it is dropped
            now = {r.id: r.info["pin_now"] for r in verdict.rows if "pin_now" in r.info}
            held = {r.id for r in verdict.rows if r.outcome.startswith("blocked:") and r.id in pins}
            keep = kept_pins(pins, planned, held, fixtures is None and entries is None, b.catalog, b.sized_tiers,
                             pinned_tiers)
            pins = dict(keep, **now)
            os.makedirs(cand.expect, exist_ok=True)
            write_pins(pins_path, pins)
            emit(f"[verify] wrote {len(pins)} pins to {pins_path} ({len(now)} from this run)")
            verdict = judge_all(plan, records, blobs, cfg, b, pins, reasons)
        run_rows = verdict
        verdict = with_size_limited(verdict, b)
        n_main = len(verdict.rows)
        rows = list(verdict.rows)
        not_planted, holes = [], []
        if canaries:
            planned_rows = {j.id: j for j in plan.judgements}
            canary_rows, not_planted = run_canaries(cfg, ex, plan, records, blobs, run_rows, b, gate, pins, reasons,
                                                    build_id)
            rows += canary_rows
            holes = unproved(not_planted, run_rows, planned_rows, records, blobs, b)
        relabel_items, relabel_info, relabel_problems, fresh_info = [], None, [], None
        if canaries and not mutate:
            relabel_items, relabel_info, relabel_problems = run_relabel(
                cfg, ex, plan, records, blobs, run_rows, b, stage, relabel_seed or secrets.token_hex(8), gate,
                build_id)
            _write_jsonl(os.path.join(out_dir, "relabel.jsonl"), relabel_items)
            emit(f"[verify] renamed inputs (seed {relabel_info['seed']}): {relabel_info['rows']} rows asked again on "
                 f"{len(relabel_info['fixtures'])} fixtures, {relabel_info['moved']} of them rows whose first answer "
                 f"the renaming makes wrong; {len(relabel_info['failed'])} failed")
            fresh_items, fresh_info, fresh_problems = run_fresh(cfg, ex, records, blobs, run_rows, b, stage, refs_dir,
                                                                build_id)
            _write_jsonl(os.path.join(out_dir, "fresh.jsonl"), fresh_items)
            shutil.rmtree(os.path.join(out_dir, "fresh"), ignore_errors=True)       # of a run before into the same directory
            for name, net in fresh_info["networks"].items():
                os.makedirs(os.path.join(out_dir, "fresh"), exist_ok=True)
                fresh.write_edges(os.path.join(out_dir, "fresh", name + ".csv"), net)
            relabel_problems = relabel_problems + fresh_problems
        final = judgemod.Verdict(rows, verdict.required, verdict.judged)
        items = _row_items(final, plan, records, blobs, b)
        _write_jsonl(os.path.join(out_dir, "rows.jsonl"), items)
        ex._write_records(list(records.values()))
        problems = holes + list(b.declared_problems) + relabel_problems
        problems += ["entries.toml: " + k + " is not in the manifest" for k in b.counts["entries_not_in_manifest"]]
        problems += stale_declarations(b.declared, items, planned, fixtures is None and entries is None)
        problems += [f"expect/{declinedmod.FILE}: {x}" for x in declined_bad]
        problems += ["expect/reasons.toml: " + x for x in declared_problems(reasons, b.manifest, b.catalog)]
        for fx, key, oracle in sorted(reasons):
            rid = f"{fx}/{key}/{oracle}"
            if rid in planned and b.meta[rid]["decl"] != "undefined":
                problems.append(f"expect/reasons.toml: {rid} is not declared undefined")
        if fixtures is None and entries is None and not mutate:
            needing = {r.id for r in verdict.rows if "pin_now" in r.info or r.outcome.startswith("blocked:")}
            stale, unchecked_pins = stale_pins(pins, needing, b.catalog, b.sized_tiers, pinned_tiers)
            problems += [f"expect/pins.tsv: {k} pins a row that needs no pin (python3 -m runner verify --pin)"
                         for k in stale]
            if unchecked_pins:
                missing = sorted(pinned_tiers - b.sized_tiers)
                emit(f"[verify] {len(unchecked_pins)} pins of fixtures outside this run (sized tier "
                     f"{', '.join(missing)} not given) are not checked for staleness")
        if gate:
            try:
                with candmod.reading(cand.expect_path("rows.toml")), open(cand.expect_path("rows.toml")) as f:
                    expected = parse_shape(f.read())
            except FileNotFoundError:
                expected = {}
                problems.append("plan: the candidate has no expect/rows.toml (python3 -m runner verify --write-expect)")
            problems += ["plan: " + x for x in shape_problems(expected, plan_shape(b.spec["rows"] + b.size_limited))]
        whole = fixtures is None and entries is None and not mutate
        if whole:
            problems += [] if declined_bad else [f"expect/{declinedmod.FILE}: {x}" for x in declinedmod.unused(b)]
            counts = waiver_counts(final, b, reasons)
            problems += candmod.budget_problems(budget, "verify", counts, required=gate)
        if mutate:
            # the floor: a mutation run judges values, so every row's candidate cell must have answered
            blocked_n = sum(1 for r in final.rows if not r.canary and (r.outcome.startswith("blocked:")
                                                                       or r.outcome in (Outcome.missing, Outcome.check_failed)))
            if blocked_n or not final.rows:
                problems.append(f"mutation: {blocked_n} of {len(final.rows)} rows were not judged on a value "
                                "(blocked, missing, or the runner's own check broke); a mutation run must judge every row")
        summary = summarize(final, n_main, t_start, b, pin, {"not_planted": not_planted, "problems": problems})
        summary["not_started"] = candmod.not_started(r for r in final.rows if not r.canary and r.info.get("class") != SIZE_LIMITED)
        summary["judged_by_seeds"] = list(b.by_seeds)
        summary["unplanned"] = dict(sorted(b.unplanned.items()))
        summary["not_asked"] = {"cells": len(b.not_asked), "rows": b.unplanned.get(NOT_ASKED, 0)}
        summary["platform"] = {"os": portable.OS, "limitations": portable.limitations()}
        summary["mapped"] = mapped_share(b, refs_dir)
        summary["held_to"] = held_to(cand, getattr(cand, "anchored", None), held_by)
        summary["relabel"], summary["fresh"] = relabel_info, fresh_info
        summary["sized"] = {"sources": list(b.sized_labels), "rows": b.counts["sized_rows"] + len(b.size_limited),
                            "size_limited": len(b.size_limited), "refused": list(b.sized_refused),
                            "own_limit": sum(x["detail"].startswith(OWN_LIMIT) for x in b.size_limited),
                            "refused_in_assets": list(b.sized_stale), "pins_unchecked": len(unchecked_pins),
                            "sized_jobs": getattr(ex, "sized_jobs_chosen", None)}
        if mutate:
            surv = survivors(items, valid_changed(verdict, plan, records, blobs, b))
            _write_jsonl(os.path.join(out_dir, "survivors.jsonl"), surv)
            summary["survivors"] = survivor_counts(surv)
            summary["mutated"] = {"rows": sum(1 for it in items if not it["canary"] and it["class"] != SIZE_LIMITED),
                                  "sized_rows": sum(1 for it in items if not it["canary"] and b.meta.get(it["id"], {})
                                                    .get("sized") and it["class"] != SIZE_LIMITED),
                                  "size_limited_not_run": len(b.size_limited),
                                  "declined": summary["classes"].get(declinedmod.DECLINED, 0)}
            summary["mutated"]["rows"] -= summary["mutated"]["declined"]
        b.states = cell_states(final, b)
        summary["screen"] = [] if mutate else readmod.report(items, b, refs_dir, out_dir)
        if not mutate:
            conclude(summary)
        write_summary(out_dir, summary)
        return final, items, summary
    finally:
        ex.drop_held()
        shutil.rmtree(stage, ignore_errors=True)


def write_summary(out_dir, summary):
    with open(os.path.join(out_dir, "summary.json"), "w") as f:
        json.dump(summary, f, indent=1, sort_keys=True)


def with_size_limited(verdict, b):
    """The verdict with a row per size_limited sized row (planned, not run): judged as size_limited,
    a class that is not value-checked, capped by expect/budget.toml [verify] size_limited."""
    rows = list(verdict.rows)
    for x in b.size_limited:
        rows.append(judgemod.Row(x["id"], "verify", Outcome.documented, x["detail"], info={"class": SIZE_LIMITED}))
        b.meta.setdefault(x["id"], {"fixture": x["graph"], "entry": x["entry"], "oracle": x["oracle"], "decl": None,
                                    "special": None, "area": "sized", "waiver": None, "sized": True})
    n = len(b.size_limited)
    return judgemod.Verdict(rows, verdict.required + n, verdict.judged + n, verdict.messages)


def waiver_counts(verdict, b, reasons):
    """Rows per class that is not value-checked (NOT_VALUE_CHECKED), and the entries of the
    candidate's own waiver files: what expect/budget.toml [verify] caps."""
    c = {}
    for r in verdict.rows:
        cls = r.info.get("class")
        if not r.canary and cls in NOT_VALUE_CHECKED:
            c[cls] = c.get(cls, 0) + 1
    if b.declared:
        # an entry for a whole measure counts as many rows as it takes
        c["file_waivers"] = sum(bool(fx or o) for fx, _e, o in b.declared) + sum(bool(m.get("wide")) for m in b.meta.values())
    if reasons:
        c["reasons"] = len(reasons)
    return c


CHANGES_TRIED = 48          # single changes of an object before a check is said to refuse none


def changes_of(vals):
    """Single changes (index, value) of an object of whole numbers or labels: at up to 16 places spread over it, another number that the
    object holds, and the next one up and down. No NaN or fraction: that only shows that the answer is read. An answer that there is
    no such object (NA alone, objects.NONE_IS_AN_ANSWER) holds no number to change: its change is the object of one node in its
    place, so that a check which passes "there is none" is shown to refuse an object where there is none."""
    n, held = len(vals), sorted({v for v in vals if math.isfinite(v)})
    if vals and all(map(cells.is_na, vals)):
        return [(0, 0.0)]
    out = []
    for i in sorted({(2 * k + 1) * n // 32 for k in range(16)}):
        v = vals[i]
        if i < n and math.isfinite(v):
            at = held.index(v)
            out += [(i, w) for w in dict.fromkeys((held[at - 1], held[(at + 1) % len(held)], v + 1, v - 1)) if w != v]
    return out[::max(1, math.ceil(len(out) / CHANGES_TRIED))]


def refused_change(b, m, ours, ref, tol):
    """(index, value, outcome) of a single change that turns the valid object `ours` into one that the runner's check refuses, a
    wrong object before one that cannot be read; None where every change tried passes."""
    unread = None
    for i, v in changes_of(ours):
        bad = [*ours[:i], v, *ours[i + 1:]]
        outcome = object_on(b, m, m["fixture"], graph_of(b, m["fixture"]), bad, ref, tol)[0]
        if outcome == Outcome.mismatch_value:
            return i, v, outcome
        if outcome == Outcome.mismatch_shape and unread is None:
            unread = i, v, outcome
    return unread


def _pick_object(rows, jmap, records, blobs, b):
    """(row, fault options, outcome due) for OBJ: a checked object of the run and a change that its check refuses. The rows with a
    property proven first, small networks first, one of each entry, up to eight; (row, None, None) where no change of any was refused."""
    have, entries = [], set()
    for r in sorted((r for r in rows if r.info.get("class") in (OBJECT_CHECKED, VALID_ONLY) and b.meta[r.id].get("object")
                     and b.meta[r.id]["special"] is None and b.meta[r.id]["decl"] is None and not b.meta[r.id].get("sized")),
                    key=lambda r: (r.info["class"] != OBJECT_CHECKED, abs(b.spec["graphs"][b.meta[r.id]["fixture"]]["n"] - 8), r.id)):
        if b.meta[r.id]["entry"] not in entries:
            entries.add(b.meta[r.id]["entry"])
            have.append(r)
    for r in have[:8]:
        j, ours, ref = _vectors(r, jmap, records, blobs)
        if ours and ref is not None and objmod.to_check(b.meta[r.id]["object"], ours):
            got = refused_change(b, b.meta[r.id], ours, ref, _tol(j.tol))
            if got:
                return r, {"fault": "SET", "index": got[0], "value": repr(float(got[1]))}, got[2]
    return (have[0], None, None) if have else (None, None, None)


def valid_changed(verdict, plan, records, blobs, b):
    """The object rows of a mutation run that pass because the changed answer is another valid object: the runner's check passed it, and
    the same check refuses some other change of it (refused_change), on this row or another one of the entry. Where it refuses none
    the row stays unexplained."""
    jmap = {j.id: j for j in plan.judgements}
    rows, bites = {}, {}
    for r in verdict.rows:
        m = b.meta.get(r.id) or {}
        if m.get("object") and not r.canary and r.id in jmap:
            if r.info.get("class") in (OBJECT_CHECKED, VALID_ONLY):
                rows.setdefault(m["entry"], []).append(r)
            elif r.outcome == Outcome.mismatch_value:
                bites[m["entry"]] = True            # the mutation itself was refused on another network
    out = set()
    for key, rs in rows.items():
        for r in rs if key not in bites else ():
            j, ours, ref = _vectors(r, jmap, records, blobs)
            if ours and ref is not None and refused_change(b, b.meta[r.id], ours, ref, _tol(j.tol)):
                bites[key] = True
                break
        if key in bites:
            out |= {r.id for r in rs}
    return out


def survivors(items, valid=()):
    """Rows of a mutation run that still pass, each with the reason it could: `one_sided` (a ge/le
    row within its bound), `empty` (the candidate's vector is empty) or `infinite` (only
    infinities, which the mutation keeps), `valid_object` (the rows `valid`: the changed answer is another valid object, by a check that
    refuses other changes, valid_changed) or `undecided` (an object on which the runner says that it cannot decide); anything else is
    `unexplained`, a hole in the judge. A size_limited sized row ran no candidate cell, and a declined row has no value, so nothing was
    mutated: neither is a survivor (the summary counts them as not run and as declined). Nor is a row whose
    cell rests on one source: it is not judged, and counted so."""
    out = []
    for it in items:
        if it["canary"] or it["klass"] != "pass" or it["outcome"].startswith("blocked:"):
            continue
        if it["class"] in (SIZE_LIMITED, declinedmod.DECLINED, ONE_SOURCE, ONE_SOURCE_DIFFERS):
            continue
        n = it.get("ours_n")
        if it["class"] in (ONE_SIDED, BOUNDED):
            why = ONE_SIDED
        elif n == 0:
            why = "empty"
        elif it.get("ours_inf"):
            why = "infinite"
        elif it["id"] in valid:
            why = "valid_object"
        elif it["class"] == UNDECIDED:
            why = UNDECIDED
        else:
            why = "unexplained"
        out.append({"id": it["id"], "class": it["class"], "outcome": it["outcome"], "why": why,
                    "ours": it.get("ours"), "ref": it.get("ref")})
    return out


def survivor_counts(surv):
    c = {}
    for x in surv:
        c[x["why"]] = c.get(x["why"], 0) + 1
    return dict(sorted(c.items()))


def fault_value(pid, mode, b, tol):
    """The value a canary writes in place of the candidate's at an index where the reference is `b`
    (finite): past the bound by more than the slack (ORD), an infinity on the wrong side (INF), or
    away from a published entry by more than the tolerance (PART)."""
    if pid == "INF":
        return -math.inf if mode == "ge" else math.inf
    delta = max(1.0, abs(b)) * (1 + 4 * tol["rel"]) + 4 * tol["abs"]
    if pid == "ORD":
        return b - delta if mode == "ge" else b + delta
    return b + delta


def _vectors(r, jmap, records, blobs):
    j = jmap[r.id]
    ours = judgemod._values(records[j.subject], blobs)
    ref = j.ref["value"] if "value" in j.ref else judgemod._values(records[j.ref["cell"]], blobs)
    return j, ours, ref


def _plain(r, m):
    return r.info.get("class") == "match" and m["special"] is None and m["decl"] is None and not m.get("sized")


def _tol_pick(pid, rows, jmap, records, blobs, b):
    """(row, index, tol) for P1 (P1H) and P1A (P1AH): the matched plain row and index where the
    relative term (P1) or the absolute term (P1A) of the tolerance has the largest share, so a
    comparator that widens that term is seen. A row with a zero tolerance cannot carry it."""
    best, best_score = None, 0.0
    for r in rows:
        m = b.meta[r.id]
        if not _plain(r, m):
            continue
        j, ours, ref = _vectors(r, jmap, records, blobs)
        if not ours or ref is None or len(ours) != len(ref):
            continue
        tol = _tol(j.tol)
        for i, x in enumerate(ref):
            if not math.isfinite(x) or judgemod.at(tol, i) is not tol or judgemod.planted(x, tol, 2) is None:
                continue
            a, rr = tol["abs"], tol["rel"] * abs(x)
            score = rr / (a + rr) if pid.startswith("P1") and not pid.startswith("P1A") else a / (a + rr)
            if score > best_score:
                best, best_score = (r, i, tol), score
            if score == 1.0:
                return best
    return best


def _pick_canary(pid, kind, rows, jmap, records, blobs, b):
    """(row, fault options, synthetic overrides or None) of the row a canary is planted in: a real
    row of `kind` that the run passed and that can carry the fault, else (L5) a synthetic one: a
    matched plain row judged under the rule of `kind` (ge, partial, a waiver or a declaration with
    a pin holding the candidate's clean value, a tolerance with the missing term), so a correct
    candidate without a row of some kind still has every canary planted."""
    if pid in ("P1", "P1H", "P1A", "P1AH"):
        base = "P1A" if pid.startswith("P1A") else "P1"
        k = 0.5 if pid.endswith("H") else 2.0
        got = _tol_pick(base, rows, jmap, records, blobs, b)
        synth = None
        if got is None:
            # no row whose tolerance has that term: add it to a matched row (a wider tolerance keeps
            # the row's other values matched)
            for r in rows:
                if not (_plain(r, b.meta[r.id]) and _finite_row(r, jmap, records, blobs)):
                    continue
                j, ours, ref = _vectors(r, jmap, records, blobs)
                if len(ours) != len(ref) or j.tol.get("more"):
                    continue
                tol = dict(_tol(j.tol))
                tol["rel" if base == "P1" else "abs"] = 1e-9
                i = max(range(len(ref)), key=lambda q: abs(ref[q])) if base == "P1" else \
                    min(range(len(ref)), key=lambda q: abs(ref[q]))
                if judgemod.planted(ref[i], tol, 2.0) is not None:
                    got, synth = (r, i, tol), {"tol": tol}
                    break
            if got is None:
                return None, None, None
        r, i, tol = got
        _j, _ours, ref = _vectors(r, jmap, records, blobs)
        return r, {"fault": "SET", "index": i, "value": repr(float(judgemod.planted(ref[i], tol, k)))}, synth
    for r in rows:
        m = b.meta[r.id]
        cls = r.info.get("class")
        j = jmap[r.id]
        if kind == "plain" and not _plain(r, m):
            continue
        if kind == "ordered" and not (cls in (ONE_SIDED, BOUNDED) and m["special"] in ("ge", "le") and m["decl"] is None):
            continue
        if kind == "partial" and not (cls == "match" and m["special"] == "partial" and m["decl"] is None):
            continue
        if kind in ("ordered", "partial") and j.tol["rel"] >= 0.1:
            continue
        if kind in ("documented", "undefined") and not (cls == kind and "pin_now" in r.info):
            continue
        _j, ours, ref = _vectors(r, jmap, records, blobs)
        if not ours or ref is None:
            continue
        opts = _fault_for(pid, kind, m["special"], ours, ref, j)
        if opts is not None:
            return r, opts, None
    # L5: no real row of this kind; plant in a matched plain row judged under the kind's rule
    for r in rows:
        if not (_plain(r, b.meta[r.id]) and _finite_row(r, jmap, records, blobs)):
            continue
        j, ours, ref = _vectors(r, jmap, records, blobs)
        if len(ours) != len(ref) or j.tol["rel"] >= 0.1:
            continue
        synth = {"ordered": {"special": "ge"}, "partial": {"special": "partial"},
                 "documented": {"decl": "differs", "waiver": "cell"},
                 "undefined": {"decl": "undefined", "has_golden": True}}.get(kind)
        if synth is None:
            return None, None, None
        special = synth.get("special")
        opts = _fault_for(pid, kind, special, ours, ref, j)
        if opts is not None:
            return r, opts, dict(synth)
    return None, None, None


def _pick_overlay(rows, jmap, records, blobs, b):
    """(row, expected outcome) of the overlay canary: the first overlay row, in plan order, that the
    run passed with a non-empty vector. Its last value dropped is a mismatch.shape for a row with no
    declaration, and drift for a declared row held to its pin. (None, None) when there is none."""
    for r in rows:
        m = b.meta.get(r.id)
        if not m or not m.get("overlay") or r.canary or r.klass != "pass":
            continue
        _j, ours, ref = _vectors(r, jmap, records, blobs)
        if not ours or ref is None:
            continue
        if m["decl"] is None and r.outcome == Outcome.match:
            return r, Outcome.mismatch_shape
        if m["decl"] is not None and "pin_now" in r.info:
            return r, DRIFT
    return None, None


def _pick_sized(rows, jmap, records, blobs, b):
    """(row, fault options) of the sized canary: the first sized row, in plan order, that the run
    found equal to its reference (class match or match_summary, or ONE_SOURCE beside a source that stands alone: the plant shows that the
    comparison works, whatever a match there is worth) with no declaration and a plain vector (no groups), with a
    finite value at the position it is planted in: the first position the summary samples where the
    candidate's value is finite, or the first finite one of a full golden. The value written there is
    max(1, |v|) (1 + 4 rel) + 4 abs past the candidate's own, out of the row's tolerance from any
    reference near v; a partition label becomes a non-integer, which the exact comparison refuses.
    (None, None) when there is none."""
    for r in rows:
        m = b.meta.get(r.id)
        if not m or not m.get("sized") or r.canary or r.info.get("class") not in ("match", BY_SUMMARY, ONE_SOURCE) or m["decl"] is not None:
            continue
        j, ours, _ref = _vectors(r, jmap, records, blobs)
        if not ours or not refs.is_flat_plain(sizedmod.unflatten(ours, m["mode"])) or m["mode"] in refs.LISTS:
            continue
        idx = m["summary"]["idx"] if m.get("summary") is not None else range(len(ours))
        i = next((k for k in idx if k < len(ours) and math.isfinite(ours[k])), None)
        if i is None:
            continue
        tol = _tol(j.tol)
        v = ours[i]
        return r, {"fault": "SET", "index": i, "value": repr(float(v + max(1.0, abs(v)) * (1 + 4 * tol["rel"])
                                                                + 4 * tol["abs"]))}
    return None, None


def _pick_subspace(rows, jmap, records, blobs, b):
    """(row, fault options) of the subspace canary: the first row, in plan order, that the run passed
    by the subspace check. (None, None) when there is none."""
    for r in rows:
        m = b.meta.get(r.id)
        if not m or m.get("decl") != "subspace" or r.canary or r.info.get("class") != SUBSPACE_CHECKED:
            continue
        ours = judgemod._values(records[jmap[r.id].subject], blobs)
        if ours and not all(v != v for v in ours):         # an answer of no value (NONE_SAID) has no number to move
            return r, {"fault": "SET", "index": 0, "value": repr(float(ours[0] + 2 * max(1.0, max(abs(v) for v in ours))))}
    return None, None


def _finite_row(r, jmap, records, blobs):
    _j, ours, ref = _vectors(r, jmap, records, blobs)
    return bool(ours) and ref is not None and all(math.isfinite(v) for v in ours) and \
        all(math.isfinite(v) for v in ref)


def _fault_for(pid, kind, special, ours, ref, j):
    if kind in ("documented", "undefined"):
        v = ours[0]
        new = 1.0 if (v != v or math.isinf(v)) else v + max(1.0, abs(v))
        return {"fault": "SET", "index": 0, "value": repr(float(new))}
    if kind == "plain":                      # a load report, or the last value dropped: whatever the values are
        return None if pid == "P3" and len(ours) < 2 else {"fault": pid}
    # not where the number has more room beside it: two tolerances are no fault there
    i = next((k for k, x in enumerate(ref) if x == x and not math.isinf(x) and judgemod.at(j.tol, k) is j.tol), None)
    if i is None or len(ours) != len(ref):
        return None
    val = fault_value(pid, special, ref[i], _tol(j.tol))
    return {"fault": "SET", "index": i, "value": repr(float(val))}


def carries_plants(m, tol, ref):
    """Whether a matched row with this reference can carry every plant of CANARIES, as it is or judged under the rule of the
    plant's kind (_pick_canary): a plain comparison of at least two finite numbers, not all zero. Read from the plan alone,
    never from the class the run gave the row, so a class that goes astray does not take the plants with it unseen."""
    return (m.get("special") is None and m.get("decl") is None and not any(
        m.get(k) for k in ("sized", "constant", "coarse", "estimate", "object", "one_source", "declined", "subspace"))
        and tol["rel"] < 0.1 and not tol.get("more") and ref is not None and len(ref) > 1 and all(map(math.isfinite, ref)) and any(ref)
        and not no_information(m, ref, tol))


def unproved(missing, verdict, jmap, records, blobs, b):
    """The problem of a run in which a plant of CANARIES could not be planted though a row that the run passed can carry it,
    []: none. Where the candidate's selection has no such row the plant is `not planted`, which is said and fails nothing."""
    missing = [p for p in missing if any(p == q for q, _k, _w in CANARIES)]
    if not missing:
        return []
    for r in verdict.rows:
        if r.id in jmap and r.klass == "pass" and b.meta.get(r.id):
            j, ours, ref = _vectors(r, jmap, records, blobs)
            if ours and carries_plants(b.meta[r.id], _tol(j.tol), ref):
                return [f"planted wrong answers: {', '.join(missing)} planted nowhere, though the row {r.id} can carry them: the "
                        "alarms are not proved in this run"]
    return []


def run_canaries(cfg, ex, plan, records, blobs, verdict, b, gate=False, pins=None, reasons=None, build_id=None):
    """Plant each canary in a real candidate row of its kind that the run passed (or, where the run
    has no such row, a synthetic one: _pick_canary), and judge it by the same rule as that row.
    Returns (rows, pids not planted). A canary that cannot be planted is a harness hole under
    --gate and a note otherwise (a filter can leave out every row of its kind)."""
    jmap = {j.id: j for j in plan.judgements}
    rows_spec, picks, faults, expect, synthetic, unpinned = [], {}, {}, {}, {}, {}
    spec_rows = {x["id"]: x for x in b.spec["rows"]}
    has_overlay = any(m.get("overlay") for rid, m in b.meta.items() if rid in jmap)
    has_sized = any(m.get("sized") for rid, m in b.meta.items() if rid in jmap)
    has_subspace = any(m.get("decl") == "subspace" for rid, m in b.meta.items() if rid in jmap)
    has_declined = any(m.get("declined") for rid, m in b.meta.items() if rid in jmap)
    has_object = any(r.info.get("class") in (OBJECT_CHECKED, VALID_ONLY) for r in verdict.rows)
    required = [p for p, _, _ in CANARIES] + ([OVERLAY_CANARY] if has_overlay else []) + \
        ([SIZED_CANARY] if has_sized else []) + ([SUBSPACE_CANARY] if has_subspace else []) + \
        ([DECLINED_CANARY] if has_declined else []) + ([OBJECT_CANARY] if has_object else [])
    holes = []
    for pid in required:
        if pid == OVERLAY_CANARY:
            pick, want = _pick_overlay(verdict.rows, jmap, records, blobs, b)
            opts, synth = {"fault": "P3"}, None
        elif pid == SIZED_CANARY:
            pick, opts = _pick_sized(verdict.rows, jmap, records, blobs, b)
            want, synth = Outcome.mismatch_value, None
        elif pid == SUBSPACE_CANARY:
            pick, opts = _pick_subspace(verdict.rows, jmap, records, blobs, b)
            want, synth = Outcome.mismatch_value, None
        elif pid == OBJECT_CANARY:
            (pick, opts, want), synth = _pick_object(verdict.rows, jmap, records, blobs, b), None
            if pick is not None and opts is None:
                picks[pid] = pick.id
                holes.append(judgemod.Row(f"canary-{pid}/{pick.id}", "verify", Outcome.harness_hole, "the runner's object checks let every "
                                          "single change of the objects tried pass", canary=True, expect=str(Outcome.mismatch_value)))
                continue
        elif pid == DECLINED_CANARY:
            pick = next((r for r in verdict.rows if _plain(r, b.meta[r.id]) and _finite_row(r, jmap, records, blobs)), None)
            opts = None if pick is None else {"fault": "SET", "index": 0,
                                              "value": repr(float(_vectors(pick, jmap, records, blobs)[1][0]))}
            want, synth = Outcome.answered_where_declined, {"declined": "planted"}
        else:
            kind, want = next((k, w) for p, k, w in CANARIES if p == pid)
            pick, opts, synth = _pick_canary(pid, kind, verdict.rows, jmap, records, blobs, b)
        if pick is None:
            continue
        picks[pid], faults[pid] = pick.id, opts
        cid = f"canary-{pid}/{pick.id}"
        expect[cid] = want
        row = dict(spec_rows[pick.id], id=cid, tool="canary_" + pid, lane="plant", canary=False)
        if synth is not None:
            synthetic[cid] = synth
            if "tol" in synth:
                row["tol"] = dict(synth["tol"])
        elif want == DRIFT and (pins or {}).get(b.meta[pick.id]["pin_id"]) is None:
            unpinned[cid] = pick.info["pin_now"]        # outside a gate run: held to the clean value of its row
        rows_spec.append(row)
    cspec = {"tools": tools_spec(b.cand, faults, build_id), "graphs": b.spec["graphs"], "rows": rows_spec}
    cplan = planmod.expand(cspec, planmod.host_context(cfg))
    overlay = {}
    for j in cplan.judgements:
        orig = j.id.split("/", 1)[1]
        j.ref = b.meta[orig]["ref"]
        b.meta[j.id] = dict(b.meta[orig])
        synth = synthetic.get(j.id)
        if j.id in unpinned:
            b.meta[j.id]["pin_id"], overlay[j.id] = j.id, unpinned[j.id]
        if synth is not None:
            b.meta[j.id].update({k: v for k, v in synth.items() if k != "tol"}, pin_id=j.id)
            if "decl" in synth:
                # the pin holds the candidate's clean value of the original row
                _jo, ours, ref = _vectors(next(r for r in verdict.rows if r.id == orig), jmap, records, blobs)
                raw, _ = raw_outcome(b.meta[j.id]["special"], ours, ref, _tol(j.tol))
                overlay[j.id] = {"relation": relation(b.meta[j.id], ours, ref, raw), "values": list(ours)}
    crecs = ex.run_cells(cplan.cells) if cplan.cells else {}
    records.update(crecs)
    cv = judgemod.judge(cplan, records, blobs, cfg)
    settle_rows(cv.rows, cplan, records, blobs, b, pins, reasons, overlay)
    for r in cv.rows:
        r.canary, r.expect = True, expect[r.id]
        r.info["canary"] = r.id.split("/")[0]
        if r.id in synthetic:
            r.info["synthetic"] = sorted(k for k in synthetic[r.id])
        if r.outcome != r.expect:
            r.detail = f"canary expected {r.expect}, judged {r.outcome}" + (f" ({r.detail})" if r.detail else "")
            r.outcome = Outcome.harness_hole
    plan.judgements.extend(cplan.judgements)                         # the canary rows in the same plan view
    plan.cells.extend(cplan.cells)
    missing = [p for p in required if p not in picks]
    rows = list(cv.rows) + holes
    if gate:
        for p in missing:
            rows.append(judgemod.Row(f"canary-{p}", "verify", Outcome.harness_hole,
                                     "no row to plant it in, real or synthetic", canary=True, expect="planted"))
    return rows, missing


def _row_items(verdict, plan, records, blobs, b):
    jmap = {j.id: j for j in plan.judgements}
    items = []
    for r in verdict.rows:
        m = b.meta.get(r.id, {})
        j = jmap.get(r.id)
        it = {"id": r.id, "fixture": m.get("fixture"), "entry": m.get("entry"), "oracle": m.get("oracle"),
              "outcome": str(r.outcome), "klass": r.klass, "class": r.info.get("class", str(r.outcome)),
              "detail": r.detail[:300], "canary": r.canary, "expect": r.expect,
              "decl": m.get("decl"), "special": m.get("special"), "area": m.get("area"), "waiver": m.get("waiver")}
        if m.get("wide"):
            it["wide"] = True
        if m.get("declined"):
            it["declined"] = m["declined"]
        if "reach" in r.info:
            it["reach"] = r.info["reach"] and {k: v if math.isfinite(v) else None for k, v in r.info["reach"].items()}
        if r.klass == "pass":                       # what the row holds, as the verdict counts it (GROUPS)
            it["group"], it["reason"] = row_group(it["class"], m, r.detail)
        if j is not None:
            it["subject_key"] = j.subject
            subj = records.get(j.subject)
            ours = judgemod._values(subj, blobs) if subj and subj["status"] == "ok" else None
            ref = None
            if j.ref and "cell" in j.ref:
                it["ref_key"] = j.ref["cell"]
                rr = records.get(j.ref["cell"])
                ref = judgemod._values(rr, blobs) if rr and rr["status"] == "ok" else None
            it["ours"], it["ref"] = _preview(ours), _preview(ref)
            it["ours_n"] = None if ours is None else len(ours)
            it["ours_inf"] = bool(ours) and all(math.isinf(v) for v in ours)
            it["subject_status"] = subj["status"] if subj else None
            if not r.canary and (r.klass != "pass" or r.outcome != Outcome.match):
                it["ours_full"], it["ref_full"] = ours, ref
        items.append(it)
    return items


# ------------------------------------------------------- what a run may say
#
# A row that passes is one of these things, and the verdict line names each with its number
# (verdict_groups, verdict_line):
#
#   agreed       the candidate's value was compared and equals the established answer within tolerance
#                (match), or passes the runner's own check of it (object_checked: a valid answer with the property the entry
#                states, not that a method ran; subspace_checked)
#   summary      it agrees with every number that is kept of a long reference of the sized tier (match_summary), and these do
#                not hold every index: the row says how large an error of one value can pass, and that several made to cancel
#                in the sums pass with far larger ones
#   estimate     it lies within the sampling error of an estimate from random draws (within_sampling), and no value is
#                held: `own_draws`, the candidate says its answer is one, beside an exact side; `tool_draws`, the
#                reference is one, and another side of the cell is exact; `no_exact_side`, every side is one
#   coarse       it equals a reference that is coarser than the entry asks: rounded, or an iterate stopped early
#   in_part      it agrees with what the row holds, and the row does not hold the value: the published
#                entries of a partial table, a reference that is one constant everywhere (match_constant),
#                an interval proven on both sides (bounded)
#   repeats      it equals the value of a tool in a cell where the manifest documents that the tool departs from the
#                established answer, by a convention or a defect (waived_match): it agrees with that tool alone
#   valid_only   the candidate's object has the property asked of it, and that proves nothing: an object that takes no
#                work has it too, and no optimum or bound tells them apart here (runner/standing.py)
#   manifest     it differs as the manifest documents for the reference's tool (`tested`: the candidate
#                has the established value, or stands in the declared relation to the tool's; `direction`:
#                it lies on the declared side; `window`: it lies within the distance that the block states, which is more than a
#                thousandth of the value, and no rule tells whether it is an answer of the method; `property`: it has the property the block names, which a
#                right answer must have and a wrong one can)
#   own_tested   it differs by the candidate's own declaration, whose reading held and is a convention
#                the manifest knows for the measure (listed_reading)
#   own_untested it differs, and only the author's word says why; or its reading holds and is no
#                convention the manifest knows (own_unlisted)
#   undecided    the runner's own check of the object stopped before it could tell: neither right nor wrong
#   not_judged   no reference holds the value: declared undefined (the measure or the tool has no
#                answer, the search was not run, the side belongs to other fixtures), within a bound
#                with an open side, nothing to compare, size-limited, pending review, a row that
#                cannot tell an answer from a constant, one that no answer could fail (cannot_fail), or a value
#                that rests on one source (one_source, one_source_differs), which establishes no answer; or waived by the
#                manifest and held by the candidate's own pin alone, which holds a wrong value as well as a right one
#                (`untested`: the block's `expect` reads the tool alone, or names an output that is missing; `pinned`: the
#                block states its difference in words alone, and no rule of runner/words.py judged the answer)
#   declined     the candidate refused, as expect/declined.toml says it does on that kind of input
#   overlay      a row of the candidate's own overlay.yaml: its author chose the tool's output it reads, so whatever it
#                agrees with, it is no agreement with an established answer, holds no cell and is in no share
AGREED = ("match", OBJECT_CHECKED, SUBSPACE_CHECKED)
IN_PART = (MATCH_CONSTANT, "partial", BOUNDED)
REPEATS = "waived_match"
OWN_DRAWS, TOOL_DRAWS, NO_EXACT = "own_draws", "tool_draws", "no_exact_side"
NO_SOURCE = "no_source"        # the source has no value on that network: nothing stands beside the answer, so it is no row of a count
GROUPS = ("agreed", "summary", "estimate", "coarse", "in_part", "repeats", "valid_only", "manifest", "own_tested", "own_untested", "undecided", "not_judged", NO_SOURCE, "declined",
          "overlay")


def row_group(cls, meta, detail=""):
    """(group, reason) of a passing row of class `cls`."""
    group, why = _row_group(cls, meta, detail)
    if group == "not_judged" and cls in ("undefined", UNPINNED) and meta.get("decl") == "undefined" and not meta.get("has_golden"):
        group = NO_SOURCE
    return ("overlay", why) if meta.get("overlay") and group != "own_untested" else (group, why)


def _row_group(cls, meta, detail):
    if cls in AGREED:
        return "agreed", cls
    if cls == BY_SUMMARY:
        return "summary", cls
    if cls in IN_PART:
        return "in_part", cls
    if cls == REPEATS:
        return "repeats", cls
    if cls in (VALID_ONLY, UNDECIDED):
        return cls, cls
    if cls == WITHIN_SAMPLING:
        est = meta.get("estimate") or {}
        return "estimate", (NO_EXACT if not est.get("exact_side") else OWN_DRAWS if est.get("draws") else TOOL_DRAWS)
    if cls == COARSE:
        return "coarse", "rounded" if "rounded" in detail else cls
    if cls == declinedmod.DECLINED:
        return "declined", str(meta.get("declined", "")).split(":")[0] or cls
    if cls == SIZE_LIMITED and detail.startswith(OWN_LIMIT):         # its own choice, as a refusal is
        return "declined", "own_size_limit"
    if cls == OWN_TESTED:
        return "own_tested", cls
    if cls in (OWN_UNTESTED, OWN_UNLISTED):
        return "own_untested", cls
    if cls == "documented" and meta.get("decl") == "differs":
        # a direction alone (ge, le) admits every value on its side: no hold on the cell
        how = next((w for w, said in (("tested", AS_DECLARED), ("window", IN_WINDOW), ("direction", BY_DIRECTION), ("property", HAS_PROPERTY),
                                      ("untested", NOT_READ)) if said in detail), "pinned")
        # what only its pin holds is the candidate's own value: a wrong one, once pinned, differs from the manifest's tool and nothing more
        return "manifest" if how not in ("untested", "pinned") else "not_judged", how
    if cls == "documented":
        return "not_judged", "pending"
    if cls == "undefined":
        return "not_judged", meta.get("why") or "undefined"
    if cls == UNPINNED:                      # what the row would be with a pin that holds this value (first_look)
        return "not_judged", meta.get("unpinned_why") or cls
    return "not_judged", cls


def verdict_groups(verdict, b):
    """{group: {reason: rows}} over the planned rows (canaries apart), `failed` for the rest, and
    `check_failed` for those on which the runner's own check broke."""
    out = {g: {} for g in GROUPS + ("failed", CHECK_FAILED)}
    for r in verdict.rows:
        if r.canary:
            continue
        if r.klass != "pass":
            g, why = CHECK_FAILED if r.outcome == Outcome.check_failed else "failed", str(r.outcome)
        else:
            g, why = row_group(r.info.get("class", str(r.outcome)), b.meta.get(r.id) or {}, r.detail)
        out[g][why] = out[g].get(why, 0) + 1
    return {g: dict(sorted(d.items())) for g, d in out.items()}


# The state of a cell, one (fixture, measure) of the candidate: the strongest thing any of its rows
# says. A cell that no row holds to a value is not judged, whatever its rows' outcomes, and the first
# reason of NOT_JUDGED_ORDER that one of its rows gives is the cell's.
NUMBER_NO_VALUE = "number_no_value"
CELL_HELD = ("value", "summary", "reading", "bounded", "no_value")
NOT_JUDGED_ORDER = (OWN_UNTESTED, OWN_UNLISTED, VALID_ONLY, UNDECIDED, ONE_SOURCE_DIFFERS, "pinned", UNPINNED, "untested", "window", "property", "direction", "pending", ONE_SOURCE,
                    CANNOT_TELL, CANNOT_FAIL, ONE_SIDED, NOT_COMPUTED, OUTSIDE_DOMAIN, "undefined", ONLY_ON,
                    "waived_match", "partial", MATCH_CONSTANT, "vacuous", SIZE_LIMITED)


def declared_none(got):
    """Whether the sources of a cell declare no value there: each that speaks of the network does, or the definition does and the others
    that give one are waived as departures from it with nothing to test them by. A check of an object is no number and is left out."""
    whys = {why for _g, why, _r, _m in got}
    by_definition = any(m.get("oracle") == "definition" and why == "undefined" for _g, why, _r, m in got)
    return ("undefined" in whys and whys <= {"undefined", ONLY_ON} | ({"untested", "pinned", UNPINNED} if by_definition else set())
            and not any(m.get("object") for _g, _why, _r, m in got))


def cell_states(verdict, b):
    """{(fixture, entry): state}: failed; check_failed (no row failed, and the runner's own check broke); value (a row agrees with the established answer, and the
    candidate waives none of the cell's); reading (a documented reading held: the candidate's own beside
    any other row, or the manifest's `expect` where no row agrees); summary (a row agrees with every number kept of a long
    reference, and none holds every index); not judged where a row of it is on
    its author's word, whatever the others say;
    bounded (an interval proven on both sides); coarse:<why> and estimate:<why> (row_group: no row holds the
    value, and one is near a rounded reference or an estimate); no_value (every side says the measure has no answer
    here and the candidate gives none: NaN or NA at every index, or nothing); number_no_value (the sources of the
    cell declare no value here (declared_none), and the candidate gives a number: neither right nor wrong); declined; overlay (a cell of the
    candidate's own overlay.yaml); else
    "not_judged:<reason>"."""
    by = {}
    for r in verdict.rows:
        m = b.meta.get(r.id)
        if r.canary or not m:
            continue
        by.setdefault((m["fixture"], m["entry"]), []).append((r, m))
    out = {}
    for cell, rs in by.items():
        if any(r.klass != "pass" for r, _m in rs):
            out[cell] = ("failed" if any(r.klass != "pass" and r.outcome != Outcome.check_failed for r, _m in rs)
                         else CHECK_FAILED)
            continue
        got = [row_group(r.info.get("class", str(r.outcome)), m, r.detail) + (r, m) for r, m in rs]
        groups = {g for g, _why, _r, _m in got}
        if groups == {"overlay"}:
            out[cell] = "overlay"
        elif "own_untested" in groups:
            out[cell] = "not_judged:" + min((w for g, w, _r, _m in got if g == "own_untested"), key=NOT_JUDGED_ORDER.index)
        elif "agreed" in groups and "own_tested" not in groups:
            out[cell] = "value"
        elif "summary" in groups and "own_tested" not in groups:
            out[cell] = "summary"
        elif "own_tested" in groups or any(g == "manifest" and why == "tested" for g, why, _r, _m in got):
            out[cell] = "reading"
        elif any(why == BOUNDED for _g, why, _r, _m in got):
            out[cell] = "bounded"
        elif groups & {"estimate", "coarse"}:
            out[cell] = next(f"{g}:{why}" for g, why, _r, _m in got if g == ("coarse" if "coarse" in groups else "estimate"))
        elif all(g == "declined" for g, _why, _r, _m in got):
            out[cell] = "declined"
        elif all(why == "undefined" and all(v != v for v in (r.info.get("pin_now") or {"values": [0.0]})["values"])
                 for _g, why, r, _m in got):
            out[cell] = "no_value"
        elif declared_none(got) and (
              any(v == v for _g, _why, r, _m in got for v in (r.info.get("pin_now") or {"values": []})["values"])):
            out[cell] = NUMBER_NO_VALUE
        else:
            whys = {why for _g, why, _r, _m in got}
            out[cell] = "not_judged:" + next((w for w in NOT_JUDGED_ORDER if w in whys), sorted(whys)[0])
    return out


def cell_counts(states):
    c = {}
    for st in states.values():
        c[st] = c.get(st, 0) + 1
    return dict(sorted(c.items()))


def mapped_share(b, refs_dir):
    """{"entries", "mapped", "by_area": {area: [mapped, entries]}}: the entries of the reference
    directory's manifest and those the candidate maps (entries.toml [verify], [randomized]; its
    overlay rows are its own and count on neither side). A gate judges the mapped entries and says
    nothing about the others."""
    cand = b.cand
    mine = set(cand.verify_entries) | set(getattr(cand, "randomized_entries", {}) or {})
    by = {}
    for area, key, _spec in refs.load_manifest(refs_dir):
        n = by.setdefault(area, [0, 0])
        n[1] += 1
        n[0] += key in mine
    return {"entries": sum(n[1] for n in by.values()), "mapped": sum(n[0] for n in by.values()),
            "by_area": dict(sorted(by.items()))}


def share_text(share):
    areas = [f"{a} {n[0]} of {n[1]}" for a, n in share["by_area"].items() if n[0]]
    pct = 100.0 * share["mapped"] / share["entries"] if share["entries"] else 0.0
    return (f"{share['mapped']} of the manifest's {share['entries']} measures ({pct:.1f}%) are mapped by the candidate"
            + (": " + ", ".join(areas) if areas else "")
            + f"; no measure of the other {len(share['by_area']) - len(areas)} areas, and nothing is said about "
            f"the {share['entries'] - share['mapped']} measures it does not map")


def _digest_file(path):
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except FileNotFoundError:
        return None


def held_to(cand, base=None, held_by=None):
    """What the run is held to, each with the sha256 of its bytes (None: no such file): the waiver
    budget, the pins, the candidate's own declarations, and under --gate the protected copy (a
    digest over its files' paths and digests). `own`: nobody but the candidate's author is named as
    holding them (--held-by names who does: a reviewer's repository, a release process); the runner
    cannot tell who wrote a file, so without that statement they are the candidate's own."""
    out = {"budget": _digest_file(cand.expect_path(candmod.BUDGET_FILE)),
           "pins": _digest_file(cand.expect_path("pins.tsv")),
           "documented": _digest_file(cand.expect_path("documented.toml")),
           "declined": _digest_file(cand.expect_path(declinedmod.FILE)),
           "base": None, "base_dir": None, "held_by": held_by or None, "own": not held_by}
    if base:
        files = candmod.anchored_files(base)
        out["base"] = schema.digest_of([[p, hashlib.sha256(data).hexdigest()] for p, data in sorted(files.items())])
        out["base_dir"] = os.path.abspath(base)
    return out


def held_text(h):
    short = lambda x: "none" if x is None else x[:16]
    who = (f"held by {h['held_by']} (as stated with --held-by)" if h.get("held_by")
           else "the candidate's own: written by its author, and no other party is named as holding them")
    return (f"held to budget {short(h['budget'])}, pins {short(h['pins'])}, own declarations {short(h['documented'])}"
            + (f", refusals {short(h['declined'])}" if h.get("declined") else "")
            + (f", base {short(h['base'])} ({h['base_dir']})" if h.get("base") else ", no base")
            + f" (sha256); {who}")


# The exit codes of `verify`: 0 the run passes; 1 a row or a check failed; 2 the run could not be
# made (usage, references, candidate) or the runner's own check broke on an answer, whatever else failed; 3 no row failed and the run leans on its
# author (not_a_pass), with --gate and without. 3 is not a pass: a workflow that reads the exit code stops on it as it
# does on 1, and one that wants to tell the two apart can.
EXIT_PASS, EXIT_FAIL, EXIT_INFRA, EXIT_UNVERIFIED = 0, 1, 2, 3


# What a run may not lean on, stated here and not in any file of the candidate. A pass needs answers
# that agree with the established ones; the candidate's own conventions, tested and known to the manifest,
# may be a tenth of the rows that were held to a value, and its refusals half of all rows.
OWN_SHARE, DECLINED_SHARE = candmod.OWN_SHARE, candmod.DECLINED_SHARE


def not_a_pass(groups):
    """Why a run in which no row failed is still no pass, [] when it is one."""
    n = {g: sum(groups[g].values()) for g in groups}
    agreed = n["agreed"] + n.get("summary", 0)
    held, every, out = agreed + n["own_tested"], sum(n.values()) - n.get("overlay", 0), []
    if n["own_untested"]:
        listed = groups["own_untested"].get(OWN_UNLISTED, 0)
        out.append(f"{n['own_untested']} rows rest on their author's word alone (unverified"
                   + (f"; {listed} of them fit a reading that the manifest does not know for the measure)" if listed else ")"))
    if n["own_tested"] > OWN_SHARE * held:
        out.append(f"{n['own_tested']} of the {held} rows held to a value differ by the candidate's own convention, "
                   f"more than {OWN_SHARE:.0%}")
    if not agreed:
        out.append("no row agreed with an established answer")
    if n["declined"] > DECLINED_SHARE * every:
        out.append(f"the candidate declined {n['declined']} of {every} rows (refusals and its own size limits), more than {DECLINED_SHARE:.0%}")
    return out


def exit_code(ok, groups):
    """Nothing but a pass is 0, in a run at hand as under --gate."""
    if not ok:
        return EXIT_INFRA if groups.get(CHECK_FAILED) else EXIT_FAIL
    return EXIT_UNVERIFIED if not_a_pass(groups) else EXIT_PASS


WORDS = {EXIT_PASS: "passes", EXIT_FAIL: "fails", EXIT_INFRA: "fails", EXIT_UNVERIFIED: "does not pass"}


def broke_text(n):
    return f"the runner's own check broke on {n} rows, an error of the runner that says nothing of the candidate"


def failures(verdict, problems):
    """Why a run fails, each reason in a few words, from its rows (canaries among them) and its problems."""
    failed = [r for r in verdict.rows if r.klass != "pass"]
    main = [r for r in failed if not r.canary]
    broke = sum(r.outcome == Outcome.check_failed for r in main)
    out = [f"{len(main) - broke} rows failed"] if len(main) > broke else []
    if broke:
        out.append(broke_text(broke))
    holes = [r for r in failed if r.canary]
    if holes:
        out.append(f"{len(holes)} planted wrong answers did not come out as planted ({', '.join(r.id.split('/')[0] for r in holes)})")
    if verdict.required != verdict.judged:
        out.append(f"{verdict.required - verdict.judged} of {verdict.required} planned rows were not judged at all")
    if not verdict.required:
        out.append("no row was planned")
    if problems:
        out.append(f"{len(problems)} problem{'' if len(problems) == 1 else 's'} beside the rows, the first: {problems[0]}")
    return out


def conclude(summary):
    """What the run says of itself, once: the exit code, the word of the verdict line and `passed` of summary.json all follow
    from it. Needs summary `rows_ok` and `why` (summarize) and the groups."""
    code = exit_code(summary["rows_ok"], summary["verdict"])
    if summary.get("not_started"):
        code, summary["why"] = EXIT_INFRA, [candmod.NOT_STARTED + summary["not_started"]]
    summary["exit"], summary["says"], summary["passed"] = code, WORDS[code], code == EXIT_PASS
    if code == EXIT_UNVERIFIED:
        summary["why"] = not_a_pass(summary["verdict"])
    return code


def estimate_parts(n):
    """{own_draws, tool_draws, no_exact_side: number} in words."""
    said = {OWN_DRAWS: "the candidate's own draws beside an exact value", TOOL_DRAWS: "a tool's draws, another side being exact",
            NO_EXACT: "every side an estimate"}
    return "; ".join(f"{v} {said[k]}" for k, v in n.items())


def cells_text(cells):
    """(what the verdict leads with, the cells that are not held): every cell is in one of the parts, and a part without a cell is left out."""
    every = sum(v for k, v in cells.items() if k != "overlay")
    held = {k: cells[k] for k in CELL_HELD if cells.get(k)}
    how = {"value": "by the established value", "summary": "by every number kept of a long reference", "reading": "by a documented reading",
           "bounded": "by a proven bound on both sides", "no_value": "by no value where the measure has none"}
    lead = f"{sum(held.values())} of {every} cells (a measure on a network) held to a value"
    if set(held) - {"value"}:
        lead += " (" + ", ".join(f"{v} {how[k]}" for k, v in held.items()) + ")"
    under = lambda p: {k.split(":", 1)[1]: v for k, v in cells.items() if k.startswith(p + ":")}
    es, co, nj = under("estimate"), under("coarse"), under("not_judged")
    rest = [f"{cells[k]} {said}" for k, said in (("failed", "with a row that failed"), (CHECK_FAILED, "where the runner's own check broke"))
            if cells.get(k)]
    if es:
        rest.append(f"{sum(es.values())} only to a sampling error ({estimate_parts(es)})")
    if co:
        rest.append(f"{sum(co.values())} to a rounded or coarser reference")
    if cells.get(NUMBER_NO_VALUE):
        rest.append(f"{cells[NUMBER_NO_VALUE]} answered with a number where the sources declare no value")
    if nj:
        rest.append(f"{sum(nj.values())} not judged (" + ", ".join(f"{v} {k}" for k, v in nj.items()) + ")")
    if cells.get("declined"):
        rest.append(f"{cells['declined']} declined")
    return ", ".join([lead, *rest])


def rows_text(groups):
    """The rows of a run, every one in one part, and the parts add up to the number at the head. A row whose source has no value on that
    network (NO_SOURCE) and one of the candidate's own overlay are told apart and are in no part."""
    n = {g: sum(groups[g].values()) for g in groups}
    parts = lambda g: ", ".join(f"{v} {k}" for k, v in groups[g].items())
    tested, window = groups["manifest"].get("tested", 0), groups["manifest"].get("window", 0)
    told = (
        ("failed", "failed"),
        (CHECK_FAILED, "on which the runner's own check broke"),
        ("agreed", "agreed with the established answer"),
        ("summary", "agree with every number that is kept of a long reference, which does not hold every value (each says how large an error of "
                    "one value can pass)"),
        ("estimate", f"lie within the sampling error of an estimate, which holds no value ({estimate_parts(groups['estimate'])})"),
        ("coarse", "equal a reference that is rounded or coarser than the measure asks"),
        ("in_part", f"agree in part ({parts('in_part')})"),
        ("repeats", "repeat a tool's value where the manifest documents that it departs, which agrees with nothing established"),
        ("valid_only", "valid only (an object with the property asked for, which an object that takes no work has too)"),
        ("undecided", "undecided (the runner's own check stopped)"),
        ("manifest", f"differ as the manifest documents ({tested} of them tested against its stated form"
                     + (f", {window} inside a stated window, which is no test of the value" if window else "") + ")"),
        ("own_tested", f"differ by the candidate's own tested declaration ({n['own_tested'] / max(1, n['own_tested'] + n['agreed'] + n.get('summary', 0)):.1%} "
                       f"of the rows held to a value, at most {OWN_SHARE:.0%} in a pass)"),
        ("own_untested", "unverified by its author's word"),
        ("not_judged", f"not judged ({parts('not_judged')})"),
        ("declined", f"declined by the candidate ({100 * n['declined'] / max(1, sum(n.values()) - n.get('overlay', 0)):.1f}% of the rows planned: {parts('declined')})"))
    said = [f"{n[g]} {words}" for g, words in told if n.get(g)]
    line = f"of {sum(n.get(g, 0) for g, _w in told)} rows (such a cell against one source) " + (", ".join(said) or "none is left")
    if n.get(NO_SOURCE):
        line += f"; {n[NO_SOURCE]} more have a source without a value on that network ({parts(NO_SOURCE)}) and are in no number"
    if n.get("overlay"):
        line += f"; {n['overlay']} rows of the candidate's own overlay are apart, in no number above"
    return line


def verdict_line(word, ok, groups, cells=None, why=()):
    """The verdict of a run in one line: the word with its reason, the cells, then the rows. "passes" stands without a qualification only
    beside the numbers of the rows that did not agree with an established answer, and a run that leans on its author (not_a_pass) is
    not called a pass at all."""
    n = {g: sum(groups[g].values()) for g in groups}
    counts = "; ".join(([cells_text(cells)] if cells is not None else []) + [rows_text(groups)])
    if not ok:
        broke = n.get(CHECK_FAILED, 0)
        why = list(why) or [f"{n['failed']} rows failed"] * (n["failed"] > 0 or not broke) + [broke_text(broke)] * (broke > 0)
        return f"{word} fails: " + "; ".join(why) + "; " + counts
    leans = not_a_pass(groups)
    return (f"{word} does not pass: no row failed, and " + "; ".join(leans) + "; " if leans else f"{word} passes with " if cells is not None else f"{word} passes: ") + counts


def summarize(verdict, n_main, t_start, b, pin, extra):
    counts, classes = {}, {}
    main_rows = [r for r in verdict.rows if not r.canary]
    for r in main_rows:
        counts[str(r.outcome)] = counts.get(str(r.outcome), 0) + 1
        c = r.info.get("class", str(r.outcome))
        classes[c] = classes.get(c, 0) + 1
    canaries = [r for r in verdict.rows if r.canary]
    return {"required": verdict.required, "judged": verdict.judged,
            "rows_ok": verdict.passed and not extra.get("problems"),
            "why": failures(verdict, extra.get("problems") or []),
            "outcomes": dict(sorted(counts.items())), "classes": dict(sorted(classes.items())),
            "canaries": len(canaries), "canaries_expected": sum(1 for r in canaries if r.klass == "pass"),
            "canaries_not_planted": list(extra.get("not_planted", [])), "problems": list(extra.get("problems", [])),
            "pin": pin, "seconds": round(time.time() - t_start, 1),
            "reference_records": len(b.refs),
            "verdict": verdict_groups(verdict, b), "cells": cell_counts(cell_states(verdict, b))}


def open_sized(cand, paths, out, gate):
    """Open each sized asset (runner.sized.open_asset) into OUT/sized-<tier>, holding it to the
    candidate's pin.toml [sized.<tier>] where there is one. Under --gate every pinned tier must be
    given and every asset given must be pinned. Returns the extracted directories."""
    pinned = dict(((cand.pin or {}).get("sized") or {}))
    dirs, seen = [], set()
    for path in paths:
        tmp = os.path.join(out, "sized-opening")
        have = sizedmod._sha_file(path)
        d, meta = sizedmod.open_asset(path, have, tmp)
        tier = meta["tier"]
        if tier in seen:
            raise sizedmod.SizedError(f"two sized assets of the {tier} tier")
        seen.add(tier)
        dest = os.path.join(out, "sized-" + tier)
        os.replace(d, dest)
        pin = pinned.get(tier)
        if pin is not None:
            bad = sizedmod.pin_problems(meta, pin, have)
            if bad:
                raise sizedmod.SizedError(f"{os.path.basename(path)} is not the candidate's pin: " + "; ".join(bad))
        elif gate:
            raise sizedmod.SizedError(f"{os.path.basename(path)}: pin.toml has no [sized.{tier}] (the gate judges "
                                      "pinned sized assets only)")
        dirs.append(dest)
    if gate:
        missing = sorted(set(pinned) - seen)
        if missing:
            raise sizedmod.SizedError("pin.toml pins sized tier " + ", ".join(missing) + " but no --sized asset of it "
                                      "was given")
    return dirs


DEFAULT_REFS = os.path.join(config.REPO, "harness")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python3 -m runner verify")
    ap.add_argument("--candidate", required=True, help="the candidate directory (candidate.toml, entries.toml, expect/)")
    ap.add_argument("--out", default=None, help="where the run writes (default: a new temporary directory, printed)")
    ap.add_argument("--gate", action="store_true",
                    help="the gate form: a pack by its sha256, no filters, every canary planted, the plan held "
                         "to expect/rows.toml")
    ap.add_argument("--pack", default=None, help="a reference pack archive (refpack-TAG.tar.zst)")
    ap.add_argument("--pack-sha256", default=None, help="the pinned sha256 of --pack")
    ap.add_argument("--refs", default=None, help="a reference directory (default: this repository's harness/)")
    ap.add_argument("--build", default=None, help="the build id the adapter's hello must report")
    ap.add_argument("--fixtures", default="", help="comma-separated fixture names (default: all)")
    ap.add_argument("--entries", default="", help="regular expression on manifest keys")
    ap.add_argument("--jobs", type=int, default=0)
    ap.add_argument("--sized-jobs", type=int, default=0,
                    help="sessions on sized fixtures at once (default: config pool.sized_jobs); within --jobs")
    ap.add_argument("--no-canaries", action="store_true")
    ap.add_argument("--relabel-seed", default=None, metavar="SEED",
                    help="the seed of the renamed-input probe (default: fresh each run; a run prints its own); the networks made "
                         "in the run have a seed that no option sets, and are left in OUT/fresh")
    ap.add_argument("--write-expect", action="store_true",
                    help="regenerate the candidate's expect/rows.toml from the plan (no run) and stop")
    ap.add_argument("--tree-plan", default=None, metavar="DIR",
                    help="with --pack: plan against the pack and against DIR (a harness/ directory), no run, "
                         "and fail when DIR's plan lacks a row of the pack's; rows DIR adds are listed (they "
                         "join expect/rows.toml at the next pin bump); then stop")
    ap.add_argument("--pin", action="store_true",
                    help="write the candidate's values of the unchecked rows of this run to expect/pins.tsv")
    ap.add_argument("--mutate", nargs="?", const="all", choices=sorted(MUTATIONS),
                    help="the mutation run: every finite value (all) or one value per vector (one) "
                         "v -> v * 1.5 + 7, NaN -> 1; lists the survivors")
    ap.add_argument("--base", default=None,
                    help="with --gate: a protected copy of the candidate's pin.toml, entries.toml, overlay.yaml and expect/ "
                         "(the merge base's); they are read from there, and the gate fails when the "
                         "candidate's copies differ")
    ap.add_argument("--held-by", default=None, metavar="WHO",
                    help="with --gate: who, other than the candidate's author, holds the protected copy, the "
                         "budget and the pins (a reviewer's repository, a release process); named in the verdict. "
                         "Without it the verdict says they are the candidate's own")
    ap.add_argument("--accept-expect-change", action="store_true",
                    help="with --gate --base: print the diff of the anchored files (waivers, pins, reasons, "
                         "budget, rows, entries, overlay, pin) for a human to review, and gate on the candidate's own")
    ap.add_argument("--sized", action="append", default=[], metavar="FILE",
                    help="a sized asset (sized-TIER-TAG.tar.zst): its rows are planned too; held to the "
                         "candidate's pin.toml [sized.TIER] where it has one (always under --gate)")
    ap.add_argument("--sized-dir", action="append", default=[], metavar="DIR",
                    help="a sized directory (an extracted asset, or harness/ with fixtures-sized/ built); "
                         "not in gate mode")
    ap.add_argument("--max-print", type=int, default=None,
                    help="single rows printed after the lines by measure (default 5, under --gate 50)")
    args = ap.parse_args(argv)
    if args.max_print is None:
        args.max_print = 50 if args.gate or args.mutate else 5
    if args.out is None:
        args.out = tempfile.mkdtemp(prefix="verify-")
    args.out = os.path.abspath(args.out)            # the candidate's process works in another folder
    if args.gate:
        used = [f for f, on in (("--fixtures", args.fixtures), ("--entries", args.entries),
                                ("--no-canaries", args.no_canaries), ("--refs", args.refs),
                                ("--mutate", args.mutate), ("--pin", args.pin),
                                ("--write-expect", args.write_expect), ("--sized-dir", args.sized_dir),
                                ("--tree-plan", args.tree_plan)) if on]
        if used:
            ap.error("--gate runs the whole plan on a pinned pack with every canary and writes nothing to the "
                     "candidate; it refuses " + ", ".join(used))
        if not args.pack:
            ap.error("--gate reads references from --pack only")
        if not args.base:
            ap.error("--gate needs --base DIR: the protected copy of what the gate is held to")
        if os.path.isdir(args.out) and os.listdir(args.out) or os.path.exists(args.out) and not os.path.isdir(args.out):
            ap.error(f"--gate writes to an empty --out only; {args.out} is not empty")
    elif args.base or args.accept_expect_change or args.held_by:
        ap.error("--base, --held-by and --accept-expect-change belong to --gate")
    if args.accept_expect_change and not args.base:
        ap.error("--accept-expect-change needs --base")
    if args.refs and args.pack:
        ap.error("--refs and --pack are two sources of references; give one")
    if args.mutate and args.pin:
        ap.error("--mutate never writes pins")
    if args.tree_plan and (not args.pack or args.fixtures or args.entries or args.write_expect):
        ap.error("--tree-plan holds a tree to the whole plan of a pinned --pack; it refuses filters and "
                 "--write-expect")
    try:
        cand = candmod.load(args.candidate)
        anchor = candmod.apply_anchor(cand, args.base, args.accept_expect_change) if args.base else []
        if anchor:
            for p in anchor:
                print(f"FAIL {p}")
            print(f"gate fails: {len(anchor)} files the gate is held to differ from the protected copy")
            return 1
        if args.gate:
            # the pack is held to the candidate's pin: its sha256 (given or taken from the pin), and
            # PACK.json's tag and commit once it is opened
            if cand.pin is None:
                raise candmod.CandidateError("--gate needs the candidate's pin.toml (tag, commit, refpack_sha256)")
            args.pack_sha256 = args.pack_sha256 or cand.pin.get("refpack_sha256")
            if args.build is None and cand.build is None:
                raise candmod.CandidateError("--gate needs a build id (--build, or build in candidate.toml) that "
                                             "the adapter's hello must report")
        if args.pack:
            if not args.pack_sha256:
                ap.error("--pack needs --pack-sha256")
            refs_dir = refs.open_pack(args.pack, args.pack_sha256, os.path.join(args.out, "pack"))
            if args.gate:
                bad = refs.pin_problems(refs_dir, cand.pin, args.pack_sha256)
                if bad:
                    raise refs.ReferenceError_("the pack is not the candidate's pin: " + "; ".join(bad))
        else:
            refs_dir = os.path.abspath(args.refs or DEFAULT_REFS)
        sized_dirs = open_sized(cand, args.sized, args.out, args.gate) + [os.path.abspath(d) for d in args.sized_dir]
    except (candmod.CandidateError, refs.ReferenceError_, sizedmod.SizedError) as e:
        print(f"INFRA verify: {e}")
        return 2
    if args.tree_plan:
        try:
            held = build(cand, refs_dir, refs.label(refs_dir), {}, {}, emit=lambda s: None)
            tree_dir = os.path.abspath(args.tree_plan)
            refused: list = []      # entries of the overlay that the tree no longer carries: their rows are lost, and why
            tree = build(cand, tree_dir, refs.label(tree_dir), {}, {}, emit=lambda s: None, refused=refused)
        except (candmod.CandidateError, refs.ReferenceError_) as e:
            print(f"INFRA verify: {e}")
            return 2
        problems, added = tree_plan_problems(plan_ids(held.spec["rows"]), plan_ids(tree.spec["rows"]))
        print(f"pinned plan {len(held.spec['rows'])} rows, tree plan {len(tree.spec['rows'])} rows; "
              f"the tree adds {sum(added.values())} rows on {len(added)} fixtures, judged only after the pin moves")
        for g, n in added.items():
            print(f"added {g}: {n} rows (they join expect/rows.toml at the next pin bump)")
        problems += refused
        for p in problems:
            print(f"FAIL plan: {p}")
        print(f"tree plan fails: {len(problems)} problems, the first: {problems[0]}" if problems else "tree plan holds every pinned row")
        return 1 if problems else 0
    if args.write_expect:
        if args.fixtures or args.entries:
            ap.error("--write-expect describes the whole plan; it refuses filters")
        try:
            b = build(cand, refs_dir, refs.label(refs_dir), {}, {}, emit=lambda s: None, sized=sized_dirs)
        except (candmod.CandidateError, refs.ReferenceError_, sizedmod.SizedError) as e:
            print(f"INFRA verify: {e}")
            return 2
        os.makedirs(cand.expect, exist_ok=True)
        with open(cand.expect_path("rows.toml"), "w") as f:
            f.write(shape_text(plan_shape(b.spec["rows"] + b.size_limited)))
        print(f"wrote {cand.expect_path('rows.toml')} ({len(b.spec['rows']) + len(b.size_limited)} rows)")
        return 0
    cfg = config.load()
    if args.jobs:
        cfg["pool"]["jobs"] = args.jobs
    if args.sized_jobs < 0:
        ap.error("--sized-jobs is a count of sessions")
    if args.sized_jobs:
        cfg["pool"]["sized_jobs"] = args.sized_jobs
    bad = pool_problems(cfg)
    if bad:
        print(f"INFRA verify: {bad[0]}")
        return 2
    try:
        verdict, items, summary = run_verify(cfg, cand, refs_dir, args.out,
                                             set(args.fixtures.split(",")) if args.fixtures else None,
                                             args.entries or None, canaries=not (args.no_canaries or args.mutate),
                                             gate=args.gate, pin_mode=args.pin, build_id=args.build,
                                             mutate=args.mutate, sized=sized_dirs, relabel_seed=args.relabel_seed,
                                             held_by=args.held_by)
    except (RuntimeError, candmod.CandidateError, refs.ReferenceError_, sizedmod.SizedError) as e:
        print(f"INFRA verify: {e}")
        return 2
    if args.mutate:
        surv = summary["survivors"]
        mut = summary["mutated"]
        print(f"mutation ({args.mutate}): {mut['rows']} rows mutated ({mut['sized_rows']} sized; "
              f"{mut['size_limited_not_run']} size_limited not run, {mut['declined']} declined), {sum(surv.values())} still pass: "
              + (", ".join(f"{n} {w}" for w, n in surv.items()) or "none"))
        with open(os.path.join(args.out, "survivors.jsonl")) as f:
            bad = [json.loads(x) for x in f if '"unexplained"' in x]
        for x in bad[:args.max_print]:
            print(f"UNEXPLAINED survivor {x['id']}: {x['class']} ours {x['ours']} ref {x['ref']}")
        floor = [p for p in summary["problems"] if p.startswith("mutation:")]
        for p in floor:
            print(f"FAIL {p}")
        print(f"survivors: {os.path.join(args.out, 'survivors.jsonl')}")
        code = EXIT_FAIL if bad or floor else EXIT_PASS
        summary.update(exit=code, passed=code == EXIT_PASS, says=WORDS[code])
        write_summary(args.out, summary)
        if code:
            print("mutation run fails: " + "; ".join(([f"{len(bad)} changed answers still pass, unexplained"] if bad else []) + floor))
        return code
    ok, code = summary["rows_ok"], conclude(summary)
    if args.gate:
        summary["anchor"] = {"base": os.path.abspath(args.base), "accepted_change": bool(args.accept_expect_change)}
        write_summary(args.out, summary)
    # the run by measure first (runner/readings.py), then rows: all wanted under the gate, a few outside it
    for line in summary.get("screen", ()):
        print(line)
    bad = sorted((r for r in verdict.rows if r.klass != "pass"), key=lambda r: r.outcome == UNPINNED)
    for r in bad[:args.max_print]:
        print(f"{r.klass} {r.id}: {r.outcome}" + (f" ({r.detail})" if r.detail else ""))
    if len(bad) > args.max_print:
        print(f"... {len(bad) - args.max_print} more in {os.path.join(args.out, 'rows.jsonl')}")
    for p in summary["problems"]:
        print(f"FAIL {p}")
    sz = summary.get("sized") or {}
    if sz.get("sources"):
        print(f"sized: {', '.join(sz['sources'])}: {sz['rows']} rows, {sz['size_limited']} size_limited (not run)"
              + (f": {sz['own_limit']} by the candidate's own limit" if sz.get("own_limit") else ""))
        # always printed, zero included: goldens the admission rule refuses are stale in the asset
        print(f"sized goldens refused by the admission rule: {len(sz['refused_in_assets'])} in the assets, "
              f"{len(sz['refused'])} on rows of this candidate")
        for x in sz["refused_in_assets"][:args.max_print]:
            print(f"refused {x}")
    for note in summary["platform"]["limitations"]:
        print(f"platform {summary['platform']['os']}: {note}")
    print("outcomes: " + ", ".join(f"{n} {o}" for o, n in sorted(summary["outcomes"].items(), key=lambda x: -x[1])))
    print("classes: " + ", ".join(f"{n} {o}" for o, n in sorted(summary["classes"].items(), key=lambda x: -x[1])))
    nv = {c: n for c, n in summary["classes"].items() if c in NOT_VALUE_CHECKED or c == UNPINNED}
    print(f"value-checked {summary['classes'].get('match', 0)} rows (equal within tolerance at every index); "
          + (f"held by a summary {summary['classes'][BY_SUMMARY]} (equal in every number kept of a long reference, not at every index: "
             "how large an error of one value can pass stands with each row, and several made to cancel in the sums can be far larger); " if summary["classes"].get(BY_SUMMARY) else "") +
          f"object-checked {summary['classes'].get(OBJECT_CHECKED, 0)} (the candidate's object is a valid "
          f"answer with the property its entry states, whatever method made it); valid only {summary['classes'].get(VALID_ONLY, 0)}; undecided "
          f"{summary['classes'].get(UNDECIDED, 0)}; subspace-checked {summary['classes'].get(SUBSPACE_CHECKED, 0)} (a value that is not "
          f"unique, in its leading singular subspace); not value-checked {sum(nv.values())}: "
          + (", ".join(f"{n} {c}" for c, n in sorted(nv.items())) or "none"))
    print(f"canaries at their planted outcome {summary['canaries_expected']} of {summary['canaries']}"
          + (f"; not planted (no row of their kind agreed in this run, so their alarm is not proved here): {', '.join(summary['canaries_not_planted'])}"
             if summary["canaries_not_planted"] and not args.gate else ""))
    rl = summary.get("relabel")
    if rl:
        print(f"renamed inputs (seed {rl['seed']}): {rl['rows']} rows asked again on {len(rl['fixtures'])} fixtures "
              f"({rl['rows'] - rl['object_rows'] - rl['graph_rows']} that follow the nodes, {rl['object_rows']} objects, {rl['graph_rows']} "
              f"of the whole network{', which no renaming changes, so that a kept answer holds there too' if rl['graph_rows'] else ''}; the first answer of {rl['moved']} is wrong after the renaming), {len(rl['failed'])} failed"
              + (f"; {len(rl['not_asked'])} of these measures found no network that tells" if rl["not_asked"] else ""))
    fr = summary.get("fresh")
    if fr:
        print(fresh_text(fr))
    left = summary.get("unplanned") or {}
    print(f"listed by the manifest and given no row: {sum(left.values())}"
          + (" (" + ", ".join(f"{n} {why}" for why, n in left.items()) + ")" if left else ""))
    na = summary.get("not_asked") or {}
    if na.get("cells"):
        print(f"not asked: {na['cells']} measures on a network ({na['rows']} of the rows above) where no source has a value, so that no answer could be judged")
    print(f"required {verdict.required}, judged {verdict.judged} (canaries apart)")
    print("scope: " + share_text(summary["mapped"]))
    print(held_text(summary["held_to"]))
    print(f"rows: {os.path.join(args.out, 'rows.jsonl')}  records: {os.path.join(args.out, 'records.jsonl')}")
    others = sorted(set(cand.randomized_entries) - set(cand.verify_entries))
    if others:
        print(f"not judged by this command: {', '.join(others)} (drawn at random, entries.toml [randomized]): "
              "python3 -m runner randomized --candidate DIR judges the law of the answers")
    line = verdict_line("gate" if args.gate else "verify", ok, summary["verdict"], summary["cells"], summary["why"])
    if args.gate:
        print(line + (" (an accepted change to what the gate is held to: review the diff above)"
                      if args.accept_expect_change else ""))
        if code == EXIT_UNVERIFIED:
            print(f"exit {EXIT_UNVERIFIED}: not a pass and not a mismatch; a declaration counts with a reading that the "
                  "runner can test and the manifest knows for the measure (expect/documented.toml, `reading`): a form of "
                  "an oracle's `expect`, or same_as an oracle of the entry")
    else:
        scope = [x for x, on in (("--fixtures", args.fixtures), ("--entries", args.entries),
                                 ("--no-canaries", args.no_canaries), ("--pin", args.pin)) if on]
        print(line + " (not a gate run" + (": " + ", ".join(scope) if scope else "") + ")")
    return code
