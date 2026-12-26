---
title: "Random spanning tree"
layout: default
parent: "Traversal, trees and DAGs"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Random spanning tree {#concept-top}

Family: [Traversal, trees and DAGs](index.html). Subfamily: Spanning trees and branchings. Concept id: `random_spanning_tree`. 3 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(n=|V|\)</td><td>number of nodes</td></tr><tr><td>\(m=|E|\)</td><td>number of edges</td></tr><tr><td>\(w(e)\)</td><td>edge weight, 1 when unweighted</td></tr><tr><td>\(R_{\mathrm{eff}}(e)\)</td><td>effective resistance between the ends of \(e\)</td></tr><tr><td>\(\mathcal T\)</td><td>set of spanning trees</td></tr></tbody></table></div>

## Definition {#concept-definition}

A random spanning tree of a connected undirected network by Wilson's algorithm.

*Definition partly written:* cat\_forest\_maximum\_random\_spanning is known by name only; the other two measures are defined.

<div class="formula-block"><p class="formula-name"><strong>Distribution of a random spanning tree (Wilson 1996)</strong> <span class="applies">applies to: undirected</span></p><div class="formula">\[\Pr(T)=\frac{\prod_{e\in T}w(e)}{\sum_{T'\in\mathcal T}\prod_{e\in T'}w(e)}\]</div><p class="formula-where">Uniform when unweighted; weighted by the product of edge weights otherwise. Wilson's algorithm samples it by loop-erased random walks.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Edge inclusion probability</strong> <span class="applies">applies to: undirected</span></p><div class="formula">\[\Pr(e\in T)=w(e)\,R_{\mathrm{eff}}(e)\]</div><p class="formula-where">Follows from the matrix-tree theorem; the effective resistance is computed from the pseudo-inverse of the Laplacian.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#random_spanning_tree">Random spanning tree</a></td><td><code>random_spanning_tree</code></td><td>4</td><td>One tree drawn from the distribution above (the result depends on the random seed).</td></tr><tr><td><a href="#rst_edge_freq">Edge frequencies of random spanning trees</a></td><td><code>rst_edge_freq</code></td><td>1</td><td>The frequency with which each edge appears in repeated draws, to be compared with \(w(e)R_{\mathrm{eff}}(e)\).</td></tr><tr><td><a href="#cat_forest_maximum_random_spanning">Random Maximum Spanning Forest</a></td><td><code>cat_forest_maximum_random_spanning</code></td><td>1</td><td>A random maximum spanning forest, as listed by a documented tool; the sources do not say how randomness enters.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/igraph.html">igraph (R)</a></th><th><a href="../../tools/graphtool.html">graph-tool</a></th><th><a href="../../tools/networkit.html">NetworKit</a></th><th><a href="../../tools/boost.html">Boost Graph Library</a></th></tr></thead><tbody><tr><td title="An undirected graph with more than one connected component, or a directed graph that is not weakly connected: some pairs of nodes have no path."><strong>Disconnected graph</strong></td><td class="def">No spanning tree: the distribution is empty.</td><td><span class="nr" title="No comparison of this tool on this kind of input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">One (empty) tree.</td><td><span class="nr" title="No comparison of this tool on this kind of input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Parallel edges add weight: \(\Pr(e\in T)\) is summed over them.</td><td><span class="nr" title="No comparison of this tool on this kind of input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="How edge weights enter: as lengths (costs) in path measures, as strengths (capacities, tie intensities) in degree, flow and spectral measures, or ignored."><strong>Edge weights</strong></td><td class="def">Weights bias the draw by the product rule; negative weights are outside the definition.</td><td><span class="nr" title="No comparison of this tool on this kind of input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Disconnected graph</summary><ul><li><strong>NetworkX</strong>: not recorded. No comparison of this tool on this kind of input. <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Single node</summary><ul><li><strong>NetworkX</strong>: not recorded. No comparison of this tool on this kind of input. <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Parallel edges</summary><ul><li><strong>NetworkX</strong>: not recorded. No comparison of this tool on this kind of input. <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Edge weights</summary><ul><li><strong>NetworkX</strong>: not recorded. No comparison of this tool on this kind of input. <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details></div>

## References {#concept-references}

- [wilson1996generating](../../references.html#wilson1996generating) Wilson, D.B. (1996) Generating Random Spanning Trees More Quickly than the Cover Time. *Proceedings of the Twenty-Eighth Annual ACM Symposium on Theory of Computing*, 296–303. doi:10.1145/237814.237880
- [kirchhoff1847ueber](../../references.html#kirchhoff1847ueber) Kirchhoff, G. (1847) Ueber die Auflösung der Gleichungen, auf welche man bei der Untersuchung der linearen Vertheilung galvanischer Ströme geführt wird. *Annalen der Physik*, 148(12), 497–508. doi:10.1002/andp.18471481202

## Random spanning tree {#random_spanning_tree}

**Not established for every form.** `rst_pair_freq_nx`, `rst_pair_freq_nx_weighted`: a value of it is still to be written by the next run of the tools. `rst_edge_freq_weighted`, `rst_pair_freq_weighted`: no tool returns this value: the tools give parts of it, and a script written here computes the rest. `rst_chi_square`: only a limit is compared, not a value.

**One source on some networks:** `rst_edge_freq` on 17 of 18, `rst_edge_freq_nx` on 14 of 18, `rst_edge_freq_nx_weighted` on 5 of 6, `rst_pair_freq` on 17 of 18.

Measure id: `random_spanning_tree`. Original family: Traversal, trees and DAGs.

<p><strong>Definition.</strong> One tree drawn from the distribution above (the result depends on the random seed).</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: one source. It is equal only to a restatement of itself or to our own formula on its output. <a href="#why-random_spanning_tree-networkx">details</a> Before comparing, our script takes a step (<code>rst_pair_freq_nx</code>, <code>rst_pair_freq_nx_weighted</code>): the share of 2000 draws that hold both edges. NetworkX itself returns one spanning tree per call, not a share.</td><td><code>random_spanning_tree</code></td><td></td></tr><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-random_spanning_tree-igraph">details</a></td><td><code>sample_spanning_tree</code></td><td>API listing</td></tr><tr><td><a href="../../tools/graphtool.html">graph-tool</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-random_spanning_tree-graphtool">details</a></td><td><code>random_spanning_tree</code></td><td>API listing</td></tr><tr><td><a href="../../tools/boost.html">Boost Graph Library</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-random_spanning_tree-boost">details</a></td><td><code>random_spanning_tree</code></td><td>API listing</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 8 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>rst_edge_freq</code>, <code>rst_edge_freq_weighted</code>, <code>rst_pair_freq</code>, <code>rst_pair_freq_nx</code>, <code>rst_pair_freq_nx_weighted</code>, <code>rst_pair_freq_weighted</code>, <code>rst_valid</code>, <code>rst_valid_weighted</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-random_spanning_tree-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworkX 3.7 was run, but no comparison settles whether its value is right. Its value equals the reference on complete6, davis\_twomode, florentine, gnp\_und\_dense, karate, kite and 11 more, but the value there is computed by a script written here from what the tool gives, with the definition's own formula: the two are one source, and their equality is no agreement. It agrees on complete6, davis\_twomode, florentine, gnp\_und\_dense, karate, kite and 10 more, but the reference value is the same number on every network, so agreeing with it says nothing.
- <a id="why-random_spanning_tree-igraph"></a>**[igraph (R)](../../tools/igraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (R) 2.3.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package igraph: exported functions and help titles.
- <a id="why-random_spanning_tree-graphtool"></a>**[graph-tool](../../tools/graphtool.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. graph-tool 4.1 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: graph-tool public classes and functions.
- <a id="why-random_spanning_tree-boost"></a>**[Boost Graph Library](../../tools/boost.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. Boost Graph Library 1.92 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: Boost Graph Library 1.90 documentation: table of contents (algorithms and random-graph tools) plus algorithm headers it omits.

**Left out of the network before the tool was asked**

- NetworkX, `rst_valid`, `rst_valid_weighted`: The measure is defined between distinct nodes, and the script takes the self-loops out before it asks; NetworkX counts them and answers otherwise with them.

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph), [hagberg2008exploring](../../references.html#hagberg2008exploring), [peixoto2014graphtool](../../references.html#peixoto2014graphtool), [siek2002boost](../../references.html#siek2002boost)

## Edge frequencies of random spanning trees {#rst_edge_freq}

**One source on some networks:** `rst_edge_freq_nx` on 14 of 18, `rst_edge_freq_nx_weighted` on 5 of 6.

Measure id: `rst_edge_freq`. Original family: Traversal, trees and DAGs.

**Definition.** A random spanning tree of a connected undirected network by Wilson's algorithm.

<p><strong>What is computed.</strong> The frequency with which each edge appears in repeated draws, to be compared with \(w(e)R_{\mathrm{eff}}(e)\).</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees after a step</a></td><td>the definition</td><td>Before comparing, our script takes a step (<code>rst_edge_freq_nx</code>, <code>rst_edge_freq_nx_weighted</code>): the share of 2000 draws that hold the edge. NetworkX itself returns one spanning tree per call, not a share.</td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 2 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>rst_edge_freq_nx</code>, <code>rst_edge_freq_nx_weighted</code></li>
</ul>
</details>

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>rst_edge_freq_nx</code></td><td>NetworkX</td><td>undirected</td><td>no-value-on-some-inputs, after a step: the share of 2000 draws that hold the edge</td><td></td><td></td><td>abs 0.059, rel 0</td><td><code>fraction of 2000 draws of nx.random_spanning_tree(G, weight = None, seed = k) containing each edge (trees_random_networkx_oracle.py)</code></td><td>NetworkX's sampler needs about 20 ms per tree; only small networks are drawn.</td></tr><tr><td><code>rst_edge_freq_nx_weighted</code></td><td>NetworkX</td><td>undirected</td><td>no-value-on-some-inputs, after a step: the share of 2000 draws that hold the edge</td><td></td><td></td><td>abs 0.059, rel 0</td><td><code>fraction of 2000 draws of nx.random_spanning_tree(G, weight = 'weight', seed = k) containing each edge (trees_random_networkx_oracle.py)</code></td><td>NetworkX's sampler needs about 20 ms per tree; only small networks are drawn.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/trees_random.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/trees_random.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>rst_edge_freq_nx</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/trees_random_networkx_oracle.py">trees_random_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/complete6/rst_edge_freq_nx.csv">complete6</a></td></tr><tr><td><code>rst_edge_freq_nx_weighted</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/trees_random_networkx_oracle.py">trees_random_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/twomode_weighted/rst_edge_freq_nx_weighted.csv">twomode_weighted</a></td></tr></tbody></table></div>

**References:** [wilson1996generating](../../references.html#wilson1996generating)

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)

## Random Maximum Spanning Forest {#cat_forest_maximum_random_spanning}

Measure id: `cat_forest_maximum_random_spanning`. Original family: Traversal, trees and DAGs.

<p><strong>Definition.</strong> A random maximum spanning forest, as listed by a documented tool; the sources do not say how randomness enters.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkit.html">NetworKit</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_forest_maximum_random_spanning-networkit">details</a></td><td><code>RandomMaximumSpanningForest</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_forest_maximum_random_spanning-networkit"></a>**[NetworKit](../../tools/networkit.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworKit 11.3 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: NetworKit public classes and functions.

**Tools cited:** [staudt2016networkit](../../references.html#staudt2016networkit)
{% endraw %}
