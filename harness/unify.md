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
| `load` | `path`, `n`, `directed`, `weighted`, `format` | `type`, 0 or 1 for each node, on a network of two modes. A judged candidate is told no more (`runner/run.py`, `HANDED`); a tool that writes references finds the fixture's directory (the parent of `path`), which holds `meta.json` and any side data, as in a pack |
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
  `unit_adapter.py`, `unit.R`, `fixture_edges.R`; `runner-TAG` gains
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
  tools written by several scripts (the R host sources each script of
  the tool into its own environment); 15 of 31 share a plumbing block
  (one hook line each) and 16 had their own loop (now on the shared
  `harness/unit.R`: `load_fixture`, one compute per tool); `NA` against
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
   does the same on the hosted runner (oracles run 48786656304).
   Why the scripts never tripped on it: nothing in the script path compares
   what R read with the file, and one unit in the last place of one weight
   is far inside every tolerance. Fixed: `harness/fixture_edges.R`
   (`read_edges`), sourced by all 31 R scripts, reads the weight column as
   text and converts it exactly (a decimal of at most 15 digits is one
   exact integer times or over one exact power of ten, one correctly
   rounded operation). Checked against Python's `float()` on all 1,049
   weights of the corpus: equal everywhere; R's reader was off on that one
   weight only. The R protocol step of `oracles.yml` now enforces the load
   proof (no report mode).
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
     (Tried on 23 December 2026 and withdrawn on 24 December: no kernel can
     be fixed on the hosted runners. In update run 51653293033 three groups
     ended in a segmentation fault inside a matrix product, a determinant or
     an eigenvalue call, and probe run 51665150157 put every kernel through
     those calls on 16 runners, five tries each, with NumPy's OpenBLAS and
     the conda one, on one thread and on the default. Haswell (and Zen,
     which runs the Haswell kernel there) fails on every try on the EPYC
     9V45 and 9V74 and never on the EPYC 7763 or the Xeon 8573C, 6973P-C
     and 6975P-C; left to itself OpenBLAS never fails. Sandybridge and Nehalem
     never fail and give the same matrix products everywhere, but their
     determinants and eigenvalues have one set of last digits on the 9V45
     and 9V74 and another on the other four, so fixing one would not make
     reruns exact either (an assumption, not tested: OpenBLAS sizes its
     blocks from the cache it finds at start, so these two CPUs cut the
     same work differently). The kernel is recorded with each group instead
     (`host.txt` of its artifact) and reruns are held to a tolerance. Such
     a crash fails the script and its group and is never read as "no
     change": the old file does not pass for a new one,
     `run_oracles.py` and the `unwritten` job.)
