# net-oracles

[![pages](https://github.com/knapply/net-oracles/actions/workflows/pages.yml/badge.svg)](https://github.com/knapply/net-oracles/actions/workflows/pages.yml) [![website](https://img.shields.io/badge/website-knapply.github.io%2Fnet--oracles-2340c8)](https://knapply.github.io/net-oracles/) [![license: all rights reserved](https://img.shields.io/badge/license-all%20rights%20reserved-lightgrey)](LICENSE) [![ORCID](https://img.shields.io/badge/ORCID-0000--0003--3284--4972-A6CE39?logo=orcid&logoColor=white)](https://orcid.org/0000-0003-3284-4972) [![last commit](https://img.shields.io/github/last-commit/knapply/net-oracles)](https://github.com/knapply/net-oracles/commits/main) [![visitors](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fnet-oracles.goatcounter.com%2Fcounter%2FTOTAL.json&query=%24.count&label=visitors&color=2340c8)](https://knapply.github.io/net-oracles/) [![data: JSON + CSV](https://img.shields.io/badge/data-JSON%20%2B%20CSV-0b8a82)](llms.txt)

A neutral, citable survey of network-analysis software: which tool implements which measure, how their conventions differ (normalization, direction, weights, self-loops, ties, defaults, tolerances), which bugs and disagreements were found, and how the tools were benchmarked. It describes other tools only, and every package and paper is cited by a BibTeX key.

Browse it at <https://knapply.github.io/net-oracles/>. Programs can load the data directly; [llms.txt](llms.txt) lists every file, its schema and how the files join.

## What this is for

This repository is a ruler: a neutral public instrument that settles the correct answer for every network measure and then measures any tool against it. Every change to it is judged by five aims:

1. Establish the right answers: run every established tool on a catalogue of graphs, from small known cases to large real networks; cross-check the tools against each other and against exact known answers; explain every disagreement as a convention, a tool's bug, or a value that is not uniquely defined. A value with one source is not yet an established answer.
2. Judge any candidate, including tools not yet tracked, plugged in once through the adapter protocol with no knowledge of any particular candidate: each row agrees within an honest tolerance, differs for a documented reason, or is wrong.
3. Compare the tools with each other: the agreement table and the bugs it finds are products in their own right.
4. Measure speed and memory fairly: one thread against one thread, all cores against all cores, machine load recorded and busy runs refused.
5. Make every claim defensible: pinned inputs, reproducible runs, verdicts traceable to their sources, and planted faults proving every alarm fires.

## How to navigate

- `data/` is the source of truth (JSON and CSV only, with a JSON Schema per file in `data/schema/`):
  - `tools.json`: tools, versions tested, licenses, how each was run.
  - `measures.json`: measures (one per tool function or published quantity), each with a concept, a variant label, a definition and citation keys.
  - `concepts.json`: concepts that group measures (the same quantity, alternative algorithms, options, one tool's function for it), arranged in families and subfamilies; grouping rules in `data/README.md`.
  - `aliases.csv`: every measure id mapped to its concept page and anchor (generated).
  - `capabilities.csv`: measure by tool, with a documented state vocabulary.
  - `conventions.json`: per measure, variant and tool: scope, call, outcome, conventions involved, tolerance.
  - `findings.json`: bugs, disagreements and limitations found in other tools.
  - `benchmarks/`: `method.md` and `results.csv` (other tools' results only).
  - `references.bib`: every cited key.
- `index.md`, `matrix.md`, `findings.md`, `benchmarks.md`, `references.md`, `data.md`, `tools/` and `measures/` are generated pages for the Jekyll site. `measures/` has one folder per family (an overview with a section per subfamily) and one page per concept, with a section per measure whose anchor is the measure id.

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

`harness/` holds everything needed to reproduce the reference values: the
test graphs (`fixtures/`, `fixtures-extra/`, `derived/`), one manifest per
measure area (`manifest/`, each entry naming its parameters, the inputs it
applies to and the tools that compute it), the oracle scripts (`oracles/`,
Python and R, each tool treated as a black box), the reference outputs they
produced (`golden/<tool>/`, plus `golden-sized/` for the larger graphs), the
sized tier's generators and driver (`sizes/`), the tool locks
(`tools/locks/`) and the runner. This repository is where all of it is
edited: a new measure starts here with its manifest entry and oracle, its
reference outputs come from a hosted run, and the next pack publishes them.

Every tool is installed from a lock: `tools/locks/main.txt` (the main
Python interpreter), `oracles/envs/NAME.txt` (one isolated environment per
tool), `tools/locks/graph-tool.conda.lock` (an explicit conda lock), and
`tools/locks/r.txt` (R and every R package, from one dated CRAN snapshot;
`Rscript tools/r_install.R` installs them and fails on any version the lock
does not name). An upgrade is a dated change to a lock, followed by a rerun of
the scripts it touches and a review of what moved.

```sh
cd harness
bash tools/oracle_envs.sh           # one isolated Python environment per tool
python3 run_oracles.py              # reruns only scripts whose inputs changed
python3 run_oracles.py --all        # every script
python3 run_oracles.py networkx     # scripts matching a word
```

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
of each script is kept in `golden/.hashes/`. Scripts whose tool is not
installed are skipped and keep their committed outputs. To compare another
implementation, compute the same entries on the same graphs and compare with
`golden/<tool>/` using the tolerances in each manifest entry and the method
in the "How entries are labelled" page.

## Reference packs

The reference outputs are also published as versioned release assets, cut by
tag (`YYYY.MM.N`) and never rebuilt: `refpack-TAG.tar.zst` (test graphs,
manifests, goldens, `rows.tsv` with one line per fixture, entry and oracle,
`expect.toml` with row counts, `PACK.json`, `FILES.sha256`) and
`harness-TAG.tar.zst` (the oracle scripts of the same tree), each with a
`.sha256` file. From 2026.12.2 on a third asset, `runner-TAG.tar.zst`, holds
the judge of the same commit: `runner/` and `examples/candidate-networkx/`
with `RUNNER.json` and `FILES.sha256`; `PACK.json` names it (`runner_asset`)
and records its sha256 (`runner_sha256`). Extracted into an empty directory
it runs `python3 -m runner selftest` and the example on its own. Builds are
reproducible; `scripts/refpack.py` builds and checks them, and the `packs`
workflow builds each tag twice, compares the bytes, runs the selftest and the
example from the extracted runner asset and publishes the release.

```sh
pip install -r packs/requirements.txt
python3 scripts/refpack.py build 2026.12.1 --out dist
python3 scripts/refpack.py verify dist/refpack-2026.12.1.tar.zst
```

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
that form, `only_on` is missing, or the pack has no such golden), and `expect/`
with the facts about it: pins of rows that are not value-checked, reasons, row
counts (overlay rows apart, under `[overlay.<fixture>]`, sized rows under `[sized.<fixture>]`), a waiver budget).
`examples/candidate-networkx/` is a
complete example. Python 3.12 or later; dependencies in `runner/requirements.txt`.

```sh
python3 -m runner selftest                                   # every planted fault at its exact outcome
python3 -m runner known --candidate examples/candidate-networkx --base BASE
python3 -m runner verify --candidate examples/candidate-networkx --gate --build example-1 \
    --base BASE --pack dist/refpack-2026.12.1.tar.zst --pack-sha256 <sha256> \
    --sized dist/sized-mid-2026.12.3.tar.zst --out EMPTY_DIR
python3 scripts/refpack.py sized TAG --tier mid --commit SHA  # a sized asset, rebuilt from its commit
python3 -m runner verify --candidate DIR --pin                # write expect/pins.tsv after looking at drift
python3 -m runner verify --candidate DIR --write-expect       # write expect/rows.toml
python3 -m runner verify --candidate DIR --mutate [all|one]   # what the judge cannot see
```

Gate mode reads references only from a pack checked against its sha256 and
judges them from memory, refuses filters, `--pin`, `--write-expect` and a
non-empty `--out`, plants thirteen canaries (each must come out at the exact
outcome it was planted for: values at twice and at half their row's
tolerance, a dropped value, a load report that loses a node, an edge or its
degree digest, and the one-sided, partial, waived and undefined rows' faults;
with an overlay, one more on the first overlay row the run passed; with sized
rows, one more on the first sized row the run passed)
and holds the plan to the candidate's `expect/rows.toml`. What the gate is held
to (`pin.toml`, `entries.toml`, `overlay.yaml`, `expect/`) is read from a protected copy,
`--base BASE` (the merge base's copy of the candidate directory); the gate fails,
naming each file, when the candidate's own copies differ. A change to them goes
through `--accept-expect-change`, which prints their diff for a human to review,
and `expect/budget.toml` caps the rows of each class that is not value-checked.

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
statistics, top values and 256 values at seeded positions, within the row's
tolerance; the sha256 of the canonical text where the tolerance is zero or the
mode is partition or sets). A row the oracle skipped (timeout, rejection), or
one over the candidate's own budget (`entries.toml [sized]`, a size per cost
class: `linear = 40000` covers n + m up to 40,000), is `size_limited`: planned,
not run, and capped by `expect/budget.toml [verify] size_limited`. A candidate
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
python3 scripts/artifact.py fetch RUN_ID ARTIFACT_NAME --out FRESH_DIR [--allow-failed]
```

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

Page views on the website are counted with GoatCounter, which sets no cookies.

## License

All rights reserved, see [LICENSE](LICENSE). Quotation and citation with attribution are welcome.
