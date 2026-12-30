# Documented differences, held to what they declare

A manifest oracle block may say that the tool's value differs from the established one, by a
convention of the tool or a defect in it: `differs_when` (fixture tags), `differs_on` (fixtures),
with a `reason` in words. A row such a block covers is `documented`, and every lane used to stop
there: the agreement lane called any differing pair with a documented side `documented`, the verify
lane passed any candidate value on a waived row once it was pinned, and the fuzz triage called any
disagreement on a tagged graph `documented`. The reason said which difference was meant; nothing
tested that the difference found was that one. A wrong value under a documented tag was a
convention.

This file is the design that closes that. It has four parts: a declaration states what the tool
returns in a form a judge can test (`expect`); a declaration by tag must be seen to differ
(`witness`); a declaration that covers every fixture says why (`everywhere`); and what cannot be
tested yet is counted in a list that may only shrink.

## 1. `expect`: what the tool returns under its convention

`expect` is a list of forms beside `differs_when` / `differs_on` (runner/declared.py, the one
implementation all lanes read). Write t for the block's own value and x for the established value
(the definition oracle's, or another side that has one).

| form | meaning | use |
|---|---|---|
| `scale: k` | t = k x, one factor for the whole output; k is neither 0 nor 1 | another normalization (ordered pairs counted twice: `scale: 2`) |
| `within: {rel, abs}` | t[i] within that distance of x[i] | a tool's own rounding or stopping error, with its measured size; `within: {abs: 0.0038, only_on: [real_small_activsg200]}` holds on the networks listed and is no form on any other |
| `values: [c, ...]` | t[i] is one of the constants, where x[i] is no value | a degenerate case the tool fills in (0 for the closeness of a node that reaches nobody) |
| `values: {is: [c, ...], at: PLACE}` | t[i] is one of the constants, at the place named (runner/places.py) | a constant that is due where x has a number: inf for the eccentricity of a node that does not reach every other |
| `ge: true`, `le: true` | t[i] never below, never above x[i], and both within the measure's range (harness/value_ranges.tsv) | a search that stops early |
| `permutation: true` | t is x in another order | the same values, listed in the tool's order |
| `instead: [c, ...]` | t is exactly this whole output, whatever the length of x | a marker the tool's script writes in place of a list (`instead: [-1]` where NetworkX raises) |
| `same_as: NAME` | t equals another reference output on the fixture | a named alternative oracle: a second tool of another library with the same convention (`same_as: sna`), or the definition evaluated under the tool's convention as another entry (`same_as: definition/density_simple`, or a reading of harness/manifest/readings.yaml, section 5); `2 * networkx` is twice that output, for a tool with two conventions at once |
| `property: CHECK` | t is a valid answer: the object check CHECK (runner/objects.py) passes on t and the graph | an answer that is not unique (`property: st_coloring_valid`): it reads no x, so it is tested where no established value exists; an answer that takes no work and has the property too (one group for all nodes) is no evidence of the difference (runner/standing.py); a check of runner/tool_rules.py works out what the tool gives under its own convention (`property: betweenness_tnet`) and is met by that value alone |

A one-sided form on numbers alone would take a modularity of -7 or a clique of -3 nodes for a search that stopped
early, so it also holds the range the definition gives the measure, its ends evaluated for the graph
(runner/ranges.py: `n - 1`, `m`, the sum of the weights). A block with `ge` needs a high end in
harness/value_ranges.tsv, one with `le` a low end; scripts/declared.py refuses it without.

A bound that one network's conditioning calls for says nothing of the others the block covers by a tag, so it lists its
networks (`only_on`). harness/check_manifest.py holds that the difference covers each of them and that every other network it
covers keeps a form; scripts/declared.py check that on each the tool differs by more than the row's tolerance, by no more
than the bound, and fits no other form of the block.

A constant is excused only where the convention writes it. At any other element it is wrong, as another number is: a
0 for the mean distance of a network whose nodes are joined, or for the connectivity beside a cut that fails its check. The
places: no `at`, the elements where x has no value; `{established: c}`, the elements where x is the number c (`nan`
for a ratio 0 / 0 that the entry takes as 0); a list of positions among the numbers of the answer, from 0 (the second number of
`connectivity, check`); or a rule read from the network, `nodes_not_reaching_all` and the others of RULES in
runner/places.py. Every declared constant of the manifest has such a place; none is taken at its word. Two blocks name
a position and no cause, because none can be told beforehand: the second check of nx_kernighan_lin_valid (whether a heuristic stops
before the best exchange) and the counts of vf2pp_iso, where a search misses every mapping on the networks its tags name.
scripts/declared.py plants each block's constant where none is due, on a network of the corpus that has such an element and on a
made one, and fails where that passes.

`scale` is read for the whole output: either every element is k times its x[i], or none is, so an output in
which some elements equal x and others are k times x fits neither (0 fits both). `within`, `values`, `ge` and `le`
are element forms: the vectors have the same length, and each element must equal x[i] (or k x[i]) within the
comparison's tolerance or fit one of the element forms listed. The other four are vector forms. A value passes when it equals x, fits a vector form, or fits element by element;
otherwise it "fits neither the established value nor the declared convention" and is refused.

What a form means depends on how the entry is compared; where it has no one meaning it is refused
(runner/declared.py FORMS_OF, held by harness/check_manifest.py):

| compare | forms |
|---|---|
| `values`, `ge`, `le` | all of them (a bound entry is a plain vector) |
| `sorted` | `scale` and `within`, position by position of the two sorted lists; `same_as`, `instead`, `property` |
| `sets`, `partition` | `le`: every group of t lies inside a group of x (a finer partition; parts of the established sets); `ge`: every group of x lies inside one of t; `same_as`, `instead`, `property` |
| `distribution` | `same_as`, `instead`, `property` |

The three ways the task of making a difference checkable can be met map onto the forms: a
transform of the established value (`scale`, `within`, `ge`, `le`, `permutation`), a named
alternative oracle (`same_as`), and the tool's own committed value with the relation it must
satisfy (`values`, `instead`, and every form: the tool's value is its reference output in harness/golden/,
pinned by the pack, and the form is the relation).

An `expect` narrows a waiver without moving its tags: `differs_when: [loops]` with `expect:
[{values: [0]}]` no longer excuses any difference on a graph with a loop, only a 0 where the
definition has no value.

`same_as` between two tools is weaker than a transform: it shows that two independent
implementations return the same convention value, not what that value is. It is still a test a
wrong value fails, and it is the only one available where the convention is another reading of the
input (parallel edges collapsed, loops dropped) until the definition oracles are run on that
reading (section 5).

## 2. Where each lane applies it

- **Forms that excuse too much (scripts/excuses.py check, in the same workflow).** `within` as wide as the
  measure's range takes every value and is refused. `ge`, `le` and a `within` of 1e-3 or more take many wrong
  values: the reason must say, after the words "No closer form:", why no rule gives the tool's value. The same
  script refuses a value called undefined that a limit of size or time kept us from computing
  (runner/catalog/not_computed.tsv), and a tool that stands as the reference where the definition has no answer.
- **Reference outputs (scripts/declared.py check, in the `checks` workflow).** For every
  declaration and every fixture it covers, the block's committed output is compared with the
  established value there (the definition's when it has one, else every other value side of
  another library). Where they differ and the block has an `expect`, it must hold; where no
  established value exists, `property` and `same_as` a reading are tested on the tool's output alone.
  This is the
  check that the tools do what the declarations say.
- **A rule for what the block leaves open (runner/words.py), in every lane below.** A block without an `expect` says in
  words how the tool differs. Where a rule can be made of the words it is asked: one that works the answer out finds it right
  or wrong; one that knows only what every answer has (a range, a shape, a sum) refuses and finds nothing right. What a
  rule refuses is `differs`; what it does not decide stays at its word and is counted so. The same is asked of a value that
  passes by a `within` of more than a thousandth of itself: such a distance is a window and no test, and is
  called one unless a rule finds the value to be an answer of the method. The page "How entries are labelled" lists both kinds,
  with the blocks that have no rule.
  One block with an `expect` has a rule too: the reading of JGraphT's transitivity (`definition/transitivity_as_jgrapht`) has no value where two nodes
  of a triangle have the same least degree, for there the tool's value can change from run to run (F172). The fuzz then holds it to the values that
  the orders of these nodes give, one order for all triangles, as the tool keeps one (3,000 runs on a network that tells the two apart). In a group of
  more than 12 such nodes the orders are not followed, each triangle chooses by itself, and more values pass than the tool can give.
  The rule of sna's autocorrelation models asks how much the logarithm L of the likelihood still gains uphill from the rho given, on either side, over |L| + 1: up to
  1.5e-8 the answer is right, a peak more than 1e-5 above on one side refuses it, and between them, or where it rises without an end, the side stays
  at its word. A change of less than 1e-10 is rounding and no way up or down, so that the verdict is the same on every processor. The bounds come from 4,707 fits of sna 2.7.2: those that end
  at a peak have at most 1.3e-7 left (the next 1.6e-8, half of them below 1e-12), and the only others are seven that never leave the start at 0, where
  the slope is 0 and 0 is no peak: four are refused, with 0.07 to 0.6 left to a peak, and three have a side that rises without an end and no peak far above. So a rho near a peak is not refused: of the fits on the fixtures,
  moved by 0.01 with the numbers that belong to it, 30 of 72 are undecided, moved by 0.05 none. The rule does not choose between peaks: a rho past a pole
  with a lower likelihood than a peak inside (-1, 1) has, as on two triangles and a node apart (F482), passes as the documented difference, on a network
  of the fuzz as on the fixtures.
- **Agreement lane (scripts/agreement.py, as_declared).** A differing pair with a documented side
  is `documented` only if that side's `expect` holds against the other side (both sides
  documented: either's, or element by element one of the two). Refused, the pair is `differs`
  (or `known`, if a known key explains it), and the unit is not a `convention`. A form whose reading has
  no reference output, or whose property is not decided, documents nothing: the pair is `untested` and names it. A
  form that reads the tool's value alone (`same_as`, `values`, `instead`, `property`, a direction) says nothing of the
  other side; where no other source judges that one, the pair is `other_unjudged`, counted apart and listed per entry
  in data/agreement/unjudged.csv (runner/pairs.py, one rule for this lane and the fuzz triage). A pair whose side
  states its difference in words that no rule judged is `not_judged`, on the large networks also where the form cannot be
  asked, and so is a pair of seeded searches whose law rounding decides there (runner/rounding.py): the detail says which, and
  no `convention` rests on such a pair. The blocks of a
  pack cut before `expect` existed have none and are judged as before; the reference outputs of
  the tree are held by scripts/declared.py meanwhile.
- **Verify lane (runner/verify.py, settle).** The reference of a waived row is the tool's value t.
  A candidate that follows the tool matches it. Any other is held to the established value x of the
  same graph and measure (the definition's, or else a side that documents no difference): equal to
  it, and t shown to stand in the declared relation to it (`same_as` with the named output read from
  the pack), the row is documented and `tested`; equal to it with the relation not shown (no
  `expect`, a named output missing) it is documented and `untested`; not equal, it is
  `mismatch.value`, whether or not it is pinned. Where no side gives an established value, the
  candidate's vector stands as x in the forms that read it (`scale`, `within`, `ge`, `le`,
  `permutation`), a `property` is asked of the candidate's own answer on the graph (a necessary
  condition: `property`, never `tested`), and a form that reads t alone (`values`, `instead`,
  `same_as`) or that takes in every value of the measure's range (`within` an absolute 1 for a
  coefficient, a `ge` from the low end) tests nothing: the row is `untested`, held by its pin.
