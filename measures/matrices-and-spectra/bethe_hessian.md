---
title: "Bethe Hessian"
layout: default
parent: "Matrices and spectra"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Bethe Hessian {#concept-top}

Family: [Matrices and spectra](index.html). Subfamily: Graph matrices. Concept id: `bethe_hessian`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(n=|V|\)</td><td>number of nodes</td></tr><tr><td>\(m=|E|\)</td><td>number of edges</td></tr><tr><td>\(A=(a_{uv})\)</td><td>adjacency matrix: \(a_{uv}\) is the number of edges from \(u\) to \(v\) (the sum of their weights when weighted)</td></tr><tr><td>\(D=\operatorname{diag}(d_1,\dots,d_n)\)</td><td>degree matrix, \(d_u=\sum_v a_{uv}\) (row sums of \(A\))</td></tr><tr><td>\(r\)</td><td>regularizer; \(r_c=\sqrt{\rho(B)}\) with \(\rho(B)\) the spectral radius of the non-backtracking matrix, estimated for sparse graphs by \(\sum_ud_u^2/\sum_ud_u-1\)</td></tr></tbody></table></div>

## Definition {#concept-definition}



<div class="formula-block"><p class="formula-name"><strong>Bethe Hessian (Saade et al. 2014)</strong> <span class="applies">applies to: undirected</span></p><div class="formula">\[H(r)=(r^2-1)I-rA+D\]</div><p class="formula-where">Symmetric matrix defined for any real \(r\); the negative eigenvalues of \(H(r_c)\) count the communities in the spectral method of the paper. \(r_c\) depends on the degree sequence.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#gm_bethe_hessian">Bethe hessian</a></td><td><code>gm_bethe_hessian</code></td><td>2</td><td>The matrix \(H(r)\) at the default \(r\) of the tool or a chosen \(r\); weights enter through \(A\) and the strength in \(D\).</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/graphtool.html">graph-tool</a></th></tr></thead><tbody><tr><td title="The graph has no nodes (n = 0)."><strong>Empty graph</strong></td><td class="def">\(n=0\): the 0\(\times\)0 matrix, but \(r_c\) is undefined (empty sums).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">\(\sum d=0\), so the estimate of \(r_c\) is 0/0; the matrix for a given \(r\) is \((r^2-1)I\).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Parallel edges add to \(A\) and \(D\); the paper defines the matrix for simple graphs.</td><td><span class="st st-w st-nov" title="NetworkX does not implement the Bethe Hessian for multigraphs.">no value</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">Defined for undirected graphs only.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="A free parameter (attenuation, damping, decay, exponent, walk length) outside the range for which the series or fixed point is defined or convergent."><strong>Parameter outside its valid range</strong></td><td class="def">Any real \(r\) gives a matrix; \(r_c\) is real only when \(\sum d^2/\sum d\ge 1\).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Empty graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Edgeless graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Parallel edges</summary><ul><li><strong>NetworkX</strong>: no value. NetworkX does not implement the Bethe Hessian for multigraphs. <em>(conventions.json gm_bethe_hessian / gm_bethe_hessian)</em></li></ul></details><details><summary>Undirected versus directed input</summary><ul><li>No tool entries.</li></ul></details><details><summary>Parameter outside its valid range</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [saade2014spectral](../../references.html#saade2014spectral) Saade, A.; Krzakala, F.; Zdeborová, L. (2014) Spectral Clustering of Graphs with the Bethe Hessian. *Advances in Neural Information Processing Systems 27*, 406–414.

## Bethe hessian {#gm_bethe_hessian}

**Not established for every form.** `gm_bethe_hessian_weighted`: the reading or the scale is NetworkX's own, which the reference restates.

**One source on some networks:** `gm_bethe_hessian` on 1 of 20.

Measure id: `gm_bethe_hessian`. Original family: Matrices and spectra.

<p><strong>Definition.</strong> The matrix \(H(r)\) at the default \(r\) of the tool or a chosen \(r\); weights enter through \(A\) and the strength in \(D\).</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td><code>bethe_hessian_matrix</code></td><td></td></tr><tr><td><a href="../../tools/graphtool.html">graph-tool</a></td><td><a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a></td><td>the definition</td><td>Wrong on some inputs: The default regularizer of the Bethe Hessian is 1 where the documented formula gives less (F408). <a href="#why-gm_bethe_hessian-graphtool">details</a></td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 4 (entries of the manifest, by tool)</summary>
<ul>
<li>graph-tool: <code>gm_bethe_hessian</code>, <code>gm_bethe_hessian_weighted</code></li>
<li>NetworkX: <code>gm_bethe_hessian</code>, <code>gm_bethe_hessian_weighted</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-gm_bethe_hessian-graphtool"></a>**[graph-tool](../../tools/graphtool.html)** <a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> graph-tool gives a wrong result on some inputs. The default regularizer of the Bethe Hessian is 1 where the documented formula gives less (F408). Each finding has a program that shows it, with what it prints and the versions it was run on. graph-tool 4.1 was run for the comparisons. No other comparison settles whether its value is right. Findings: [F408](../../findings.html#f408). **State by the comparisons alone** (not judged): graph-tool 4.1 was run, but no comparison settles whether its value is right. Its values are computed here, and the comparison that judges them has not been made since the entry was added to the measure.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>gm_bethe_hessian</code></td><td>NetworkX</td><td>undirected</td><td>no-value-on-some-inputs</td><td>(no value) edgeless</td><td></td><td>abs 1e-12, rel 1e-12</td><td><code>nx.bethe_hessian_matrix(G, r = sqrt(sum d^2 / sum d - 1)).toarray() (graph built without weights); r is passed because the default, sum d^2 / sum d - 1, leaves out the square root of the papers NetworkX cites (finding F136); parallel edges, which the function does not take, as one edge with their number as its weight</code></td><td>Without edges the r that is passed to it is 0 / 0, so there is nothing to call it with.</td></tr><tr><td><code>gm_bethe_hessian_weighted</code></td><td>NetworkX</td><td>undirected</td><td>no-value-on-some-inputs</td><td>(no value) edgeless</td><td></td><td>abs 1e-12, rel 1e-12</td><td><code>nx.bethe_hessian_matrix(G, r = sqrt(sum d^2 / sum d - 1)).toarray() (it reads the attribute 'weight' into A and D; r from the unweighted degrees, passed as in gm_bethe_hessian); parallel edges, which the function does not take, as one edge with the sum of their weights</code></td><td>Without edges the r that is passed to it is 0 / 0, so there is nothing to call it with.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/graph_matrices.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/graph_matrices.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>gm_bethe_hessian</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/graph_matrices_networkx_oracle.py">graph_matrices_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/gm_bethe_hessian.csv">karate</a></td></tr><tr><td><code>gm_bethe_hessian_weighted</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/graph_matrices_networkx_oracle.py">graph_matrices_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/les_miserables/gm_bethe_hessian_weighted.csv">les_miserables</a></td></tr></tbody></table></div>

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f136">F136</a></td><td>NetworkX</td><td>convention</td><td>bethe_hessian_matrix's default regularizer is without the square root of the papers it cites</td></tr><tr><td><a href="../../findings.html#f408">F408</a></td><td>graph-tool</td><td>defect</td><td>The default regularizer of the Bethe Hessian is 1 where the documented formula gives less</td></tr></tbody></table></div>

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring), [peixoto2014graphtool](../../references.html#peixoto2014graphtool)
{% endraw %}
