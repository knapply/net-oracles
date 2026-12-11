# One tool interface

Design note, 11 December 2026. Status: the core, NetworkX and one R tool are
implemented; see "Progress and resume note" at the end.

## The problem

A tool enters this repository in one of two ways today.

- An **oracle script** (`harness/oracles/*_oracle.py`, `*.R`, 185 files, 42
  tools): a program that loops over fixtures and manifest entries, calls the
  tool and writes `golden/<tool>/<fixture>/<entry>.csv`. Its values become
  references (verify lane) and sides of the agreement table. It cannot be
  judged as a candidate, it is not timed by the runner, and every script has
  its own loop (50 different `main` functions in the 55 NetworkX scripts),
  its own skip rules and its own way to drop a value it could not compute.
- A **candidate adapter** (`runner/adapters/host.py` protocol, a candidate
  directory): judged by the runner against every reference, with a load
  proof, limits, planted faults and timing. Its values never become
  references and never enter the agreement table.

The instrument has five jobs: establish the right answers by running every
tool and explaining every disagreement; judge any candidate, tracked or
not; compare the tools with each other; measure speed and memory fairly;
make every claim defensible. Each job needs the same thing from a tool: a
value for one (graph, entry), with the version, the settings and the seed
that produced it, or a stated refusal, and the time and memory the call
took. A tool should say how to do that once.

## The interface

**The adapter protocol is the one interface.** A tool is a command that
speaks protocol 1 (JSON lines: `hello`, `load`, `call`, `fetch`, `calib`)
and knows nothing about who asks. What the answer is used for (a judged
candidate cell, a stored reference, a side of the agreement table, a timed
cell) is decided by the driver on the other end. Protocol 1 does not
change for existing candidates; four additions are optional and additive.

| op | today | addition |
|---|---|---|
| `hello` | `tool`, `version`, `build`, `pid`, `threads` | `packages`: `{name: version}` of everything the tool's values depend on (the tool, its numeric libraries, the interpreter). `version` stays the line written to `golden/<tool>/VERSION` |
| `load` | `path`, `n`, `directed`, `weighted`, `format` | nothing. The fixture's directory (the parent of `path`) holds `meta.json` and any side data, as in a pack |
| `call` | `entry`, `settings` (`call`, `mode`), `loops` | `settings.call` for a tool tracked in the manifest is the entry's `params`; `settings.seed` when the entry is randomized (today the seed lives in `params`; it moves to its own field with the seed samples of the plan's package N13). Refusal: `{ok: false, unsupported: REASON}` as today; the reason is kept |
| `fetch` | flat values in the entry's comparison mode, inline or in the offered side file | when the request offers `golden: true` the adapter may answer `{ok, len, golden: TEXT}`: the body of a golden file (`value` header, one line per row, numbers separated by spaces). The driver parses it with the one golden parser (`runner.references.parse_golden`) and applies the comparison mode itself, exactly as it treats a stored golden |

The `golden` answer is what makes a tool a reference source without a
second code path: the text the driver judges is the text the golden writer
stores. An adapter that only answers flat values (every candidate today)
is still a reference source: the driver writes its values with the one
codec, grouped vectors decoded from their header form. The `golden` answer
exists because golden files written by R, C++, Java and Octave carry those
tools' own number formatting (`NA`, `NaN`, `Inf`, fewer digits); storing
the tool's text verbatim keeps every committed byte. When the plan's
package N6 (one value codec, the small goldens rewritten once) lands, the
driver re-encodes and the text becomes canonical.

### Roles, all from the one plug-in

1. **Candidate.** `python3 -m runner verify --candidate DIR` as today. For a
   tracked tool the candidate directory is generated
   (`python3 harness/unit.py candidate TOOL DIR`: `candidate.toml` with the
   host command, `entries.toml` with every manifest entry that lists the
   tool). Rows against the tool's own goldens are **self rows**: they must
   match at zero difference, which is the reproducibility check through the
   candidate path. Rows against other tools are the live form of the
   agreement table.