- **Fuzz triage (fuzz/triage.py, as_declared).** On a generated graph that carries a tag of
  `differs_when`, a disagreement is `documented` only if the `expect` holds there; otherwise it is
  `differs` and goes to the known keys, and an unexplained one fails the run. `same_as` reads the
  named oracle's value on the same graph; where it did not run the pair is `untested`, never documented, and the
  summary names the reading. A `property` is asked of the tool's answer on the graph, in this lane and in the
  agreement lane. The other side is judged as there, `other_unjudged` where nothing does.

Blocks without an `expect`, `pending_on` cells, partial tables and seed distributions are taken at
their word in every lane, as before.

## 3. Tags that must be seen to differ: `witness`, `everywhere`

A `differs_when` declaration covers every graph with the tag, in the corpus and in the fuzz lane.
scripts/declared.py fails on one whose output agrees with the established value on every tagged
fixture that has one: such a waiver is wider than any difference shown. The ways out:

- narrow the tags, or list the fixtures in `differs_on`;
- drop the declaration (the text stays as a `note`);
- name a `witness`: a graph of fuzz/cases/ that carries one of the tags and on which the
  difference shows. The fuzz lane runs every case graph for the entries that name it
  (fuzz/run.py case_entries) and fails when the oracle does not differ there, documented by its
  own block (fuzz/triage.py check_witnesses), so the witness is proved again on every run.

