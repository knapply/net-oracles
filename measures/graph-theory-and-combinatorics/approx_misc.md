---
title: "Approximation heuristics (annealing, random)"
layout: default
parent: "Graph theory and combinatorics"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Approximation heuristics (annealing, random) {#concept-top}

Family: [Graph theory and combinatorics](index.html). Subfamily: Independent sets and approximation. Concept id: `approx_misc`. 2 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(n=|V|\)</td><td>number of nodes</td></tr><tr><td>\(m=|E|\)</td><td>number of edges</td></tr><tr><td>\(\pi\)</td><td>tour</td></tr><tr><td>\(L(\pi)\)</td><td>tour length</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Definition partly written:* Both entries are procedures whose result is defined by their random draws or move rules; the objectives are stated here, but the draws themselves are not published formulas.

<div class="formula-block"><p class="formula-name"><strong>Simulated annealing (Kirkpatrick et al. 1983)</strong> <span class="applies">applies to: any</span></p><div class="formula">\[\Pr(\text{accept a move with change }\Delta)=\min\bigl(1,e^{-\Delta/T}\bigr)\]</div><p class="formula-where">Moves that lengthen the tour by \(\Delta&gt;0\) are accepted with this probability at temperature \(T\), which is lowered over time.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Threshold accepting (Dueck and Scheuer 1990)</strong> <span class="applies">applies to: any</span></p><div class="formula">\[\text{accept a move iff }\Delta\le\theta\]</div><p class="formula-where">Deterministic acceptance rule with a threshold \(\theta\) that is lowered over time.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#ap_nx_random">Random procedures of NetworkX</a></td><td><code>ap_nx_random</code></td><td>2</td><td>Procedures driven by a random generator: a random maximal independent set (Luby 1986), a sampled average clustering coefficient (Schank and Wagner 2005), a two-sweep diameter bound (Magnien et al. 2009), and randomized cut heuristics.</td></tr><tr><td><a href="#ap_nx_anneal">Traveling salesman by simulated annealing</a></td><td><code>ap_nx_anneal</code></td><td>1</td><td>Tours of the travelling salesman problem found by simulated annealing and by threshold accepting from a greedy tour, with two kinds of move; the result depends on the random seed.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/graphtool.html">graph-tool</a></th></tr></thead><tbody><tr><td title="The graph has fewer nodes than a normalizing constant or a term of the formula needs (for example n &lt; 3 when dividing by (n-1)(n-2)), so a division by zero or an empty sum arises."><strong>Too few nodes for the formula</strong></td><td class="def">Fewer than three nodes: no tour to improve.</td><td><span class="nr" title="No comparison of this tool on this kind of input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An undirected graph with more than one connected component, or a directed graph that is not weakly connected: some pairs of nodes have no path."><strong>Disconnected graph</strong></td><td class="def">No tour covers all nodes.</td><td><span class="nr" title="No comparison of this tool on this kind of input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Equal-gain moves are decided by the random draw.</td><td><span class="nr" title="No comparison of this tool on this kind of input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Too few nodes for the formula</summary><ul><li><strong>NetworkX</strong>: not recorded. No comparison of this tool on this kind of input. <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Disconnected graph</summary><ul><li><strong>NetworkX</strong>: not recorded. No comparison of this tool on this kind of input. <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Ties and equal values</summary><ul><li><strong>NetworkX</strong>: not recorded. No comparison of this tool on this kind of input. <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details></div>

## References {#concept-references}

- [kirkpatrick1983optimization](../../references.html#kirkpatrick1983optimization) Kirkpatrick, S.; Gelatt, C.D., Jr.; Vecchi, M.P. (1983) Optimization by Simulated Annealing. *Science*, 220(4598), 671–680. doi:10.1126/science.220.4598.671
- [dueck1990threshold](../../references.html#dueck1990threshold) Dueck, G.; Scheuer, T. (1990) Threshold Accepting: A General Purpose Optimization Algorithm Appearing Superior to Simulated Annealing. *Journal of Computational Physics*, 90(1), 161–175. doi:10.1016/0021-9991(90)90201-B
- [luby1986simple](../../references.html#luby1986simple) Luby, M. (1986) A Simple Parallel Algorithm for the Maximal Independent Set Problem. *SIAM Journal on Computing*, 15(4), 1036–1053. doi:10.1137/0215074
- [schank2005approximating](../../references.html#schank2005approximating) Schank, T.; Wagner, D. (2005) Approximating Clustering Coefficient and Transitivity. *Journal of Graph Algorithms and Applications*, 9(2), 265–275. doi:10.7155/jgaa.00108
- [magnien2009fast](../../references.html#magnien2009fast) Magnien, C.; Latapy, M.; Habib, M. (2009) Fast Computation of Empirically Tight Bounds for the Diameter of Massive Graphs. *ACM Journal of Experimental Algorithmics*, 13. doi:10.1145/1412228.1455266

## Random procedures of NetworkX {#ap_nx_random}

**Not established for every form.** `ap_nx_random`: the value is one random run of a single tool, which no other run repeats.

Measure id: `ap_nx_random`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> Procedures driven by a random generator: a random maximal independent set (Luby 1986), a sampled average clustering coefficient (Schank and Wagner 2005), a two-sweep diameter bound (Magnien et al. 2009), and randomized cut heuristics.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: it is documented to differ, and no other source can confirm its value. <a href="#why-ap_nx_random-networkx">details</a></td><td><code>random_graph</code></td><td></td></tr><tr><td><a href="../../tools/graphtool.html">graph-tool</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-ap_nx_random-graphtool">details</a></td><td><code>random_graph</code></td><td>API listing</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 2 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>ap_nx_random</code>, <code>ap_nx_random_valid</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-ap_nx_random-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworkX 3.7 was run, but no comparison settles whether its value is right. It is documented to differ on complete6, cut\_node\_multi, davis\_twomode, florentine, gnp\_und\_dense, gnp\_und\_sparse and 18 more, and no other source can confirm its value there. No other tool, and no independent evaluation of the definition, has a value on complete6, cut\_node\_multi, davis\_twomode, florentine, gnp\_und\_dense, gnp\_und\_sparse and 18 more. It agrees on complete6, cut\_node\_multi, davis\_twomode, florentine, gnp\_und\_dense, gnp\_und\_sparse and 18 more, but the reference value is the same number on every network, so agreeing with it says nothing.
- <a id="why-ap_nx_random-graphtool"></a>**[graph-tool](../../tools/graphtool.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. graph-tool 4.6 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: graph-tool public classes and functions.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>ap_nx_random</code></td><td>NetworkX</td><td>undirected</td><td>differs</td><td>undirected</td><td></td><td>abs 0, rel 0</td><td><code>with seed=7: maximal_independent_set, average_clustering(trials=200) closed pairs, diameter (NA if disconnected), randomized_partitioning and one_exchange (cut size, then the sorted cut)</code></td><td>Not uniquely defined on the listed fixtures: NetworkX's answer follows the draws of Python's generator, applied to the nodes in the order in which NetworkX iterates them (set and dict order). On each listed fixture NetworkX's own procedure, run on the same graph with its nodes renamed and its answer mapped back, gives another answer, not the same one written in another order (scripts/order_dependence.py names the renaming and says how answers are compared), so several answers fit the procedure and none may stand as the reference. On the fixtures not listed no renaming changed it. ap_nx_random_valid checks the properties every answer has.</td></tr><tr><td><code>ap_nx_random_valid</code></td><td>NetworkX</td><td>undirected</td><td>agrees</td><td></td><td></td><td>abs 0, rel 0</td><td><code>the same checks on NetworkX's results</code></td><td></td></tr></tbody></table></div>

**Harness files:** [harness/manifest/approximation.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/approximation.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>ap_nx_random</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/approximation_networkx_oracle.py">approximation_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/ap_nx_random.csv">karate</a></td></tr><tr><td><code>ap_nx_random_valid</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/approximation_networkx_oracle.py">approximation_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/ap_nx_random_valid.csv">karate</a></td></tr></tbody></table></div>

**Left out of the network before the tool was asked**

- NetworkX, `ap_nx_random`, `ap_nx_random_valid`: The measure is defined between distinct nodes, and the script takes the self-loops out before it asks; NetworkX counts them and answers otherwise with them.

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring), [peixoto2014graphtool](../../references.html#peixoto2014graphtool)

## Traveling salesman by simulated annealing {#ap_nx_anneal}

**Not established for every form.** `ap_nx_anneal`: the value is one random run of a single tool, which no other run repeats.

Measure id: `ap_nx_anneal`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> Tours of the travelling salesman problem found by simulated annealing and by threshold accepting from a greedy tour, with two kinds of move; the result depends on the random seed.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: it is documented to differ, and no other source can confirm its value. <a href="#why-ap_nx_anneal-networkx">details</a></td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 2 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>ap_nx_anneal</code>, <code>ap_nx_anneal_valid</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-ap_nx_anneal-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworkX 3.7 was run, but no comparison settles whether its value is right. It is documented to differ on complete6, cut\_node\_multi, davis\_twomode, florentine, gnp\_und\_dense, karate and 13 more, and no other source can confirm its value there. No other tool, and no independent evaluation of the definition, has a value on complete6, cut\_node\_multi, davis\_twomode, florentine, gnp\_und\_dense, karate and 13 more. It agrees on complete6, cut\_node\_multi, davis\_twomode, florentine, gnp\_und\_dense, karate and 13 more, but the reference value is the same number on every network, so agreeing with it says nothing.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>ap_nx_anneal</code></td><td>NetworkX</td><td>undirected</td><td>differs</td><td>undirected, (no value) disconnected, (no value) null_graph, (no value) one_node, (no value) two_nodes</td><td></td><td>abs 0, rel 0</td><td><code>simulated_annealing_tsp and threshold_accepting_tsp(K, 'greedy', move='1-1' and '1-0', seed=7), K the complete graph of shortest-path lengths (nx.all_pairs_shortest_path_length), each tour with its number of nodes first</code></td><td>Not uniquely defined on the listed fixtures: NetworkX's answer follows the draws of Python's generator, applied to the nodes in the order in which NetworkX iterates them (set and dict order). On each listed fixture NetworkX's own procedure, run on the same graph with its nodes renamed and its answer mapped back, gives another answer, not the same one written in another order (scripts/order_dependence.py names the renaming and says how answers are compared), so several answers fit the procedure and none may stand as the reference. On the fixtures not listed no renaming changed it. ap_nx_anneal_valid checks that a candidate's tours are tours.</td></tr><tr><td><code>ap_nx_anneal_valid</code></td><td>NetworkX</td><td>undirected</td><td>no-value-on-some-inputs</td><td>(no value) disconnected, (no value) null_graph, (no value) one_node, (no value) two_nodes</td><td></td><td>abs 0, rel 0</td><td><code>the same checks, ours, on NetworkX's tours (those of ap_nx_anneal)</code></td><td>The checks show a valid answer with this property, not that the method named here made it.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/approximation.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/approximation.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>ap_nx_anneal</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/approximation_networkx_oracle.py">approximation_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/ap_nx_anneal.csv">karate</a></td></tr><tr><td><code>ap_nx_anneal_valid</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/approximation_networkx_oracle.py">approximation_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/ap_nx_anneal_valid.csv">karate</a></td></tr></tbody></table></div>

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
