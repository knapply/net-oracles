---
title: "Maximum-weight clique"
layout: default
parent: "Cohesion and subgroups"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Maximum-weight clique {#concept-top}

**Not established: no reference value.** [Max weight clique nodes](#max_weight_clique_nodes): see the first lines there.

Family: [Cohesion and subgroups](index.html). Subfamily: Cliques. Concept id: `max_weight_clique`. 3 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>simple undirected graph (direction ignored, parallel edges merged, loops dropped) with node set \(V\), \(n=|V|\)</td></tr><tr><td>\(w_v\)</td><td>weight of node \(v\) (integer or real)</td></tr><tr><td>\(\mathcal C(G)\)</td><td>set of cliques</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Definition partly written:* The problem is stated from its definition; the original algorithm paper is not in the bibliography, so no citation is given. cat\_clique\_largest\_weighted (igraph) is documented only and was never run.

<div class="formula-block"><p class="formula-name"><strong>Maximum-weight clique</strong> <span class="applies">applies to: undirected, simple</span></p><div class="formula">\[S^\star\in\arg\max_{S\in\mathcal C(G)}\sum_{v\in S}w_v\]</div><p class="formula-where">A clique whose node weights sum to the maximum; with all weights 1 it is a maximum clique. Positive weights make the optimum a maximal clique; zero or negative weights can make the empty clique (weight 0) best, and the optimum need not be unique.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#max_weight_clique">Max weight clique</a></td><td><code>max_weight_clique</code></td><td>1</td><td>The pair (total weight, 1 if the returned nodes form a clique) of one maximum-weight clique.</td></tr><tr><td><a href="#cat_clique_largest_weighted">Largest weighted cliques</a></td><td><code>cat_clique_largest_weighted</code></td><td>1</td><td>Documented for igraph as the largest weighted cliques; not recorded in detail.</td></tr><tr><td><a href="#max_weight_clique_nodes">Max weight clique nodes</a></td><td><code>max_weight_clique_nodes</code></td><td>1</td><td>The members of one maximum-weight clique, in the order in which the search adds them (the set is defined only up to ties).</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/igraph.html">igraph (R)</a></th></tr></thead><tbody><tr><td title="The graph has no nodes (n = 0)."><strong>Empty graph</strong></td><td class="def">Only the empty clique, of weight 0.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">The single node of largest weight (if positive).</td><td><span class="nr" title="No comparison of this tool on this kind of input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Edges with weight 0."><strong>Zero weights</strong></td><td class="def">Nodes of weight 0 add nothing to the sum; the optimum may not be unique.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Edges with a negative weight."><strong>Negative weights</strong></td><td class="def">A node of negative weight lowers any clique containing it: the optimum never contains it unless forced, and may be the empty set.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Several cliques can reach the maximum weight; the definition names the value, not which set is returned.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (karate, kite, les_miserables).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Every pair of distinct nodes is joined by an edge. All nodes are structurally equivalent."><strong>Complete graph</strong></td><td class="def">All nodes with positive weight.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (complete6).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Empty graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Edgeless graph</summary><ul><li><strong>NetworkX</strong>: not recorded. No comparison of this tool on this kind of input. <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Zero weights</summary><ul><li>No tool entries.</li></ul></details><details><summary>Negative weights</summary><ul><li>No tool entries.</li></ul></details><details><summary>Ties and equal values</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (karate, kite, les_miserables). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Complete graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (complete6). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details></div>

## Max weight clique {#max_weight_clique}

Measure id: `max_weight_clique`. Original family: Cohesion and subgroups.

<p><strong>Definition.</strong> The pair (total weight, 1 if the returned nodes form a clique) of one maximum-weight clique.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>max_weight_clique</code></li>
</ul>
</details>

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>max_weight_clique</code></td><td>NetworkX</td><td>undirected</td><td>agrees</td><td></td><td></td><td>abs 0, rel 0</td><td><code>nx.max_weight_clique(G) with node attribute weight = (7 v mod 5) - 1: (weight, 1 if the nodes form a clique)</code></td><td></td></tr></tbody></table></div>

**Harness files:** [harness/manifest/combinatorial.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/combinatorial.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>max_weight_clique</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/combinatorial_networkx_oracle.py">combinatorial_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/max_weight_clique.csv">karate</a></td></tr></tbody></table></div>

**Left out of the network before the tool was asked**

- NetworkX, `max_weight_clique`: The measure is defined between distinct nodes, and the script takes the self-loops out before it asks; NetworkX counts them and answers otherwise with them.

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)

## Largest weighted cliques {#cat_clique_largest_weighted}

Measure id: `cat_clique_largest_weighted`. Original family: Cohesion and subgroups.

<p><strong>Definition.</strong> Documented for igraph as the largest weighted cliques; not recorded in detail.</p>

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_clique_largest_weighted-igraph">details</a></td><td><code>largest_weighted_cliques</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_clique_largest_weighted-igraph"></a>**[igraph (R)](../../tools/igraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (R) 2.3.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package igraph: exported functions and help titles.

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph)

## Max weight clique nodes {#max_weight_clique_nodes}

**Not established: no reference value.** Several answers are right and the tool returns one of them, so only the properties of an answer can be checked (`max_weight_clique_nodes`).

Measure id: `max_weight_clique_nodes`. Original family: Cohesion and subgroups.

<p><strong>Definition.</strong> The members of one maximum-weight clique, in the order in which the search adds them (the set is defined only up to ties).</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>nothing else</td><td>Not judged: it is documented to differ, and no other source can confirm its value. <a href="#why-max_weight_clique_nodes-networkx">details</a></td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>max_weight_clique_nodes</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-max_weight_clique_nodes-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworkX 3.7 was run, but no comparison settles whether its value is right. It is documented to differ on complete6, cut\_node\_multi, davis\_twomode, florentine, gnp\_und\_dense, gnp\_und\_sparse and 18 more, and no other source can confirm its value there. No other tool, and no independent evaluation of the definition, has a value on complete6, cut\_node\_multi, davis\_twomode, florentine, gnp\_und\_dense, gnp\_und\_sparse and 18 more.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>max_weight_clique_nodes</code></td><td>NetworkX</td><td>undirected</td><td>differs</td><td>undirected</td><td></td><td>abs 0, rel 0</td><td><code>nx.max_weight_clique(G)[0] (members in the order NetworkX's branch and bound adds them)</code></td><td>Not uniquely defined on the listed fixtures: NetworkX's answer follows the order in which Python iterates the nodes (set and dict order), which decides its ties and starting points. On each listed fixture NetworkX's own procedure, run on the same graph with its nodes renamed and its answer mapped back, gives another answer, not the same one written in another order (scripts/order_dependence.py names the renaming and says how answers are compared), so several answers fit the procedure and none may stand as the reference. On the fixtures not listed no renaming changed it. What changes is the clique itself (another clique of the same weight). max_weight_clique checks the weight of a candidate's clique and that it is a clique. The renamings keep every node's weight ((7 v) mod 5 - 1).</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/combinatorial.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/combinatorial.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>max_weight_clique_nodes</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/combinatorial_networkx_oracle.py">combinatorial_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/max_weight_clique_nodes.csv">karate</a></td></tr></tbody></table></div>

**Left out of the network before the tool was asked**

- NetworkX, `max_weight_clique_nodes`: The measure is defined between distinct nodes, and the script takes the self-loops out before it asks; NetworkX counts them and answers otherwise with them.

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
