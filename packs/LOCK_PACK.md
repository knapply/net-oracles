# Cutting a reference pack, and the pack of the lock

The agreement states of `data/capabilities.csv` are judged on a released reference pack, not on the
working tree. This is the whole procedure for replacing that pack. The pack of the lock is cut the same
way, at the lock commit, with the two steps marked **lock**.

A pack is cut from a commit C, and the pins that name it come in the next commit.
So the lock is two commits: C, whose `harness/` is final, and P, right after it, which moves the pins and
regenerates what is judged from them. P changes nothing under `harness/`, and
`scripts/pins.py check --lock` proves that. The records of why a rule or a pin changed stand in `ledgers/`,
which P may change (a pin it moves has its line there); no judge reads them
(`scripts/tests/test_ledgers.py`).

C has to be in the history of `main` when the pack is released (`scripts/release_gate.py` refuses it
otherwise), and need not be there before. A branch may pin a commit of its own: it builds the pack from C
(step 4), judges it and commits P, and the agreement workflow, which finds no release, builds the same bytes
from C. The branch is then merged, never squashed or rebased, so that C and P become part of `main`; the
release (steps 2 and 3) follows. `scripts/pins.py check` fails wherever the pinned commit is not in the
history of what is checked out, so a squashed branch fails on `main`. **lock**: C is on `main` first, and the
steps are taken in order.

1. Choose C. **lock**: `agreement/unpacked_fixtures.toml` is empty or absent, no branch that
   changes `harness/` is waiting, `harness/golden_missing.tsv` lists nothing (from 2026.12.6 on the build
   refuses a pack in which a value, bound or documented row has no reference output), and the version of
   the tag is YYYY.MM.N with N one above the last release.
   Then count, and commit what the count writes as part of C, before anything is judged:

       python3 scripts/corroboration.py count
       python3 scripts/corroboration.py check

   It writes `harness/one_source.tsv`, the cells whose value rests on one source, which the runner reads: it judges no
   candidate by them. The count depends on the values, the manifest and the lineage alone, none of which P
   changes, so the file is final in C and `scripts/pins.py check --lock` holds P to it. A change of
   `agreement/lineage.toml`, `agreement/delivers.tsv` or `answers/` after C moves the count and with it that
   file: it asks for a new C.
2. Verify C. The release gate wants a run of the `oracles` workflow on C itself in which every group of the
   small corpus and the `unwritten` audit succeeded. A push to `main` that touches `harness/` starts one;
   otherwise dispatch it with mode `verify` on a ref that points at C. The gate says whether C has one:

       python3 scripts/release_gate.py C

   **lock**: include the sized tiers (a dispatch with no `groups` runs them; a push does not), and never
   use the `unverified` input.
3. Publish. Dispatch `packs` on a ref that points at C:

       gh api -X POST repos/knapply/net-oracles/actions/workflows/packs.yml/dispatches \
         -f ref=REF -f 'inputs[tag]=TAG'

   It builds every archive twice, compares the builds byte for byte, checks every file against C, runs the
   runner asset on its own, asks the gate, and publishes the release TAG on C. A release is never replaced:
   a mistake costs the next N.
4. Fetch the release's `refpack`, `harness`, `sized-mid` and `sized-large` archives with their `.sha256` files into an
   empty directory DIR. The build depends on C alone, so building there instead gives the same bytes
   (`scripts/refpack.py build TAG --commit C --out DIR`, `scripts/refpack.py sized TAG --tier TIER --commit C
   --out DIR --sources SOURCES` for mid and large, SOURCES holding the files of the release `sized-sources`).
5. Move every pin in one change, in the commit after C or on a branch cut from `main`:

       python3 scripts/pins.py move DIR
       python3 scripts/version_lock.py check     # names each `pack_version` of data/tools.json to add or drop

   `move` also rewrites the command of README.md that builds the pinned pack. When the release is there, say so in README.md
   ("Reference packs"): `scripts/pins.py check` fails while it calls a pack unpublished whose tag exists.
   Drop from `agreement/unpacked_fixtures.toml` every network the pack now holds, and from
   `agreement/stale_waivers.toml` every cell its manifest no longer lists.
6. Judge, and explain everything new:

       python3 scripts/agreement.py judge --pack DIR/refpack-TAG.tar.zst --tables TABLES -v
       python3 scripts/sized_agreement.py judge --assets DIR --tables TABLES

   Nothing is written while a problem stands. A pair that comes out `differs` is a convention (declared in
   the manifest), a tool's defect (a finding of kind defect, named in the reason of the manifest's `differs_on` or in a known key), or a value that
   is not uniquely defined; on the sized tiers the reason goes in `agreement/sized_explained.toml`. A tolerance is never widened for it. **lock**: no pair and no unit is
   `differs`.
7. Regenerate the example candidate's expectations and read the difference before committing it:

       python3 -m runner verify --candidate examples/candidate-networkx --pack DIR/refpack-TAG.tar.zst \
         --pack-sha256 SHA --sized DIR/sized-mid-TAG.tar.zst --write-expect
       python3 -m runner verify --candidate examples/candidate-networkx --build example-1 \
         --pack DIR/refpack-TAG.tar.zst --pack-sha256 SHA --sized DIR/sized-mid-TAG.tar.zst --pin

8. `python3 scripts/build.py`, then the checks:

       python3 scripts/pins.py check             # lock: check --lock
       python3 scripts/agreement.py check --pack DIR/refpack-TAG.tar.zst
       python3 scripts/sized_agreement.py check --assets DIR
       python3 scripts/build.py --check

9. Merge. **lock**: `main` is now P. Run `scripts/pins.py check --lock` on it, then rerun the `bench`
   workflow on P and publish its records, so the timings name the locked commit too.

Between packs a branch may add a network to `harness/fixtures`. `scripts/pins.py check` (workflow
`checks`) fails until `agreement/unpacked_fixtures.toml` lists it:

    [[fixture]]
    name = "real_small_example"
    why = "added after pack 2026.12.6 was cut; no agreement state covers it"
    added = "2026-12-23"

`data/agreement/summary.json` names every such network under `fixtures_not_judged`.

## Networks wanted in the next corpus

They stand in `NEXT_CORPUS.md`, with the entries that wait for one.
