# Mid-size and large fixtures

The main corpus (`fixtures/`) is small so that the exact
definition oracles can run on all of it. This tier repeats the comparison on
networks that only the compiled reference tools can follow:

| Tag | Size |
|---|---|
| `size_mid` | about 1,000 to 10,000 nodes |
| `size_large` | about 100,000 to 1,000,000 edges |

Every fixture also records `"size": "mid" | "large"` and `"m"` (edge rows) in
its `meta.json`; fixtures of the main corpus carry neither (they are the
small tier).

```
gen.py              seeded generators and the fixture list (SPECS)
catalogue.py        the catalogue of real networks: provenance, pins, download,
                    verification, parsers, licence notices (no oracle code)
fetch.py            builds fixtures from the catalogue's verified files (uses gen.py)
sources.yaml        which real networks (and `mirror:`, the one place the copies'
                    base address is written), sources.lock.json their hashes
limits.yaml         which entries run against which oracle, up to what size
sized.py            admission, the packed golden format, the summary comparison
oracle_driver.py    runs an unchanged oracle script on the admitted pairs only
run_sized.py        generates the golden values (the `oracles` workflow runs it)
selftest.py         self-test of the packed format and the summary comparison
r_timed.R           times an R oracle script's calls (run_sized.py --times)
../fixtures-sized/  the fixtures (not committed; rebuilt by gen.py / fetch.py)
../golden-sized/    <oracle>/<fixture>.json.gz, one pack per oracle and fixture
```

## Fixtures

Seeded generators (standard-library `random.Random`, so the output depends
only on the seeds recorded in `meta.json`): G(n, m), Holme-Kim power-law
with triadic closure, microcanonical stochastic block models, several
components with isolates, two-mode, and a dense graph; directed variants
(random orientation with reciprocity for the power-law family), integer and
real weights, and variants with self-loops and repeated edges. Node labels
are shuffled. Tags are computed by `common.structure_tags`, like the main
corpus, so the manifest's `differs_when` / `undefined_when` declarations
classify these fixtures too. The real networks (`sources.yaml`) are used only
where their publisher releases the data into the public domain or under an
open licence (public domain for the US Census Bureau file, CC0 for the
Wikimedia Clickstream, the Open Database License with the Database Contents
License for OpenFlights routes); SNAP data sets state no licence and
Netzschleuder states none for its data sets, so neither is used. The
file hash is pinned in `sources.lock.json`. Nothing downloaded is committed:
a verified copy of each pinned file is published as an asset of the release
`sized-sources` (workflow `sized-sources`, with `LICENCES.txt`: the
attribution and licence notice of each network, which also travels with a
sized asset that holds the network), which `fetch.py` reads before the
source's own address, so a source that republishes a file under the same
address cannot change a fixture.

    python3 sizes/gen.py --list
    python3 sizes/gen.py --tier mid        # build what is missing
    python3 sizes/fetch.py --survey        # licences and sizes on offer

## Real networks in the judged release

A sized asset (`scripts/refpack.py sized TAG --tier TIER --sources DIR`, run by
the `packs` workflow with the files of the release `sized-sources`) holds a
real network next to the generated fixtures only when everything ties it to
its pin; the judge (`runner/sized.py`, `check_asset`) refuses the asset
otherwise:

- the build reads the network only from a copy of the pinned file whose
  sha256 and size are the lock's, and the network it parses to (nodes, edge
  rows, direction, weights) is the lock's (`fetch.build_pinned`);
- the fixture's directory holds that file as `source.raw`; its sha256 and
  size must be the pin's, its `meta.json` (`pinned_source`, `source_sha256`,
  `spec`, counts, url, licence) must agree with the pin, and `edges.csv` must
  have the pin's number of edge rows;
- every golden pack of the fixture records `source_sha256`, the sha256 of the
  file its values were computed on (`run_sized.py` writes it; a pack that
  names another file, or none, is discarded and recomputed there, never
  extended), so a value computed before a source republished its file is
  refused;
- `sizes/sources.lock.json` and `LICENCES.txt` are in the asset (with the
  OpenFlights attribution and the ODbL / DbCL notice).

A network the build cannot tie like this is left out of the asset and listed
with its reason under `excluded_real` in `SIZED.json`. A mirror file is never
trusted by its name: it is hashed against the lock.

Which oracle runs on which real network is decided by the admission rule
below, like any other fixture: a network above an oracle's hard limits or
budget gets no row for it, and an oracle that times out or rejects the
network is recorded as skipped with the reason. `real_large_clickstream_plwiki`
(339,588 nodes, 965,527 edge rows) is within the 400,000 node limit of the
oracles enabled for the large tier (raised from 300,000 on 9 December 2026
to admit it); its size (n + m about 1.3 million) is inside their linear
budget and outside the path and dense budgets, so it is compared on the
linear-cost functions only.

