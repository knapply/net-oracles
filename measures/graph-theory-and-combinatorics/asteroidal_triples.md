---
title: "Asteroidal triples and AT-free graphs"
layout: default
parent: "Graph theory and combinatorics"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Asteroidal triples and AT-free graphs {#concept-top}

Family: [Graph theory and combinatorics](index.html). Subfamily: Chordal, perfect and special graph classes. Concept id: `asteroidal_triples`. 2 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(n=|V|\)</td><td>number of nodes</td></tr><tr><td>\(m=|E|\)</td><td>number of edges</td></tr><tr><td>\(N(v)\)</td><td>set of neighbours of \(v\) (adjacent nodes); \(d_v=|N(v)|\) in a simple graph</td></tr><tr><td>\(N[v]\)</td><td>closed neighbourhood \(N(v)\cup\{v\}\)</td></tr></tbody></table></div>

## Definition {#concept-definition}



<div class="formula-block"><p class="formula-name"><strong>Asteroidal triple (Lekkerkerker and Boland 1962)</strong> <span class="applies">applies to: undirected</span></p><div class="formula">\[\{a,b,c\}\ \text{pairwise non-adjacent and, for each of the three, the other two are joined by a path avoiding its closed neighbourhood}\]</div><p class="formula-where">Three pairwise non-adjacent nodes such that for each one the other two lie in the same component of \(G-N[\cdot]\) of it. A graph without such a triple is AT-free (interval graphs are the chordal AT-free graphs).</p></div>

<div class="formula-block"><p class="formula-name"><strong>AT-free test</strong> <span class="applies">applies to: undirected</span></p><div class="formula">\[G\ \text{is AT-free}\iff\text{no asteroidal triple exists}\]</div><p class="formula-where">True when \(n&lt;3\) or when no triple of non-adjacent nodes qualifies.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#st_asteroidal">Asteroidal</a></td><td><code>st_asteroidal</code></td><td>1</td><td>A triple (or none) found by search; when several triples exist which one is returned follows the iteration order of the implementation.</td></tr><tr><td><a href="#st_at_free">Test for no asteroidal triple</a></td><td><code>st_at_free</code></td><td>1</td><td>The yes/no test: no asteroidal triple.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th></tr></thead><tbody><tr><td title="The graph has no nodes (n = 0)."><strong>Empty graph</strong></td><td class="def">No triple: AT-free.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has fewer nodes than a normalizing constant or a term of the formula needs (for example n &lt; 3 when dividing by (n-1)(n-2)), so a division by zero or an empty sum arises."><strong>Too few nodes for the formula</strong></td><td class="def">Fewer than three nodes: no triple, AT-free.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (single_node).">agrees</span></td></tr><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">Any three nodes are pairwise non-adjacent but are not joined by paths: no triple.</td><td><span class="nr" title="No comparison of this tool on this kind of input.">not recorded</span></td></tr><tr><td title="Every pair of distinct nodes is joined by an edge. All nodes are structurally equivalent."><strong>Complete graph</strong></td><td class="def">No three pairwise non-adjacent nodes: AT-free.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (complete6).">agrees</span></td></tr><tr><td title="An undirected graph with more than one connected component, or a directed graph that is not weakly connected: some pairs of nodes have no path."><strong>Disconnected graph</strong></td><td class="def">A path between two of the nodes is needed, so triples live inside one component.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (two_triangles_isolate, gnp_und_sparse, multi_loops_und).">agrees</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Several asteroidal triples can exist; the test is unique, the triple is not.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (karate, kite, les_miserables).">agrees</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Empty graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Too few nodes for the formula</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (single_node). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Edgeless graph</summary><ul><li><strong>NetworkX</strong>: not recorded. No comparison of this tool on this kind of input. <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Complete graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (complete6). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Disconnected graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (two_triangles_isolate, gnp_und_sparse, multi_loops_und). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Ties and equal values</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (karate, kite, les_miserables). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details></div>

## References {#concept-references}

- [lekkerkerker1962representation](../../references.html#lekkerkerker1962representation) Lekkerkerker, C.G.; Boland, J.C. (1962) Representation of a Finite Graph by a Set of Intervals on the Real Line. *Fundamenta Mathematicae*, 51(1), 45–64. doi:10.4064/fm-51-1-45-64

## Asteroidal {#st_asteroidal}

**Not established for every form.** `st_asteroidal`: sources agree only where the answer takes no work (no value, 0 or one number at every node, the components, one group of all nodes, or a network of one or two nodes), so a match says nothing about the tool.

Measure id: `st_asteroidal`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> A triple (or none) found by search; when several triples exist which one is returned follows the iteration order of the implementation.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: it is documented to differ, and no other source can confirm its value. <a href="#why-st_asteroidal-networkx">details</a></td><td><code>find_asteroidal_triple</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 2 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>st_asteroidal</code>, <code>st_asteroidal_valid</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-st_asteroidal-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworkX 3.7 was run, but no comparison settles whether its value is right. It is documented to differ on davis\_twomode, florentine, gnp\_und\_dense, gnp\_und\_sparse, karate, kite and 9 more, and no other source can confirm its value there. No other tool, and no independent evaluation of the definition, has a value on davis\_twomode, florentine, gnp\_und\_dense, gnp\_und\_sparse, karate, kite and 9 more. On complete6, cut\_node\_multi, path10, real\_small\_senate\_month, single\_node, star8 and 3 more neither it nor the side it is compared with has a value, so none of its values is tested there. It agrees on davis\_twomode, florentine, gnp\_und\_dense, gnp\_und\_sparse, karate, kite and 9 more, but the reference value is the same number on every network, so agreeing with it says nothing.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>st_asteroidal</code></td><td>NetworkX</td><td>undirected</td><td>differs</td><td>undirected</td><td></td><td>abs 0, rel 0</td><td><code>nx.find_asteroidal_triple(G): the triple, or NA</code></td><td>Not uniquely defined on the listed fixtures: NetworkX's answer follows which asteroidal triple is found first, set by the order in which Python iterates the nodes. On each listed fixture NetworkX's own procedure, run on the same graph with its nodes renamed and its answer mapped back, gives another answer (scripts/order_dependence.py names the renaming), so several answers fit the procedure and none may stand as the reference. On the fixtures not listed no renaming changed it. st_asteroidal_valid checks whether a triple exists, which does not depend on the order.</td></tr><tr><td><code>st_asteroidal_valid</code></td><td>NetworkX</td><td>undirected</td><td>agrees</td><td></td><td></td><td>abs 0, rel 0</td><td><code>1 if nx.find_asteroidal_triple(G) returns a triple, else NA</code></td><td></td></tr></tbody></table></div>

**Harness files:** [harness/manifest/structure_nx.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/structure_nx.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>st_asteroidal</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/structure_nx_networkx_oracle.py">structure_nx_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/st_asteroidal.csv">karate</a></td></tr><tr><td><code>st_asteroidal_valid</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/structure_nx_networkx_oracle.py">structure_nx_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/st_asteroidal_valid.csv">karate</a></td></tr></tbody></table></div>

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)

## Test for no asteroidal triple {#st_at_free}

Measure id: `st_at_free`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> The yes/no test: no asteroidal triple.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td><code>is_at_free</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>st_at_free</code></li>
</ul>
</details>

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>st_at_free</code></td><td>NetworkX</td><td>undirected</td><td>agrees</td><td></td><td></td><td>abs 0, rel 0</td><td><code>nx.is_at_free(G)</code></td><td></td></tr></tbody></table></div>

**Harness files:** [harness/manifest/structure_nx.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/structure_nx.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>st_at_free</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/structure_nx_networkx_oracle.py">structure_nx_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/st_at_free.csv">karate</a></td></tr></tbody></table></div>

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