4. **The runner had two degree digests**: `graphio.degree_digest`
   (decimal text; the host's `describe` path) and `known.digest_degrees`
   (u32; the verify lane's catalog), so a tool module that answered
   `describe` failed the verify lane's load proof. Settled: there is one,
   `graphio.degree_digest` (u32), and `describe` is tested through
   `verify` (`runner/tests/test_verify_run.py`).
5. **`golden/networkx/VERSION` depended on which script wrote last**
   (`automorphisms` wrote `networkx 3.7 (vf2pp_is_isomorphic)`, the rest
   `networkx 3.7`). Units of one tool must name one version; the adapter
   refuses otherwise.
6. **The golden writer ran every script with the machine's default
   thread count; the protocol's children run on one thread.** A threaded
   BLAS (the hosted R uses `libopenblas0-pthread`; NumPy and SciPy ship a
   threaded OpenBLAS) and a thread pool (rustworkx) sum in an order that
   depends on the thread count, so last digits followed the core count.
   Seen on main: netrankr's `cx_communicability` on `les_miserables` (a
   matrix exponential) written by the script and through the protocol in
   one job differed in the last digits (oracles run 48805814025, job r).
   Fixed: `run_oracles.py` runs every script with the six thread
   variables of `runner/config.toml` set to 1. Expected rewrites of the
   next update run are listed in the resume note.
7. **More entries that two runs of the unchanged script do not
   reproduce** (found by running old and new scripts twice on one
   machine). Seeded now (the script fixes the seed per cell; reruns give
   the same bytes; values move in the last digits against the committed
   files): python-igraph `eigenvector`, `eigenvector_weighted`,
   `hits_hubs`, `hits_authorities` (`random.seed(1)`); R igraph
   `eigenvector`, `eigenvector_undirected`, `twomode_eigenvector`,
   `centralization_eigenvector` (`set.seed(1)` at the start of every
   igraph cell of the 13 converted scripts). Not seedable through the
   tool's arguments, held to another oracle at the entry's tolerance:
   NetworKit `eig_adjacency_largest`, `eig_adjacency_smallest`,
   `eig_laplacian_smallest`, `eig_laplacian_weighted`; scikit-network
   `eig_normalized_embedding`, `hits_hubs_networkx`,
   `hits_authorities_networkx`; rustworkx `betweenness`,
   `betweenness_normalized`, `edge_betweenness` (thread order; one thread
   since finding 6) and `bridges` (the order of the list; compared as a
   set). With R igraph an unseeded start can also end in an ARPACK error:
   the old `r_topography.R` stopped with it on this machine (igraph
   1.6.0), writing nothing after that fixture; in the shared loop an error
   of the tool is one reported cell.

## Progress and resume note

State on 11 December 2026, branch `unify-tools` (the core, NetworkX, the
definition and the Python environment tools are merged to main; the rest
is on the branch).

Done (steps 1 to 7 of the table, and the reasons part of step 8):

- Core: `harness/unit.py` (the shared loop, batch units, refusals,
  discovery, a candidate directory for a tracked tool under the tool's own
  interpreter or prefix), `harness/unit_adapter.py`, `harness/unit.R` (the
  shared R loop), `harness/fixture_edges.R` (exact weights),
  `runner/adapters/host.py` and `host.R` (several scripts per tool),
  `runner/emit.py`, tests, a `tools` job in `runner.yml`, an R protocol
  step in `oracles.yml`.
- Every oracle script is a unit: `python3 harness/unit.py list` names 42
  tools over 156 Python and 32 R scripts. Python: `cell` (152 scripts) or
  `batch` (4 drivers that write their own files: JGraphT, Gephi, Boost,
  BCT). R: 15 scripts with the hook line in their own loop, 17 on
  `unit.R`.
- Finding R2 of `runner/JUDGE_FINDINGS.md`: the verify lane takes the
  manifest's `undefined_reason` for a declared-undefined row that differs
  from its golden; candidates carry none; the replay writes no
  `expect/reasons.toml`.
- Every script runs on one thread (finding 6); R reads weights exactly
  (finding 2); seeds where a tool takes one (findings 1 and 7).

Evidence (one machine: the unchanged script against the unit, two scratch
golden directories, `diff -r`; the local tool versions differ from the
lock, so this compares old with new, not with the committed files):

- NetworkX: 16,515 files, the same bytes except the six entries of
  finding 1. Through the protocol: the same.
- definition: 24,606 files, no difference.
- Python environment tools (bctpy, powerlaw, python-igraph, NetworKit,
  rustworkx, scikit-network, SciPy, graphblas): 5,611 files through the
  loop and through the protocol under each tool's interpreter: the same
  bytes except the entries of finding 7 that two runs of the unchanged
  script do not reproduce either.
- R, the 14 scripts that run here (igraph, sna, stats, s2, sf): every
  file both versions wrote is the same except the four igraph entries
  now seeded (finding 7); the old scripts stopped early on this machine
  on three tool errors, which the shared loop reports per cell. sna and
  igraph through the protocol (several scripts per tool): the same bytes
  as the loop. Not run here: `r_rem.R`, `r_temporal.R`, and the
  keyplayer and homophily cells (packages missing); the hosted r group is
  their check. `r_rem.R` and `r_temporal.R` took the second-source work
  from main in a merge (event types, weights and ties; walks with a
  traversal time, latest departure, fastest, slices): the cells are the
  bodies of main's loops, the traversal of a step is computed once per
  fixture with the same `profiles` choice as main's pass, and a slice
  cell returns text lines that `write_values` hands to `write_lines`.
- R after the merge of main at 1387d2c07 (new second sources in
  `r_groups.R`, `r_roles.R`, `r_inference.R`, `r_resilience.R`,
  `r_spectral.R`, `r_topography.R`, `r_backbone.R`, and the new
  `r_centrality_extra.R`, converted to a unit here): main's eight scripts
  against the merged ones on one machine: 1,633 files of main's scripts,
  the same bytes except the seeded igraph eigenvector entries and nine
  weighted files on `real_weights_und` (igraph and sna `bonacich_weighted*`,
  igraph `pagerank_weighted`, sna `flow_betweenness_capacity`,
  `network_lag_model_weighted`), which is the exact weight. Main's
  `r_groups.R` and `r_topography.R` stop early on this machine's igraph,
  so the new stats cells of `r_groups.R` (core-periphery and factions by
  exhaustive search) were not compared here; the hosted r group is their
  check. No R script reads `edges.csv` with `read.csv` any more.
- System tools: JGraphT (two scripts) and the published tables: 541
  files, the same; JGraphT through the protocol (the driver once per
  fixture): the same 517 value files. Not run here: Gephi, Boost (three
  scripts), BCT (no tool on this machine); the hosted system group is
  their check. `golden/jgrapht/ERRORS.tsv` is a file of the driver's
  whole run and is not served through the protocol.
- Hosted: see "Hosted runs" below.

Resume here first: read the r job of run 48845988130 (job 150210560095,
step "R units through the adapter protocol"). On 5f8c41bb the step took
minutes, because only the 15 scripts with the hook line were served; now
all 32 R scripts are served cell by cell (igraph about 3,900 files, sna
about 1,600) and the step ran over 37 minutes without ending. If it
succeeded, the head is mergeable as it is. If it failed, the log names
the tool and file whose bytes differ from the scripts' (the candidates
are the cells converted without a local run: the remstats and tsna
cells, the keyplayer and homophily cells, the stats cells of
`r_groups.R`). If it is only slow, bound it: serve the fixtures of a
tool in parallel children (`--jobs`), or sample the entries per tool
(`--entries`) in the verify lane and keep the full pass for update runs.

