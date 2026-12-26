---
title: "Laplacian centrality"
layout: default
parent: "Centrality"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Laplacian centrality {#concept-top}

Family: [Centrality](index.html). Subfamily: Local and structural scores. Concept id: `laplacian_centrality`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(s_i\)</td><td>strength of node \(i\) (degree if unweighted)</td></tr><tr><td>\(w_{ij}\)</td><td>edge weight (1 if unweighted)</td></tr><tr><td>\(E_L(G)\)</td><td>Laplacian energy \(\sum_i\lambda_i^2=\sum_i s_i^2+2\sum_{i&lt;j}w_{ij}^2\), with \(\lambda_i\) the eigenvalues of the Laplacian</td></tr></tbody></table></div>

## Definition {#concept-definition}



<div class="formula-block"><p class="formula-name"><strong>Laplacian centrality (Qi et al. 2012)</strong> <span class="applies">applies to: undirected, weighted</span></p><div class="formula">\[C_L(v)=\frac{E_L(G)-E_L(G-v)}{E_L(G)}\]</div><p class="formula-where">Relative drop of the Laplacian energy when \(v\) is removed. The implementation notes of one tool say it simplifies the original algorithm; the raw (unnormalized) form is the numerator.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#cx_laplacian">Laplacian centrality</a></td><td><code>cx_laplacian</code></td><td>2</td><td>The formula above, raw or normalized by the energy of the whole graph.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/networkit.html">NetworKit</a></th></tr></thead><tbody><tr><td title="The graph has no nodes (n = 0)."><strong>Empty graph</strong></td><td class="def">Not defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">\(E_L(G)=0\): the quotient is 0/0.</td><td><span class="nr" title="No comparison of this tool on this kind of input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">A loop adds to the strength (an undirected loop counts twice); the energy formula is stated for graphs without loops.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (multi_loops_und).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Parallel edges add to weights and strengths.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (multi_loops_und).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Edges with a negative weight."><strong>Negative weights</strong></td><td class="def">\(w^2\) still positive; the interpretation changes.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Empty graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Edgeless graph</summary><ul><li><strong>NetworkX</strong>: not recorded. No comparison of this tool on this kind of input. <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Self-loops</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (multi_loops_und). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Parallel edges</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (multi_loops_und). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Negative weights</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [qi2012laplacian](../../references.html#qi2012laplacian) Qi, X.; Fuller, E.; Wu, Q.; Wu, Y.; Zhang, C.Q. (2012) Laplacian Centrality: A New Centrality Measure for Weighted Networks. *Information Sciences*, 194, 240–253. doi:10.1016/j.ins.2011.12.027

## Laplacian centrality {#cx_laplacian}

Measure id: `cx_laplacian`. Original family: Centrality.

<p><strong>Definition.</strong> The formula above, raw or normalized by the energy of the whole graph.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td><code>laplacian_centrality</code></td><td></td></tr><tr><td><a href="../../tools/networkit.html">NetworKit</a></td><td><a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a></td><td>the definition</td><td>Wrong on some inputs: Normalized Laplacian centrality exceeds 1 on a graph with self-loops (F231). <a href="#why-cx_laplacian-networkit">details</a></td><td><code>LaplacianCentrality</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 6 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworKit: <code>cx_laplacian</code>, <code>cx_laplacian_raw</code>, <code>cx_laplacian_weighted</code></li>
<li>NetworkX: <code>cx_laplacian</code>, <code>cx_laplacian_raw</code>, <code>cx_laplacian_weighted</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cx_laplacian-networkit"></a>**[NetworKit](../../tools/networkit.html)** <a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> NetworKit gives a wrong result on some inputs. Normalized Laplacian centrality exceeds 1 on a graph with self-loops (F231). Each finding has a program that shows it, with what it prints and the versions it was run on. NetworKit 11.3 was run for the comparisons. Of 40 comparisons with the reference value 40 agree and 0 differ. The networks compared do not meet the defect. Findings: [F231](../../findings.html#f231).

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>cx_laplacian</code></td><td>NetworkX</td><td>undirected</td><td>no-value-on-some-inputs</td><td>(no value) edgeless</td><td></td><td>abs 1e-12, rel 1e-09</td><td><code>nx.laplacian_centrality(G, weight = None)</code></td><td>Without edges the share is 0 / 0 and NetworkX raises ZeroDivisionError.</td></tr><tr><td><code>cx_laplacian</code></td><td>NetworKit</td><td>undirected</td><td>differs</td><td>loops, multi_edges</td><td></td><td>abs 1e-12, rel 1e-09</td><td><code>nk.centrality.LaplacianCentrality(G, normalized = True)</code></td><td>The definition's value on a simple graph, weighted or not. With parallel edges or a loop NetworKit's sum is the loss of no matrix (F231; parallel edges are documented as not supported).</td></tr><tr><td><code>cx_laplacian_raw</code></td><td>NetworkX</td><td>undirected</td><td>agrees</td><td></td><td></td><td>abs 1e-12, rel 1e-09</td><td><code>nx.laplacian_centrality(G, normalized = False, weight = None)</code></td><td></td></tr><tr><td><code>cx_laplacian_raw</code></td><td>NetworKit</td><td>undirected</td><td>differs</td><td>loops, multi_edges</td><td></td><td>abs 1e-12, rel 1e-09</td><td><code>nk.centrality.LaplacianCentrality(G, normalized = False)</code></td><td>The definition's value on a simple graph, weighted or not. With parallel edges or a loop NetworKit's sum is the loss of no matrix (F231; parallel edges are documented as not supported).</td></tr><tr><td><code>cx_laplacian_weighted</code></td><td>NetworkX</td><td>undirected</td><td>no-value-on-some-inputs</td><td>(no value) negative_weights</td><td></td><td>abs 1e-12, rel 1e-09</td><td><code>nx.laplacian_centrality(G, weight = 'weight')</code></td><td>Laplacian centrality (Qi et al. 2012) is the share of the Laplacian energy, sum of x_i^2 plus 2 sum of w_ij^2 with x_i the strength, lost when node i is removed, defined for tie strengths that are not negative. With a negative weight the two readings of the neighbours' new strengths part: x_j - w_ij (the energy of the network without i) and x_j - |w_ij| (NetworkX's code, followed by the definition oracle), which agree only for w_ij &gt;= 0. On the fuzz graph s075_gnp_sparse of seed 20261215303 (edges 1-3 weight 3, 2-6 and 2-7 weight -2, 3-6 weight 1; energy 82) node 6 has 30/82 = 0.366 by the first and -2/82 = -0.024 by the second, and NetworkX itself raises ZeroDivisionError, since the weights sum to 0 and it reads that as a network without edges. No value is unique.</td></tr><tr><td><code>cx_laplacian_weighted</code></td><td>NetworKit</td><td>undirected</td><td>differs</td><td>loops, multi_edges, (no value) negative_weights</td><td></td><td>abs 1e-12, rel 1e-09</td><td><code>nk.centrality.LaplacianCentrality(G_weighted, normalized = True)</code></td><td>The definition's value on a simple graph, weighted or not. With parallel edges or a loop NetworKit's sum is the loss of no matrix (F231; parallel edges are documented as not supported).</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/centrality_extra.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/centrality_extra.yaml); [harness/golden/networkit/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkit/); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>cx_laplacian</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/centrality_extra_networkx_oracle.py">centrality_extra_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/cx_laplacian.csv">karate</a></td></tr><tr><td><code>cx_laplacian</code></td><td>NetworKit</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/networkit_oracle.py">networkit_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkit/karate/cx_laplacian.csv">karate</a></td></tr><tr><td><code>cx_laplacian_raw</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/centrality_extra_networkx_oracle.py">centrality_extra_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/cx_laplacian_raw.csv">karate</a></td></tr><tr><td><code>cx_laplacian_raw</code></td><td>NetworKit</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/networkit_oracle.py">networkit_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkit/karate/cx_laplacian_raw.csv">karate</a></td></tr><tr><td><code>cx_laplacian_weighted</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/centrality_extra_networkx_oracle.py">centrality_extra_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/cut_node_multi/cx_laplacian_weighted.csv">cut_node_multi</a></td></tr><tr><td><code>cx_laplacian_weighted</code></td><td>NetworKit</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/networkit_oracle.py">networkit_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkit/cut_node_multi/cx_laplacian_weighted.csv">cut_node_multi</a></td></tr></tbody></table></div>

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f231">F231</a></td><td>NetworKit</td><td>defect</td><td>Normalized Laplacian centrality exceeds 1 on a graph with self-loops</td></tr></tbody></table></div>

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring), [staudt2016networkit](../../references.html#staudt2016networkit)
{% endraw %}
