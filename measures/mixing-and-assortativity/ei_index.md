---
title: "E-I index"
layout: default
parent: "Mixing and assortativity"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# E-I index {#concept-top}

Family: [Mixing and assortativity](index.html). Subfamily: Segregation and homophily indices. Concept id: `ei_index`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(E_v\)</td><td>number of ties of ego \(v\) to nodes of a different group (external)</td></tr><tr><td>\(I_v\)</td><td>number of ties of \(v\) to nodes of the same group (internal)</td></tr></tbody></table></div>

## Definition {#concept-definition}



<div class="formula-block"><p class="formula-name"><strong>E-I index (Krackhardt and Stern 1988)</strong> <span class="applies">applies to: any</span></p><div class="formula">\[\mathrm{EI}=\frac{E-I}{E+I}\]</div><p class="formula-where">Ranges from \(-1\) (all ties internal) to \(+1\) (all external); for a node, \(E,I\) count its ties, for a group or whole graph the ties of its members. Not defined when \(E+I=0\) (no ties).</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#ei_index">Ei index</a></td><td><code>ei_index</code></td><td>4</td><td>Node-level (ego) E-I index \((E_v-I_v)/(E_v+I_v)\) from the counts of ties to other and same groups, as computed by egor's comp_ei() from alters; the group and whole-network forms use the totals.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/graphtool.html">graph-tool</a></th><th><a href="../../tools/ucinet.html">UCINET</a></th><th><a href="../../tools/egor.html">egor</a></th><th><a href="../../tools/netseg.html">netseg</a></th></tr></thead><tbody><tr><td title="At least one node has no edge to any other node (degree 0), in a graph that has other edges."><strong>Isolated nodes</strong></td><td class="def">An ego without ties has \(E+I=0\): not defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (empty, single_node, two_triangles_isolate, gnp_und_sparse).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">No ties: not defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">A self-loop is a tie to a node of the same group: counted in \(I\) when loops are counted as ties.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Each parallel tie counts when ties are counted; counts of alters count each neighbour once.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">Whether in-, out- or all ties are counted is a choice of the analysis; ties in either direction are counted separately when ties are counted per edge.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (karate, gnp_dir_dense).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Isolated nodes</summary><ul><li><strong>egor</strong>: agrees. No difference from the reference value on the compared inputs of this kind (empty, single_node, two_triangles_isolate, gnp_und_sparse). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Single node</summary><ul><li>No tool entries.</li></ul></details><details><summary>Self-loops</summary><ul><li><strong>egor</strong>: agrees. No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Parallel edges</summary><ul><li><strong>egor</strong>: agrees. No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Undirected versus directed input</summary><ul><li><strong>egor</strong>: agrees. No difference from the reference value on the compared inputs of this kind (karate, gnp_dir_dense). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details></div>

## References {#concept-references}

- [krackhardt1988informal](../../references.html#krackhardt1988informal) Krackhardt, D.; Stern, R.N. (1988) Informal Networks and Organizational Crises: An Experimental Simulation. *Social Psychology Quarterly*, 51(2), 123–140. doi:10.2307/2786835

## Ei index {#ei_index}

**One source on some networks:** `ei_index_group` on 35 of 37, `ei_index_group_homophily` on 35 of 37, `ei_index_group_out` on 15 of 16, `ei_index_node` on 11 of 37, `ei_index_node_homophily` on 35 of 37.

Measure id: `ei_index`. Original family: Mixing and assortativity.

<p><strong>Definition.</strong> Node-level (ego) E-I index \((E_v-I_v)/(E_v+I_v)\) from the counts of ties to other and same groups, as computed by egor's comp_ei() from alters; the group and whole-network forms use the totals.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/graphtool.html">graph-tool</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged yet: the tool is run for this measure, and its values are still to be judged. <a href="#why-ei_index-graphtool">details</a></td><td></td><td></td></tr><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared: UCINET is commercial software for Windows and was never run here. <a href="#why-ei_index-ucinet">details</a></td><td><code>E-I index; EI</code></td><td>published documentation</td></tr><tr><td><a href="../../tools/egor.html">egor</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (direction, parallel edges and self-loops): egor counts the rows of its table of alters. <a href="#why-ei_index-egor">details</a></td><td></td><td></td></tr><tr><td><a href="../../tools/netseg.html">netseg</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared: netseg was never run here; only its documentation was read. <a href="#why-ei_index-netseg">details</a></td><td><code>ei</code></td><td>API listing</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 8 (entries of the manifest, by tool)</summary>
<ul>
<li>egor: <code>ei_index_node</code></li>
<li>graph-tool: <code>ei_index_group_homophily</code>, <code>ei_index_node_homophily</code></li>
<li>homophily (a second source, not a surveyed tool): <code>ei_index</code>, <code>ei_index_group</code>, <code>ei_index_group_homophily</code>, <code>ei_index_group_out</code>, <code>ei_index_node_homophily</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-ei_index-graphtool"></a>**[graph-tool](../../tools/graphtool.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> graph-tool 4.1 was run, but no comparison settles whether its value is right. Its values are computed here, and the comparison that judges them has not been made since the entry was added to the measure.
- <a id="why-ei_index-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: UCINET is commercial, closed-source software for Windows. Listed in: published help pages and program documentation.
- <a id="why-ei_index-egor"></a>**[egor](../../tools/egor.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> egor counts the rows of its table of alters. The values compared here gave it one row for each neighbour, so they count neighbours, where the reference value counts ties: every edge in either direction, and a loop as an internal tie. Given a row for every tie, egor returns the reference value. A node without neighbours has no value in either. Under the binary undirected reading (as the adjacency-matrix reading, and a directed network symmetrized): each alter counted once whatever the number or direction of ties the reference value equals the tool's on the networks where that was checked (gnp\_dir\_dense, gnp\_dir\_sparse, multi\_loops\_dir, multi\_loops\_und, real\_weights\_dir and weighted\_dir). egor 1.25.10 was run. Of 37 comparisons with the reference value 26 agree and 11 differ, on gnp\_dir\_dense, gnp\_dir\_sparse, multi\_loops\_dir, multi\_loops\_und, real\_small\_bea\_use71, real\_small\_borders\_africa and 5 more.
- <a id="why-ei_index-netseg"></a>**[netseg](../../tools/netseg.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: only the documentation of netseg 1.0-3 was read. Listed in: CRAN reference manual of netseg 1.0-3: help topics.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>ei_index_node</code></td><td>egor</td><td>any</td><td>agrees</td><td></td><td>defaults, direction, multi_edges, self_loops, ties</td><td>abs 1e-15, rel 1e-14</td><td><code>egor::comp_ei(egor object with one alter for every tie of the ego, alt.attr = 'group', ego.attr = 'group')</code></td><td>egor counts the rows of its table of alters. The script hands it one row for a tie, a second one for a parallel edge and one of the ego's own group for a self-loop, since the index counts ties; with one row for a neighbour, as in a survey of names, the index is of neighbours.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/spectral.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/spectral.yaml); [harness/golden/egor/](https://github.com/knapply/net-oracles/tree/main/harness/golden/egor/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>ei_index_node</code></td><td>egor</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_egor.R">r_egor.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/egor/karate/ei_index_node.csv">karate</a></td></tr></tbody></table></div>

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet), [peixoto2014graphtool](../../references.html#peixoto2014graphtool), [tool_egor](../../references.html#tool_egor), [tool_netseg](../../references.html#tool_netseg)
{% endraw %}
