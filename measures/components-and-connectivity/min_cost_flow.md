---
title: "Minimum-cost flow"
layout: default
parent: "Components and connectivity"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Minimum-cost flow {#concept-top}

Family: [Components and connectivity](index.html). Subfamily: Flows and flow trees. Concept id: `min_cost_flow`. 4 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\), \(n=|V|\), \(m=|E|\); every edge has a source and a target (the ends of an undirected edge are interchangeable)</td></tr><tr><td>\(c(e),u(e)\)</td><td>cost per unit and capacity of arc \(e\)</td></tr><tr><td>\(b(v)\)</td><td>supply (positive) or demand (negative) at node \(v\), with \(\sum_vb(v)=0\)</td></tr></tbody></table></div>

## Definition {#concept-definition}

A maximum flow of least cost between two nodes, with its value.

*Definition partly written:* cat\_capacity\_cost\_flow\_minimum\_scaling and cat\_ahuja\_augmentation\_cyclic\_exchange\_local\_orlin\_sharma (JGraphT) are documented only and were never run; they are algorithms for the same problem, with options not recorded.

<div class="formula-block"><p class="formula-name"><strong>Minimum-cost flow (Ahuja, Magnanti and Orlin 1993)</strong> <span class="applies">applies to: directed</span></p><div class="formula">\[\min_f\sum_ec(e)f(e)\quad\text{s.t. }\ 0\le f(e)\le u(e),\ \ \sum_{e\text{ out of }v}f(e)-\sum_{e\text{ into }v}f(e)=b(v)\]</div><p class="formula-where">A flow meeting all supplies and demands at least cost; infeasible when no such flow exists. Network simplex is due to Dantzig 1951 and Cunningham 1976 for the strongly feasible version. Costs may be negative if there is no negative-cost cycle of unbounded capacity.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#cat_ahuja_augmentation_cyclic_exchange_local_orlin_sharma">Ahuja Orlin Sharma Cyclic Exchange Local Augmentation</a></td><td><code>cat_ahuja_augmentation_cyclic_exchange_local_orlin_sharma</code></td><td>1</td><td>Documented for JGraphT as the Ahuja-Orlin-Sharma cyclic exchange local augmentation for minimum cost flow.</td></tr><tr><td><a href="#cat_capacity_cost_flow_minimum_scaling">Capacity Scaling Minimum Cost Flow</a></td><td><code>cat_capacity_cost_flow_minimum_scaling</code></td><td>1</td><td>Documented for JGraphT as the capacity scaling algorithm for minimum cost flow.</td></tr><tr><td><a href="#max_flow_min_cost">Max flow min cost</a></td><td><code>max_flow_min_cost</code></td><td>2</td><td>A maximum flow of least cost between two nodes, with its value (the value and cost are determined; the flow is not).</td></tr><tr><td><a href="#gb_mincost">Mincost</a></td><td><code>gb_mincost</code></td><td>1</td><td>The minimum cost of sending one unit from node 0 to node \(n-1\) (demand \(-1\) and \(+1\)).</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/jgrapht.html">JGraphT</a></th><th><a href="../../tools/boost.html">Boost Graph Library</a></th></tr></thead><tbody><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">No flow to route.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An undirected graph with more than one connected component, or a directed graph that is not weakly connected: some pairs of nodes have no path."><strong>Disconnected graph</strong></td><td class="def">Infeasible if a demand cannot be met.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="A directed graph in which some node cannot reach another along edge directions although the graph may be weakly connected (not strongly connected)."><strong>Directed graph, unreachable pairs</strong></td><td class="def">Infeasible when a demand cannot be routed.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="How edge weights enter: as lengths (costs) in path measures, as strengths (capacities, tie intensities) in degree, flow and spectral measures, or ignored."><strong>Edge weights</strong></td><td class="def">Capacities and costs from edge attributes.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Edges with weight 0."><strong>Zero weights</strong></td><td class="def">Zero costs make the optimum non-unique.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Edges with a negative weight."><strong>Negative weights</strong></td><td class="def">Negative costs are allowed if no negative-cost cycle has unbounded capacity.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Parallel arcs are separate arcs with their own cost and capacity.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">A loop of negative cost with positive capacity is a negative cycle.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Several flows of equal cost: the cost is determined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Single node</summary><ul><li>No tool entries.</li></ul></details><details><summary>Disconnected graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Directed graph, unreachable pairs</summary><ul><li>No tool entries.</li></ul></details><details><summary>Edge weights</summary><ul><li>No tool entries.</li></ul></details><details><summary>Zero weights</summary><ul><li>No tool entries.</li></ul></details><details><summary>Negative weights</summary><ul><li>No tool entries.</li></ul></details><details><summary>Parallel edges</summary><ul><li>No tool entries.</li></ul></details><details><summary>Self-loops</summary><ul><li>No tool entries.</li></ul></details><details><summary>Ties and equal values</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [ahuja1993network](../../references.html#ahuja1993network) Ahuja, R.K.; Magnanti, T.L.; Orlin, J.B. (1993) Network Flows: Theory, Algorithms, and Applications.
- [dantzig1951application](../../references.html#dantzig1951application) Dantzig, G.B. (1951) Application of the Simplex Method to a Transportation Problem. *Activity Analysis of Production and Allocation*, 359–373.
- [cunningham1976network](../../references.html#cunningham1976network) Cunningham, W.H. (1976) A Network Simplex Method. *Mathematical Programming*, 11(1), 105–116. doi:10.1007/BF01580379

## Ahuja Orlin Sharma Cyclic Exchange Local Augmentation {#cat_ahuja_augmentation_cyclic_exchange_local_orlin_sharma}

Measure id: `cat_ahuja_augmentation_cyclic_exchange_local_orlin_sharma`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> Documented for JGraphT as the Ahuja-Orlin-Sharma cyclic exchange local augmentation for minimum cost flow.</p>

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/jgrapht.html">JGraphT</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_ahuja_augmentation_cyclic_exchange_local_orlin_sharma-jgrapht">details</a></td><td><code>AhujaOrlinSharmaCyclicExchangeLocalAugmentation</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_ahuja_augmentation_cyclic_exchange_local_orlin_sharma-jgrapht"></a>**[JGraphT](../../tools/jgrapht.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. JGraphT 1.5.2 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: JGraphT 1.5.2 javadoc: all classes and interfaces (org.jgrapht.\*).

**Tools cited:** [michail2020jgrapht](../../references.html#michail2020jgrapht)

## Capacity Scaling Minimum Cost Flow {#cat_capacity_cost_flow_minimum_scaling}

Measure id: `cat_capacity_cost_flow_minimum_scaling`. Original family: Components and connectivity.

<p><strong>Definition.</strong> Documented for JGraphT as the capacity scaling algorithm for minimum cost flow.</p>

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/jgrapht.html">JGraphT</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_capacity_cost_flow_minimum_scaling-jgrapht">details</a></td><td><code>CapacityScalingMinimumCostFlow</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_capacity_cost_flow_minimum_scaling-jgrapht"></a>**[JGraphT](../../tools/jgrapht.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. JGraphT 1.5.2 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: JGraphT 1.5.2 javadoc: all classes and interfaces (org.jgrapht.\*).

**Tools cited:** [michail2020jgrapht](../../references.html#michail2020jgrapht)

## Max flow min cost {#max_flow_min_cost}

**One source on some networks:** `flow_max_flow_min_cost` on 1 of 16.

Measure id: `max_flow_min_cost`. Original family: Components and connectivity.

**Definition.** A maximum flow of least cost between two nodes, with its value.

<p><strong>What is computed.</strong> A maximum flow of least cost between two nodes, with its value (the value and cost are determined; the flow is not).</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td><code>cost_of_flow; max_flow_min_cost; min_cost_flow; min_cost_flow_cost; network_simplex</code></td><td></td></tr><tr><td><a href="../../tools/boost.html">Boost Graph Library</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-max_flow_min_cost-boost">details</a></td><td><code>cycle_canceling; successive_shortest_path_nonnegative_weights</code></td><td>API listing</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>flow_max_flow_min_cost</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-max_flow_min_cost-boost"></a>**[Boost Graph Library](../../tools/boost.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. Boost Graph Library 1.92 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: Boost Graph Library 1.90 documentation: table of contents (algorithms and random-graph tools) plus algorithm headers it omits.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>flow_max_flow_min_cost</code></td><td>NetworkX</td><td>directed</td><td>no-value-on-some-inputs</td><td>(no value) null_graph, (no value) one_node</td><td>weights</td><td>abs 1e-09, rel 1e-09</td><td><code>F = nx.maximum_flow_value(G, 0, n - 1); nx.min_cost_flow_cost(M) on the multigraph M with demand -F at 0 and F at n - 1</code></td><td>NetworkX's network simplex reports this real-valued problem infeasible (NetworkXUnfeasible): its documentation warns that it may fail on floating-point capacities and suggests integers. The linear program of the direct evaluation of the definition confirms the reference value's value and cost.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/flow.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/flow.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>flow_max_flow_min_cost</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/flow_networkx_oracle.py">flow_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/complete5_dir/flow_max_flow_min_cost.csv">complete5_dir</a></td></tr></tbody></table></div>

**References:** [ahuja1993network](../../references.html#ahuja1993network), [cunningham1976network](../../references.html#cunningham1976network), [dantzig1951application](../../references.html#dantzig1951application)

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring), [siek2002boost](../../references.html#siek2002boost)

## Mincost {#gb_mincost}

**One source on some networks:** `gb_mincost` on 1 of 17.

Measure id: `gb_mincost`. Original family: Traversal, trees and DAGs.

<p><strong>Definition.</strong> The minimum cost of sending one unit from node 0 to node \(n-1\) (demand \(-1\) and \(+1\)).</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a></td><td>the definition</td><td>Wrong on some inputs: network_simplex may never return where a cycle of negative cost has no limit on its flow (F476). <a href="#why-gb_mincost-networkx">details</a></td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>gb_mincost</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-gb_mincost-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> NetworkX gives a wrong result on some inputs. network\_simplex may never return where a cycle of negative cost has no limit on its flow (F476). Each finding has a program that shows it, with what it prints and the versions it was run on. NetworkX 3.7 was run for the comparisons. Of 12 comparisons with the reference value 12 agree and 0 differ. The networks compared do not meet the defect. Findings: [F476](../../findings.html#f476).

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>gb_mincost</code></td><td>NetworkX</td><td>directed</td><td>no-value-on-some-inputs</td><td>(no value) fractional_weights</td><td></td><td>abs 1e-12, rel 1e-09</td><td><code>nx.network_simplex(M) with demand -1 at 0 and 1 at n - 1</code></td><td>NetworkX's network simplex is documented for integer weights and does not stop on some fractional ones (rounding), so the script does not call it there and writes no value; the cost exists (real_weights_dir: 2.412137, the definition).</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/traversal_b.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/traversal_b.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>gb_mincost</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/traversal_b_networkx_oracle.py">traversal_b_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/complete5_dir/gb_mincost.csv">complete5_dir</a></td></tr></tbody></table></div>

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f476">F476</a></td><td>NetworkX</td><td>defect</td><td>network_simplex may never return where a cycle of negative cost has no limit on its flow</td></tr></tbody></table></div>

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
