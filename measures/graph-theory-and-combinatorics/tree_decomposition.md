---
title: "Tree decomposition and treewidth"
layout: default
parent: "Graph theory and combinatorics"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Tree decomposition and treewidth {#concept-top}

Family: [Graph theory and combinatorics](index.html). Subfamily: Tree decomposition. Concept id: `tree_decomposition`. 2 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(n=|V|\)</td><td>number of nodes</td></tr><tr><td>\(m=|E|\)</td><td>number of edges</td></tr><tr><td>\(\{X_i\}_{i\in I}\)</td><td>bags, subsets of \(V\)</td></tr><tr><td>\(T\)</td><td>tree on the index set \(I\)</td></tr><tr><td>\(\operatorname{tw}(G)\)</td><td>treewidth</td></tr></tbody></table></div>

## Definition {#concept-definition}

A tree of overlapping groups of nodes that covers every edge; the treewidth is the size of the largest group, less one, in the best such tree. Most functions use a heuristic and give an upper bound.

<div class="formula-block"><p class="formula-name"><strong>Tree decomposition and width (Bodlaender and Koster 2010)</strong> <span class="applies">applies to: undirected</span></p><div class="formula">\[\bigcup_iX_i=V;\ \forall uv\in E\ \exists i:\ u,v\in X_i;\ \forall v:\ \{i:v\in X_i\}\text{ induces a subtree of }T;\qquad\text{width}=\max_i|X_i|-1\]</div><p class="formula-where">\(\operatorname{tw}(G)\) is the least width over all decompositions (NP-hard).</p></div>

<div class="formula-block"><p class="formula-name"><strong>Elimination heuristics</strong> <span class="applies">applies to: undirected</span></p><div class="formula">\[\text{eliminate }v=\arg\min\ \deg(v)\ \ (\text{min-degree})\ \text{or}\ \arg\min\ |\text{fill edges}|\ \ (\text{min-fill-in});\ \text{bag}=N[v];\ \text{connect }N(v)\text{ pairwise}\]</div><p class="formula-where">Eliminating nodes in this greedy order gives a decomposition whose width is an upper bound on \(\operatorname{tw}(G)\); ties among nodes of equal key change the decomposition.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#ap_tw_min_degree">Tree decomposition by minimum degree</a></td><td><code>ap_tw_min_degree</code></td><td>1</td><td>Width and bags from the min-degree heuristic; the bags and their order depend on tie rules.</td></tr><tr><td><a href="#ap_treewidth">Treewidth</a></td><td><code>ap_treewidth</code></td><td>1</td><td>Width and bags from the min-fill-in heuristic, as bags and edges between bags.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th></tr></thead><tbody><tr><td title="The graph has no nodes (n = 0)."><strong>Empty graph</strong></td><td class="def">No bags; width \(-1\) by convention.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">Width 0.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (empty).">agrees</span></td></tr><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">Width 0.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (single_node).">agrees</span></td></tr><tr><td title="Every pair of distinct nodes is joined by an edge. All nodes are structurally equivalent."><strong>Complete graph</strong></td><td class="def">One bag \(V\): width \(n-1\).</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (complete6, complete5_dir).">agrees</span></td></tr><tr><td title="An undirected graph with more than one connected component, or a directed graph that is not weakly connected: some pairs of nodes have no path."><strong>Disconnected graph</strong></td><td class="def">The width is the maximum over the components; the tree is a forest or joins them arbitrarily.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (two_triangles_isolate, gnp_und_sparse, multi_loops_und).">agrees</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">Loops do not constrain a decomposition.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir).">agrees</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Parallel edges do not either: the decomposition is for the simple graph.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir).">agrees</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Equal degree or fill: several decompositions, widths can differ.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (karate, kite, les_miserables).">agrees</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">Directions are ignored.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (karate, gnp_dir_dense).">agrees</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Empty graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Edgeless graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (empty). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Single node</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (single_node). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Complete graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (complete6, complete5_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Disconnected graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (two_triangles_isolate, gnp_und_sparse, multi_loops_und). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Self-loops</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Parallel edges</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Ties and equal values</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (karate, kite, les_miserables). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Undirected versus directed input</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (karate, gnp_dir_dense). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details></div>

## References {#concept-references}

- [bodlaender2010treewidth](../../references.html#bodlaender2010treewidth) Bodlaender, H.L.; Koster, A.M.C.A. (2010) Treewidth Computations I. Upper Bounds. *Information and Computation*, 208(3), 259–275. doi:10.1016/j.ic.2009.03.008

## Tree decomposition by minimum degree {#ap_tw_min_degree}

**Not established for every form.** `ap_tw_min_degree`: sources agree only where the answer takes no work (no value, 0 or one number at every node, the components, one group of all nodes, or a network of one or two nodes), so a match says nothing about the tool.

Measure id: `ap_tw_min_degree`. Original family: Graph theory and combinatorics.

**Definition.** Tree decomposition of a simple undirected network by an elimination heuristic: the bags, the edges between bags and the width.

<p><strong>What is computed.</strong> Width and bags from the min-degree heuristic; the bags and their order depend on tie rules.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: it is documented to differ, and no other source can confirm its value. <a href="#why-ap_tw_min_degree-networkx">details</a></td><td><code>treewidth_min_degree</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 2 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>ap_tw_min_degree</code>, <code>ap_tw_min_degree_valid</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-ap_tw_min_degree-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworkX 3.7 was run, but no comparison settles whether its value is right. It is documented to differ on cut\_node\_multi, cycle7\_dir, davis\_twomode, empty, florentine, gnp\_dir\_dense and 30 more, and no other source can confirm its value there. No other tool, and no independent evaluation of the definition, has a value on cut\_node\_multi, cycle7\_dir, davis\_twomode, empty, florentine, gnp\_dir\_dense and 30 more. It agrees on complete5\_dir, complete6, cut\_node\_multi, cycle7\_dir, davis\_twomode, empty and 35 more, but the reference value is the same number on every network, so agreeing with it says nothing.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>ap_tw_min_degree</code></td><td>NetworkX</td><td>any</td><td>differs</td><td>directed, undirected</td><td></td><td>abs 0, rel 0</td><td><code>nx.approximation.treewidth_min_degree(G_sorted): the width, the bags in decomposition order (sorted), then (-1, i, j) per edge</code></td><td>Not uniquely defined on the listed fixtures: NetworkX's answer follows which node of least degree is eliminated first among ties, set by the order in which Python iterates the nodes. On each listed fixture NetworkX's own procedure, run on the same graph with its nodes renamed and its answer mapped back, gives another answer (scripts/order_dependence.py names the renaming), so several answers fit the procedure and none may stand as the reference. On the fixtures not listed no renaming changed it. ap_tw_min_degree_valid checks an answer's decomposition (bags cover every node and edge, a tree with the running intersection property, the width its largest bag less one).</td></tr><tr><td><code>ap_tw_min_degree_valid</code></td><td>NetworkX</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 0, rel 0</td><td><code>the same checks on NetworkX's decomposition</code></td><td></td></tr></tbody></table></div>

**Harness files:** [harness/manifest/approximation.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/approximation.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>ap_tw_min_degree</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/approximation_networkx_oracle.py">approximation_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/ap_tw_min_degree.csv">karate</a></td></tr><tr><td><code>ap_tw_min_degree_valid</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/approximation_networkx_oracle.py">approximation_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/ap_tw_min_degree_valid.csv">karate</a></td></tr></tbody></table></div>

**Left out of the network before the tool was asked**

- NetworkX, `ap_tw_min_degree`, `ap_tw_min_degree_valid`: The measure is defined between distinct nodes, and the script takes the self-loops out before it asks; NetworkX counts them and answers otherwise with them.

**References:** [bodlaender2010treewidth](../../references.html#bodlaender2010treewidth)

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)

## Treewidth {#ap_treewidth}

**One source on some networks:** `ap_treewidth` on 29 of 41.

Measure id: `ap_treewidth`. Original family: Graph theory and combinatorics.

**Definition.** Tree decomposition of a simple undirected network by an elimination heuristic: the bags, the edges between bags and the width.

<p><strong>What is computed.</strong> Width and bags from the min-fill-in heuristic, as bags and edges between bags.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: one source. It is equal only to a restatement of itself or to our own formula on its output. <a href="#why-ap_treewidth-networkx">details</a></td><td><code>treewidth_min_fill_in</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>ap_treewidth</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-ap_treewidth-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworkX 3.7 was run, but no comparison settles whether its value is right. Its value equals the reference on complete5\_dir, complete6, cut\_node\_multi, cycle7\_dir, davis\_twomode, empty and 35 more, but the definition it is held to there restates this tool's own procedure: the two are one source, and their equality is no agreement.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>ap_treewidth</code></td><td>NetworkX</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 0, rel 0</td><td><code>(width, bags) of nx.approximation.treewidth_min_fill_in(G_sorted)</code></td><td></td></tr></tbody></table></div>

**Harness files:** [harness/manifest/approximation.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/approximation.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>ap_treewidth</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/approximation_networkx_oracle.py">approximation_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/ap_treewidth.csv">karate</a></td></tr></tbody></table></div>

**References:** [bodlaender2010treewidth](../../references.html#bodlaender2010treewidth)

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
