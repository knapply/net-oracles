---
title: "Kuratowski subgraph and counterexample"
layout: default
parent: "Graph theory and combinatorics"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Kuratowski subgraph and counterexample {#concept-top}

Family: [Graph theory and combinatorics](index.html). Subfamily: Planarity. Concept id: `kuratowski_subgraph`. 2 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(n=|V|\)</td><td>number of nodes</td></tr><tr><td>\(m=|E|\)</td><td>number of edges</td></tr><tr><td>\(K_5,\ K_{3,3}\)</td><td>the complete graph on 5 nodes, the complete bipartite graph on 3+3</td></tr></tbody></table></div>

## Definition {#concept-definition}



<div class="formula-block"><p class="formula-name"><strong>Kuratowski's theorem (Kuratowski 1930)</strong> <span class="applies">applies to: undirected</span></p><div class="formula">\[G\ \text{planar}\iff G\ \text{has no subgraph that is a subdivision of }K_5\ \text{or}\ K_{3,3}\]</div><p class="formula-where">A non-planar graph contains such a subgraph (a Kuratowski subgraph, also called a counterexample to planarity); it is not unique.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#st_counterexample">Counterexample</a></td><td><code>st_counterexample</code></td><td>1</td><td>A Kuratowski subgraph, as sorted edges (none for a planar graph); which one is found follows the order of edge deletion.</td></tr><tr><td><a href="#st_kuratowski">Kuratowski</a></td><td><code>st_kuratowski</code></td><td>2</td><td>1 if the counterexample reduces to \(K_5\) or \(K_{3,3}\) after smoothing degree-2 nodes, -1 if the graph is planar.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/boost.html">Boost Graph Library</a></th></tr></thead><tbody><tr><td title="The graph has no nodes (n = 0)."><strong>Empty graph</strong></td><td class="def">Planar: no subgraph.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has fewer nodes than a normalizing constant or a term of the formula needs (for example n &lt; 3 when dividing by (n-1)(n-2)), so a division by zero or an empty sum arises."><strong>Too few nodes for the formula</strong></td><td class="def">Fewer than 5 nodes: planar.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (pair, single_node).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Every pair of distinct nodes is joined by an edge. All nodes are structurally equivalent."><strong>Complete graph</strong></td><td class="def">\(K_n\) for \(n\ge5\) contains \(K_5\).</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (complete6, complete5_dir).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The node set splits into two classes with edges only between classes (periodic structure; two-mode data)."><strong>Bipartite or two-mode graph</strong></td><td class="def">\(K_{3,3}\) itself is the smallest non-planar bipartite graph.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (davis_twomode, southern_women, twomode_random).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Several Kuratowski subgraphs may exist.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (karate, kite, les_miserables).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Empty graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Too few nodes for the formula</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (pair, single_node). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Complete graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (complete6, complete5_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Bipartite or two-mode graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (davis_twomode, southern_women, twomode_random). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Ties and equal values</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (karate, kite, les_miserables). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details></div>

## References {#concept-references}

- [kuratowski1930probleme](../../references.html#kuratowski1930probleme) Kuratowski, C. (1930) Sur le problème des courbes gauches en Topologie. *Fundamenta Mathematicae*, 15, 271–283. doi:10.4064/fm-15-1-271-283

## Counterexample {#st_counterexample}

**One source on some networks:** `pl_kuratowski_nx` on 39 of 41, `st_counterexample` on 39 of 41.

Measure id: `st_counterexample`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> A Kuratowski subgraph, as sorted edges (none for a planar graph); which one is found follows the order of edge deletion.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: one source. It is equal only to a restatement of itself or to our own formula on its output. <a href="#why-st_counterexample-networkx">details</a></td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 2 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>pl_kuratowski_nx</code>, <code>st_counterexample</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-st_counterexample-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworkX 3.7 was run, but no comparison settles whether its value is right. Its value equals the reference on complete5\_dir, complete6, davis\_twomode, gnp\_dir\_dense, gnp\_dir\_sparse, gnp\_und\_dense and 20 more, but the definition it is held to there restates this tool's own procedure: the two are one source, and their equality is no agreement. On cut\_node\_multi, cycle7\_dir, empty, florentine, kite, pair and 9 more it gives no value, as the source it is compared with, which says nothing of the values it gives.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>st_counterexample</code></td><td>NetworkX</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 0, rel 0</td><td><code>sorted edges of nx.get_counterexample(G), or NA if planar</code></td><td></td></tr></tbody></table></div>

**Harness files:** [harness/manifest/structure_nx.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/structure_nx.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>st_counterexample</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/structure_nx_networkx_oracle.py">structure_nx_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/st_counterexample.csv">karate</a></td></tr></tbody></table></div>

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)

## Kuratowski {#st_kuratowski}

Measure id: `st_kuratowski`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> 1 if the counterexample reduces to \(K_5\) or \(K_{3,3}\) after smoothing degree-2 nodes, -1 if the graph is planar.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: it agrees only where neither side has a value. <a href="#why-st_kuratowski-networkx">details</a></td><td></td><td></td></tr><tr><td><a href="../../tools/boost.html">Boost Graph Library</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: it agrees only where neither side has a value. <a href="#why-st_kuratowski-boost">details</a></td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 4 (entries of the manifest, by tool)</summary>
<ul>
<li>Boost Graph Library: <code>pl_kuratowski_contained</code></li>
<li>NetworkX: <code>pl_kuratowski_contained</code>, <code>pl_kuratowski_valid</code>, <code>st_kuratowski</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-st_kuratowski-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworkX 3.7 was run, but no comparison settles whether its value is right. On cut\_node\_multi, cycle7\_dir, empty, florentine, kite, pair and 9 more it gives no value, as the source it is compared with, which says nothing of the values it gives. It agrees on complete5\_dir, complete6, davis\_twomode, gnp\_dir\_dense, gnp\_dir\_sparse, gnp\_und\_dense and 20 more, but the reference value is the same number on every network, so agreeing with it says nothing.
- <a id="why-st_kuratowski-boost"></a>**[Boost Graph Library](../../tools/boost.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> Boost Graph Library 1.92 was run, but no comparison settles whether its value is right. On cut\_node\_multi, cycle7\_dir, empty, florentine, kite, pair and 9 more it gives no value, as the source it is compared with, which says nothing of the values it gives. It agrees on complete5\_dir, complete6, davis\_twomode, gnp\_dir\_dense, gnp\_dir\_sparse, gnp\_und\_dense and 20 more, but the reference value is the same number on every network, so agreeing with it says nothing.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>st_kuratowski</code></td><td>NetworkX</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 0, rel 0</td><td><code>1 if nx.get_counterexample(G) smooths to K5 or K3,3, NA if planar</code></td><td></td></tr></tbody></table></div>

**Harness files:** [harness/manifest/structure_nx.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/structure_nx.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>st_kuratowski</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/structure_nx_networkx_oracle.py">structure_nx_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/st_kuratowski.csv">karate</a></td></tr></tbody></table></div>

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring), [siek2002boost](../../references.html#siek2002boost)
{% endraw %}
