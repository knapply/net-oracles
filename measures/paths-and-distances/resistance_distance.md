---
title: "Resistance distance and effective resistance"
layout: default
parent: "Paths and distances"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Resistance distance and effective resistance {#concept-top}

Family: [Paths and distances](index.html). Subfamily: Resistance and spectral distances. Concept id: `resistance_distance`. 3 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\), \(n=|V|\); every edge has a source and a target</td></tr><tr><td>\(L=D-A\)</td><td>Laplacian matrix (weights as conductances)</td></tr><tr><td>\(L^{+}\)</td><td>Moore-Penrose pseudoinverse of \(L\)</td></tr></tbody></table></div>

## Definition {#concept-definition}

Electrical resistance between two nodes when every edge is a resistor of one ohm (Klein and Randic 1993).

*Definition partly written:* resistance\_based (NetworKit's resistance-based and spectral edge and vertex scores) is documented only and was never run; its definition is not recorded in the sources.

<div class="formula-block"><p class="formula-name"><strong>Resistance distance (Klein and Randic 1993)</strong> <span class="applies">applies to: connected, undirected</span></p><div class="formula">\[\Omega_{ij}=L^{+}_{ii}+L^{+}_{jj}-2L^{+}_{ij}\]</div><p class="formula-where">Effective resistance between two nodes when each edge is a unit resistor (or a conductor of the given weight). Infinite between components.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Effective graph resistance, Kirchhoff index (Ellens et al. 2011)</strong> <span class="applies">applies to: connected, undirected</span></p><div class="formula">\[R_G=\sum_{i&lt;j}\Omega_{ij}=n\,\mathrm{tr}(L^{+})\]</div><p class="formula-where">Sum of resistance distances over all pairs; infinite for a disconnected graph.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#cx_effective_resistance">Effective resistance</a></td><td><code>cx_effective_resistance</code></td><td>2</td><td>The Kirchhoff index \(R_G=\sum_{i&lt;j}\Omega_{ij}\).</td></tr><tr><td><a href="#cx_resistance">Resistance</a></td><td><code>cx_resistance</code></td><td>3</td><td>The matrix of resistance distances, infinite across components.</td></tr><tr><td><a href="#resistance_based">Resistance-based and spectral edge/vertex scores</a></td><td><code>resistance_based</code></td><td>1</td><td>Documented for NetworKit as resistance-based and spectral edge and vertex scores; not recorded in detail.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/graphtool.html">graph-tool</a></th><th><a href="../../tools/networkit.html">NetworKit</a></th><th><a href="../../tools/netrankr.html">netrankr</a></th></tr></thead><tbody><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">\(\Omega_{ii}=0\); \(R_G=0\).</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (single_node).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="At least one node has no edge to any other node (degree 0), in a graph that has other edges."><strong>Isolated nodes</strong></td><td class="def">Infinite resistance to every other node.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (single_node, two_triangles_isolate, gnp_und_sparse).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An undirected graph with more than one connected component, or a directed graph that is not weakly connected: some pairs of nodes have no path."><strong>Disconnected graph</strong></td><td class="def">Infinite between components; \(R_G=\infty\).</td><td><span class="st st-w st-nov" title="NetworkX&#x27;s resistance_distance and kemeny_constant raise an error on disconnected graphs; the reference gives infinite resistance between components and NaN for Kemeny&#x27;s constant.">no value</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="st st-w st-nov" title="netrankr reads the network as undirected and unweighted and has no value for a single node; its resistance distance (type = &quot;dist_resist&quot;, &quot;depend_curflow&quot;) is defined only for connected graphs and raises an error otherwise.">no value</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">Defined for undirected graphs.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (karate).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="st st-w st-nov" title="netrankr reads the network as undirected and unweighted and has no value for a single node;">no value</span></td></tr><tr><td title="How edge weights enter: as lengths (costs) in path measures, as strengths (capacities, tie intensities) in degree, flow and spectral measures, or ignored."><strong>Edge weights</strong></td><td class="def">Weights are conductances: heavier edges lower the resistance.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (weighted_und, real_weights_und).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">A loop carries no current between distinct nodes: no effect.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (multi_loops_und).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="No comparison of this tool on this kind of input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Parallel edges are parallel resistors: conductances add.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (multi_loops_und).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="No comparison of this tool on this kind of input.">not recorded</span></td></tr><tr><td title="Every pair of distinct nodes is joined by an edge. All nodes are structurally equivalent."><strong>Complete graph</strong></td><td class="def">\(\Omega_{ij}=2/n\).</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (complete6).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="One centre joined to every other node and no other edges."><strong>Star</strong></td><td class="def">\(\Omega=1\) from centre to leaf and 2 between leaves.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (star8).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Single node</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (single_node). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Isolated nodes</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (single_node, two_triangles_isolate, gnp_und_sparse). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Disconnected graph</summary><ul><li><strong>NetworkX</strong>: no value. NetworkX's resistance_distance and kemeny_constant raise an error on disconnected graphs; the reference gives infinite resistance between components and NaN for Kemeny's constant. <em>(conventions.json cx_resistance / cx_resistance)</em></li><li><strong>netrankr</strong>: no value. netrankr reads the network as undirected and unweighted and has no value for a single node; its resistance distance (type = "dist_resist", "depend_curflow") is defined only for connected graphs and raises an error otherwise. <em>(conventions.json cx_resistance / cx_resistance)</em></li></ul></details><details><summary>Undirected versus directed input</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (karate). <em>(harness/golden and harness/manifest (the outputs compared))</em></li><li><strong>netrankr</strong>: no value. netrankr reads the network as undirected and unweighted and has no value for a single node; <em>(conventions.json cx_resistance / cx_resistance)</em></li></ul></details><details><summary>Edge weights</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (weighted_und, real_weights_und). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Self-loops</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (multi_loops_und). <em>(harness/golden and harness/manifest (the outputs compared))</em></li><li><strong>netrankr</strong>: not recorded. No comparison of this tool on this kind of input. <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Parallel edges</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (multi_loops_und). <em>(harness/golden and harness/manifest (the outputs compared))</em></li><li><strong>netrankr</strong>: not recorded. No comparison of this tool on this kind of input. <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Complete graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (complete6). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Star</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (star8). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details></div>

## References {#concept-references}

- [klein1993resistance](../../references.html#klein1993resistance) Klein, D.J.; Randić, M. (1993) Resistance Distance. *Journal of Mathematical Chemistry*, 12(1), 81–95. doi:10.1007/BF01164627
- [ellens2011effective](../../references.html#ellens2011effective) Ellens, W.; Spieksma, F.M.; Van Mieghem, P.; Jamakovic, A.; Kooij, R.E. (2011) Effective Graph Resistance. *Linear Algebra and its Applications*, 435(10), 2491–2506. doi:10.1016/j.laa.2011.02.024

## Effective resistance {#cx_effective_resistance}

Measure id: `cx_effective_resistance`. Original family: Descriptive statistics.

**Definition.** Effective graph resistance (Kirchhoff index): the sum of resistance distances over all node pairs (Ellens et al. 2011).

<p><strong>What is computed.</strong> The Kirchhoff index \(R_G=\sum_{i&lt;j}\Omega_{ij}\).</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td><code>effective_graph_resistance</code></td><td></td></tr><tr><td><a href="../../tools/graphtool.html">graph-tool</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged yet: the tool is run for this measure, and its values are still to be judged. <a href="#why-cx_effective_resistance-graphtool">details</a></td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 4 (entries of the manifest, by tool)</summary>
<ul>
<li>graph-tool: <code>cx_effective_resistance</code>, <code>cx_effective_resistance_weighted</code></li>
<li>NetworkX: <code>cx_effective_resistance</code>, <code>cx_effective_resistance_weighted</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cx_effective_resistance-graphtool"></a>**[graph-tool](../../tools/graphtool.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> graph-tool 4.1 was run, but no comparison settles whether its value is right. Its values are computed here, and the comparison that judges them has not been made since the entry was added to the measure.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>cx_effective_resistance</code></td><td>NetworkX</td><td>undirected</td><td>agrees</td><td></td><td></td><td>abs 1e-14, rel 1e-12</td><td><code>nx.effective_graph_resistance(G)</code></td><td></td></tr><tr><td><code>cx_effective_resistance_weighted</code></td><td>NetworkX</td><td>undirected</td><td>no-value-on-some-inputs</td><td>(no value) negative_weights</td><td></td><td>abs 1e-14, rel 1e-12</td><td><code>nx.effective_graph_resistance(G, weight = 'weight')</code></td><td>senate_month: negative weights read as conductances. The Laplacian is then not positive semi-definite, so resistance distances, the Kemeny constant and second- order centrality are undefined (NetworkX raises or divides by zero).</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/centrality_extra.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/centrality_extra.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>cx_effective_resistance</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/centrality_extra_networkx_oracle.py">centrality_extra_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/cx_effective_resistance.csv">karate</a></td></tr><tr><td><code>cx_effective_resistance_weighted</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/centrality_extra_networkx_oracle.py">centrality_extra_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/cut_node_multi/cx_effective_resistance_weighted.csv">cut_node_multi</a></td></tr></tbody></table></div>

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f191">F191</a></td><td>NetworkX</td><td>limitation</td><td>Resistance distances and the current-flow measures lose digits, without a message, where weights span many orders of magnitude</td></tr></tbody></table></div>

**References:** [ellens2011effective](../../references.html#ellens2011effective), [klein1993resistance](../../references.html#klein1993resistance)

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring), [peixoto2014graphtool](../../references.html#peixoto2014graphtool)

## Resistance {#cx_resistance}

**One source on some networks:** `cx_resistance` on 3 of 21.

Measure id: `cx_resistance`. Original family: Centrality.

**Definition.** Resistance distance between every pair of nodes, infinite across components (Klein and Randic 1993).

<p><strong>What is computed.</strong> The matrix of resistance distances, infinite across components.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a></td><td>the definition</td><td>Wrong on some inputs: resistance_distance inverts the Laplacian's zero eigenvalue when it is computed slightly negative (F102). <a href="#why-cx_resistance-networkx">details</a></td><td><code>resistance_distance</code></td><td></td></tr><tr><td><a href="../../tools/graphtool.html">graph-tool</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged yet: the tool is run for this measure, and its values are still to be judged. <a href="#why-cx_resistance-graphtool">details</a></td><td></td><td></td></tr><tr><td><a href="../../tools/netrankr.html">netrankr</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 5 (entries of the manifest, by tool)</summary>
<ul>
<li>graph-tool: <code>cx_resistance</code>, <code>cx_resistance_weighted</code></li>
<li>netrankr: <code>cx_resistance</code></li>
<li>NetworkX: <code>cx_resistance</code>, <code>cx_resistance_weighted</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cx_resistance-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> NetworkX gives a wrong result on some inputs. resistance\_distance inverts the Laplacian's zero eigenvalue when it is computed slightly negative (F102). Each finding has a program that shows it, with what it prints and the versions it was run on. NetworkX 3.7 was run for the comparisons. Of 24 comparisons with the reference value 24 agree and 0 differ. The networks compared do not meet the defect. Findings: [F102](../../findings.html#f102).
- <a id="why-cx_resistance-graphtool"></a>**[graph-tool](../../tools/graphtool.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> graph-tool 4.1 was run, but no comparison settles whether its value is right. Its values are computed here, and the comparison that judges them has not been made since the entry was added to the measure.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>cx_resistance</code></td><td>NetworkX</td><td>undirected</td><td>no-value-on-some-inputs</td><td>(no value) disconnected</td><td>defaults, normalization</td><td>abs 1e-14, rel 1e-12</td><td><code>nx.resistance_distance(G)</code></td><td>NetworkX's resistance_distance and kemeny_constant raise an error on disconnected graphs; the reference gives infinite resistance between components and NaN for Kemeny's constant.</td></tr><tr><td><code>cx_resistance</code></td><td>netrankr</td><td>undirected</td><td>no-value-on-some-inputs</td><td>(no value) directed, (no value) disconnected</td><td>defaults, direction, weights</td><td>abs 1e-14, rel 1e-12</td><td><code>indirect_relations(g, 'dist_resist')</code></td><td>netrankr reads the network as undirected and unweighted and has no value for a single node; its resistance distance (type = "dist_resist", "depend_curflow") is defined only for connected graphs and raises an error otherwise.</td></tr><tr><td><code>cx_resistance_weighted</code></td><td>NetworkX</td><td>undirected</td><td>no-value-on-some-inputs</td><td>(no value) disconnected, (no value) negative_weights</td><td>defaults, normalization</td><td>abs 1e-14, rel 1e-12</td><td><code>nx.resistance_distance(G, weight = 'weight', invert_weight = True)</code></td><td>NetworkX's resistance_distance and kemeny_constant raise an error on disconnected graphs; the reference gives infinite resistance between components and NaN for Kemeny's constant.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/centrality_extra.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/centrality_extra.yaml); [harness/golden/netrankr/](https://github.com/knapply/net-oracles/tree/main/harness/golden/netrankr/); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>cx_resistance</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/centrality_extra_networkx_oracle.py">centrality_extra_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/cx_resistance.csv">karate</a></td></tr><tr><td><code>cx_resistance</code></td><td>netrankr</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_netrankr.R">r_netrankr.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/netrankr/karate/cx_resistance.csv">karate</a></td></tr><tr><td><code>cx_resistance_weighted</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/centrality_extra_networkx_oracle.py">centrality_extra_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/cut_node_multi/cx_resistance_weighted.csv">cut_node_multi</a></td></tr></tbody></table></div>

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f102">F102</a></td><td>NetworkX</td><td>defect</td><td>resistance_distance inverts the Laplacian's zero eigenvalue when it is computed slightly negative</td></tr></tbody></table></div>

**References:** [ellens2011effective](../../references.html#ellens2011effective), [klein1993resistance](../../references.html#klein1993resistance)

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring), [peixoto2014graphtool](../../references.html#peixoto2014graphtool), [schoch2018centrality](../../references.html#schoch2018centrality)

## Resistance-based and spectral edge/vertex scores {#resistance_based}

Measure id: `resistance_based`. Original family: Centrality.

<p><strong>Definition.</strong> Documented for NetworKit as resistance-based and spectral edge and vertex scores; not recorded in detail.</p>

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkit.html">NetworKit</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-resistance_based-networkit">details</a></td><td><code>AlgebraicDistance; ApproxElectricalCloseness; ApproxSpanningEdge; CommuteTimeDistance; ForestCentrality; SpanningEdgeCentrality</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-resistance_based-networkit"></a>**[NetworKit](../../tools/networkit.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworKit 11.3 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: NetworKit public classes and functions.

**Tools cited:** [staudt2016networkit](../../references.html#staudt2016networkit)
{% endraw %}
