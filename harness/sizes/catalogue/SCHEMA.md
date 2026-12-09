# Catalogue schema (frozen 9 December 2026)

The catalogue lists every real network the reference corpus uses or will use, with where each
file comes from, under which licence, how it becomes a graph and what the graph is for. One
YAML file per network, `entries/<id>.yaml`; `schema.py` checks every rule below
(`python3 schema.py`), `tests/` hold the checks of the checker.

## Ids

- `id` = `<origin>_<tier>_<slug>`: origin `real` (observed or realistic synthetic data) or
  `gen` (generated); tier `small`, `mid`, `large` or `xlarge`; slug `[a-z0-9_]{1,40}`. The
  file name is the id.
- An id is never changed and never reused, whatever happens to the entry (excluded and
  retired entries stay in the catalogue).
- `variant` (`v1`, `v2`, ...) changes with any change of meaning: another snapshot, subset,
  threshold or reading. The fixture key is `<id>@<variant>`; a replaced variant stays as an
  entry with `status: retired` and `retired_by`, with its pins, so earlier results still
  resolve. (In this repository one entry holds one variant; a second variant gets the same id
  in a new file only when the hosting layout supports it; until then a change of meaning takes
  a new id.)
- `derivation.fixture_sha256` is the content address of the graph (below). Same files, same
  reader version: same address. A repin or a reader change that moves it needs a new variant.
- The tier is frozen into the id. If tier limits move, `tier` may change with a
  `tier_history` record (`{from, to, date, reason}`); the id does not.

## Fields

| field | content |
|---|---|
| `id`, `variant` | as above |
| `status` | `adopted` (in the catalogue, licence confirmed), `gated` (licence not yet confirmed: never built into a release), `excluded` (not open or not confirmable: `exclusion_reason` says why; never built), `retired` (replaced variant) |
| `judged` | `now` (reference values computed for the coming release), `after_lock` (adopted, judged after the harness lock), `never` |
| `reference` | `oracle` (values checked against the reference tools) or `regression` (xlarge: values recorded to detect change, not oracle-checked) |
| `origin` | `real`, `realistic_synthetic` (with prefix `real`), `generated` (prefix `gen`) |
| `title`, `domain`, `tier`, `tier_history` | description; domains from the list in `schema.py` |
| `source.publisher`, `landing_url`, `version`, `doi`, `snapshot_date` | provenance of the release used |
| `source.files[]` | every raw file: `name` (what the reader calls it), `url`, `sha256`, `bytes`, `retrieved` (date), `mirror` (`<id>-<sha16>.raw`, single file); a repin adds `previous_sha256`, `repin_reason`, `repinned` |
| `source.bundle` | for several files: the mirror unit, a deterministic ustar archive of the verbatim files (`bundle.py`): `format`, `sha256`, `bytes`, `mirror` |
| `licence.spdx` | SPDX id, or `LicenseRef-US-Government-Work`, `LicenseRef-CC-BY-unversioned`, `LicenseRef-Public-Domain` |
| `licence.statement`, `attribution`, `citation_keys`, `notices` | the licence in words, the attribution to give, BibTeX keys, notices that must travel with the data (ODbL, NCBI disclaimer) |
| `licence.share_alike` | true exactly for share-alike licences (ODbL): derived fixture files keep the licence and notice |
| `licence.evidence_url`, `more_evidence_urls`, `evidence_quote` | where the licence is stated and the exact words |
| `licence.evidence_sha256`, `evidence_retrieved`, `verified` | sha256 of the page as fetched, when, and the date the quote was found on it (`pin.py` sets them only when the quote is on the stored page) |
| `derivation.converter`, `converter_version`, `params`, `steps` | the reader (`readers.py`), its version, its parameters, and what it does in words, in order |
| `derivation.fixture_sha256` | content address of the canonical graph |
| `graph` | measured from the reader's output, never typed in: `nodes`, `edge_rows` (repeats and loops counted), `directed`, `weights` (`name`, `type` integer or real, `min`, `max`, `zeros`, `negatives`) or null, `layers` (names) or null, `modes` (`sizes`, `hyperedge_mode`) or null, `node_attributes`, `edge_attributes`, `id_kind` (integer or string), `tags` |
| `coverage_cells` | the only hand-written list: the coverage-matrix cells the entry is in the catalogue for; each must be one of the computed `graph.tags` |
| `exclusion_reason`, `notes`, `oracle_notes`, `retired_by` | as named |

An adopted entry needs an open licence (public domain, CC0, CC BY without NC or ND, ODbL with
its notice, MIT), the evidence quote found on the evidence page, and an attribution. An entry
judged now also needs every file pinned, the mirror unit pinned, a reader at the recorded
version, `fixture_sha256` and the graph block.

No field may name the hosting repository's paths, workflows or tools (`schema.py` refuses
them): the catalogue moves to a data repository of its own unchanged.

## Canonical graph (what `fixture_sha256` hashes)

`graph.py`: UTF-8 (NFC), LF, no BOM, tab separated. `nodes.tsv`: `index`, `id` (as
published), `type` for two-mode, then node attributes in name order. `edges.tsv`: `source`,
`target` (ids), the weight, then edge columns (`layer`, `time`, others) in name order; rows in
source order with repeats and loops kept. Numbers as Python writes them (int as is, float by
shortest round trip). `fixture_sha256` = sha256(`canonical graph 1\n` + header JSON + `\n` +
nodes.tsv + edges.tsv), the header naming direction, weight, columns and modes. Tags and counts
are not hashed: a new tag definition never moves a content address.

The judged fixtures hold what the fixture formats hold (edge list, one weight, node modes):
layers, times and other columns stay in the canonical graph.

## Tags

`tags.py`: the structure tags (a verbatim copy of the harness's `common.structure_tags`, the
vocabulary of `differs_when` / `undefined_when`) plus one coverage tag per property of the
coverage matrix, each with its threshold in `tags.COVERAGE`, plus `size_<tier>`.

## Views

`views.py` writes from the entries: `../sources.yaml` and `../sources.lock.json` (the sized
networks, in the shape the sized build and the judge read; the `mirror:` line of
`sources.yaml` is the one place the mirror's base address is written and is kept),
`catalogue.lock.json` (every pinned entry: mirror unit, files, fixture_sha256) and
`CATALOGUE.md` (the adopted list). `views.py --check` fails when a view is stale.
