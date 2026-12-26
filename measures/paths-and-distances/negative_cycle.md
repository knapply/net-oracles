---
title: "Negative cycle detection"
layout: default
parent: "Paths and distances"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Negative cycle detection {#concept-top}

Family: [Paths and distances](index.html). Subfamily: Shortest paths. Concept id: `negative_cycle`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\), \(n=|V|\); every edge has a source and a target</td></tr><tr><td>\(\ell(e)\)</td><td>edge length, possibly negative</td></tr></tbody></table></div>

## Definition {#concept-definition}



<div class="formula-block"><p class="formula-name"><strong>Negative cycle</strong> <span class="applies">applies to: any</span></p><div class="formula">\[\exists\ \text{cycle }(v_0,\dots,v_m=v_0):\ \sum_{i=1}^{m}\ell(v_{i-1},v_i)&lt;0\]</div><p class="formula-where">A closed walk of negative total length. Shortest paths are undefined (unbounded below) for nodes reachable from and reaching it. Detected by an extra Bellman-Ford round (Cherkassky and Goldberg 1999 compare algorithms).</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#paths_negative_cycle">Paths negative cycle</a></td><td><code>paths_negative_cycle</code></td><td>2</td><td>Whether (and where) a cycle of negative total length exists, reachable from the source or anywhere in the graph.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/rustworkx.html">rustworkx</a></th></tr></thead><tbody><tr><td title="The graph has no nodes (n = 0)."><strong>Empty graph</strong></td><td class="def">No cycle.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">A negative loop is a negative cycle; otherwise none.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (single_node).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">A single loop of negative length is a negative cycle.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">A pair of antiparallel (or parallel undirected) edges forms a 2-cycle whose length is the sum.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">In an undirected graph each negative edge is a negative cycle (traverse it forward and back); in a directed graph it needs a directed cycle.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (karate, gnp_dir_dense).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Edges with weight 0."><strong>Zero weights</strong></td><td class="def">A cycle of total length 0 is not negative.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Edges with a negative weight."><strong>Negative weights</strong></td><td class="def">This is the case the definition addresses.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An undirected graph with more than one connected component, or a directed graph that is not weakly connected: some pairs of nodes have no path."><strong>Disconnected graph</strong></td><td class="def">A negative cycle in a component not reachable from the source is a negative cycle of the graph but does not affect the source's distances.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (two_triangles_isolate, gnp_und_sparse, multi_loops_und).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Empty graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Single node</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (single_node). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Self-loops</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Parallel edges</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Undirected versus directed input</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (karate, gnp_dir_dense). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Zero weights</summary><ul><li>No tool entries.</li></ul></details><details><summary>Negative weights</summary><ul><li>No tool entries.</li></ul></details><details><summary>Disconnected graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (two_triangles_isolate, gnp_und_sparse, multi_loops_und). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details></div>

## References {#concept-references}

- [bellman1958routing](../../references.html#bellman1958routing) Bellman, R. (1958) On a Routing Problem. *Quarterly of Applied Mathematics*, 16(1), 87–90. doi:10.1090/qam/102435
- [cherkassky1999negative](../../references.html#cherkassky1999negative) Cherkassky, B.V.; Goldberg, A.V. (1999) Negative-Cycle Detection Algorithms. *Mathematical Programming*, 85(2), 277–311. doi:10.1007/s101070050058

## Paths negative cycle {#paths_negative_cycle}

**Not established for every form.** `paths_negative_cycle_potential`: the reference is the same on every network, so a match says nothing about the tool.

Measure id: `paths_negative_cycle`. Original family: Paths and distances.

<p><strong>Definition.</strong> Whether (and where) a cycle of negative total length exists, reachable from the source or anywhere in the graph.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td><code>find_negative_cycle; negative_edge_cycle</code></td><td></td></tr><tr><td><a href="../../tools/rustworkx.html">rustworkx</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-paths_negative_cycle-rustworkx">details</a></td><td><code>find_negative_cycle; negative_edge_cycle</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-paths_negative_cycle-rustworkx"></a>**[rustworkx](../../tools/rustworkx.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. rustworkx 0.18.1 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: rustworkx public functions and generators.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>paths_negative_cycle_potential</code></td><td>NetworkX</td><td>directed</td><td>no-value-on-some-inputs</td><td></td><td></td><td>abs 0, rel 0</td><td><code>nx.negative_edge_cycle(G, weight = 'len')</code></td><td>bea_use71: negative weights taken as path lengths. NetworkX's shortest-path routines are Dijkstra-based and need non-negative lengths: they raise 'Contradictory paths found: negative weights?' or return values that are not shortest-path lengths (bea_use71 has one arc of weight -156).</td></tr><tr><td><code>paths_negative_cycle_shift</code></td><td>NetworkX</td><td>any</td><td>no-value-on-some-inputs</td><td>(no value) negative_weights</td><td></td><td>abs 0, rel 0</td><td><code>nx.negative_edge_cycle(G, weight = 'len')</code></td><td>bea_use71, senate_month: negative weights taken as path lengths. NetworkX's shortest-path routines are Dijkstra-based and need non-negative lengths: they raise 'Contradictory paths found: negative weights?' or return values that are not shortest-path lengths (bea_use71 has one arc of weight -156; senate_month has 836 negative edges (on an undirected network each is a negative cycle)). The tag negative_weights declares the same on every input with a negative weight (both small networks that have one are listed), so the real networks of the sized tier are covered too.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/paths.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/paths.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>paths_negative_cycle_potential</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/paths_networkx_oracle.py">paths_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/complete5_dir/paths_negative_cycle_potential.csv">complete5_dir</a></td></tr><tr><td><code>paths_negative_cycle_shift</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/paths_networkx_oracle.py">paths_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/paths_negative_cycle_shift.csv">karate</a></td></tr></tbody></table></div>

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring), [tool_rustworkx](../../references.html#tool_rustworkx)
{% endraw %}