A block whose `differs_when` or `undefined_when` names both `directed` and `undirected` covers
every fixture there is. It needs `everywhere`: a sentence saying why no narrower set exists (ties
that no tag marks; a heuristic with no definition to evaluate).

A heuristic, or a problem with several right answers, still has one answer on some networks: no two
gains tie on the way, there is one maximum matching, one embedding. There every correct implementation
must return it. The definition block then lists those networks in `only_on` and gives the value, and the
tool's block lists the ones it is held to in `held_on`: the tags do not cover them, and a disagreement is
an error of the tool, not its convention. Both lists are found by the rules of harness/forced.py and held
to them (`python3 scripts/forced_answers.py check`, scripts/tests/test_forced.py); a tool that differs on such a
network is listed in `differs_on`, with what it does.

## 4. What is not checkable yet

A declaration without an `expect` has no form to check. Most have a rule in runner/words.py that the lanes ask
(section 2); those with none are named there with the reason (`NO_RULE`), and a test refuses a block with neither. Each
is listed in harness/declared_unchecked.tsv (entry, oracle, scope), and harness/declared_pin.toml holds the number of lines. `check` fails on a declaration
that is neither checkable nor listed, on a listed one that is checkable by now, and on a count
above the pin; a count below it asks for the pin to be lowered. A new declaration therefore comes
with an `expect`.

