---
title: "Group betweenness centrality"
layout: default
parent: "Centrality"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Group betweenness centrality {#concept-top}

Family: [Centrality](index.html). Subfamily: Betweenness, load and flow. Concept id: `group_betweenness`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(n=|V|\)</td><td>number of nodes</td></tr><tr><td>\(S\subset V\)</td><td>the group</td></tr><tr><td>\(\sigma_{st}(S)\)</td><td>number of shortest paths from \(s\) to \(t\) with at least one inner node in \(S\)</td></tr></tbody></table></div>

## Definition {#concept-definition}

Betweenness of a set of nodes taken together: the share of the shortest paths between nodes outside the set that pass through at least one member (Everett and Borgatti 1999).

<div class="formula-block"><p class="formula-name"><strong>Group betweenness (Everett and Borgatti 1999)</strong> <span class="applies">applies to: group, raw</span></p><div class="formula">\[C_B(S)=\sum_{\substack{s,t\notin S\\ s\ne t}}\frac{\sigma_{st}(S)}{\sigma_{st}}\]</div><p class="formula-where">The share of shortest paths between non-members that pass through the group. Each unordered pair counts once in an undirected graph.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Normalized group betweenness</strong> <span class="applies">applies to: group, normalized</span></p><div class="formula">\[C_B'(S)=\frac{C_B(S)}{(n-|S|)(n-|S|-1)}\ \text{(directed)},\qquad \frac{C_B(S)}{(n-|S|)(n-|S|-1)/2}\ \text{(undirected)}\]</div><p class="formula-where">Divides by the number of pairs of non-members; needs at least two non-members.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#group-betweenness">Group / betweenness</a></td><td><code>group:betweenness</code></td><td>2</td><td>The group formulas above for a given set \(S\); a single-node group gives ordinary betweenness.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/rustworkx.html">rustworkx</a></th></tr></thead><tbody><tr><td title="A group, source set, target set or sample that is empty, a single node, or the whole node set."><strong>Degenerate group or subset input</strong></td><td class="def">Empty \(S\): value 0 (no path has an inner node in \(S\)). \(|S|\ge n-1\): fewer than two non-members, an empty sum, and the normalized form divides by 0.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">\(\sigma\) counted as edge sequences multiplies paths by the parallel edges; node-sequence counting does not.</td><td><a class="st st-w st-conv" href="#why-group-betweenness-networkx" title="NetworkX counts parallel edges as one path;">differs</a></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An undirected graph with more than one connected component, or a directed graph that is not weakly connected: some pairs of nodes have no path."><strong>Disconnected graph</strong></td><td class="def">Pairs without a path are not terms.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">All shortest paths count; the share is \(\sigma_{st}(S)/\sigma_{st}\).</td><td><a class="st st-w st-conv" href="../../findings.html#f001" title="NetworkX compares floating-point path lengths exactly, so paths whose non-integer lengths are equal in exact arithmetic can compare unequal and be dropped (306 against 310 paths on real_weights_dir).">differs</a></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="How edge weights enter: as lengths (costs) in path measures, as strengths (capacities, tie intensities) in degree, flow and spectral measures, or ignored."><strong>Edge weights</strong></td><td class="def">Weights as lengths decide the shortest paths; non-integer lengths tie only in exact arithmetic.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has fewer nodes than a normalizing constant or a term of the formula needs (for example n &lt; 3 when dividing by (n-1)(n-2)), so a division by zero or an empty sum arises."><strong>Too few nodes for the formula</strong></td><td class="def">Fewer than two non-members: the sum is empty and the normalizer is 0.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Degenerate group or subset input</summary><ul><li>No tool entries.</li></ul></details><details><summary>Parallel edges</summary><ul><li><strong>NetworkX</strong>: differs. NetworkX counts parallel edges as one path; <em>(conventions.json group:betweenness / group_betweenness)</em></li></ul></details><details><summary>Disconnected graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Ties and equal values</summary><ul><li><strong>NetworkX</strong>: differs. NetworkX compares floating-point path lengths exactly, so paths whose non-integer lengths are equal in exact arithmetic can compare unequal and be dropped (306 against 310 paths on real_weights_dir). <em>(conventions.json group:betweenness / group_betweenness_weighted)</em></li></ul></details><details><summary>Edge weights</summary><ul><li>No tool entries.</li></ul></details><details><summary>Too few nodes for the formula</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [everett1999centrality](../../references.html#everett1999centrality) Everett, M.G.; Borgatti, S.P. (1999) The Centrality of Groups and Classes. *Journal of Mathematical Sociology*, 23(3), 181–201. doi:10.1080/0022250X.1999.9990219
- [borgatti2006identifying](../../references.html#borgatti2006identifying) Borgatti, S.P. (2006) Identifying Sets of Key Players in a Social Network. *Computational and Mathematical Organization Theory*, 12(1), 21–34. doi:10.1007/s10588-006-7084-x
- [brandes2008variants](../../references.html#brandes2008variants) Brandes, U. (2008) On Variants of Shortest-Path Betweenness Centrality and Their Generic Computation. *Social Networks*, 30(2), 136–145. doi:10.1016/j.socnet.2007.11.001
- [freeman1977set](../../references.html#freeman1977set) Freeman, L.C. (1977) A Set of Measures of Centrality Based on Betweenness. *Sociometry*, 40(1), 35–41. doi:10.2307/3033543

## Group / betweenness {#group-betweenness}

**One source on some networks:** `group_betweenness` on 3 of 41, `group_betweenness_raw` on 2 of 41, `group_betweenness_weighted` on 4 of 13.

Measure id: `group:betweenness`. Original family: Centrality.

**Definition.** Betweenness of a set of nodes taken together: the share of the shortest paths between nodes outside the set that pass through at least one member (Everett and Borgatti 1999).

<p><strong>What is computed.</strong> The group formulas above for a given set \(S\); a single-node group gives ordinary betweenness.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a></td><td>the definition</td><td>Wrong on some inputs: group_betweenness_centrality compares float path lengths exactly (F001); group_betweenness_centrality depends on the order in which Python iterates the group (F030). <a href="#why-group-betweenness-networkx">details</a></td><td><code>group_betweenness_centrality</code></td><td></td></tr><tr><td><a href="../../tools/rustworkx.html">rustworkx</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-group-betweenness-rustworkx">details</a></td><td><code>digraph_group_betweenness_centrality; graph_group_betweenness_centrality; group_betweenness_centrality</code></td><td>API listing</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 3 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>group_betweenness</code>, <code>group_betweenness_raw</code>, <code>group_betweenness_weighted</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-group-betweenness-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> NetworkX gives a wrong result on some inputs. group\_betweenness\_centrality compares float path lengths exactly (F001); group\_betweenness\_centrality depends on the order in which Python iterates the group (F030). Each finding has a program that shows it, with what it prints and the versions it was run on. NetworkX 3.7 was run for the comparisons. Of 92 comparisons with the reference value 85 agree and 7 differ. Findings: [F001](../../findings.html#f001), [F030](../../findings.html#f030). **State by the comparisons alone** (checked, differs by convention): NetworkX counts parallel edges as one path; the reference value counts them as distinct shortest paths. On weighted networks it compares path lengths exactly, so rounding can add or drop a path (F001). NetworkX 3.7 was run. Of 92 comparisons with the reference value 85 agree and 7 differ, on multi\_loops\_dir, multi\_loops\_und, real\_small\_activsg200, real\_weights\_dir and real\_weights\_und.
- <a id="why-group-betweenness-rustworkx"></a>**[rustworkx](../../tools/rustworkx.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. rustworkx 0.18.1 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: rustworkx public functions and generators.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>group_betweenness</code></td><td>NetworkX</td><td>any</td><td>differs</td><td>multi_edges</td><td>multi_edges</td><td>abs 1e-14, rel 1e-12</td><td><code>nx.group_betweenness_centrality(G, C, normalized = True) on the simple graph</code></td><td>NetworkX counts parallel edges as one path; the reference counts them as distinct shortest paths, as igraph's betweenness does. NetworkX requires at least two non-members.</td></tr><tr><td><code>group_betweenness_raw</code></td><td>NetworkX</td><td>any</td><td>differs</td><td>multi_edges</td><td>multi_edges</td><td>abs 1e-14, rel 1e-12</td><td><code>nx.group_betweenness_centrality(G, C, normalized = False) on the simple graph</code></td><td>NetworkX counts parallel edges as one path. NetworkX requires at least two non-members.</td></tr><tr><td><code>group_betweenness_weighted</code></td><td>NetworkX</td><td>any</td><td>differs</td><td>multi_edges, fractional_weights, (no value) zero_weights, (no value) negative_weights</td><td>multi_edges, weights</td><td>abs 1e-12, rel 1e-09</td><td><code>nx.group_betweenness_centrality(G, C, normalized = False, weight = 'weight')</code></td><td>The direct evaluation of the definition, in exact arithmetic, agrees with the reference. NetworkX compares floating-point path lengths exactly, so paths whose non-integer lengths are equal in exact arithmetic can compare unequal and be dropped (306 against 310 paths on real_weights_dir). The direct evaluation of the definition, in exact arithmetic, agrees with the reference there. (the oracle script skips these fixtures; on other graphs the tag declarations apply)</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/resilience.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/resilience.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>group_betweenness</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/resilience_networkx_oracle.py">resilience_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/group_betweenness.csv">karate</a></td></tr><tr><td><code>group_betweenness_raw</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/resilience_networkx_oracle.py">resilience_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/group_betweenness_raw.csv">karate</a></td></tr><tr><td><code>group_betweenness_weighted</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/resilience_networkx_oracle.py">resilience_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/cut_node_multi/group_betweenness_weighted.csv">cut_node_multi</a></td></tr></tbody></table></div>

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f001">F001</a></td><td>NetworkX</td><td>defect</td><td>group_betweenness_centrality compares float path lengths exactly</td></tr><tr><td><a href="../../findings.html#f030">F030</a></td><td>NetworkX</td><td>defect</td><td>group_betweenness_centrality depends on the order in which Python iterates the group</td></tr></tbody></table></div>

**References:** [borgatti2006identifying](../../references.html#borgatti2006identifying), [brandes2008variants](../../references.html#brandes2008variants), [everett1999centrality](../../references.html#everett1999centrality)

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring), [tool_rustworkx](../../references.html#tool_rustworkx)
{% endraw %}