2. **Reference source.** The golden writer is a driver of the same
   protocol: for every (fixture, entry) the manifest lists for the tool it
   calls, fetches `golden` and stores the text; a refusal stores nothing and
   is recorded. `VERSION` is `hello.version`.
3. **Agreement.** `scripts/agreement.py` reads goldens from a pinned pack
   and does not change. A tool that is not in the manifest (a private
   candidate) joins by emitting a side directory (goldens plus `sides.tsv`:
   fixture, entry, class) that `agreement.py --with DIR` adds as one more
   tool; no manifest edit, no knowledge of the candidate in the public
   tables.
4. **Timing and memory.** `call` already returns `inner_s` per loop and the
   runner measures wall, CPU and peak memory from outside, with thread
   counts from `candidate.toml` and calibration cells. A tracked tool
   served through the host is timed by the same path as a candidate: one
   thread against one thread, all cores against all cores, on the same
   loaded graph. The sized tier's own timing (`sizes/oracle_driver.py`
   patches `common.applies` and `common.write_values` and times the gap)
   moves to this path with the efficiency apparatus (stage M). Until then
   the in-process loop below keeps that gap meaning what it means now.
5. **Defensibility.** Every stored value is the answer to a recorded
   request (entry, params, fixture digest) from a tool whose `hello` names
   its versions, loaded from a graph it proved it loaded. Refusals are
   answers, not silence.

### Units: how the tracked tools speak the protocol

Rewriting 185 scripts as protocol servers would be waste. A script becomes
a **unit**: a file that says which tool it is and how to compute one cell,
with no loop and no file writing of its own.

Python unit (`harness/oracles/NAME_oracle.py`):

```python
ORACLE = "networkx"            # the tool: golden/<ORACLE>/
AREA = "paths"                 # manifest file(s) it reads: a name, a tuple, or None for all

def version() -> str: ...      # the VERSION line
def cell(variant, spec, fx):   # rows for one (entry, fixture), or None: no value
    ...

if __name__ == "__main__":
    import unit; unit.main(__name__)
```

`cell` returns what `write_values` takes (numbers, or tuples for grouped
lines), or `None` when the tool has no value there. `unit.Refused(reason)`
is the tool rejecting the input; any other exception is an error and
fails the run, in the loop and over the protocol alike. Whatever a script's `main` did around `compute`
(its skip rules, `np.errstate`, post-processing) moves into `cell`.

Two things consume a unit, and they share `cell`:

- `unit.main` (the script run directly, as `run_oracles.py`, the sized
  driver and the fuzz lane run it): the one loop, in process. It asks
  `common.applies` before a cell and calls `common.write_values` after,
  in the order every script used (fixtures, then manifest order), so
  hashes, sized timings and the fuzz redirection keep working unchanged.
- `harness/unit_adapter.py` (a tool module for `runner.adapters.host`):
  serves every unit of one tool over the protocol. `prepare` reads the
  fixture, `describe` gives the parsed edges for the load proof,
  `measure` calls `cell`, `fetch` returns the golden text through the same
  codec `write_values` uses.

R unit: the script keeps its functions and its plumbing block (the R
scripts stay self-contained) and ends with
`run_oracle(ORACLE, VERSION, compute)`. One line at the top of
`run_oracle` registers with `runner/adapters/host.R` when that host
sourced the script, and loops as before when the script runs on its own.
The host serves the protocol with the script's own `load_fixture`,
`compute` and `write_values`, so the golden text it answers is the text
the script writes. Requests are parsed with the `yaml` package (JSON
lines are YAML), so the R lock gains nothing.

System tools (Boost, JGraphT, Gephi, nauty, Octave/BCT): the compiled
driver stays a batch program. The Python unit runs it once per fixture set
into a scratch directory on first `call` and serves the files it wrote,
verbatim, as `golden` answers; a row of the driver's `ERRORS.tsv` is the
refusal of that cell.

