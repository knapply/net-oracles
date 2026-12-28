---
title: "Mixing matrices"
layout: default
parent: "Mixing and assortativity"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Mixing matrices {#concept-top}

Family: [Mixing and assortativity](index.html). Subfamily: Mixing matrices. Concept id: `mixing_matrix`. 3 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(c(u)\)</td><td>class of node \(u\) (an attribute value, or a degree value for the degree mixing matrix)</td></tr><tr><td>\(M_{ij}\)</td><td>number of edges from a node of class \(i\) to a node of class \(j\)</td></tr><tr><td>\(e_{ij}=M_{ij}/\sum_{kl}M_{kl}\)</td><td>normalized mixing matrix (Newman 2003)</td></tr></tbody></table></div>

## Definition {#concept-definition}



<div class="formula-block"><p class="formula-name"><strong>Mixing matrix (Newman 2003)</strong> <span class="applies">applies to: any</span></p><div class="formula">\[M_{ij}=\bigl|\{(u,v)\in E: c(u)=i,\;c(v)=j\}\bigr|\]</div><p class="formula-where">Counts of edges between classes. For an undirected graph each edge (u,v) is counted in both orders (so \(M\) is symmetric and a within-class edge adds 2 to \(M_{ii}\)); for a directed graph each arc once, from source class to target class. Defined for any graph; \(e=M/\sum M\) is defined only with at least one edge.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Degree mixing matrix</strong> <span class="applies">applies to: any</span></p><div class="formula">\[c(u)=k_u\]</div><p class="formula-where">The classes are degree values (out at the source, in at the target for directed graphs); the matrix is indexed by degree.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#cat_attribute_matrix_mixing">Attribute mixing matrix</a></td><td><code>cat_attribute_matrix_mixing</code></td><td>1</td><td>The mixing matrix \(M\) with classes given by a node attribute, as documented for NetworkX (not run).</td></tr><tr><td><a href="#cat_degree_matrix_mixing">Degree mixing matrix</a></td><td><code>cat_degree_matrix_mixing</code></td><td>1</td><td>The mixing matrix \(M\) with classes given by node degree, as documented for NetworkX (not run).</td></tr><tr><td><a href="#mixing">Mixing</a></td><td><code>mixing</code></td><td>3</td><td>The attribute or degree mixing matrix \(M\) as produced by a generic mixing function; the counting of edges in both orders for undirected graphs follows the formula above.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/graphtool.html">graph-tool</a></th><th><a href="../../tools/ucinet.html">UCINET</a></th></tr></thead><tbody><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">No edges: \(M=0\); the normalized \(e_{ij}\) is 0/0.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (empty).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">A loop is an edge from a node to itself: it adds to \(M_{c,c}\) on the diagonal.</td><td><span class="st st-w st-conv" title="It differs as the manifest declares on the compared inputs of this kind (multi_loops_und: mixing_degree_subset; multi_loops_dir: mixing_degree_subset).">differs</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Each parallel edge counts: \(M\) counts edges, not distinct pairs.</td><td><span class="st st-w st-conv" title="It differs as the manifest declares on the compared inputs of this kind (multi_loops_und: mixing_degree_subset; multi_loops_dir: mixing_degree_subset).">differs</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">Directed graphs give an asymmetric \(M\) by source and target class; undirected graphs a symmetric one with each edge in both orders.</td><td><span class="st st-w st-conv" title="It differs as the manifest declares on the compared inputs of this kind (karate: mixing_degree_subset; gnp_dir_dense: mixing_degree_subset).">differs</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="How edge weights enter: as lengths (costs) in path measures, as strengths (capacities, tie intensities) in degree, flow and spectral measures, or ignored."><strong>Edge weights</strong></td><td class="def">With weights, each edge adds its weight instead of 1.</td><td><span class="st st-w st-conv" title="It differs as the manifest declares on the compared inputs of this kind (weighted_und: mixing_degree_subset; weighted_dir: mixing_degree_subset; real_weights_und: mixing_degree_subset; real_weights_dir: mixing_degree_subset).">differs</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Edgeless graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (empty). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Self-loops</summary><ul><li><strong>NetworkX</strong>: differs. It differs as the manifest declares on the compared inputs of this kind (multi_loops_und: mixing_degree_subset; multi_loops_dir: mixing_degree_subset). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Parallel edges</summary><ul><li><strong>NetworkX</strong>: differs. It differs as the manifest declares on the compared inputs of this kind (multi_loops_und: mixing_degree_subset; multi_loops_dir: mixing_degree_subset). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Undirected versus directed input</summary><ul><li><strong>NetworkX</strong>: differs. It differs as the manifest declares on the compared inputs of this kind (karate: mixing_degree_subset; gnp_dir_dense: mixing_degree_subset). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Edge weights</summary><ul><li><strong>NetworkX</strong>: differs. It differs as the manifest declares on the compared inputs of this kind (weighted_und: mixing_degree_subset; weighted_dir: mixing_degree_subset; real_weights_und: mixing_degree_subset; real_weights_dir: mixing_degree_subset). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details></div>

## References {#concept-references}

- [newman2003mixing](../../references.html#newman2003mixing) Newman, M.E.J. (2003) Mixing Patterns in Networks. *Physical Review E*, 67(2), 026126. doi:10.1103/PhysRevE.67.026126

## Attribute mixing matrix {#cat_attribute_matrix_mixing}

Measure id: `cat_attribute_matrix_mixing`. Original family: Mixing and assortativity.

<p><strong>Definition.</strong> The mixing matrix \(M\) with classes given by a node attribute, as documented for NetworkX (not run).</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_attribute_matrix_mixing-networkx">details</a></td><td><code>attribute_mixing_matrix</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_attribute_matrix_mixing-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworkX 3.7 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: networkx public API (algorithms, generators, linalg, readwrite).

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)

## Degree mixing matrix {#cat_degree_matrix_mixing}

Measure id: `cat_degree_matrix_mixing`. Original family: Mixing and assortativity.

<p><strong>Definition.</strong> The mixing matrix \(M\) with classes given by node degree, as documented for NetworkX (not run).</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_degree_matrix_mixing-networkx">details</a></td><td><code>degree_mixing_matrix</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_degree_matrix_mixing-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworkX 3.7 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: networkx public API (algorithms, generators, linalg, readwrite).

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)

