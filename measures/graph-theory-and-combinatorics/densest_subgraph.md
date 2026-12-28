---
title: "Densest subgraph"
layout: default
parent: "Graph theory and combinatorics"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Densest subgraph {#concept-top}

Family: [Graph theory and combinatorics](index.html). Subfamily: Independent sets and approximation. Concept id: `densest_subgraph`. 5 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(n=|V|\)</td><td>number of nodes</td></tr><tr><td>\(m=|E|\)</td><td>number of edges</td></tr><tr><td>\(E(S)\)</td><td>edges with both ends in \(S\)</td></tr><tr><td>\(\rho(S)\)</td><td>density \(|E(S)|/|S|\)</td></tr></tbody></table></div>

## Definition {#concept-definition}

The set of nodes with the most edges among them per node.

*Definition partly written:* The exact density of the four Goldberg entries (base, node weights, edge weights) is known by name only, and Goldberg's original paper is not among the checked sources; the unweighted objective and Greedy++ are defined.

<div class="formula-block"><p class="formula-name"><strong>Densest subgraph</strong> <span class="applies">applies to: undirected</span></p><div class="formula">\[\rho^{*}=\max_{\emptyset\ne S\subseteq V}\frac{|E(S)|}{|S|}\]</div><p class="formula-where">The subgraph of maximum average degree divided by 2; solvable exactly by maximum flow, and approximately by greedy peeling.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Greedy++ (Boob et al. 2020)</strong> <span class="applies">applies to: undirected</span></p><div class="formula">\[\text{repeat }T\text{ times: peel the node of least load}+\text{degree; load}\mathrel{+}=\text{degree at removal; keep the densest prefix}\]</div><p class="formula-where">Iterated peeling that converges to \(\rho^{*}\) as \(T\) grows; each pass is an approximation with ratio 2 or better.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#ap_densest">Densest</a></td><td><code>ap_densest</code></td><td>1</td><td>The best density found by Greedy++ peeling and its node set, for a simple undirected graph.</td></tr><tr><td><a href="#cat_density_goldberg_maximum_subgraph">Goldberg Maximum Density Subgraph Algorithm</a></td><td><code>cat_density_goldberg_maximum_subgraph</code></td><td>1</td><td>Goldberg maximum-density subgraph; documented only.</td></tr><tr><td><a href="#cat_base_density_goldberg_maximum_subgraph">Goldberg Maximum Density Subgraph Algorithm Base</a></td><td><code>cat_base_density_goldberg_maximum_subgraph</code></td><td>1</td><td>Goldberg maximum-density subgraph, base version; documented only.</td></tr><tr><td><a href="#cat_density_edge_goldberg_maximum_per_subgraph_weight">Goldberg Maximum Density Subgraph Algorithm Node Weight Per Edge Weight</a></td><td><code>cat_density_edge_goldberg_maximum_per_subgraph_weight</code></td><td>1</td><td>Goldberg maximum-density subgraph with node weight per edge weight; documented only.</td></tr><tr><td><a href="#cat_density_goldberg_maximum_subgraph_weights">Goldberg Maximum Density Subgraph Algorithm Node Weights</a></td><td><code>cat_density_goldberg_maximum_subgraph_weights</code></td><td>1</td><td>Goldberg maximum-density subgraph with node weights; documented only.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/jgrapht.html">JGraphT</a></th></tr></thead><tbody><tr><td title="The graph has no nodes (n = 0)."><strong>Empty graph</strong></td><td class="def">No subgraph; not defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">\(\rho^{*}=0\).</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (empty).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Every pair of distinct nodes is joined by an edge. All nodes are structurally equivalent."><strong>Complete graph</strong></td><td class="def">\(\rho^{*}=(n-1)/2\) with \(S=V\).</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (complete6, complete5_dir).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Several subgraphs reach \(\rho^{*}\): the density is unique, the set is not.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (karate, kite, les_miserables).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Parallel edges would add to \(|E(S)|\); the entry above is for simple graphs.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Empty graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Edgeless graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (empty). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Complete graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (complete6, complete5_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Ties and equal values</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (karate, kite, les_miserables). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Parallel edges</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details></div>

## References {#concept-references}

- [boob2020flowless](../../references.html#boob2020flowless) Boob, D.; Gao, Y.; Peng, R.; Sawlani, S.; Tsourakakis, C.; Wang, D. et al. (2020) Flowless: Extracting Densest Subgraphs Without Flow Computations. *Proceedings of The Web Conference 2020*, 573–583. doi:10.1145/3366423.3380140

## Densest {#ap_densest}

**One source on some networks:** `ap_densest` on 29 of 41.

Measure id: `ap_densest`. Original family: Graph theory and combinatorics.

**Definition.** Densest subgraph of a simple undirected network by Greedy++ peeling, as the best density and its nodes.

<p><strong>What is computed.</strong> The best density found by Greedy++ peeling and its node set, for a simple undirected graph.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: one source. It is equal only to a restatement of itself or to our own formula on its output. <a href="#why-ap_densest-networkx">details</a></td><td><code>densest_subgraph</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>ap_densest</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-ap_densest-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworkX 3.7 was run, but no comparison settles whether its value is right. Its value equals the reference on complete5\_dir, complete6, cut\_node\_multi, cycle7\_dir, davis\_twomode, empty and 35 more, but the definition it is held to there restates this tool's own procedure: the two are one source, and their equality is no agreement.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>ap_densest</code></td><td>NetworkX</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 0, rel 1e-15</td><td><code>nx.approximation.densest_subgraph(G_sorted, 2, method = 'greedy++'): (density, size)</code></td><td></td></tr></tbody></table></div>

**Harness files:** [harness/manifest/approximation.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/approximation.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>ap_densest</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/approximation_networkx_oracle.py">approximation_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/ap_densest.csv">karate</a></td></tr></tbody></table></div>

**Left out of the network before the tool was asked**

- NetworkX, `ap_densest`: The measure is defined between distinct nodes, and the script takes the self-loops out before it asks; NetworkX counts them and answers otherwise with them.

**References:** [boob2020flowless](../../references.html#boob2020flowless)

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)

## Goldberg Maximum Density Subgraph Algorithm {#cat_density_goldberg_maximum_subgraph}

Measure id: `cat_density_goldberg_maximum_subgraph`. Original family: Inference (QAP, null models).

<p><strong>Definition.</strong> Goldberg maximum-density subgraph; documented only.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/jgrapht.html">JGraphT</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_density_goldberg_maximum_subgraph-jgrapht">details</a></td><td><code>GoldbergMaximumDensitySubgraphAlgorithm</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_density_goldberg_maximum_subgraph-jgrapht"></a>**[JGraphT](../../tools/jgrapht.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. JGraphT 1.5.2 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: JGraphT 1.5.2 javadoc: all classes and interfaces (org.jgrapht.\*).

**Tools cited:** [michail2020jgrapht](../../references.html#michail2020jgrapht)

## Goldberg Maximum Density Subgraph Algorithm Base {#cat_base_density_goldberg_maximum_subgraph}

Measure id: `cat_base_density_goldberg_maximum_subgraph`. Original family: Inference (QAP, null models).

<p><strong>Definition.</strong> Goldberg maximum-density subgraph, base version; documented only.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/jgrapht.html">JGraphT</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_base_density_goldberg_maximum_subgraph-jgrapht">details</a></td><td><code>GoldbergMaximumDensitySubgraphAlgorithmBase</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_base_density_goldberg_maximum_subgraph-jgrapht"></a>**[JGraphT](../../tools/jgrapht.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. JGraphT 1.5.2 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: JGraphT 1.5.2 javadoc: all classes and interfaces (org.jgrapht.\*).

**Tools cited:** [michail2020jgrapht](../../references.html#michail2020jgrapht)

## Goldberg Maximum Density Subgraph Algorithm Node Weight Per Edge Weight {#cat_density_edge_goldberg_maximum_per_subgraph_weight}

Measure id: `cat_density_edge_goldberg_maximum_per_subgraph_weight`. Original family: Inference (QAP, null models).

<p><strong>Definition.</strong> Goldberg maximum-density subgraph with node weight per edge weight; documented only.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/jgrapht.html">JGraphT</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_density_edge_goldberg_maximum_per_subgraph_weight-jgrapht">details</a></td><td><code>GoldbergMaximumDensitySubgraphAlgorithmNodeWeightPerEdgeWeight</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_density_edge_goldberg_maximum_per_subgraph_weight-jgrapht"></a>**[JGraphT](../../tools/jgrapht.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. JGraphT 1.5.2 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: JGraphT 1.5.2 javadoc: all classes and interfaces (org.jgrapht.\*).

**Tools cited:** [michail2020jgrapht](../../references.html#michail2020jgrapht)

## Goldberg Maximum Density Subgraph Algorithm Node Weights {#cat_density_goldberg_maximum_subgraph_weights}

Measure id: `cat_density_goldberg_maximum_subgraph_weights`. Original family: Inference (QAP, null models).

<p><strong>Definition.</strong> Goldberg maximum-density subgraph with node weights; documented only.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/jgrapht.html">JGraphT</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_density_goldberg_maximum_subgraph_weights-jgrapht">details</a></td><td><code>GoldbergMaximumDensitySubgraphAlgorithmNodeWeights</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_density_goldberg_maximum_subgraph_weights-jgrapht"></a>**[JGraphT](../../tools/jgrapht.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. JGraphT 1.5.2 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: JGraphT 1.5.2 javadoc: all classes and interfaces (org.jgrapht.\*).

**Tools cited:** [michail2020jgrapht](../../references.html#michail2020jgrapht)
{% endraw %}