## 5. What the unchecked declarations wait for

Most of them are of three kinds.

- **Another reading of the input.** The tool collapses parallel edges, drops loops, ignores
  weights or reads the graph as undirected, or takes another formula. The form is `same_as:
  definition/ENTRY_as_TOOL`, an entry of harness/manifest/readings.yaml: this repository's own code
  evaluates the entry on the graph as the tool reads it (`graph: [one_edge, no_loops]`), with a
  parameter changed (`with: {loops: once}`), or by the formula the tool documents (`rule: NAME` of
  harness/oracles/readings_definition_oracle.py, each with its source). A transform is preferred to
  a rule. A reading carries the lineage of its tool and is counted apart (agreement/lineage.toml,
  rule 4b, `reading = true`): it checks the tool against its documentation and never corroborates a value. What is
  left are tools whose rule is not documented and whose source may not be read or was not found.
- **A value that is not unique.** Ties broken by the tool's own order, a randomized procedure, a
  repeated eigenvalue. The check is of the object, not the number: the tool's answer must be one
  of the valid ones (`property`). Where its defining property needs a solver (the optimal
  matching of a general graph), the property is what can be seen without one: that it is a matching to which no
  edge can be added. What is left are answers with none that a wrong answer would fail (the mean of a
  randomized search, a heuristic without a stated guarantee). A property is a necessary
  condition, and says so: a partition that no merge of two communities improves need not be the best.
- **A defect of the tool.** The value is wrong by the definition, with a finding. The form is the
  defect reproduced: the definition evaluated with the defect, as an entry of its own.

## 6. Plants

- scripts/declared.py check moves one element (a label, a group) of every checkable block's output
  away from both the established value and every declared form, and each must be refused; it hands
  a tagged block without such a plant the established value and expects "agrees on every tagged
  fixture"; it unlists an
  unchecked block and expects "no expect". For every one-sided block on numbers it also plants a value past the
  end of the measure's range that the form leaves open (a `ge` value above the high end, a `le` value
  below the low one). It prints `plants N, flagged N`.
- scripts/agreement.py: `ruled_far` (a value moved whose block has words alone and a rule for them: differs), and canaries `declared` (a real documented pair, given an `expect` its values
  meet, stays documented), `undeclared` (one wrong value under that `expect`: differs) and `no_reading` (an `expect`
  that names a reading without a value: untested).
- python3 -m runner selftest: `VE2` (a waived row whose pinned candidate value fits neither the
  reference nor the declared form: mismatch.value) and `VEH` (the declared relation: documented);
  `VSB` and `VSG` the same for a `same_as` row; `VWO` and `VWH` a factor on part of the answer and on all of it.
- python3 -m runner.garbage: a candidate whose every answer is none, pinned and declared, holds no cell.
- runner/tests/test_at_least.py, test_words_fit.py and scripts/tests/test_agreement.py: for each rule of runner/words.py an answer that
  it must refuse, beside others, alone in its cell, and inside a wide `within`.
- scripts/key_teeth.py: the same for the known keys of the fuzz triage (fuzz.md, "Keys with teeth").
- fuzz/tests/test_triage.py: a tagged graph with a wrong value under an `expect` is `differs`;
  a witness that does not differ fails its case.
