---
title: Data and schemas
layout: default
nav_order: 8
---

{% raw %}

# Data and schemas

<div class="table-wrapper"><table><thead><tr><th>File</th><th>Content</th></tr></thead><tbody><tr><td><code>data/tools.json</code></td><td>Tools: id, name, language, version tested, license, homepage, citation key, role, how it was run.</td></tr><tr><td><code>data/measures.json</code></td><td>Measures: id, name, original family, concept, variant label, definition, citation keys.</td></tr><tr><td><code>data/concepts.json</code></td><td>Concepts: id, name, family, subfamily, definition, citation keys. A concept groups measures that are the same quantity, alternative algorithms, options or one tool's function for it.</td></tr><tr><td><code>data/aliases.csv</code></td><td>Old measure id to concept page and anchor (generated). Join key: <code>measure</code>.</td></tr><tr><td><code>data/capabilities.csv</code></td><td>Measure by tool: state, API names, comparison counts. Join keys: <code>measure</code>, <code>tool</code>.</td></tr><tr><td><code>data/agreement/states.csv, summary.json, followups.csv, platforms.csv</code></td><td>The cross-tool agreement lane (<code>scripts/agreement.py</code>): per measure and tool, the state and the number of its judged units of each outcome (<code>states.csv</code>; every checked state of <code>capabilities.csv</code> is generated from it); the pinned pack, counts, canaries and the sha256 of the full tables, one judged pair and one unit per line, which the <code>agreement</code> workflow publishes as an artifact (<code>summary.json</code>); the <code>differs_when</code> tags under which a tool agrees (<code>followups.csv</code>); and, per platform, tool and manifest entry, the values a platform does not compute because the tool's script cannot run there, with the reason recorded in <code>harness/platforms/</code> (<code>platforms.csv</code>).</td></tr><tr><td><code>data/reasons.json</code></td><td>Per measure and tool, for every entry whose state is not <code>checked-agrees</code>: plain-words reason, short form, structured fields (convention, relation, inputs, tolerance, finding, source) and <code>reason_incomplete</code>.</td></tr><tr><td><code>data/fixtures.json</code></td><td>The input graphs used for the comparisons: id, tier, kind, size, direction, weights, source and citation key.</td></tr><tr><td><code>data/conventions.json</code></td><td>Per measure, variant and tool: scope, call, outcome, differing conditions, normalization/direction/weights/self-loops/ties/defaults dimensions, note, tolerance.</td></tr><tr><td><code>data/findings.json</code></td><td>Bugs, disagreements and limitations in other tools.</td></tr><tr><td><code>data/benchmarks/results.csv</code></td><td>Withdrawn: timing rows that contradict their own repeats (<code>benchmarks.md</code> says how). Kept as they were; nothing is built from them.</td></tr><tr><td><code>data/benchmarks/hosted.csv</code></td><td>The same measures run on GitHub-hosted runners (suite <code>hosted</code>), per thread mode, each row from one named job; hardware in <code>benchmarks/hosted-environments.json</code>. Derived from the timing records <code>bench/results/hosted-cells.jsonl.gz</code>.</td></tr><tr><td><code>data/definitions/&lt;family-slug&gt;.json</code></td><td>Precise definitions per concept of a family: notation, LaTeX formulas, variants per measure, edge cases (what the published definition gives and what each tool does). Cases are defined in <code>definitions/_vocabulary.json</code>; procedure in <code>data/definitions/README.md</code>.</td></tr><tr><td><code>data/references.bib</code></td><td>BibTeX for every cited key.</td></tr></tbody></table></div>

Each JSON or CSV file has a JSON Schema in `data/schema/` (draft 2020-12). `python3 scripts/build.py --check` validates all of them with a stdlib-only validator and checks the joins below, that every measure appears in exactly one concept page, and that every alias resolves to an anchor on its page. How measures were grouped into concepts and concepts into subfamilies is written down in [`data/README.md`](https://github.com/knapply/net-oracles/blob/main/data/README.md).

## Joins

- `measures.json[].concept` is `concepts.json[].id`; `aliases.csv.measure` is `measures.json[].id` and `aliases.csv.concept` is `concepts.json[].id`. The page of a measure is `aliases.csv.page` plus `#` plus `aliases.csv.anchor`.
- `capabilities.csv.measure` is `measures.json[].id`; `capabilities.csv.tool` is `tools.json[].id`.
- `reasons.json[].measure`, `.tool` use the same ids; every row of `capabilities.csv` whose state is not `checked-agrees` has exactly one record there, and no other row has one.
- `fixtures.json[].id` are the fixture names used in `conventions.json` (`differs_on_inputs`, `no_value_on_inputs`) and in `reasons.json[].inputs`.
- `conventions.json[].measure`, `.tool` use the same ids. `.variant` names one parameterization of the measure (for example normalized or weighted).
- `findings.json[].tool`, `.measure` (nullable) use the same ids.
- `benchmarks/results.csv.tool` is `tools.json[].id`.
- Citation keys in `tools.json[].citation_key`, `measures.json[].references`, `concepts.json[].references`, `findings.json[].references` and `conventions.json[].reference` are keys of `references.bib`.

## Reasons

Every entry that is not `checked-agrees` has a reason in `reasons.json`. `build.py --check` fails if one is missing or lacks what its state requires. `reason_incomplete: true` marks the entries for which the sources do not state everything; `missing` says what is not known. The states, the comparison rules and the fixtures are defined on [How entries are labelled](method.html).

## Conventions record fields

`outcome` is `agrees` (values agreed on every compared input), `differs` (they differ under `differs_when`), `no-value-on-some-inputs` (the tool returns no value or an error under `undefined_when`), or `documented` (taken from documentation). `dimensions` lists which conventions are involved. `tolerance` is the absolute and relative tolerance used when comparing: integer outputs are compared exactly, floating-point outputs within the stated bound. The structural conditions are: `loops`, `multi_edges`, `directed`, `undirected`, `disconnected`, `not_strongly_connected`, `null_graph`, `one_node`, `two_nodes`, `three_nodes`, `edgeless`, `isolates`, `symmetric_nodes`, `negative_weights`, `zero_weights`, `integer_weights`, `fractional_weights`, `weighted`, `bipartite`, `onemode`, `unsorted_edges`, `no_two_paths`, `edge_case`.
{% endraw %}