Not done, in order:

1. Step 8, the runner side: `oracle =` in `candidate.toml` is written by
   `unit.py candidate` and not yet read (self rows); the verify lane does
   not yet read a `golden` answer (R tools and batch units answer golden
   text only, so they can be written from, not yet judged as candidates);
   `agreement.py --with`; `--strict` on undeclared refusals.
2. Step 9: the sized tier through the protocol; batch units answer no
   per-cell time.
3. The protocol step of `oracles.yml` covers the R group only. The same
   step for the env and system groups needs a comparison that allows the
   entries of finding 7 (not byte-stable); for Boost and BCT the unit's
   `version()` before any run starts the driver on an empty fixture
   directory, which no run has exercised yet.
4. Pinning the BLAS kernel (finding 3) and rewriting the goldens once
   under the pins and seeds: an update run, with the owner of
   `harness/golden`. This branch commits nothing under `harness/golden/`;
   the records in `golden/.hashes/` are stale for every script (their
   inputs changed) and the next update run rewrites them.
5. `harness/tools/oracle_envs.sh` builds the environments the protocol
   needs; a tool whose environment is missing is refused by
   `unit.py candidate` with the path it looked for.

### Hosted runs

| Head | What | Run | Result |
|---|---|---|---|
| 81908ccc | oracles verify, base-1..4 and the 13 env groups (default threads) | 48812825324 | success |
| 5f8c41bb | oracles verify, base, env and r, one thread, exact weights; the R protocol step with the load proof enforced, every protocol file the scripts' bytes (14 R tools) | 48820206016 | success |
| 4d09d441 | runner | 48822976572 | success |
| 968c6a14 | runner, replay | 48828365625, 48828365617 | success |
| 968c6a14 | oracles verify, system and r | 48828363889 | system: Boost and BCT ran, see below; r: compared with the committed outputs, then cancelled in the protocol step to free the queue for the next row |
| 3ef5e0fc | oracles verify, r and system, after the merges of main (1387d2c07) | 48845988130 | system: success, all seven scripts ran (Gephi and JGraphT included) and no file differs from the committed ones; r: every script ran and the comparison with the committed outputs succeeded; the protocol step was still running after 37 minutes when this note was written |

In 48828363889 the system group ran the Boost (three scripts) and BCT
units: one file within tolerance, the rest identical to the committed
files, which is the hosted check of those batch and driver conversions.
Its Gephi and JGraphT scripts did not start: the jar downloads were
answered with HTTP 429 by the host of the jars (nothing of this branch).

### What the next update run rewrites, and why

Measured on the hosted runners: run 48820206016 (one thread) against the
committed files, and against run 48812825324 (default threads; R:
48786656304) to see what moves between two hosted runs. Sizes are the
largest difference in a file divided by the file's largest value.