Why keep the in-process loop at all, if the protocol is the interface?
Because three dependents (incremental hashes, sized timings, fuzz) run the
scripts in process today, and moving them in the same change would hide
which change moved a byte. The claim that both paths give the same bytes
is tested, not assumed: `python3 -m runner emit` writes goldens through
the protocol, and CI compares them byte for byte with the committed ones
for every migrated tool. Once the sized tier is timed through the
protocol, `unit.main` becomes a call to the protocol driver and the
in-process loop goes.

## Goldens, declarations, refusals and agreement from the one path

- **Goldens**: `golden/<tool>/<fixture>/<entry>.csv`, unchanged in place
  and bytes. Written by `unit.main` (in process) or `runner emit`
  (protocol); both end in the same writer.
- **VERSION**: `hello.version` / `version()`, unchanged.
- **Refusals**: every cell the manifest lists for the tool and the tool
  did not answer is a record (fixture, entry, kind, reason). Kinds:
  `declined` (`cell` returned None), `error` (it raised, or the tool
  failed), `timeout`. The loop prints them and writes them to the run
  report. A refusal the manifest does not declare (`undefined_on`,
  `undefined_when`, `only_on`) is listed apart as **undeclared**; with
  `--strict` (to be turned on with the outcome accounting of package N2)
  it fails the run, which closes the finding that any exception in an
  oracle script leaves the run green. In the other direction, a value on
  a declared-undefined cell is kept as now (the agreement table's
  `undefined_valued`).