## Mixing {#mixing}

**One source on some networks:** `mixing_attribute` on 2 of 41, `mixing_attribute_subset` on 2 of 41, `mixing_degree` on 2 of 41, `mixing_degree_weighted` on 1 of 15.

Measure id: `mixing`. Original family: Mixing and assortativity.

<p><strong>Definition.</strong> The attribute or degree mixing matrix \(M\) as produced by a generic mixing function; the counting of edges in both orders for undirected graphs follows the formula above.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a></td><td>the definition</td><td>Wrong on some inputs: node_degree_xy(nodes=...) leaves out the edges that go to a node outside the set (F133). <a href="#why-mixing-networkx">details</a></td><td><code>attribute_mixing_dict; degree_mixing_dict</code></td><td></td></tr><tr><td><a href="../../tools/graphtool.html">graph-tool</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td></td><td></td></tr><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared: UCINET is commercial software for Windows and was never run here. <a href="#why-mixing-ucinet">details</a></td><td><code>Homophily: categorical (categonethomophily), continuous attributes (own FAQ), PropSame (6.793), mixing matrices / tables (6.813, 6.837)</code></td><td>published documentation</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 19 (entries of the manifest, by tool)</summary>
<ul>
<li>graph-tool: <code>mixing_degree_subset</code>, <code>mixing_degree_subset_both_ends</code>, <code>mixing_matrix</code>, <code>mixing_matrix_in</code>, <code>mixing_matrix_nodes</code>, <code>mixing_matrix_nodes_in</code>, <code>mixing_matrix_nodes_out</code></li>
<li>NetworkX: <code>mixing_attribute</code>, <code>mixing_attribute_subset</code>, <code>mixing_degree</code>, <code>mixing_degree_in_out</code>, <code>mixing_degree_subset</code>, <code>mixing_degree_subset_both_ends</code>, <code>mixing_degree_weighted</code></li>
<li>homophily (a second source, not a surveyed tool): <code>mixing_matrix</code>, <code>mixing_matrix_in</code>, <code>mixing_matrix_nodes</code>, <code>mixing_matrix_nodes_in</code>, <code>mixing_matrix_nodes_out</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-mixing-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> NetworkX gives a wrong result on some inputs. node\_degree\_xy(nodes=...) leaves out the edges that go to a node outside the set (F133). Each finding has a program that shows it, with what it prints and the versions it was run on. NetworkX 3.7 was run for the comparisons. Of 217 comparisons with the reference value 178 agree and 39 differ. Findings: [F133](../../findings.html#f133). **State by the comparisons alone** (checked, differs by convention): NetworkX's node\_degree\_xy keeps an edge only when both of its ends are in `nodes`, where its documentation says "each edge incident to a node in nodes" and its attribute counterpart (node\_attribute\_xy) keeps every edge that leaves one (finding F133). The definition follows the one rule in all the subset entries: an edge counts when it leaves a node of the set. The two agree only where no edge joins an even node to an odd one (empty and single\_node among the fixtures), so the difference is declared on every graph. NetworkX 3.7 was run. Of 217 comparisons with the reference value 178 agree and 39 differ, on complete5\_dir, complete6, cut\_node\_multi, cycle7\_dir, davis\_twomode, florentine and 33 more. **Reason incomplete:** the convention is not named, and the reason is still in the words of the comparison set-up.
- <a id="why-mixing-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: UCINET is commercial, closed-source software for Windows. Listed in: published help pages and program documentation.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>mixing_attribute</code></td><td>NetworkX</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 0, rel 0</td><td><code>nx.attribute_mixing_dict(G, 'label')</code></td><td></td></tr><tr><td><code>mixing_attribute_subset</code></td><td>NetworkX</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 0, rel 0</td><td><code>nx.attribute_mixing_dict(G, 'label', nodes = even nodes)</code></td><td></td></tr><tr><td><code>mixing_degree</code></td><td>NetworkX</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 0, rel 0</td><td><code>nx.degree_mixing_dict(G)</code></td><td></td></tr><tr><td><code>mixing_degree_in_out</code></td><td>NetworkX</td><td>directed</td><td>agrees</td><td></td><td></td><td>abs 0, rel 0</td><td><code>nx.degree_mixing_dict(G, x = 'in', y = 'out')</code></td><td></td></tr><tr><td><code>mixing_degree_subset</code></td><td>NetworkX</td><td>any</td><td>differs</td><td>directed, undirected</td><td></td><td>abs 0, rel 0</td><td><code>nx.degree_mixing_dict(G, nodes = even nodes)</code></td><td>NetworkX's node_degree_xy keeps an edge only when both of its ends are in <code>nodes</code>, where its documentation says "each edge incident to a node in nodes" and its attribute counterpart (node_attribute_xy) keeps every edge that leaves one (finding F133). The definition follows the one rule in all the subset entries: an edge counts when it leaves a node of the set. The two agree only where no edge joins an even node to an odd one (empty and single_node among the fixtures), so the difference is declared on every graph.</td></tr><tr><td><code>mixing_degree_weighted</code></td><td>NetworkX</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 1e-12, rel 1e-12</td><td><code>nx.degree_mixing_dict(G, weight = 'weight')</code></td><td></td></tr></tbody></table></div>

**Harness files:** [harness/manifest/assortativity.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/assortativity.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>mixing_attribute</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/assortativity_networkx_oracle.py">assortativity_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/mixing_attribute.csv">karate</a></td></tr><tr><td><code>mixing_attribute_subset</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/assortativity_networkx_oracle.py">assortativity_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/mixing_attribute_subset.csv">karate</a></td></tr><tr><td><code>mixing_degree</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/assortativity_networkx_oracle.py">assortativity_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/mixing_degree.csv">karate</a></td></tr><tr><td><code>mixing_degree_in_out</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/assortativity_networkx_oracle.py">assortativity_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/complete5_dir/mixing_degree_in_out.csv">complete5_dir</a></td></tr><tr><td><code>mixing_degree_subset</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/assortativity_networkx_oracle.py">assortativity_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/mixing_degree_subset.csv">karate</a></td></tr><tr><td><code>mixing_degree_weighted</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/assortativity_networkx_oracle.py">assortativity_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/cut_node_multi/mixing_degree_weighted.csv">cut_node_multi</a></td></tr></tbody></table></div>

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f133">F133</a></td><td>NetworkX</td><td>defect</td><td>node_degree_xy(nodes=...) leaves out the edges that go to a node outside the set</td></tr></tbody></table></div>

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet), [hagberg2008exploring](../../references.html#hagberg2008exploring), [peixoto2014graphtool](../../references.html#peixoto2014graphtool)
{% endraw %}