### The catalogue boundary

Everything about the real networks themselves lives in `catalogue/` (the
package) and in the two views it generates, `sources.yaml` and
`sources.lock.json`:

- `catalogue/entries/<id>.yaml`, one file per network, keyed by fixture id:
  provenance, licence with its evidence, derivation, graph facts, tags and
  coverage cells (`catalogue/SCHEMA.md` is the frozen schema; `schema.py`
  validates it);
- the code that fetches, bundles, pins, reads and verifies those files
  (`evidence.py`, `requests.py`, `pin.py`, `bundle.py`, `readers.py`,
  `graph.py`, `tags.py`, `mirror.py`, `views.py`).

The package imports nothing of the oracle or judging code (a test checks
this); `fetch.py`, `gen.py`, `run_sized.py`, `scripts/refpack.py` and
`runner/sized.py` are its consumers. It can therefore move to a data
repository of its own: mirror copies are named
`<id>-<first 16 hex of the sha256>.raw` whatever hosts them, fixture ids and
`fixture_sha256` hash only the graph, never the host, and only `mirror:` in
`sources.yaml` names the host, so a move changes that address alone (ids,
sha256 values and goldens stay). New per-network fields belong in the
entries, never in the oracle code; edit an entry and rerun `views.py`, never
the views.

### Real networks in the small corpus

Small catalogue entries become committed fixtures (`harness/fixtures/<id>/`,
edges.csv and meta.json in the corpus format) through
`fetch.py --small --sources DIR`, built from their verified mirror units;
`fetch.py --check-small --sources DIR` rebuilds them and fails on any
difference. meta.json records the catalogue id, `fixture_sha256`, the licence
and the source file's sha256. Every adopted licence is committable (CC0, public domain, US Government works,
CC BY, ODbL, MIT, and the others the catalogue records); the licence notice of
each committed fixture is written beside them in `harness/fixtures/LICENCES.txt`
by the same code that writes the notice of the mirror (`mirror.py --licences`),
and `--check-small` fails if it differs. ODbL data keeps the ODbL notice.

Writing a fixture is not admitting it. The small corpus runs every oracle
script on every fixture, and several scripts assume what the hand-made
fixtures give them: exact exponential searches (feedback sets, exact tours)
are excused per fixture by `undefined_on` lists in the manifests, and the
weighted path, role and core scripts divide by weights or refuse negative
ones. A real small fixture is committed once its manifest entries and those
scripts take it; until then `--check-small` lists it as not admitted.

The NCBI Hominoidea clade (`taxonomy_hominoidea`) stays out of the corpus: its
tree has nodes with 11 leaf children, so its automorphism group is far too large
for the scripts that enumerate it (pynauty, the definition and the NetworkX
automorphism scripts run past 40 s per measure and the nauty job did not
finish), and its exact searches and simulations time out as well; admitting it
would mean declaring most of its measures undefined.

## Which entries run where

`limits.yaml` decides, per (entry, oracle) and fixture: the oracle must be
enabled for the tier; the function its `params` call (`params.fn`) needs a cost class
(`linear`: n + m, `paths`: n * m, `dense`: n); the fixture must fit the
oracle's budget for that class and its hard limits (`max_nodes`,
`max_edges`). Functions the file does not list do not run at these sizes;
add them with the class that describes their cost. An entry's oracle block
may tighten this with `size_limit: {nodes, edges, nm, n_plus_m}` and a
`size_reason`. The definition oracles are
never enabled: they are exact and slow by design.

When a tool times out or rejects an admitted input, the runner records the
entry as skipped with the reason in the pack, so a comparison can count it as
**size-limited** instead of "not run": a missing golden value without such a
record is a gap.

## Golden values

One gzip JSON pack per (oracle, fixture) in `golden-sized/`. A vector of at
most `FULL_MAX` (1,000) values is stored in full. A longer one is stored as
a summary (`sized.py` documents the fields): length, counts of NaN and
infinities, sum, extremes, order statistics, the largest values, 256 values
at seeded positions (the positions depend only on the length, so the
vector of another implementation is sampled at the same places), and, for
integer vectors, partitions, and clique lists, a SHA-256 of the canonical
text. Another implementation agrees with the summary when it is within the
entry's tolerance (`sized.summary_agree`), and exactly where the tolerance is
zero. A floating-point vector above `FULL_MAX` is also held element by
element at the entry's tolerance by seeded random projections over 64 blocks
of positions (`proj`) and by the exact positions of NaN and infinities
(`nonfin`): values at the wrong nodes, or one error at an unsampled position
that is large beside the tolerances of its block, fail. Several errors made to
cancel in the sums of a block pass. A summary written before `proj` existed has none
and is judged by the statistics and the sample only until its pack is
regenerated by an update. NA, no value, is counted with the NaN and told from
it by `na` and `nas` (how many, and the places); a full vector lists the places
in `na`. A pack written before that spells both as null: what its entry declares
(`non_numbers`) then says which it is, and where that declares both, the judge
does not judge an answer with an NA (`runner/sized.py` `na_apart`).