- **A value on a cell declared undefined** (123 rows today: `rem_fit_*`
  of remstats, `hits_*` of python-igraph and scikit-network, six bctpy
  entries, two of JGraphT, where the golden holds a marker or a value
  that differs from the other tools'). Today the verify lane asks every
  candidate for a reason per such row (`expect/reasons.toml`), which is
  knowledge of other tools' quirks that a new tool should not need. In
  the one path the reason is held once, on the reference side: the
  manifest already requires `undefined_reason` beside every
  `undefined_on` / `undefined_when`; the golden writer keeps the tool's
  value as evidence (the agreement table's `value_vs_undefined` needs it)
  and the pack's `rows.tsv` classes the row `undefined_valued` with that
  reason. The verify lane then pins the candidate's value on such a row
  without asking for a reason, and `expect/reasons.toml` is left for
  reasons that are the candidate's own. (Step 8; it changes what the
  example candidate's `expect/` holds, so it goes through the anchor.)
- **`undefined_on` declarations** stay hand-written in the manifest,
  because they are claims with reasons; what the one path adds is that
  each is checked against a recorded refusal or value rather than against
  the absence of a file.
- **ERRORS.tsv** (four system tools today): produced from the refusal
  records with the same columns; other tools gain one only when N6
  rewrites the goldens, so no golden directory changes now.
- **Agreement**: unchanged input (a pinned pack). New: `--with DIR` for
  tools outside the manifest (role 3).

## Reproducibility and the pack

- `oracles.yml` verify, update and reproduce keep their contract:
  `scripts/oracle_jobs.py run GROUP` calls `run_oracles.run(script)`,
  which runs the script; a unit's `__main__` is the shared loop. `compare`
  reads `git status` as now.
- The input hash of a unit also covers `unit.py` (and for R, `unit.R`), so
  a change to the shared loop reruns every unit. The records in
  `golden/.hashes/` of migrated scripts change once (their inputs
  changed); no golden file does.
- A second, stronger reproducibility check comes free: the tool as a
  candidate against its own goldens (self rows), through the protocol,
  with the load proof and the limits.
- Pack: `refpack` is unchanged. `harness-TAG` gains `unit.py`,
  `unit_adapter.py`, `oracles/unit.R`; `runner-TAG` gains
  `adapters/host.R` and `emit.py`. Serving a unit over the protocol needs
  both assets of one tag (PACK.json already binds them).

## What changes for candidates

Nothing has to. Protocol 1, `pin.toml`, `entries.toml`, `overlay.yaml`
and `expect/` keep their meaning, and the anchor covers the same files.
Optional additions:

- `candidate.toml` `oracle = "NAME"`: the candidate is the manifest's tool
  NAME. Rows against NAME's own goldens are self rows (zero tolerance, no
  waiver class), and the candidate's own declarations in the manifest
  apply to its rows against other tools, as `agreement.py` already does
  for pairs. Without this key a candidate is judged as today.
- `entries.toml` may be generated for a tracked tool; a hand-written one
  is still the way to map a foreign tool's calls.
- `runner emit --candidate DIR --out GOLDEN_DIR` makes any candidate a
  reference source and an agreement side; `expect/` is not read by it.
- An adapter may answer `fetch` with `golden`; flat values stay valid.

## Migration

Order, with worker hours (hosted runs are waits, about 2.5 h each):

| step | what | hours |
|---|---|---|
| 1 | Core: `unit.py`, `unit_adapter.py`, `fetch` `golden` in host and runner, `runner emit`, hash inputs, tests | 8 |
| 2 | NetworkX, 55 scripts: mechanical (`main` becomes `cell`); proof is zero changed bytes | 9 |
| 3 | R host and loop (`host.R`, `unit.R`), one R tool | 5 |
| 4 | `definition`, 68 scripts: same shape as NetworkX | 11 |
| 5 | Python tools in their own environments, 22 scripts: most use `tool_common.run`, migrated once | 4 |
| 6 | R, the other 30 scripts | 9 |
| 7 | System tools, 7 scripts: batch units | 7 |
| 8 | Candidate as a manifest tool (`oracle =`), self rows, the runner reading a `golden` answer (R tools as candidates), reasons of declared-undefined rows held by the pack, `agreement.py --with`, `--strict` refusals | 16 |
| 9 | Sized tier timed through the protocol (stage M, with the efficiency apparatus); in-process loop retired | 12 |

About 81 worker hours and 5 or 6 hosted runs. Steps 1 to 7 are provable
by byte identity on the small tier, one hosted verify per family.

Which tools need care:

- **R**: scripts that write two tools (`r_core.R`: igraph and sna), and
  tools written by several scripts (the R host serves one script; igraph
  and sna need the host to source several); 15 of 31 share a plumbing
  block (one hook line each) and 16 have their own loop; `NA` against
  `NaN`; the load proof needs sha256 in R (`tools::sha256sum`, or the
  `sha256sum` program before R 4.5; no new package); requests parsed by
  `yaml`; R's number parser (finding 2 below).
- **Java, C++, Octave**: batch drivers, own number formatting (served
  verbatim), build step inside `prepare`; timing per cell is not
  meaningful for a batch and is reported as such (`inner_s` of the batch
  on its first cell is wrong; these tools answer `timing: "batch"` and the
  timing lane skips them until a driver has a per-call mode).
- **graph-tool**: a conda environment; the host must run under that
  interpreter with `runner/` importable. The host imports only the
  standard library, checked by a test.
- **Order dependence**: a unit whose value depends on which cells ran
  before it (a shared random generator, a cache) reproduces in the loop's
  order and nowhere else. The protocol emit, which loads fixtures one by
  one in a fresh process, exposes it; such a unit seeds per cell.
- **Scripts with several areas or shared helper modules**
  (`io_formats_*`, `aut_reduce.py`, `map_equation.py`): helpers stay
  modules; only files ending `_oracle.py` are units.

## Risks

- A migrated script changes a value. Guard: zero changed bytes locally
  and on a hosted verify before each family merges; the migration never
  touches `compute`.
- The self rows fail for a tool whose values depend on thread count or
  call order. That is a finding, not a migration bug; it is listed and
  the unit fixed or the entry declared.
- The load proof of a unit proves the parsed fixture, not each graph
  object a call builds from it (a unit builds a different graph class per
  entry). The proof says so (`proof: "parsed"` in the load answer) and the
  gate of a real candidate still demands the tool's own object.
- Two live branches touch nearby files: `on-small-real` (goldens,
  fixtures) and `replay-candidate` (`runner/adapters/replay.py`,
  `fault_proxy.py`). This branch does not edit goldens, and in `runner/`
  it only adds a branch in `fetch` handling and new files.
- The lock freezes the unit contract (`ORACLE`, `AREA`, `version`,
  `cell`) and the four protocol additions. `settings.seed` and
  `timing: "batch"` are named here and not yet used; they should be
  exercised (N13, stage M) before the lock or left out of it.

## Out of scope

- Rewriting goldens or the value codec (N6).
- Changing what any tool computes, any tolerance or any declaration.
- The sized tier's driver and packs (step 9, stage M).
- Gate mode for tracked tools (`expect/` for 42 tools); they are judged
  without a gate until someone needs one held.
- Runner images, locks, workflows other than adding a check.

## Findings made on the way

1. **Six NetworkX entries did not reproduce byte for byte on one
   machine.** `gm_fiedler_value`, `gm_fiedler_value_normalized_weighted`,
   `gm_fiedler_vector`, `gm_fiedler_vector_normalized` (NetworkX's
   TraceMIN iteration starts from a random vector) and
   `eigenvector_networkx`, `eigenvector_weighted_networkx`
   (`nx.eigenvector_centrality_numpy`: ARPACK's start vector). Two runs of
   the unchanged scripts differed in the last digits on about 80 files.
   Treatment: the four Fiedler entries are now seeded (`seed = 1`, in the
   script and in the manifest's `call`); two runs give the same bytes. The
   two eigenvector entries cannot be seeded through NetworkX's function
   and stay unseeded. None of the six rests on a replay of a seed: each
   has the `definition` oracle (a dense eigendecomposition) as a second
   source and is held to it at its tolerance (1e-9 and 1e-5 relative for
   the Fiedler values and vectors, 5e-9 for the eigenvectors), and a rerun
   is held to the committed value at twice that. The committed goldens of
   the four seeded entries were written unseeded; the next update run
   rewrites them within tolerance.
2. **R reads one weight of `real_weights_und` one unit in the last place
   off** (R 4.3.3: `1.323851` is read as 1.3238509999999999). Every R
   tool computes on that weight. The load proof of the R host caught it:
   the edge digest differs. `runner emit --load-mismatch report` writes the
   values and lists the fixture; the default refuses. The lock's R (4.6.2)
   does the same on the hosted runner (oracles run 48786656304). To be
   fixed in the scripts' `load_fixture` or declared.
3. **A hosted rerun does not give the committed bytes where a script
   uses dense linear algebra, and two hosted runs differ from each
   other.** What was compared: the changed files of two verify runs of
   base-1 to base-4 (main 48685979696, this branch 48784704370) against
   the committed goldens, number by number.
   - Which files: `golden/definition` 1,183 files in the first run and
     1,863 in the second (the scripts are the same in both); `golden/networkx`
     497 and 518; `golden/scipy` none and 78. The entries are those
     computed with NumPy or SciPy linear algebra (PageRank, Katz, Bonacich,
     HITS, eigenvectors, classical MDS, the network autocorrelation and
     QAP models, relational event fits, spatial geometry).
   - What differs: floating-point last digits only. No file changes
     shape, no value changes kind (finite, NaN, infinite), no formatting
     changes, and no tool version moved (`VERSION` files unchanged; every
     package is installed from the lock). Of the 2,459 changed files of
     the second run, 2,360 differ by at most 1e-13 relative; six files
     hold the same numbers in another order (`pagerank*` of the
     definition and `cx_cbc`, compared as sorted), where near-ties swap;
     the rest are iterative fits and the unseeded entries of finding 1.
   - Cause: the BLAS kernel. NumPy and SciPy ship OpenBLAS, which picks
     its kernel from the CPU at run time, and hosted runners are not one
     CPU model. Reproduced on one machine: `spectral_definition_oracle.py`
     with `OPENBLAS_CORETYPE=Haswell` against `SkylakeX` changes 509 of
     its files in the last digits; the same kernel twice changes none.
   - How verify passes them today: by tolerance, not by declaration.
     `oracle_jobs.py compare` classed every one `within tolerance`
     (twice the manifest tolerance of the entry) and 18 `bound` (one-sided
     `ge`/`le` entries such as layout stress); none was a `documented
     input`.
   - What would make reruns exact: pin the kernel in the workflows and
     the lock (`OPENBLAS_CORETYPE=Haswell`, which every hosted x86 runner
     has), record the CPU and the kernel in each run, and rewrite the
     affected goldens once under the pin (with N6). Then `identical` can
     be required for every entry that is not iterative. Not done here: it
     rewrites goldens. This branch adds the recording step only.
4. **The runner has two degree digests**: `graphio.degree_digest`
   (decimal text; the host's `describe` path) and `known.digest_degrees`
   (u32; the verify lane's catalog). A tool module that answers
   `describe` fails the verify lane's load proof; units answer
   `load_report` with the verify lane's digest.
5. **`golden/networkx/VERSION` depended on which script wrote last**
   (`automorphisms` wrote `networkx 3.7 (vf2pp_is_isomorphic)`, the rest
   `networkx 3.7`). Units of one tool must name one version; the adapter
   refuses otherwise.

## Progress and resume note

State on 11 December 2026 (branch `unify-tools`, not merged).

Done (steps 1 to 3 of the table):

- `harness/unit.py` (the shared loop, refusals, discovery, a candidate
  directory for a tracked tool), `harness/unit_adapter.py` (a tool's units
  over the protocol), `runner/adapters/host.py` (`golden` answer of a
  fetch, `packages` in hello), `runner/adapters/host.R`,
  `runner/emit.py` (`python3 -m runner emit`), `runner/references.py`
  (`parse_golden_text`), `harness/run_oracles.py` (a unit's hash covers
  `unit.py`), `runner/tests/test_units.py`, a `tools` job in `runner.yml`
  and an R protocol step in `oracles.yml`.
- All 55 NetworkX scripts are units. netrankr (`r_netrankr.R`) registers
  with the R host.

Evidence:

- One machine, unchanged scripts against units: 16,515 files of
  `golden/networkx`, every byte the same except the six entries of
  finding 1 (84 files), which differ between two runs of the unchanged
  scripts in the same way (79 files).
- The same 16,514 values written through the protocol (`runner emit`,
  one child per fixture, load proof checked): the same bytes as the loop,
  with the same six entries apart.
- Hosted, oracles verify of base-1 to base-4 on the branch (run
  48784704370): success, 126 scripts ran, nothing beyond tolerance. Main's
  last verify (48685979696) for comparison: `networkx` 497 files within
  tolerance or bound there, 518 here; the untouched `definition` scripts
  1,183 there, 1,863 here (finding 3).
- Hosted, NetworkX through the protocol against the committed tree
  (runner run 48786659127, job tools): 16,521 files written, 499 within
  tolerance, 18 bound, none differing.
- Hosted, R group (oracles run 48786656304): success; netrankr through
  the protocol wrote 132 files and VERSION, the same bytes as the script
  in the same job.
- Runner tests, selftest, gate and the replay workflow green at
  9bdf3738 (runner 48790196421, replay 48790196420).
- NetworkX judged as a candidate through `runner verify` (generated
  directory, `--refs harness`): rows against its own goldens and the
  definition's match; rows the manifest declares undefined ask for pins,
  as for any candidate without `expect/`.

Not done, in order:

1. Step 4, `definition` (68 scripts): the table-driven rewrite used for
   NetworkX applies (a `cell` body per script; check: `diff -r` of the old
   and new scripts' output in two scratch golden directories on one
   machine, then a hosted verify of base-1 to base-4).
2. Step 5: `tool_common.run` becomes a unit loop once; the scripts that
   call it gain `ORACLE`, `version`, `cell`. The adapter must run under
   each tool's own interpreter (`# oracle-env:`), which
   `unit.write_candidate` does not yet choose.
3. Step 6: the hook line in the other 14 R scripts with the shared
   plumbing; the 16 with their own loop need `run_oracle` first. The R
   host serves one script; igraph and sna need several.
4. Steps 7 to 9 as in the table. Step 8 holds the runner-side changes
   that touch the gate: `oracle =` in `candidate.toml` (written by
   `unit.py candidate`, not yet read), the runner reading a `golden`
   answer, reasons of declared-undefined rows from the pack, `--strict`.
5. After a merge, the records in `golden/.hashes/` of the 55 NetworkX
   scripts and `r_netrankr.R` are stale (their inputs changed); the next
   update run rewrites them. This branch commits nothing under
   `harness/golden/`.

## Plan: stable goldens (the BLAS kernel and the unstable entries)

Planning only; nothing below is done, and nothing in `harness/golden/` is
rewritten by this note. Goal: a rerun gives the committed bytes for every
entry that is not declared unstable, so `oracle_jobs.py compare` can require
`identical` there and any other move is an alarm.

1. **Pin the kernel (finding 3).** Add `OPENBLAS_CORETYPE` to the
   variables `run_oracles.py` sets for every script, read from
   `runner/config.toml` beside the six thread variables, so the protocol
   children and the golden writer use one kernel. The candidate value is
   `Haswell`, which every hosted x86 runner supports. Set the same variable
   for the R steps, because the hosted R links OpenBLAS too. Record the
   kernel that is actually in use with each run (NumPy's runtime report, and
   `sessionInfo()` for R) in the host step that `oracles.yml` already has.
   Refuse a run whose recorded kernel is not the pinned one.
2. **Prove the pin before relying on it.** Run one base group twice on
   hosted runners with different CPU models, with the pin set: every file
   must come out as the same bytes. Then run a planted job without the pin
   (or with `SkylakeX`) on the same group: the comparison must report the
   last-digit moves already measured (509 files of
   `spectral_definition_oracle.py`). This shows the check fires.
3. **Seed where the tool takes a seed (finding 7, item 4 of the resume
   note).** For each entry, check whether the tool exposes a seed through
   its arguments or a global generator, and use it per cell as the
   converted R igraph cells do (`set.seed(1)`):
   - R igraph `hits_hubs` and `hits_authorities`;
   - cpnet `core_periphery_*`;
   - scikit-network `hits_*_networkx` and `eig_normalized_embedding`;
   - NetworKit `eig_*`.
   The manifest's `call` names the seed, as it does for the four Fiedler
   entries.
4. **Declare what cannot be seeded.** Add a manifest field, for example
   `rerun: within_tolerance` with a `rerun_reason`, read by
   `oracle_jobs.py compare`. A file of an entry without the field must be
   `identical`, so a new unstable entry fails until it is either declared
   or fixed. The first entries to declare:
   - rustworkx `betweenness*` and `edge_betweenness` (thread order, if
     moves remain on one thread);
   - `bridges` (list order; compared as a set);
   - the iterative fits (`rem_fit_*`, `core_periphery_correlation`,
     `reciprocity_correlation`).
   `gsp_modularity` is different: its eigenvector is not unique, so it is
   declared undefined on the fixtures with a repeated leading eigenvalue,
   or compared as a subspace. It is not held loosely.
5. **One rewrite, reviewed.** Run a single update under the pin and the
   seeds, with N6 if the value codec lands first. Every changed file is
   listed with its largest relative move against the committed value, and
   no file may move beyond its entry's tolerance. The lead reviews the list
   before it is accepted.
6. **Hold the result.** Hold every non-declared entry to `identical` in
   verify, and keep the planted job of step 2 in `oracles.yml` (one small
   group). The number of `within_tolerance` declarations is pinned as a
   ceiling that may only fall, the same way `agreement/corroboration_pin.toml`
   is.
