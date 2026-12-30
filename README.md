# net-oracles

[![pages](https://github.com/knapply/net-oracles/actions/workflows/pages.yml/badge.svg)](https://github.com/knapply/net-oracles/actions/workflows/pages.yml) [![website](https://img.shields.io/badge/website-knapply.github.io%2Fnet--oracles-2340c8)](https://knapply.github.io/net-oracles/) [![license: all rights reserved](https://img.shields.io/badge/license-all%20rights%20reserved-lightgrey)](LICENSE) [![ORCID](https://img.shields.io/badge/ORCID-0000--0003--3284--4972-A6CE39?logo=orcid&logoColor=white)](https://orcid.org/0000-0003-3284-4972) [![last commit](https://img.shields.io/github/last-commit/knapply/net-oracles)](https://github.com/knapply/net-oracles/commits/main) [![visitors](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fnet-oracles.goatcounter.com%2Fcounter%2FTOTAL.json&query=%24.count&label=visitors&color=2340c8)](https://knapply.github.io/net-oracles/) [![data: JSON + CSV](https://img.shields.io/badge/data-JSON%20%2B%20CSV-0b8a82)](llms.txt)

Tools for network analysis, such as igraph and NetworkX, often give different numbers for the same measure on the same network. This repository runs the tools on the same networks, works out what the published definition gives wherever that can be done directly, and says of each difference whether it is a choice the definition leaves open, a bug, or a value that nothing settles yet. A library of your own, in any language, can be judged by the same rules.

It is unfinished: most measures are listed from the documentation of the tools and not yet checked, and many have no written definition or cited paper. The [home page](https://knapply.github.io/net-oracles/#coverage) counts how many do.

**Where to begin**

| You are | Go to |
|---|---|
| new here | [Start here](https://knapply.github.io/net-oracles/start.html): one example from beginning to end, a map of the parts, ten words |
| a researcher whose two tools disagree | [Why do my two tools disagree?](https://knapply.github.io/net-oracles/start.html#path-disagree) |
| the author of a library | [Judge your own library](runner/JUDGE_YOUR_LIBRARY.md): three small files and one command |
| doubtful of a number | [Why should I believe this?](https://knapply.github.io/net-oracles/start.html#path-believe) |
| a program | [llms.txt](llms.txt) lists every data file, its schema and how the files join |

The website is <https://knapply.github.io/net-oracles/>. Every page of it is generated from the files here.

## The folders

| Folder | What it holds |
|---|---|
| `data/` | The source of truth of the pages, as JSON and CSV with a JSON Schema per file: tools, measures, definitions, the state of every tool for every measure with its reason, findings, timings. [The files of `data/`](#the-files-of-data), below. |
| `harness/` | What the reference values are computed with: the networks (`fixtures/`), one manifest per area of measures (`manifest/`), the scripts that call each tool or evaluate a definition (`oracles/`), and what they printed (`golden/`). [Run the oracles](#run-the-oracles). |
| `agreement/` | The rules of the comparison between sources: which sources count as independent (`lineage.toml`), which pack is judged (`pin.toml`). |
| `answers/` | Exact answers derived by hand, with the derivation, for measures that no second tool offers. |
| `runner/` | The program that judges a library against the reference values, and its guide, `JUDGE_YOUR_LIBRARY.md`. [Judge a candidate implementation](#judge-a-candidate-implementation). |
| `examples/` | One library set up to be judged, as a pattern. |
| `bench/` | The runner for speed and memory, and its protocol. |
| `fuzz/` | The tools against each other on random graphs, and the disagreements this found. |
| `scripts/` | The generator of the pages (`build.py`) and the checks that the workflows run, with their tests. |
| `ledgers/` | Why something was changed, and what is held to what it was. |
| `packs/` | How a reference pack, the stored outputs of one commit, is built and locked. [Reference packs](#reference-packs). |
| `measures/`, `tools/` and the `.md` files at the top | The generated pages of the website. Do not edit them. |
| `research/`, `watch/` | A weekly scan of new papers and releases, and the script that makes it. |
| `_includes/`, `_sass/`, `assets/` | The look of the website. |

## Five files, in this order

To understand how it works, read these:

1. [`start.md`](start.md), the page "Start here": betweenness on a network of ten nodes, from the definition to a verdict.
2. [`data/method.md`](data/method.md): what is compared with what, on which networks, within which tolerance, and what each state means.
3. [`harness/README.md`](harness/README.md): the manifest, where every measure is an entry with its parameters, its sources and its documented differences, and the format of a reference output.
4. [`scripts/agreement.py`](scripts/agreement.py), its first lines: how the tools are judged against the reference and against each other.
5. [`runner/JUDGE_YOUR_LIBRARY.md`](runner/JUDGE_YOUR_LIBRARY.md): how any other library is judged, and how to read the answer.

## What this is for

This repository is meant to become a ruler: a neutral public instrument that settles the correct answer for every network measure and then measures any tool against it. It is not there yet: the [home page](https://knapply.github.io/net-oracles/#coverage) counts the measures whose tools were checked, and `not-established.md` lists the values that one source alone gives. Five aims, by which a change is judged:

1. Establish the right answers: run every established tool on a catalogue of graphs, from small known cases to large real networks; cross-check the tools against each other and against exact known answers; explain every disagreement as a convention, a tool's bug, or a value that is not uniquely defined. A value with one source is not yet an established answer.
2. Judge any candidate, including tools not yet tracked, plugged in once through the adapter protocol with no knowledge of any particular candidate: each row agrees within an honest tolerance, differs for a documented reason, or is wrong.
3. Compare the tools with each other: the agreement table and the bugs it finds are products in their own right.
4. Measure speed and memory fairly: one thread against one thread, all cores against all cores, machine load recorded and busy runs refused.
5. Make every claim defensible: pinned inputs, reproducible runs, verdicts traceable to their sources, and planted faults proving every alarm fires.

## The files of `data/`

- `data/` is the source of truth (JSON and CSV only, with a JSON Schema per file in `data/schema/`):
  - `tools.json`: tools, versions tested, licenses, how each was run. Its record `definition` is no tool but our own evaluation of the definitions.
  - `measures.json`: measures (one per tool function or published quantity), each with a concept, a variant label, a definition (for most only the name again; the written definitions are in `definitions/`) and, where a paper is known, its citation keys.
  - `concepts.json`: concepts that group measures (the same quantity, alternative algorithms, options, one tool's function for it), arranged in families and subfamilies; grouping rules in `data/README.md`.
  - `aliases.csv`: every measure id mapped to its concept page and anchor (generated).
  - `capabilities.csv`: measure by tool, with a documented state vocabulary.
  - `conventions.json`: per measure, variant and tool: scope, call, outcome, conventions involved, tolerance.
  - `keys.csv`: from the names of a measure to the manifest key a library is judged by, with what to return (the page `keys.md`). A manifest *entry* is a measure with its parameters, so one measure can have several entries, and most listed measures have none.
  - `findings.json`: defects, conventions and limitations found in the surveyed tools, told apart by the rule in
    `findings_rule.md`; `findings_withdrawn.json` and `findings_history.json` keep what left or was reworded.
  - `benchmarks/`: `method.md`, `hosted.csv` (first timings of the surveyed tools; the `flag` of a row says what was wrong with its run, and a row without a memory figure did not finish, is a fit or the building of a network, for which none is taken, or has a figure that the kernel's own counts do not bear out) and `results.csv`, which is withdrawn (`method.md` says why).
  - `corroboration/`: how many independent sources agree on each reference value, per entry, per measure and per lane, and which values are not established (generated by `scripts/corroboration.py`; independence rule in `agreement/lineage.toml`, gate in `agreement/corroboration_pin.toml`).
  - `references.bib`: every cited key.
- `ledgers/`: why something was changed, and what is held to what it was: every rule held less strictly than before (`loosened.toml`), the digests of the code that judges (`judging.tsv`), who read a source that is said to leave something out (`unsaid.tsv`). No judge reads them (`scripts/tests/test_ledgers.py`).
- `answers/`: known-answer families, exact values derived by hand with the derivation printed, for measures no second tool offers (format and rules in `answers/README.md`), and `answers/lanes.md`, the entries that still have one source, by lane, each with a suggested second source.
- `index.md`, `matrix.md`, `findings.md`, `benchmarks.md`, `references.md`, `not-established.md` (every entry with one source, no reference value, sources that agree only where the answer takes no work, or a reference that checks nothing), `data.md`, `tools/` and `measures/` are generated pages for the Jekyll site. `measures/` has one folder per family (an overview with a section per subfamily) and one page per concept, with a section per measure whose anchor is the measure id.

## Regenerate

```sh
python3 scripts/build.py          # validate data/ against data/schema/ and write every page
python3 scripts/build.py --check  # fail if the data is invalid, a measure is missing from its concept page, an alias does not resolve, or any generated page is stale
```

The generator uses only the Python standard library. Do not edit generated pages; edit `data/` and regenerate.

## Load the data

```python
import csv, json
tools = json.load(open("data/tools.json"))
caps = list(csv.DictReader(open("data/capabilities.csv")))
checked = [c for c in caps if c["state"].startswith("checked")]
concepts = {c["id"]: c for c in json.load(open("data/concepts.json"))}
measures = json.load(open("data/measures.json"))
by_family = [m["id"] for m in measures if concepts[m["concept"]]["family"] == "Centrality"]
```

## Run the oracles

`harness/` holds what the reference values are computed with, but for the tools
themselves, which are installed from locks ("If an index drops a package", below): the
test graphs (`fixtures/`, `fixtures-extra/`, `derived/`), one manifest per
measure area (`manifest/`, each entry naming its parameters, the inputs it
applies to and the tools that compute it; the format is in `harness/README.md`), the oracle scripts (`oracles/`,
Python and R, each tool treated as a black box), the reference outputs they
produced (`golden/<tool>/`, plus `golden-sized/` for the larger graphs), the
sized tier's generators and driver (`sizes/`), the tool locks
(`tools/locks/`) and the runner. This repository is where all of it is
edited: a new measure starts here with its manifest entry and oracle, its
reference outputs come from a hosted run, and the next pack publishes them.

Every tool is installed from a lock (the Ubuntu packages that the R job adds are the exception, below): `tools/locks/main.txt` (the main
Python interpreter), `oracles/envs/NAME.txt` (one isolated environment per
tool), `tools/locks/graph-tool.conda.lock` (an explicit conda lock), and
`tools/locks/r.txt` with `r-packages.txt` (R, every R package and all they
depend on, from one dated CRAN snapshot; `Rscript tools/r_install.R` installs
them and fails on any version or, on Linux, any bytes the lock does not name). An upgrade is a dated change to a lock, followed by a rerun of
the scripts it touches and a review of what moved.

```sh
cd harness
bash tools/oracle_envs.sh           # one isolated Python environment per tool
python3 run_oracles.py              # reruns only scripts whose inputs changed
python3 run_oracles.py --all        # every script
python3 run_oracles.py networkx     # scripts matching a word
```

### Reference files

A reference output, `golden/<tool>/<fixture>/<entry>.csv`, is a `value` header
and one line per row; a line holds one cell, or a group of cells separated by
single spaces, or nothing (an empty group). Since reference format 2
(`golden/FORMAT`; the published packs up to 2026.12.5 are format 1) a cell is either a
finite decimal number or one of four tokens, and nothing else:

| cell | meaning |
|---|---|
| a number | `-1`, `0.5`, `3.0000000000000004`: 17 significant digits |
| `nan` | NaN: the measure's formula has no number here (0 / 0, a variance of zero) |
| `inf`, `-inf` | an infinity (the distance to a node that cannot be reached) |
| `NA` | no value: the measure has none for this element or input (a precondition fails: not a DAG, no cycle, an eigenvector that is not unique, a size the oracle refuses) |

So no number ever stands for a non-number: the area markers of format 1
(-999 for NaN, -1000 and -1001 for the infinities, -1 for NaN in some areas,
-1e9 and -2e9 for an unreachable node and a negative cycle, an empty line for
NaN) are gone, and a genuine -1
or -999 is a number. One codec reads and writes every cell
(`runner/cells.py`): the runner, the harness, the fuzzer and the sized tier
parse with it, and a format-1 pack is still read as it was. A manifest entry
lists the non-numbers its references may hold (`non_numbers: [nan, inf, -inf,
NA]`, none without the key); `scripts/golden_audit.py nonnumbers` fails a
reference that holds an undeclared token, a spelling format 2 does not take
(`NaN`, `Inf`, `-nan`), or a format-1 marker that
`harness/inband_markers.tsv` does not list as not migrated yet (that list may
only shrink), or whose every cell is -1 unless the same list says what the -1
is: a genuine value, the tool's own return, or a marker still to be migrated. The judge matches a non-number only with the same non-number: NaN
only NaN, NA only NA, an infinity only the same infinity, never a number. A
candidate answers NaN and the infinities as doubles, and no value as `null` in
an inline vector (or as the NA bits, a quiet NaN whose low word is 1954, in a
side file); `scripts/marker_migration.py BASE` proves that a rewrite of the
reference outputs changed only the cells that spelt a non-number.

An oracle script is being turned into a unit (`harness/unify.md`): it names
its tool and computes one (entry, fixture), and the loop, the file writing
and the refusals are shared (`harness/unit.py`). A tool with units is also
served over the adapter protocol the runner judges candidates with
(`harness/unit_adapter.py`, `runner/adapters/host.R`), so the same code can
be judged and timed like any candidate (`python3 harness/unit.py candidate
TOOL DIR`, then `python3 -m runner verify --candidate DIR`) and its
reference values written through the protocol (`python3 -m runner emit
--tool TOOL --out DIR`). NetworkX and netrankr are served this way so far.

The sized tier (mid-size and large graphs, `sizes/README.md`) is built by
seeded generators and pinned downloads and regenerated with
`python3 sizes/run_sized.py`.

On GitHub-hosted runners the `oracles` workflow reruns every group of
scripts and compares the outputs with the committed ones (verify), commits
new outputs to a review branch (update), or cuts a pack with every
regenerated output in place and compares it cell by cell with a published
pack (reproduce, `scripts/reproduce.py`).

A script reruns when its own code, the shared helpers, the test graphs, its
manifest or the installed version of the tool it calls change; the input hash
of each script is kept in `golden/.hashes/`. The hash covers what a script can compute with; it leaves out
the sentences of a manifest entry (`reason`, `note`, `call`, ...), its tolerance and its declared
differences, unless the script asks for them or its reading of the entries cannot be followed
(`harness/manifest_reads.py`), and `scripts/unread_keys.py SCRIPT` shows by running it that other text there
changes no byte (for `r_rem.R` and the keyplayer values of `r_resilience.R` with a stand-in for the R package; the
full hosted run at the lock runs the real tools). Scripts whose tool is not
installed are skipped and keep their committed outputs. To compare another
implementation, compute the same entries on the same graphs and compare with
`golden/<tool>/` using the tolerances in each manifest entry and the method
in the "How entries are labelled" page.

### Where a value comes from

`harness/provenance/` lists every reference file with its sha256, the hosted run and job that wrote
those bytes and the last one that computed the value again; `runs/` holds each run's commit and, per
job, the runner image, the processor model and the BLAS kernel, written by the job itself. The page of a
measure links the script and a value file of each tool, and one command follows a value, to its script, the
version of the tool, the runs and how they ended:

```sh
python3 scripts/provenance.py where networkx/karate/betweenness
```

Two exceptions, counted in `harness/provenance/summary.tsv`:

- Of 2,121 of the 119,118 files the run that wrote the bytes is not known: they are older than these records
  (`made` is `-`). A recorded run has computed each of them again and found the same value within the tolerance of a rerun.
- Some jobs named here failed. A job runs many scripts, goes on after one that fails, and the
  update takes what the others wrote; a sized job also fails when one of its values moved. 8,817 files were written in
  such a job, and 8,817 of these were computed again by a job that succeeded. For 2,099 the last job to compute them again failed:
  2,057 of them were written by a job that succeeded, and the other 42 are among the 2,121, so that for these 42
  only their own script is known to have ended well. The check refuses a value of a failed job where neither holds.

The artifacts of a run, with the files as its jobs wrote them, are kept for 14 days, and GitHub drops the log some time
later. After that a run's page still shows its commit and how its jobs ended, but its outputs can no longer be compared with the
listing: what then stands is the listing, the machine and the inputs of each script (`harness/golden/.hashes/`), all written by the
run, and the way to test a value is to compute it again with the locked tools, as above.

`scripts/provenance.py check` runs on every push, without the tools: a value whose bytes are not the
listed ones, an input record that the tree no longer matches (what it covers: above), a generated network that its seed no
longer gives, or a value without a run fails, unless `harness/provenance/pending.toml` names the hosted
update that will bring it. Someone who edits a value and its line together passes this check; the line
then names a run, and rerunning the script is what shows the difference.

### If an index drops a package

Every install from a lock is held to a sha256, so a file that an index withdraws or replaces stops a rebuild
with an error. But it does stop it: this repository keeps copies of the source networks (the release `sized-sources`) and of its
own values and scripts (the packs), not of the tools. Who meets such an error in two years can look for
the same file elsewhere, and its sha256 in the lock proves it is the same; can move that one lock to the
nearest version still served and rerun the scripts it touches, which gives a comparison across versions
and not a reproduction; or can judge against a pack, which needs none of the tools (a published one with the runner of its own release). To rebuild
everything without the indexes, these would have to be kept (sizes of 25 December 2026):

| What | Files | Size |
|---|---|---|
| Python wheels of `tools/locks/main.txt`, `build.txt`, `oracles/envs/` and the runner's and packs' requirements | 418 | 3.1 GB |
| conda packages, graph-tool's lock | 156 | 0.27 GB |
| conda packages, native tools, Linux | 224 | 0.90 GB |
| conda packages, native tools, macOS and Windows (platform checks only) | 224 | 0.94 GB |
| R packages of the snapshot (`r-packages.txt`), and homophily from its commit | 146 | not measured |
| R 4.6.2 for Ubuntu 24.04 (one `.deb`) | 1 | not measured |
| Ubuntu packages the R job adds with apt, which are not pinned but for GLPK and OpenBLAS | | 0.21 GB |
| Java archives of `downloads.txt` | 6 | 0.09 GB |
| the Brain Connectivity Toolbox archive, at one personal file-share address; no licence to publish a copy is known | 1 | not recorded |
| the container that builds these pages | 1 | 0.29 GB |
| GitHub's `ubuntu-24.04` runner image, which cannot be pinned or kept from here; each run records its version | 1 | not measured |

The weakest points are the toolbox archive, the dated R snapshot, which one service keeps, and the runner
image, which GitHub retires. Nothing of this is mirrored today.

## Reference packs

The reference outputs are also published as versioned release assets, cut by
tag (`YYYY.MM.N`): `refpack-TAG.tar.zst` (test graphs,
manifests, goldens, `rows.tsv` with one line per fixture, entry and oracle,
`expect.toml` with row counts, `PACK.json`, `FILES.sha256`) and
`harness-TAG.tar.zst` (the oracle scripts of the same tree), each with a
`.sha256` file. From 2026.12.2 on a third asset, `runner-TAG.tar.zst`, holds
the judge of the same commit: `runner/`, `examples/candidate-networkx/` and
the few files the runner reads elsewhere (`runner/asset_files.txt`), with
`RUNNER.json` and `FILES.sha256`; `PACK.json` names it (`runner_asset`) and
records its sha256 (`runner_sha256`). Extracted into an empty directory
it runs `python3 -m runner selftest` and the example on its own. Builds are
reproducible; `scripts/refpack.py` builds and checks them, and the `packs`
workflow builds each tag twice, compares the bytes, runs the selftest and the
example from the extracted runner asset and publishes the release.

```sh
pip install --require-hashes -r packs/requirements.txt
python3 scripts/refpack.py build 2026.12.6 --commit 89da8a5a4c0d5dfdc96c9cdd18ea3d37d365d1a8 --out dist
python3 scripts/refpack.py verify dist/refpack-2026.12.6.tar.zst
```

Pack 2026.12.6, which the example candidate is pinned to, is not published:
there is no release of that tag to download. Until there is, two ways are open.

- Without a pack: `python3 -m runner verify --candidate DIR` judges by the
  `harness/` of the checkout, with the packages of `runner/requirements.txt`
  installed. That is no gate.
- With a pack built here: the command above builds it from the commit that
  `examples/candidate-networkx/pin.toml` names (many minutes on one core, and
  the checkout must hold that commit: a shallow clone does not). The gate
  refuses an archive whose sha256 is not the one in that file.

The published packs up to 2026.12.5 are in reference format 1, and this runner
refuses them. A run with `--pack` unpacks the whole archive into `pack/` of its
output directory, whatever the candidate implements: about 120,000 small files, 1 GB on a
disk with blocks of 4 KiB. It can be deleted after the run.

What waits for the next corpus release, entry by entry: `packs/NEXT_CORPUS.md`.

## Judge a candidate implementation

`runner/` is the runner that judges an implementation against the reference
pack: planner, executor (one child process per candidate and graph, speaking
JSON lines, with wall, stall and memory limits and a scrubbed environment; a
fetched vector may come back in a side file at the path the runner offers, 8
bytes a value as little-endian IEEE doubles, instead of on a JSON line of at
most 1 GiB; an inline integer a double does not hold exactly, above 2^53, makes
the cell garbage, so such values are sent as doubles),
judge, a selftest of planted faults, and the known-answer catalog. A candidate
is a directory passed as `--candidate DIR` (`candidate.toml` with the command
to start, `entries.toml` mapping manifest entries to the candidate's own call
specs, an optional `overlay.yaml` of rows beyond the public manifest (manifest
entries whose oracle keys `<tool>/<entry>` read another entry's goldens, each
with `only_on`; refused when a key is already public, an oracle key is not of
that form, `only_on` is missing, the pack has no such golden, or the row is held to it
less strictly than the manifest holds that tool: a wider tolerance, another
comparison, or a fixture where the manifest says the tool differs), and `expect/`
with the facts about it: pins of rows that are not value-checked, reasons, row
counts (overlay rows apart, under `[overlay.<fixture>]`, sized rows under `[sized.<fixture>]`), a waiver budget).
`examples/candidate-networkx/` is a
complete example. Python 3.12 or later; dependencies in `runner/requirements.txt`.

```sh
python3 -m runner selftest                                   # every planted fault at its exact outcome
python3 -m runner known --candidate examples/candidate-networkx --base BASE
python3 -m runner verify --candidate examples/candidate-networkx --gate --build example-1 \
    --base BASE --pack dist/refpack-2026.12.6.tar.zst \
    --sized dist/sized-mid-2026.12.6.tar.zst --out EMPTY_DIR
python3 scripts/refpack.py sized TAG --tier mid --commit SHA --sources SOURCES
                                                              # a sized asset, rebuilt from its commit; SOURCES holds
                                                              # the files of the release sized-sources
python3 -m runner verify --candidate DIR --pin                # write expect/pins.tsv after looking at drift
python3 -m runner verify --candidate DIR --pack PACK --pack-sha256 SHA --sized ASSET --write-expect
                                                              # write expect/rows.toml: the pinned pack's plan
python3 -m runner verify --candidate DIR --pack PACK --pack-sha256 SHA --tree-plan harness
                                                              # the tree's plan keeps every pinned row
python3 -m runner verify --candidate DIR --mutate [all|one]   # what the judge cannot see
```

Gate mode reads references only from a pack checked against its sha256 (the one of `pin.toml`), holds
in memory what it judges by from before the candidate starts, refuses filters, `--pin`, `--write-expect` and a
non-empty `--out`, plants thirteen canaries (each must come out at the exact
outcome it was planted for: values at twice and at half their row's
tolerance, a dropped value, a load report that loses a node, an edge or its
degree digest, and the one-sided, partial, waived and undefined rows' faults;
with an overlay, one more on the first overlay row the run passed; with sized
rows, one more on the first sized row the run passed)
and holds the plan to the candidate's `expect/rows.toml`, the plan of the pinned
pack (rewritten when the pin moves). The working tree's plan is held to the
pinned one by `--tree-plan`: a manifest change may add rows, which join
`rows.toml` at the next pin bump, but may not drop one. The pin moves at each
reference pack release; rows added since the pin are judged by the gate only
after that move, and the gate job's summary lists them per fixture until then. What the gate is held
to (`pin.toml`, `entries.toml`, `overlay.yaml`, `expect/`) is read from a protected copy,
`--base BASE` (the merge base's copy of the candidate directory); the gate fails,
naming each file, when the candidate's own copies differ. A change to them goes
through `--accept-expect-change`, which prints their diff for a human to review,
and `expect/budget.toml` caps the rows of each class that is not value-checked.

What a verdict says. A row that passes agreed with the established answer (of an object: it is a valid
answer with the property the entry states, and the entry's `proves` says where that does not show that the
method it is named after made it; on the larger networks, whose references are kept as summaries, one value
among many can be off by more than the tolerance and not show: `runner/JUDGE_YOUR_LIBRARY.md`
says by how much), agrees in part, repeats a tool's documented departure, is valid only (an object with the property asked for,
which one that takes no work has too, `runner/standing.py`), is undecided (the runner's own check stopped), differs as the manifest documents, differs by the candidate's own
declaration, was not judged or was declined, and the last line of a run counts each
apart. It leads with the cells (a measure on a network) and then gives the rows (such a cell against
one source): "gate passes with H of N cells (a measure on a network) held to a value, J not judged,
K declined; of M rows (such a cell against one source) A agreed with the established answer, E lie within the
sampling error of an estimate, which holds no value, R equal a reference that is rounded or coarser
than the measure asks, B agree in part, W repeat a tool's value where the manifest documents
that it departs, which agrees with nothing established,
V valid only, U undecided, C differ as the manifest documents (T of them tested against its stated form,
S inside a stated window, which is no test of the value), D
differ by the candidate's own tested declaration (P% of the rows held to a value, at
most 10% in a pass), E unverified by its author's word, F not judged, G declined by
the candidate" (rows of the candidate's own overlay are apart, in none of these numbers; a part without a cell or a row is left out, and a run
without `--gate` says "verify" for "gate"). A run that fails begins "verify fails: " with the reason and gives the same numbers, the failed cells and rows first. "Agreed" counts the rows
checked by value alone; "in part" are a partial table (its published entries match),
a match on a measure that is one constant everywhere, and a value between two proven bounds.
An answer that equals the one of a tool which departs from the established value there is
counted apart and is no agreement, in whole or in part. A measure whose answer a tool may
estimate from random draws (`runner/catalog/sampling.toml`) is held to its exact side at that
side's precision, unless the candidate says in `entries.toml` `[estimates]` that its answer is
an estimate and from how many draws: then to what those draws allow, value by value, in the sum
and in all values together (`runner/estimates.py`). A row beside an estimate is counted apart
whichever side drew it, and says so where no side is exact. A row the
manifest documents as a tool's departure is held to the established value where the
corpus has one for that graph and measure; without one, to the documented form if
that form reads the candidate's value; a form that reads only the tool, or that
takes in every possible answer, tests nothing: the row is `untested` and counts as not judged, with
or without a pin, for a pin holds a wrong value as well as a right one. A row is declined where the candidate refuses a kind of
input that `expect/declined.toml` says it does not take, with its reason
(`runner/declined.py`): a limitation, as for the tools compared here, so it fails
nothing, and never an agreement, so its share of the rows is printed; a value or
a crash in place of the refusal fails. A
row is not judged where no two sources agree on a value (on the small networks
`harness/one_source.tsv`, written from the corroboration rows; on a mid-size or large
one each cell is worked out from the asset's own references, `runner/verify.py`
sized_sources, the sources of one lineage being one: one source establishes no answer, so a
candidate that differs from it is not wrong and one that repeats it has not
agreed), or where no reference holds the value: the side belongs to
other fixtures (`only_on`), the measure or the tool has no answer there, the
value exists and the reference side does not give it, its search not run at
that size or the tool not taking the input (`runner/catalog/not_computed.tsv`), the stated domain of the measure leaves the
graph out and nothing shows the measure has no value there
(`runner/catalog/outside_domain.tsv`), the row is a bound with an open side
(only the rows of `runner/catalog/bounds_proven.tsv` are held on both sides),
or its tolerance exceeds its reference's spread, so that a constant matches it
too (`cannot_tell`), or the manifest waives any difference there, so that a
value that agrees could not have failed (`cannot_fail`). A candidate's own declaration (`expect/documented.toml`)
names a `reading` the runner tests on every run, a factor or another source's
output (`reading = [{scale = 2}]`, `[{same_as = "networkx"}]`). A factor is not 0
and is one factor for the whole answer: elements that equal the reference and
elements that are scaled do not mix (0 fits both).

What a candidate cannot pass on. Its own declarations explain a difference; they do
not make a pass, whatever its budget allows. The limits are in the runner
(`runner/verify.py` not_a_pass) and no file of a candidate moves them. A run in
which no row failed is still no pass, and exits 3, with `--gate` or without it, when any row rests on its
author's word (a declaration without a reading, with one that tests nothing, or with
one the manifest does not know for that measure: a reading is known when an oracle of
the measure documents that form, or it is `same_as` an oracle of the measure or an
output its blocks name); when more than 10% of the rows held to a value (agreed, or
differing by the candidate's own tested reading) are of the second kind; when no row
agreed with an established answer; or when the candidate declined more than half of
the rows. The line begins "verify does not pass: no row failed, and" ("gate does not pass" in a gate) and gives each
reason with its number. The exit codes of `verify`: 0 the run passes, 1 a row or a check
failed, 2 the run could not be made (usage, references, the candidate's
files) or the runner's own check broke on an answer (`check_failed`: the
runner's error, which says nothing of the candidate), 3 no row failed and one of these limits is passed. A
script or workflow that stops on a nonzero code stops on 3 as on 1; nothing
but 0 is a pass. Before the verdict the run prints the share of the manifest the candidate
maps, by area (a gate says nothing about a measure the candidate left out),
and the budget, pins, declarations and base it was held to, each with its
sha256, and whose they are: the candidate's own unless `--held-by WHO` names
the party that keeps them (the first base, budget and pins of a candidate are
its author's, and nothing in a run can show otherwise). What the manifest lists
and the plan gives no row (a measure not meant for that kind of graph, a reference
tool not run at that size, a measure on a network where no source has a value, which
is therefore not asked) is counted by reason in the line "listed by the manifest
and given no row" and in `summary.json` (`unplanned`, `not_asked`).

How much a candidate that knows nothing can hold is measured: `python3 -m
runner.garbage` answers every small cell (a network of at most 60 nodes and a measure)
that carries a documented difference with a vector that is no answer, pins it and
declares every form there is. No cell may be held on it. The cells left without a
failing row are listed by name in `runner/garbage.tsv`, and a new one fails. They are
1,668 of the 9,758 cells asked. **In these a wrong answer of any kind goes unrefused**,
because no source gives an established value to hold it to, so no answer there is
counted as agreed: it is counted as not judged. By reason: 1,057 have values and no two
independent sources that agree on one (`one_source_differs`); 311 are declared undefined
(`undefined`); 95 were not computed by any source (`not_computed`); 90 belong to a
measure that a tool answers on other networks alone (`only_on`); 71 have sources that
each document their answer as their own (`pinned`); 41 have a declared difference that
nothing tests there (`untested`); 2 have one tool with a value and another that has none
(`one_sided`); 1 is held to a property alone (`property`). The last line of every
`verify` run, passed or failed, says the same of the run itself: how many
of its cells were held to a value and how many were not judged, with the reasons
in brackets, and then how many rows agreed with the established answer.

Sized tier. A candidate whose `pin.toml` has `[sized.mid]` or `[sized.large]`
(tag, commit, sha256) is judged in gate mode on that sized asset too
(`--sized FILE`; `scripts/refpack.py sized` builds it from the commit, and the
packs workflow publishes it with the release): the tier's generated fixtures
and the real networks tied to their pinned source files (the file itself, its
sha256 against `harness/sizes/sources.lock.json`, and goldens that record that
sha256; see `harness/sizes/README.md`), their packed goldens, the manifest and
`harness/sizes/limits.yaml`, checked file by file like a pack. A row is planned
where the admission rule of limits.yaml admits the (entry, oracle) pair at the
fixture's size (a golden recorded for a pair it does not admit is refused and
listed). A golden of at most 1,000 values is compared in full; a longer one is
a summary (length, counts of NaN and infinities, sum, extremes, order
statistics, top values, 256 values at seeded positions and 128 weighted sums, 2 over each of 64
blocks of all values, within the row's tolerance; the sha256 of the canonical text where
the values are whole numbers). A row held by the numbers and not by the sha256 is
`match_summary`, counted apart from `match`: it says how large an error of one value can pass (several
made to cancel in the weighted sums pass with far larger ones). No definition runs at
these sizes, so a row counts as agreed only where two libraries that share no code agree
on the cell; beside one alone it is `one_source`, not judged. A row the oracle skipped (timeout, rejection), or
one over the candidate's own budget (`entries.toml [sized]`, a size per cost
class: `linear = 40000` covers n + m up to 40,000), is `size_limited`: planned,
not run, and capped by `expect/budget.toml [verify] size_limited`. The rows that the
candidate's own limit leaves out count as declined by it, are named with their measures in the report, and
are among the declined rows that may be no more than half of a run that passes. A candidate
cell's wall limit follows its fixture's tier (600 s on the small corpus and the
mid tier, 1800 s on the large tier; `runner/verify.py` WALL_S), never the
candidate's own files. It applies to the call and again to the fetch (each
starts the clock anew); past it the cell is `timeout`.

Pins. A row that is not value-checked (declared undefined, waived, or a partial
table with an unpublished entry) is held by its pin in `expect/pins.tsv`, which
`--pin` writes. A pin of up to 4,096 values and 64 KiB written out holds the
vector itself (`values`, the repr of each value), compared at the row's
tolerance. A longer vector (an enumeration of cliques, k-plexes or cycles can
run to megabytes) is pinned by its length and the sha256 of its exact encoding
(`sha256 LENGTH:DIGEST`: float.hex of each value, NaN and infinities spelt out,
-0.0 as 0), so any change to it, one ulp included, is drift: stricter than the
tolerance, and the file stays small. Either form reads back; a changed value or
relation fails as drift until it is looked at and re-pinned.

## Workflow artifacts

Artifacts of this repository's workflow runs are taken only through
`scripts/artifact.py`:

```sh
python3 scripts/artifact.py fetch RUN_ID ARTIFACT_NAME --out FRESH_DIR [--allow-failed] (--head-sha SHA | --require-main)
```

Every fetch names the commit it trusts: `--head-sha SHA`, the reviewed commit the run must be
of, or `--require-main`, a run of a commit on main. A fetch that names neither is refused, so an
artifact of a dispatch on an unreviewed branch is never taken by default.

It refuses a run from a fork, a run started by a pull request (or any event
but push, schedule and workflow_dispatch), a workflow outside its list and,
without `--allow-failed`, a run that did not succeed. It checks the zip against
the line `artifact-sha256 NAME HEX` that the uploading job prints into its log,
and unpacks plain files only (no links, no paths that leave the directory,
size caps, no execute bits) into a fresh directory outside any repository,
checking `FILES.sha256` where the artifact has one. What it unpacks is data:
nothing from an artifact is ever run, and readers of packs parse data only. A
workflow that uploads an artifact prints that line after the upload; the
`artifact-rule` workflow fails when any other way of downloading artifacts
appears in the repository.

## Cite

```bibtex
@misc{netoracles,
  title        = {net-oracles: a survey of network-analysis software, its conventions, findings and benchmarks},
  author       = {Knapp, Brendan},
  year         = {2026},
  howpublished = {\url{https://github.com/knapply/net-oracles}}
}
```

Cite the individual tools and papers with the keys in `data/references.bib`.

## Analytics

Page views on the website are counted with GoatCounter.

## License

All rights reserved, see [LICENSE](LICENSE). Quotation and citation with attribution are welcome.
