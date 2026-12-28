---
title: "Statistical backbone extraction"
layout: default
parent: "Data transforms"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Statistical backbone extraction {#concept-top}

Family: [Data transforms](index.html). Subfamily: Sparsification and backbones. Concept id: `statistical_backbone`. 12 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>network with node set \(V\), \(n=|V|\), and edge set \(E\)</td></tr><tr><td>\(w_{uv}\)</td><td>weight of the edge between \(u\) and \(v\); a loop is left out, and parallel edges are separate edges</td></tr><tr><td>\(k_u,\ s_u\)</td><td>number of edges at \(u\) and the sum of their weights (in a directed network of its out-edges, \(s^{\mathrm{out}}\), or its in-edges, \(s^{\mathrm{in}}\))</td></tr><tr><td>\(T\)</td><td>sum of all weights</td></tr><tr><td>\(p_{uv}\)</td><td>p-value of the edge; the backbone at level \(\alpha\) is the edges with \(p_{uv}&lt;\alpha\)</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Definition partly written:* Written for the three filters of a weighted network whose values are computed here: the disparity filter, LANS and the marginal likelihood filter. The procedures for the projection of a two-mode network (SDSM, FDSM, BiCM, fixed row, column and fill, fastball) are listed by name only and none of them is computed.

<div class="formula-block"><p class="formula-name"><strong>Disparity filter (Serrano et al. 2009)</strong> <span class="applies">applies to: weighted</span></p><div class="formula">\[p_{uv}=\min_{x\in\{u,v\}}\Bigl(1-\frac{w_{uv}}{s_x}\Bigr)^{k_x-1}\]</div><p class="formula-where">The chance that a node that spreads its strength at random over its edges gives one of them at least this share. The smaller of the values at the two ends; in a directed network, of the source among its out-edges and the target among its in-edges. An end with one edge gives 1.</p></div>

<div class="formula-block"><p class="formula-name"><strong>LANS (Foti et al. 2011)</strong> <span class="applies">applies to: weighted</span></p><div class="formula">\[p_{uv}=\min_{x\in\{u,v\}}\frac{|\{e\ni x:\ w_e&gt;w_{uv}\}|}{k_x}\]</div><p class="formula-where">The share of the edges of the end that are heavier: no distribution is assumed, and the heaviest edge of a node gets 0. The ends are taken as above.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Marginal likelihood filter (Dianati 2016)</strong> <span class="applies">applies to: weighted</span></p><div class="formula">\[p_{uv}=P(X\ge w_{uv}),\qquad X\sim\mathrm{Bin}\Bigl(T,\ \frac{s_us_v}{2T^2}\Bigr)\]</div><p class="formula-where">The weights are whole numbers, read as counts of events that fall on pairs in proportion to the strengths. In a directed network the chance is \(s_u^{\mathrm{out}}s_v^{\mathrm{in}}/T^2\).</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#backbone_extraction">Backbone extraction (SDSM/BiCM, FDSM, fixed-row/column/fill)</a></td><td><code>backbone_extraction</code></td><td>1</td><td>The filters for two-mode projections; listed by name only; no formula of it was read.</td></tr><tr><td><a href="#cat_disparity">Disparity</a></td><td><code>cat_disparity</code></td><td>2</td><td>The p-value of the disparity filter for every edge, or 1 for the edges below the level and 0 for the others.</td></tr><tr><td><a href="#cat_lans">Lans</a></td><td><code>cat_lans</code></td><td>1</td><td>The p-value of LANS for every edge.</td></tr><tr><td><a href="#cat_mlf">Mlf</a></td><td><code>cat_mlf</code></td><td>1</td><td>The p-value of the marginal likelihood filter for every edge.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkit.html">NetworKit</a></th><th><a href="../../tools/bct.html">BCT (Octave)</a></th><th><a href="../../tools/backbone.html">backbone</a></th></tr></thead><tbody><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">A loop has no p-value, and it counts in no degree or strength.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Each parallel edge has a p-value of its own. A tool that sums them first has another network.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Edges of equal weight at a node have equal LANS values: only heavier edges count.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="How edge weights enter: as lengths (costs) in path measures, as strengths (capacities, tie intensities) in degree, flow and spectral measures, or ignored."><strong>Edge weights</strong></td><td class="def">The marginal likelihood filter has no value where a weight is not a whole number.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Self-loops</summary><ul><li>No tool entries.</li></ul></details><details><summary>Parallel edges</summary><ul><li>No tool entries.</li></ul></details><details><summary>Ties and equal values</summary><ul><li>No tool entries.</li></ul></details><details><summary>Edge weights</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [dianati2016unwinding](../../references.html#dianati2016unwinding) Dianati, N. (2016) Unwinding the Hairball Graph: Pruning Algorithms for Weighted Complex Networks. *Physical Review E*, 93(1), 012304. doi:10.1103/PhysRevE.93.012304
- [foti2011nonparametric](../../references.html#foti2011nonparametric) Foti, N.J.; Hughes, J.M.; Rockmore, D.N. (2011) Nonparametric Sparsification of Complex Multiscale Networks. *PLoS ONE*, 6(2), e16431. doi:10.1371/journal.pone.0016431
- [serrano2009extracting](../../references.html#serrano2009extracting) Serrano, M.Á.; Boguñá, M.; Vespignani, A. (2009) Extracting the Multiscale Backbone of Complex Weighted Networks. *Proceedings of the National Academy of Sciences*, 106(16), 6483–6488. doi:10.1073/pnas.0808904106

## Backbone {#cat_backbone}

Measure id: `cat_backbone`. Original family: Graph theory and combinatorics.

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/bct.html">BCT (Octave)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_backbone-bct">details</a></td><td><code>backbone_wu</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_backbone-bct"></a>**[BCT (Octave)](../../tools/bct.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. BCT (Octave) 2019-03-03 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: bctpy public functions (the Python port of the Brain Connectivity Toolbox function set).

**Tools cited:** [rubinov2010complex](../../references.html#rubinov2010complex)

## Backbone extraction (SDSM/BiCM, FDSM, fixed-row/column/fill) {#backbone_extraction}

Measure id: `backbone_extraction`. Original family: Two-mode and bipartite.

<p><strong>Definition.</strong> The filters for two-mode projections; listed by name only; no formula of it was read.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/backbone.html">backbone</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-backbone_extraction-backbone">details</a></td><td></td><td>documentation</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-backbone_extraction-backbone"></a>**[backbone](../../tools/backbone.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. backbone 3.0.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: CRAN reference manual of backbone 3.0.4: help topics.

**Tools cited:** [tool_backbone](../../references.html#tool_backbone)

## Bicm {#cat_bicm}

Measure id: `cat_bicm`. Original family: Graph theory and combinatorics.

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/backbone.html">backbone</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_bicm-backbone">details</a></td><td><code>bicm</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_bicm-backbone"></a>**[backbone](../../tools/backbone.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. backbone 3.0.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: CRAN reference manual of backbone 3.0.4: help topics.

**Tools cited:** [tool_backbone](../../references.html#tool_backbone)

## Disparity {#cat_disparity}

**One source on some networks:** `bb_disparity` on 2 of 8, `bb_disparity_directed` on 2 of 5, `bb_disparity_kept` on 1 of 8.

Measure id: `cat_disparity`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> The p-value of the disparity filter for every edge, or 1 for the edges below the level and 0 for the others.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkit.html">NetworKit</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (not named): Between two nodes whose ties all weigh 0 NetworKit scores an edge 0, a p-value of 1, where the definition has none (0 / 0). <em>(reason incomplete)</em> <a href="#why-cat_disparity-networkit">details</a> Before comparing, our script takes a step (<code>bb_disparity</code>): subtracted from 1. NetworKit itself returns one minus the reference value.</td><td></td><td></td></tr><tr><td><a href="../../tools/backbone.html">backbone</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (not named): backbone reads the weighted adjacency matrix, where parallel edges are summed into one entry; the definition scores each edge on its own. <em>(reason incomplete)</em> <a href="#why-cat_disparity-backbone">details</a></td><td><code>disparity</code></td><td>API listing</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 4 (entries of the manifest, by tool)</summary>
<ul>
<li>backbone: <code>bb_disparity</code>, <code>bb_disparity_directed</code>, <code>bb_disparity_kept</code></li>
<li>NetworKit: <code>bb_disparity</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_disparity-networkit"></a>**[NetworKit](../../tools/networkit.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Between two nodes whose ties all weigh 0 NetworKit scores an edge 0, a p-value of 1, where the definition has none (0 / 0). NetworKit's graph keeps loops in a node's degree and strength and finds parallel edges by node pair, which gives the first of them the last weight and the others 0; the definition leaves loops out and scores each parallel edge on its own. The rule (runner/tool\_rules.py disparity\_networkit) is that of its source, MIT licence. NetworKit 11.3 was run. Of 8 comparisons with the reference value 6 agree and 2 differ, on cut\_node\_multi and twomode\_split. **Reason incomplete:** the convention is not named, and the reason is still in the words of the comparison set-up.
- <a id="why-cat_disparity-backbone"></a>**[backbone](../../tools/backbone.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> backbone reads the weighted adjacency matrix, where parallel edges are summed into one entry; the definition scores each edge on its own. In that matrix a weight of 0 is no edge: such an edge has no p-value and does not count in its nodes' degrees. backbone reads the weighted adjacency matrix, where parallel edges are summed into one entry. In that matrix a weight of 0 is no arc: the 254 arcs of weight 0 on state\_migration leave its degrees and get no p-value. The measure's formula on the arcs of non-zero weight reproduces backbone to 1e-16 there. backbone reads the weighted adjacency matrix, where parallel edges are summed into one entry, and compares p-values computed in doubles: 1 - 4/5 is 0.19999999999999996 there and below 0.2, where the exact p-value 1/5 is not. backbone 3.0.4 was run. Of 21 comparisons with the reference value 16 agree and 5 differ, on cut\_node\_multi, real\_small\_state\_migration, repeated\_arc\_dir and twomode\_split. **Reason incomplete:** the convention is not named, and the reason is still in the words of the comparison set-up.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>bb_disparity</code></td><td>NetworKit</td><td>undirected</td><td>differs, after a step: subtracted from 1</td><td>multi_edges, loops, zero_weights, (no value) negative_weights</td><td></td><td>abs 1e-14, rel 1e-12</td><td><code>1 - nk.sparsification.MultiscaleScore(G, weights).scores(), per input edge</code></td><td>Between two nodes whose ties all weigh 0 NetworKit scores an edge 0, a p-value of 1, where the definition has none (0 / 0). NetworKit's graph keeps loops in a node's degree and strength and finds parallel edges by node pair, which gives the first of them the last weight and the others 0; the definition leaves loops out and scores each parallel edge on its own. The rule (runner/tool_rules.py disparity_networkit) is that of its source, MIT licence.</td></tr><tr><td><code>bb_disparity</code></td><td>backbone</td><td>undirected</td><td>differs</td><td>multi_edges, zero_weights, (no value) negative_weights</td><td></td><td>abs 1e-14, rel 1e-12</td><td><code>backbone::backbone_from_weighted(W, model = 'disparity', backbone_only = FALSE) p-values at each edge's node pair</code></td><td>backbone reads the weighted adjacency matrix, where parallel edges are summed into one entry; the definition scores each edge on its own. In that matrix a weight of 0 is no edge: such an edge has no p-value and does not count in its nodes' degrees.</td></tr><tr><td><code>bb_disparity_directed</code></td><td>backbone</td><td>directed</td><td>differs</td><td>multi_edges, zero_weights, (no value) negative_weights</td><td></td><td>abs 1e-14, rel 1e-12</td><td><code>backbone::backbone_from_weighted(W, model = 'disparity', backbone_only = FALSE) p-values, directed</code></td><td>backbone reads the weighted adjacency matrix, where parallel edges are summed into one entry. In that matrix a weight of 0 is no arc: the 254 arcs of weight 0 on state_migration leave its degrees and get no p-value. The measure's formula on the arcs of non-zero weight reproduces backbone to 1e-16 there.</td></tr><tr><td><code>bb_disparity_kept</code></td><td>backbone</td><td>undirected</td><td>differs</td><td>undirected, (no value) negative_weights</td><td></td><td>abs 0, rel 0</td><td><code>backbone::backbone_from_weighted(W, model = 'disparity', alpha = 0.2): 1 where the backbone keeps the pair</code></td><td>backbone reads the weighted adjacency matrix, where parallel edges are summed into one entry, and compares p-values computed in doubles: 1 - 4/5 is 0.19999999999999996 there and below 0.2, where the exact p-value 1/5 is not.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/backbone.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/backbone.yaml); [harness/golden/backbone/](https://github.com/knapply/net-oracles/tree/main/harness/golden/backbone/); [harness/golden/networkit/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkit/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>bb_disparity</code></td><td>NetworKit</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/networkit_oracle.py">networkit_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkit/cut_node_multi/bb_disparity.csv">cut_node_multi</a></td></tr><tr><td><code>bb_disparity</code></td><td>backbone</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_backbone.R">r_backbone.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/backbone/cut_node_multi/bb_disparity.csv">cut_node_multi</a></td></tr><tr><td><code>bb_disparity_directed</code></td><td>backbone</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_backbone.R">r_backbone.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/backbone/real_small_osm_village/bb_disparity_directed.csv">real_small_osm_village</a></td></tr><tr><td><code>bb_disparity_kept</code></td><td>backbone</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_backbone.R">r_backbone.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/backbone/cut_node_multi/bb_disparity_kept.csv">cut_node_multi</a></td></tr></tbody></table></div>

**Rules fitted to the tool's output.** Each of these rules was found by running the tool, from its output alone. That the tool's value equals such a rule shows what the tool did on the networks compared. It is no agreement with a definition and no second source.

- backbone, <code>bb_disparity_kept</code>: fitted to the tool's output, <code>bb_disparity_kept_as_backbone</code>

**Left out of the network before the tool was asked**

- backbone, `bb_disparity`, `bb_disparity_kept`, `bb_disparity_directed`: The measure leaves self-loops out of a node's edges and strength, and the script sets the diagonal of W to 0 before it asks. Whether backbone answers otherwise with self-loops was not asked: the package was not installed where this was checked.

**Tools cited:** [staudt2016networkit](../../references.html#staudt2016networkit), [tool_backbone](../../references.html#tool_backbone)

## Fastball {#cat_fastball}

Measure id: `cat_fastball`. Original family: Graph theory and combinatorics.

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/backbone.html">backbone</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_fastball-backbone">details</a></td><td><code>fastball</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_fastball-backbone"></a>**[backbone](../../tools/backbone.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. backbone 3.0.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: CRAN reference manual of backbone 3.0.4: help topics.

**Tools cited:** [tool_backbone](../../references.html#tool_backbone)

## Fdsm {#cat_fdsm}

Measure id: `cat_fdsm`. Original family: Graph theory and combinatorics.

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/backbone.html">backbone</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_fdsm-backbone">details</a></td><td><code>fdsm</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_fdsm-backbone"></a>**[backbone](../../tools/backbone.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. backbone 3.0.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: CRAN reference manual of backbone 3.0.4: help topics.

**Tools cited:** [tool_backbone](../../references.html#tool_backbone)

## Fixedcol {#cat_fixedcol}

Measure id: `cat_fixedcol`. Original family: Graph theory and combinatorics.

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/backbone.html">backbone</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_fixedcol-backbone">details</a></td><td><code>fixedcol</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_fixedcol-backbone"></a>**[backbone](../../tools/backbone.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. backbone 3.0.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: CRAN reference manual of backbone 3.0.4: help topics.

**Tools cited:** [tool_backbone](../../references.html#tool_backbone)

## Fixedfill {#cat_fixedfill}

Measure id: `cat_fixedfill`. Original family: Graph theory and combinatorics.

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/backbone.html">backbone</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_fixedfill-backbone">details</a></td><td><code>fixedfill</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_fixedfill-backbone"></a>**[backbone](../../tools/backbone.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. backbone 3.0.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: CRAN reference manual of backbone 3.0.4: help topics.

**Tools cited:** [tool_backbone](../../references.html#tool_backbone)

## Fixedrow {#cat_fixedrow}

Measure id: `cat_fixedrow`. Original family: Graph theory and combinatorics.

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/backbone.html">backbone</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_fixedrow-backbone">details</a></td><td><code>fixedrow</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_fixedrow-backbone"></a>**[backbone](../../tools/backbone.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. backbone 3.0.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: CRAN reference manual of backbone 3.0.4: help topics.

**Tools cited:** [tool_backbone](../../references.html#tool_backbone)

## Lans {#cat_lans}

**One source on some networks:** `bb_lans` on 2 of 8, `bb_lans_directed` on 2 of 5.

Measure id: `cat_lans`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> The p-value of LANS for every edge.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/backbone.html">backbone</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (not named): backbone reads the weighted adjacency matrix, where parallel edges are summed into one entry and a weight of 0 is no edge: such an edge has no p-value and does not count at its nodes. backbone reads the weighted adjacency matrix, where... <em>(reason incomplete)</em> <a href="#why-cat_lans-backbone">details</a></td><td><code>lans</code></td><td>API listing</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 2 (entries of the manifest, by tool)</summary>
<ul>
<li>backbone: <code>bb_lans</code>, <code>bb_lans_directed</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_lans-backbone"></a>**[backbone](../../tools/backbone.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> backbone reads the weighted adjacency matrix, where parallel edges are summed into one entry and a weight of 0 is no edge: such an edge has no p-value and does not count at its nodes. backbone reads the weighted adjacency matrix, where parallel arcs are summed into one entry and a weight of 0 is no arc: the 254 arcs of weight 0 on state\_migration leave its degrees and get no p-value. The measure's formula on the arcs of non-zero weight reproduces backbone to 1e-16 there. backbone 3.0.4 was run. Of 13 comparisons with the reference value 9 agree and 4 differ, on cut\_node\_multi, real\_small\_state\_migration, repeated\_arc\_dir and twomode\_split. **Reason incomplete:** the convention is not named, and the reason is still in the words of the comparison set-up.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>bb_lans</code></td><td>backbone</td><td>undirected</td><td>differs</td><td>multi_edges, zero_weights, (no value) negative_weights</td><td></td><td>abs 1e-14, rel 1e-12</td><td><code>backbone::backbone_from_weighted(W, model = 'lans', backbone_only = FALSE) p-values</code></td><td>backbone reads the weighted adjacency matrix, where parallel edges are summed into one entry and a weight of 0 is no edge: such an edge has no p-value and does not count at its nodes.</td></tr><tr><td><code>bb_lans_directed</code></td><td>backbone</td><td>directed</td><td>differs</td><td>multi_edges, zero_weights, (no value) negative_weights</td><td></td><td>abs 1e-14, rel 1e-12</td><td><code>the smaller of backbone::backbone_from_weighted(W, model = 'lans', backbone_only = FALSE) p-values on W and on t(W) (transposed back), directed</code></td><td>backbone reads the weighted adjacency matrix, where parallel arcs are summed into one entry and a weight of 0 is no arc: the 254 arcs of weight 0 on state_migration leave its degrees and get no p-value. The measure's formula on the arcs of non-zero weight reproduces backbone to 1e-16 there.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/backbone.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/backbone.yaml); [harness/golden/backbone/](https://github.com/knapply/net-oracles/tree/main/harness/golden/backbone/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>bb_lans</code></td><td>backbone</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_backbone.R">r_backbone.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/backbone/cut_node_multi/bb_lans.csv">cut_node_multi</a></td></tr><tr><td><code>bb_lans_directed</code></td><td>backbone</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_backbone.R">r_backbone.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/backbone/real_small_osm_village/bb_lans_directed.csv">real_small_osm_village</a></td></tr></tbody></table></div>

**Left out of the network before the tool was asked**

- backbone, `bb_lans`, `bb_lans_directed`: The measure leaves self-loops out of a node's edges and strength, and the script sets the diagonal of W to 0 before it asks. Whether backbone answers otherwise with self-loops was not asked: the package was not installed where this was checked.

**Tools cited:** [tool_backbone](../../references.html#tool_backbone)

## Mlf {#cat_mlf}

**One source on some networks:** `bb_mlf` on 2 of 5, `bb_mlf_directed` on 2 of 4.

Measure id: `cat_mlf`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> The p-value of the marginal likelihood filter for every edge.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/backbone.html">backbone</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (not named): backbone reads the weighted adjacency matrix, where parallel edges are summed into one entry and a weight of 0 is no edge: such an edge has no p-value and does not count at its nodes. <em>(reason incomplete)</em> <a href="#why-cat_mlf-backbone">details</a></td><td><code>mlf</code></td><td>API listing</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 2 (entries of the manifest, by tool)</summary>
<ul>
<li>backbone: <code>bb_mlf</code>, <code>bb_mlf_directed</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_mlf-backbone"></a>**[backbone](../../tools/backbone.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> backbone reads the weighted adjacency matrix, where parallel edges are summed into one entry and a weight of 0 is no edge: such an edge has no p-value and does not count at its nodes. backbone 3.0.4 was run. Of 9 comparisons with the reference value 5 agree and 4 differ, on cut\_node\_multi, real\_small\_state\_migration, repeated\_arc\_dir and twomode\_split. **Reason incomplete:** the convention is not named, and the reason is still in the words of the comparison set-up.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>bb_mlf</code></td><td>backbone</td><td>undirected</td><td>differs</td><td>multi_edges, zero_weights, (no value) fractional_weights, (no value) negative_weights</td><td></td><td>abs 1e-14, rel 1e-09</td><td><code>backbone::backbone_from_weighted(W, model = 'mlf', backbone_only = FALSE) p-values</code></td><td>backbone reads the weighted adjacency matrix, where parallel edges are summed into one entry and a weight of 0 is no edge: such an edge has no p-value and does not count at its nodes.</td></tr><tr><td><code>bb_mlf_directed</code></td><td>backbone</td><td>directed</td><td>differs</td><td>multi_edges, zero_weights, (no value) fractional_weights</td><td></td><td>abs 1e-14, rel 1e-09</td><td><code>backbone::backbone_from_weighted(W, model = 'mlf', backbone_only = FALSE) p-values, directed</code></td><td>backbone reads the weighted adjacency matrix, where parallel edges are summed into one entry and a weight of 0 is no edge: such an edge has no p-value and does not count at its nodes.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/backbone.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/backbone.yaml); [harness/golden/backbone/](https://github.com/knapply/net-oracles/tree/main/harness/golden/backbone/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>bb_mlf</code></td><td>backbone</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_backbone.R">r_backbone.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/backbone/cut_node_multi/bb_mlf.csv">cut_node_multi</a></td></tr><tr><td><code>bb_mlf_directed</code></td><td>backbone</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_backbone.R">r_backbone.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/backbone/real_small_osm_village/bb_mlf_directed.csv">real_small_osm_village</a></td></tr></tbody></table></div>

**Left out of the network before the tool was asked**

- backbone, `bb_mlf`, `bb_mlf_directed`: The measure leaves self-loops out of a node's edges and strength, and the script sets the diagonal of W to 0 before it asks. Whether backbone answers otherwise with self-loops was not asked: the package was not installed where this was checked.

**Tools cited:** [tool_backbone](../../references.html#tool_backbone)

## Sdsm {#cat_sdsm}

Measure id: `cat_sdsm`. Original family: Graph theory and combinatorics.

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/backbone.html">backbone</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_sdsm-backbone">details</a></td><td><code>sdsm</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_sdsm-backbone"></a>**[backbone](../../tools/backbone.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. backbone 3.0.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: CRAN reference manual of backbone 3.0.4: help topics.

**Tools cited:** [tool_backbone](../../references.html#tool_backbone)
{% endraw %}
