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
fetch.py            real networks (licence checked, hash pinned)
sources.yaml        which real networks, sources.lock.json their hashes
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
classify these fixtures too. Real networks come from
[Netzschleuder](https://networks.skewed.de) (Peixoto 2020) and are used only
when the data set's stated licence is CC0, public domain, or CC BY without a
non-commercial or no-derivatives clause (`fetch.ALLOWED`); the file hash is
pinned in `sources.lock.json`. SNAP data sets state no licence and are not
used. Nothing downloaded is committed: a verified copy of each pinned file is
published as an asset of the release `sized-sources` (workflow
`sized-sources`), which `fetch.py` reads before the source's own address, so
a source that republishes a file under the same address cannot change a
fixture.

    python3 sizes/gen.py --list
    python3 sizes/gen.py --tier mid        # build what is missing
    python3 sizes/fetch.py --survey        # licences and sizes on offer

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
zero. For a floating-point vector above `FULL_MAX` this is
a statistical check plus a seeded sample, not an elementwise one: the price
of keeping the repository small.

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
`sized-ORACLE-TIER` (scripts/oracle_jobs.py lists them): each builds the
fixtures of its tier, regenerates every value the committed packs hold into
an empty directory (`NETORACLES_GOLDEN_SIZED_DIR`, `--known golden-sized`:
pairs that timed out before are not retried) and compares the new packs with
the committed ones (`scripts/reproduce.py`). In update mode the new packs are
committed to a review branch like every other reference output.
