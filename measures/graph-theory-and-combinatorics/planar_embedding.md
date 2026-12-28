---
title: "Planar embedding"
layout: default
parent: "Graph theory and combinatorics"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Planar embedding {#concept-top}

Family: [Graph theory and combinatorics](index.html). Subfamily: Planarity. Concept id: `planar_embedding`. 2 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(n=|V|\)</td><td>number of nodes</td></tr><tr><td>\(m=|E|\)</td><td>number of edges</td></tr><tr><td>\(F\)</td><td>number of faces of an embedding</td></tr><tr><td>\(c\)</td><td>number of connected components</td></tr></tbody></table></div>

## Definition {#concept-definition}



<div class="formula-block"><p class="formula-name"><strong>Euler's formula for planar embeddings (Euler 1741)</strong> <span class="applies">applies to: undirected</span></p><div class="formula">\[n-m+F=1+c\]</div><p class="formula-where">For a planar embedding of a graph with \(c\) components, counting the outer face. An embedding is described by the clockwise order of the neighbours of each node (a rotation system); the left-right test (de Fraysseix and Rosenstiehl 1982; Brandes 2009) constructs one.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#st_embedding">Embedding</a></td><td><code>st_embedding</code></td><td>2</td><td>The embedding as the clockwise neighbours of every node (not unique; none if the graph is not planar).</td></tr><tr><td><a href="#st_embedding_euler">Embedding euler</a></td><td><code>st_embedding_euler</code></td><td>1</td><td>The check \(n-m+F=1+c\) on the faces of the embedding found; yes for planar graphs.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/boost.html">Boost Graph Library</a></th></tr></thead><tbody><tr><td title="The graph has no nodes (n = 0)."><strong>Empty graph</strong></td><td class="def">The empty embedding.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">One face: \(1-0+1=2\).</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (single_node).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An undirected graph with more than one connected component, or a directed graph that is not weakly connected: some pairs of nodes have no path."><strong>Disconnected graph</strong></td><td class="def">\(c&gt;1\) enters Euler's formula.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (two_triangles_isolate, gnp_und_sparse, multi_loops_und).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">A planar graph generally has many embeddings.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (karate, kite, les_miserables).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">Loops are drawn without crossing; they add a face.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Parallel edges add a face each.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Empty graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Single node</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (single_node). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Disconnected graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (two_triangles_isolate, gnp_und_sparse, multi_loops_und). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Ties and equal values</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (karate, kite, les_miserables). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Self-loops</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Parallel edges</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details></div>

## References {#concept-references}

- [euler1741solutio](../../references.html#euler1741solutio) Euler, L. (1741) Solutio Problematis ad Geometriam Situs Pertinentis. *Commentarii Academiae Scientiarum Petropolitanae*, 8, 128–140.
- [defraysseix1982depth](../../references.html#defraysseix1982depth) de Fraysseix, H.; Rosenstiehl, P. (1982) A Depth-First-Search Characterization of Planarity. *Graph Theory*, 13, 75–80. doi:10.1016/S0304-0208(08)73550-3
- [brandes2009left](../../references.html#brandes2009left) Brandes, U. (2009) The Left-Right Planarity Test.

## Embedding {#st_embedding}

**Not established for every form.** `pl_embedding`, `st_embedding`: sources agree only where the answer takes no work (no value, 0 or one number at every node, the components, one group of all nodes, or a network of one or two nodes), so a match says nothing about the tool.

Measure id: `st_embedding`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> The embedding as the clockwise neighbours of every node (not unique; none if the graph is not planar).</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: it is documented to differ, and no other source can confirm its value. <a href="#why-st_embedding-networkx">details</a></td><td></td><td></td></tr><tr><td><a href="../../tools/boost.html">Boost Graph Library</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: it agrees only where neither side has a value. <a href="#why-st_embedding-boost">details</a></td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 6 (entries of the manifest, by tool)</summary>
<ul>
<li>Boost Graph Library: <code>pl_embedding_valid</code></li>
<li>NetworkX: <code>pl_embedding</code>, <code>pl_embedding_darts</code>, <code>pl_embedding_smallest</code>, <code>pl_embedding_valid</code>, <code>st_embedding</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-st_embedding-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworkX 3.7 was run, but no comparison settles whether its value is right. It is documented to differ on cut\_node\_multi, cycle7\_dir, florentine, kite, path10, real\_small\_glottolog\_chibchan and 6 more, and no other source can confirm its value there. No other tool, and no independent evaluation of the definition, has a value on cut\_node\_multi, cycle7\_dir, florentine, kite, path10, real\_small\_glottolog\_chibchan and 6 more. On complete5\_dir, complete6, davis\_twomode, gnp\_dir\_dense, gnp\_dir\_sparse, gnp\_und\_dense and 20 more neither it nor the side it is compared with has a value, so none of its values is tested there. It agrees on cut\_node\_multi, cycle7\_dir, empty, florentine, kite, pair and 9 more, but the reference value is the same number on every network, so agreeing with it says nothing. Of 6 comparisons with the reference value 6 agree and 0 differ.
- <a id="why-st_embedding-boost"></a>**[Boost Graph Library](../../tools/boost.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> Boost Graph Library 1.92 was run, but no comparison settles whether its value is right. On complete5\_dir, complete6, davis\_twomode, gnp\_dir\_dense, gnp\_dir\_sparse, gnp\_und\_dense and 20 more neither it nor the side it is compared with has a value, so none of its values is tested there. It agrees on cut\_node\_multi, cycle7\_dir, empty, florentine, kite, pair and 9 more, but the reference value is the same number on every network, so agreeing with it says nothing.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>pl_embedding</code></td><td>NetworkX</td><td>any</td><td>differs</td><td>directed, undirected</td><td></td><td>abs 0, rel 0</td><td><code>check_planarity(G)[1].get_data(): each node's neighbours clockwise from the leftmost, flat with a count first; NA if not planar</code></td><td>Not uniquely defined on the listed fixtures: NetworkX's answer follows the order in which Python iterates the nodes (set and dict order), which decides its ties and starting points. On each listed fixture NetworkX's own procedure, run on the same graph with its nodes renamed and its answer mapped back, gives another answer, not the same one written in another order (scripts/order_dependence.py names the renaming and says how answers are compared), so several answers fit the procedure and none may stand as the reference. On the fixtures not listed no renaming changed it. pl_embedding_valid checks that a candidate's rotation system is a planar embedding of the graph.</td></tr><tr><td><code>pl_embedding_smallest</code></td><td>NetworkX</td><td>any</td><td>differs</td><td>directed, undirected</td><td></td><td>abs 0, rel 0</td><td><code>check_planarity(G)[1].get_data() with every node's cyclic list rotated to start at its smallest neighbour; NA if not planar</code></td><td>Not uniquely defined on the listed fixtures: NetworkX's answer follows the order in which Python iterates the nodes (set and dict order), which decides its ties and starting points. On each listed fixture NetworkX's own procedure, run on the same graph with its nodes renamed and its answer mapped back, gives another answer, not the same one written in another order (scripts/order_dependence.py names the renaming and says how answers are compared), so several answers fit the procedure and none may stand as the reference. On the fixtures not listed no renaming changed it. pl_embedding_valid checks that a candidate's rotation system is a planar embedding of the graph.</td></tr><tr><td><code>st_embedding</code></td><td>NetworkX</td><td>any</td><td>differs</td><td>directed, undirected</td><td></td><td>abs 0, rel 0</td><td><code>check_planarity(G)[1].get_data(): each node's neighbours clockwise, flat with a count first; NA if not planar</code></td><td>Not uniquely defined on the listed fixtures: NetworkX's answer follows the order in which Python iterates the nodes (set and dict order), which decides its ties and starting points. On each listed fixture NetworkX's own procedure, run on the same graph with its nodes renamed and its answer mapped back, gives another answer, not the same one written in another order (scripts/order_dependence.py names the renaming and says how answers are compared), so several answers fit the procedure and none may stand as the reference. On the fixtures not listed no renaming changed it. st_embedding_euler checks a candidate's rotation system by Euler's formula.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/planarity.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/planarity.yaml); [harness/manifest/structure_nx.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/structure_nx.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>pl_embedding</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/planarity_networkx_oracle.py">planarity_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/pl_embedding.csv">karate</a></td></tr><tr><td><code>pl_embedding_smallest</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/planarity_networkx_oracle.py">planarity_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/pl_embedding_smallest.csv">karate</a></td></tr><tr><td><code>st_embedding</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/structure_nx_networkx_oracle.py">structure_nx_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/st_embedding.csv">karate</a></td></tr></tbody></table></div>

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring), [siek2002boost](../../references.html#siek2002boost)

## Embedding euler {#st_embedding_euler}

Measure id: `st_embedding_euler`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> The check \(n-m+F=1+c\) on the faces of the embedding found; yes for planar graphs.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: it agrees only where neither side has a value. <a href="#why-st_embedding_euler-networkx">details</a></td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>st_embedding_euler</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-st_embedding_euler-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworkX 3.7 was run, but no comparison settles whether its value is right. On complete5\_dir, complete6, davis\_twomode, gnp\_dir\_dense, gnp\_dir\_sparse, gnp\_und\_dense and 20 more neither it nor the side it is compared with has a value, so none of its values is tested there. It agrees on cut\_node\_multi, cycle7\_dir, empty, florentine, kite, pair and 9 more, but the reference value is the same number on every network, so agreeing with it says nothing.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>st_embedding_euler</code></td><td>NetworkX</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 0, rel 0</td><td><code>1 if the faces of check_planarity(G)[1] satisfy V - E + F = 1 + C, NA if not planar</code></td><td></td></tr></tbody></table></div>

**Harness files:** [harness/manifest/structure_nx.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/structure_nx.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>st_embedding_euler</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/structure_nx_networkx_oracle.py">structure_nx_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/st_embedding_euler.csv">karate</a></td></tr></tbody></table></div>

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