## Running

    python3 sizes/gen.py --tier mid                   # build the fixtures (fetch.py for the real ones)
    python3 sizes/run_sized.py --tier mid --dry-run   # the admitted (entry, oracle, fixture) pairs
    python3 sizes/run_sized.py --tier mid --oracle networkit --jobs 4 --max-minutes 100
    python3 sizes/selftest.py                         # the packed format and summary comparison

Run from `harness/`. `run_sized.py` runs every oracle script unchanged, one
fixture at a time, restricted to the admitted pairs (`oracle_driver.py`
narrows the manifest loaders; R scripts get a scratch tree with a narrowed
manifest). A chunk that fails or runs out of time is split in halves until
the entry at fault is isolated. The run resumes: pairs already in a pack are
not computed again unless `--force`.

On GitHub-hosted runners the `oracles` workflow runs the tier in groups
`sized-ORACLE-TIER` (scripts/oracle_jobs.py lists them; a group that
`hosted_shards` in limits.yaml names runs as N jobs `sized-ORACLE-TIER-KofN`,
each on its share of the tier's fixtures, `run_sized.py --shard K/N`, with the
measured reason there): each builds the fixtures of its tier, regenerates every value the committed packs hold into
an empty directory (`NETORACLES_GOLDEN_SIZED_DIR`, `--known golden-sized`:
pairs that timed out before are not retried) and compares the new packs with
the committed ones (`scripts/reproduce.py`). In update mode the new packs are
committed to a review branch like every other reference output.

## Pairs without a value

A pair the plan admits and that ends without a value is recorded in the pack (`skipped`) with its reason:

- `declined: SCRIPT FUNCTION: CONDITION`: the script gives no value on such an input. `oracle_driver.py`
  asks the cell a second time under a profile hook and names the test in the script that returned nothing; an
  R script says it itself (`decline()` in `harness/unit.R`).
- `rejected by the tool: MESSAGE`: the tool's own error, as the script reports it.
- `no result within ...`, `out of memory`: past the tier's limits.
- `not planned: WHY`, `not attempted`: the plan, or the job's time budget.
- `unexplained`: the script ran to its end, wrote nothing and said nothing. This is an error and fails the
  group (`run_sized.verdict`), like a script error and an error of the tool that nothing caught.

`scripts/golden_audit.py sized` holds the committed packs to this in the checks workflow, and holds the values
an update kept from the pack before instead of computing them to the list `carried.tsv`, which may only shrink.

## When a sized difference blocks

A difference fails its group, like one of the small corpus. The sized tier has blocked since 24 December 2026.
Before that the file `harness/sizes/STAGE` (`non_blocking_until: STAGE` and a reason) held its differences back,
counted and listed; a file of that name would do so again, and hold nothing else: a failed regeneration, a pair
without a reason and the small corpus are never held. The hold could go when all of these were true:

1. every pack was regenerated by the scripts of the same commit (`oracles`, mode update, every `sized-` group,
   merged), so that every float summary holds its projections;
2. `scripts/golden_audit.py sized` finds no pair without a reason;
3. a verify run of every `sized-` group on that commit or a later one reports no difference, or each one it
   reports is declared in the manifest (`undefined_on` where the tool has no one answer on the network, a
   `size_limit` where it does not finish in time) with its measurement, not with a wider tolerance.

Run 51437316063 (update, all 21 `sized-` groups) regenerated every pack and reported 9 differences, all of igraph
on 4 networks: the leading eigenvector divisions of mid_plc_und_5000, real_mid_clics3 and real_mid_string_ecoli,
where the largest eigenvalue of a community's modularity matrix is repeated, so the division follows ARPACK's
random start (the script declines such a network by that rule: `leading_division` in `harness/oracles/r_groups.R`),
and HITS on real_mid_house_session, an undirected bipartite
network, where no entry of HITS has one answer (`sized.no_one_answer`; such pairs are no longer planned).

A difference found after that is handled as in 3, and never by putting the file back without a reason that
names the run and the pairs.