Against the committed files run 48820206016 changed 2,935 files: 2,764
within tolerance, 127 bound, 44 documented input, none unexplained. Most
of that is not this branch: two hosted runs of the same scripts differ in
the last digits wherever LAPACK or BLAS is used (finding 3: the kernel
follows the runner's CPU), so the split below names what a controlled
comparison attributes to each cause.

1. One thread (finding 6). Controlled, one machine, 4 threads against 1:
   only `definition/saom_sim_density` moved (3 files, 3e-16); NetworkX
   and the Python environment tools moved only in entries that are not
   run-to-run stable anyway. Hosted R: in the job that failed on main
   (run 48805814025) the protocol child (one thread) and the script
   (default threads) wrote different last digits of
   `netrankr/les_miserables/cx_communicability`; with both on one thread
   (48820206016) every file is the same bytes. Yet the scripts' netrankr
   files of 48786656304 (default threads) and of 48820206016 (one
   thread) are also the same bytes, so the effect of the thread count
   depends on the runner and is not isolated: expect at most last-digit
   moves (1e-15) in the R entries that go through BLAS (netrankr `cx_*`),
   and none is shown.
2. Exact weights (finding 2): the R tools' weighted entries on
   `real_weights_und`, one file each, 1e-18 to 4e-16: igraph
   `bonacich_weighted`, `bonacich_weighted_rescale`,
   `bonacich_weighted_negative`, `constraint_weighted`,
   `harmonic_weighted`, `strength_all`, `distances_weighted`,
   `distances_weighted_strength`, `pagerank_weighted`,
   `clustering_barrat`, `eigenvector_weighted`, `symmetrize_product`,
   `_sum`, `_max`, `_mean`, `_min`; sna `bonacich_weighted`,
   `bonacich_weighted_rescale`, `bonacich_weighted_negative`,
   `flow_betweenness_capacity`,
   `structural_equivalence_euclidean_weighted`, `symmetrize_lower`,
   `symmetrize_upper`, `network_lag_model_weighted` (1.4e-12);
   blockmodeling `structural_equivalence_euclidean_weighted`; centiserve
   `harmonic_weighted`; ergm `ergm_mcmle_gwesp` (7e-16).
3. Seeds (findings 1 and 7), a different but now fixed start vector:
   NetworkX `gm_fiedler_vector` (2e-8), `gm_fiedler_vector_normalized`
   (2e-7) and the other entries of finding 1; python-igraph, the
   four entries whose manifest call now reads `random.seed(1); ...`; R
   igraph `eigenvector`, `eigenvector_undirected`, `twomode_eigenvector`,
   `centralization_eigenvector` (seeded from 4d09d441 on; up to the size
   of the value on fixtures where the vector is not unique).
4. Not stable between two runs, whatever this branch does (finding 7; an
   update run rewrites them every time until each is seeded, bounded or
   declared): cpnet `core_periphery_vs_cpnet`, `_zeros_`, `_ones_`,
   `_weighted_`, `_minres_vs_cpnet`; R igraph `hits_hubs`,
   `hits_authorities`; scikit-network `hits_hubs_networkx`,
   `hits_authorities_networkx`, `eig_normalized_embedding`; NetworKit
   `eig_laplacian_smallest`, `eig_laplacian_weighted`,
   `eig_adjacency_largest`, `eig_adjacency_smallest`; rustworkx
   `bridges`, `betweenness`, `betweenness_normalized`,
   `edge_betweenness`; definition `gsp_modularity` (0.7 of the value: an
   eigenvector that is not unique), `core_periphery_correlation` (4e-10),
   `reciprocity_correlation` (3e-13); remstats `rem_fit_window` (3e-8)
   and the other `rem_fit_*` (1e-15).
5. The runner's kernel (finding 3), 1e-16 to 4e-14: 81 definition and 41
   NetworkX entries between the two hosted runs (the `cx_*` current-flow
   and resistance families, `katz_*`, `eigenvector_*`, `bonacich_*`,
   `gsp_*`, `rem_fit_*`, `information_centrality*`), SciPy `spatial_*`
   (2e-16 to 4e-16), bctpy `betweenness`, `clustering_onnela`,
   `nxo_directed_clustering_weighted` (2e-16 to 3e-16). These stop moving
   only when the kernel is pinned (not done, item 4 above).

The per-entry table comes from the two runs' `outputs-GROUP.tar.gz`
artifacts (`scripts/artifact.py fetch RUN oracles-GROUP --head-sha SHA`), each file
compared with the other run's and with the committed one.
