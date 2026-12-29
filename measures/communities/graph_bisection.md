---
title: "Graph bisection"
layout: default
parent: "Communities"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Graph bisection {#concept-top}

Family: [Communities](index.html). Subfamily: Graph bisection and partitioning. Concept id: `graph_bisection`. 3 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\), \(n=|V|\); every edge has a source and a target (the ends of an undirected edge are interchangeable)</td></tr><tr><td>\((A,B)\)</td><td>a bisection of \(V\) into two parts of fixed sizes</td></tr><tr><td>\(D_v\)</td><td>external minus internal cost of \(v\): edge weight to the other part minus to its own part</td></tr><tr><td>\(c_{ab}\)</td><td>weight of the edge \(\{a,b\}\)</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Definition partly written:* cat\_partitioner\_spectral (NetworKit) and cat\_bipartition\_greedy\_swap@community (NetworkX) are documented only and were never run; their objectives and options are not recorded in the sources.

<div class="formula-block"><p class="formula-name"><strong>Kernighan-Lin gain (Kernighan and Lin 1970)</strong> <span class="applies">applies to: undirected</span></p><div class="formula">\[g(a,b)=D_a+D_b-2c_{ab}\]</div><p class="formula-where">Reduction in cut weight when \(a\in A\) and \(b\in B\) are swapped. A pass swaps the pair of largest gain, locks both nodes, and applies the prefix of swaps with the largest total gain; passes repeat until no gain or a pass limit. A local search: it does not guarantee the minimum bisection, and the result depends on the starting partition and tie-breaking.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#cat_bipartition_greedy_swap-community">Greedy node swap bipartition (community)</a></td><td><code>cat_bipartition_greedy_swap@community</code></td><td>1</td><td>Documented for NetworkX as a greedy node-swap bipartition; not recorded in detail.</td></tr><tr><td><a href="#cnx_kernighan_lin">Kernighan lin</a></td><td><code>cnx_kernighan_lin</code></td><td>1</td><td>A bisection improved by the Kernighan-Lin procedure from a given starting partition, with a pass limit and optional weights.</td></tr><tr><td><a href="#cat_partitioner_spectral">Spectral Partitioner</a></td><td><code>cat_partitioner_spectral</code></td><td>1</td><td>Documented for NetworKit as a spectral partitioner; not recorded in detail.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/networkit.html">NetworKit</a></th></tr></thead><tbody><tr><td title="The graph has no nodes (n = 0)."><strong>Empty graph</strong></td><td class="def">No bisection.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">Cannot bisect one node.</td><td><span class="nr" title="No comparison of this tool on this kind of input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has exactly two nodes."><strong>Two nodes</strong></td><td class="def">One node on each side.</td><td><span class="nr" title="No comparison of this tool on this kind of input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An undirected graph with more than one connected component, or a directed graph that is not weakly connected: some pairs of nodes have no path."><strong>Disconnected graph</strong></td><td class="def">A bisection with cut 0 exists if components fit the sizes.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (two_triangles_isolate).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">Never cut.</td><td><span class="nr" title="No comparison of this tool on this kind of input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Add to the cut weight.</td><td><span class="nr" title="No comparison of this tool on this kind of input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="How edge weights enter: as lengths (costs) in path measures, as strengths (capacities, tie intensities) in degree, flow and spectral measures, or ignored."><strong>Edge weights</strong></td><td class="def">Weights are cut costs.</td><td><span class="st st-w st-conv" title="It differs as the manifest declares on the compared inputs of this kind (real_weights_und: nx_kernighan_lin).">differs</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Equal gains: the pair chosen depends on iteration order.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (karate, kite).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="A free parameter (attenuation, damping, decay, exponent, walk length) outside the range for which the series or fixed point is defined or convergent."><strong>Parameter outside its valid range</strong></td><td class="def">Part sizes must be fixed (here: halves); the pass limit bounds the effort.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Empty graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Single node</summary><ul><li><strong>NetworkX</strong>: not recorded. No comparison of this tool on this kind of input. <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Two nodes</summary><ul><li><strong>NetworkX</strong>: not recorded. No comparison of this tool on this kind of input. <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Disconnected graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (two_triangles_isolate). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Self-loops</summary><ul><li><strong>NetworkX</strong>: not recorded. No comparison of this tool on this kind of input. <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Parallel edges</summary><ul><li><strong>NetworkX</strong>: not recorded. No comparison of this tool on this kind of input. <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Edge weights</summary><ul><li><strong>NetworkX</strong>: differs. It differs as the manifest declares on the compared inputs of this kind (real_weights_und: nx_kernighan_lin). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Ties and equal values</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (karate, kite). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Parameter outside its valid range</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [kernighan1970efficient](../../references.html#kernighan1970efficient) Kernighan, B.W.; Lin, S. (1970) An Efficient Heuristic Procedure for Partitioning Graphs. *The Bell System Technical Journal*, 49(2), 291–307. doi:10.1002/j.1538-7305.1970.tb01770.x

## Greedy node swap bipartition (community) {#cat_bipartition_greedy_swap-community}

Measure id: `cat_bipartition_greedy_swap@community`. Original family: Generators and rewiring.

<p><strong>Definition.</strong> Documented for NetworkX as a greedy node-swap bipartition; not recorded in detail.</p>

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_bipartition_greedy_swap-community-networkx">details</a></td><td><code>greedy_node_swap_bipartition</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_bipartition_greedy_swap-community-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworkX 3.7 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: networkx public API (algorithms, generators, linalg, readwrite).

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)

## Kernighan lin {#cnx_kernighan_lin}

**One source on some networks:** `nx_kernighan_lin` on 2 of 13, `nx_kernighan_lin_valid` on 1 of 23.

Measure id: `cnx_kernighan_lin`. Original family: Communities.

<p><strong>Definition.</strong> A bisection improved by the Kernighan-Lin procedure from a given starting partition, with a pass limit and optional weights.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (not named): On real_weights_und and twomode_weighted the published method has one answer and NetworkX gives another, of a larger cut (39.37536 against 32.984855, and 20 against 17). <em>(reason incomplete)</em> <a href="#why-cnx_kernighan_lin-networkx">details</a></td><td><code>kernighan_lin_bisection</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 2 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>nx_kernighan_lin</code>, <code>nx_kernighan_lin_valid</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cnx_kernighan_lin-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> On real\_weights\_und and twomode\_weighted the published method has one answer and NetworkX gives another, of a larger cut (39.37536 against 32.984855, and 20 against 17). Its page says that it runs a modified form of the method: it moves single nodes, one from either side in turn, each the best by itself, where Kernighan and Lin exchange the best pair, so it can miss an exchange that lowers the cut. Not uniquely defined on the other listed fixtures: NetworkX's answer follows the order in which Python iterates the nodes (set and dict order), which decides its ties and starting points. On each of them NetworkX's own procedure, run on the same graph with its nodes renamed and its answer mapped back, gives another answer, not the same one written in another order (scripts/order\_dependence.py names the renaming and says how answers are compared), so several answers fit the procedure and none may stand as the reference. On the fixtures not listed no renaming changed it. The renamings keep each node in its half of the starting bisection (the first half of the names and the rest), which the entry reads from the names. An answer is held to what every order of the exchanges leaves: two halves with no more weight between them than between the first ones. nx\_kernighan\_lin\_valid checks a candidate's bisection. The second check is 0 on real\_weights\_und: one exchange there lowers the weight between NetworkX's two sides from 39.37536 to 38.623396. NetworkX's page says that it runs a modified form of the method, which moves single nodes, one from either side in turn: a sweep opens with the best node of one side and then the best of the other, not with the best pair, so it can stop where an exchange still lowers the cut. The other two checks hold. NetworkX 3.7 was run. Of 36 comparisons with the reference value 33 agree and 3 differ, on real\_weights\_und and twomode\_weighted. **Reason incomplete:** the convention is not named, and the reason is still in the words of the comparison set-up.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>nx_kernighan_lin</code></td><td>NetworkX</td><td>undirected</td><td>differs</td><td>undirected, (no value) null_graph, (no value) one_node</td><td></td><td>abs 0, rel 0</td><td><code>nx.community.kernighan_lin_bisection(G_sorted, (first half, rest), max_iter = 10, weight = 'weight' if weighted)</code></td><td>NetworkX documents a modified form: the bisection it returns can still have an exchange of two nodes that lowers the cut, where Kernighan and Lin (1970) go on. Held to the forced answer where the method leaves no choice.</td></tr><tr><td><code>nx_kernighan_lin_valid</code></td><td>NetworkX</td><td>undirected</td><td>differs</td><td>undirected, (no value) null_graph, (no value) one_node</td><td></td><td>abs 0, rel 0</td><td><code>the same checks on NetworkX's bisection (nx_kernighan_lin)</code></td><td>The second check is 0 on real_weights_und: one exchange there lowers the weight between NetworkX's two sides from 39.37536 to 38.623396. NetworkX's page says that it runs a modified form of the method, which moves single nodes, one from either side in turn: a sweep opens with the best node of one side and then the best of the other, not with the best pair, so it can stop where an exchange still lowers the cut. The other two checks hold.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/community_nx.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/community_nx.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>nx_kernighan_lin</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/community_nx_networkx_oracle.py">community_nx_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/nx_kernighan_lin.csv">karate</a></td></tr><tr><td><code>nx_kernighan_lin_valid</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/community_nx_networkx_oracle.py">community_nx_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/nx_kernighan_lin_valid.csv">karate</a></td></tr></tbody></table></div>

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)

## Spectral Partitioner {#cat_partitioner_spectral}

Measure id: `cat_partitioner_spectral`. Original family: Communities.

<p><strong>Definition.</strong> Documented for NetworKit as a spectral partitioner; not recorded in detail.</p>

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkit.html">NetworKit</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_partitioner_spectral-networkit">details</a></td><td><code>SpectralPartitioner</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_partitioner_spectral-networkit"></a>**[NetworKit](../../tools/networkit.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworKit 11.3 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: NetworKit public classes and functions.

**Tools cited:** [staudt2016networkit](../../references.html#staudt2016networkit)
{% endraw %}
