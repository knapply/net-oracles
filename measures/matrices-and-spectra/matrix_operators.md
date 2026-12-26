---
title: "Graph matrix operators"
layout: default
parent: "Matrices and spectra"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Graph matrix operators {#concept-top}

Family: [Matrices and spectra](index.html). Subfamily: Graph matrices. Concept id: `matrix_operators`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(n=|V|\)</td><td>number of nodes</td></tr><tr><td>\(m=|E|\)</td><td>number of edges</td></tr><tr><td>\(A=(a_{uv})\)</td><td>adjacency matrix: \(a_{uv}\) is the number of edges from \(u\) to \(v\) (the sum of their weights when weighted)</td></tr><tr><td>\(D=\operatorname{diag}(d_1,\dots,d_n)\)</td><td>degree matrix, \(d_u=\sum_v a_{uv}\) (row sums of \(A\))</td></tr><tr><td>\(\vec E\)</td><td>set of directed edges (each undirected edge as two directed ones)</td></tr><tr><td>\(B_H\)</td><td>Hashimoto (non-backtracking) matrix, indexed by directed edges</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Definition partly written:* One entry of a documented-only tool lists four operators together; which of them each tool exposes, and with which conventions, is not recorded.

<div class="formula-block"><p class="formula-name"><strong>Hashimoto non-backtracking matrix (Hashimoto 1989)</strong> <span class="applies">applies to: any</span></p><div class="formula">\[(B_H)_{(u\to v),(x\to y)}=\begin{cases}1&amp;v=x\ \text{and}\ y\neq u\\0&amp;\text{otherwise}\end{cases}\]</div><p class="formula-where">A \(2m\times 2m\) matrix (for undirected input) on directed edges: edge \(u\to v\) leads to every edge out of \(v\) except the one returning to \(u\).</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#matrix_operators">Graph matrix operators (adjacency, Laplacian, Hashimoto, incidence)</a></td><td><code>matrix_operators</code></td><td>7</td><td>Collective entry of a documented tool for the adjacency, Laplacian, Hashimoto and incidence operators; the adjacency, Laplacian and incidence forms are written on their own concept pages (adjacency_matrix, laplacian_matrix, incidence_matrix) and the Hashimoto form above.</td></tr></tbody></table></div>

## References {#concept-references}

- [hashimoto1989zeta](../../references.html#hashimoto1989zeta) Hashimoto, K.i. (1989) Zeta Functions of Finite Graphs and Representations of p-Adic Groups. *Automorphic Forms and Geometry of Arithmetic Varieties*, 15, 211–280. doi:10.2969/aspm/01510211

## Graph matrix operators (adjacency, Laplacian, Hashimoto, incidence) {#matrix_operators}

**Not established for every form.** `gmx_ihara_bass`: no tool returns this value: the tools give parts of it, and a script written here computes the rest.

**One source on some networks:** `gmx_adjacency` on 2 of 41, `gmx_adjacency_weighted` on 1 of 15, `gmx_incidence` on 5 of 41, `gmx_signless` on 5 of 41, `gmx_signless_weighted` on 3 of 15.

Measure id: `matrix_operators`. Original family: Matrices and spectra.

<p><strong>Definition.</strong> Collective entry of a documented tool for the adjacency, Laplacian, Hashimoto and incidence operators; the adjacency, Laplacian and incidence forms are written on their own concept pages (adjacency_matrix, laplacian_matrix, incidence_matrix) and the Hashimoto form above.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td></td><td></td></tr><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (not named): igraph enters an undirected self-loop twice in the matrix and in the degree (Newman's convention), the entry once. <em>(reason incomplete)</em> <a href="#why-matrix_operators-pyigraph">details</a></td><td></td><td></td></tr><tr><td><a href="../../tools/graphtool.html">graph-tool</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (not named): graph-tool enters an undirected self-loop twice (Newman's convention, as its documentation says); the entry enters it once. <em>(reason incomplete)</em> <a href="#why-matrix_operators-graphtool">details</a></td><td><code>AdjacencyOperator; CompactHashimotoOperator; HashimotoOperator; IncidenceOperator; LaplacianOperator; TransitionOperator; hashimoto; transition</code></td><td>API listing</td></tr><tr><td><a href="../../tools/rustworkx.html">rustworkx</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (not named): rustworkx adds the second and every further self-loop of a node of an undirected graph twice (F210, a defect), but once where the loops before it cancel to 0. <em>(reason incomplete)</em> <a href="#why-matrix_operators-rustworkx">details</a></td><td></td><td></td></tr><tr><td><a href="../../tools/sknetwork.html">scikit-network</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees after a step</a></td><td>the definition</td><td>Before comparing, our script takes a step (<code>gmx_signless</code>, <code>gmx_signless_weighted</code>): twice the adjacency matrix added. scikit-network itself returns the Laplacian D - A, not the signless one D + A.</td><td></td><td></td></tr><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared: UCINET is commercial software for Windows and was never run here. <a href="#why-matrix_operators-ucinet">details</a></td><td><code>transition</code></td><td>API listing</td></tr><tr><td><a href="../../tools/graspologic.html">graspologic</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 37 (entries of the manifest, by tool)</summary>
<ul>
<li>graph-tool: <code>gmx_adjacency</code>, <code>gmx_adjacency_weighted</code>, <code>gmx_incidence</code>, <code>gmx_modularity</code>, <code>gmx_modularity_weighted</code>, <code>gmx_non_backtracking</code>, <code>gmx_non_backtracking_ones</code>, <code>gmx_normalized_laplacian</code>, <code>gmx_normalized_laplacian_weighted</code>, <code>gmx_signless</code>, <code>gmx_signless_weighted</code>, <code>gmx_transition</code></li>
<li>graspologic: <code>gmx_normalized_laplacian</code>, <code>gmx_normalized_laplacian_weighted</code></li>
<li>NetworkX: <code>gmx_adjacency</code>, <code>gmx_adjacency_weighted</code>, <code>gmx_ihara_bass</code>, <code>gmx_incidence</code>, <code>gmx_incidence_oriented_weighted</code>, <code>gmx_laplacian</code>, <code>gmx_laplacian_weighted</code>, <code>gmx_modularity</code>, <code>gmx_modularity_weighted</code>, <code>gmx_non_backtracking</code>, <code>gmx_non_backtracking_ones</code>, <code>gmx_normalized_laplacian</code>, <code>gmx_normalized_laplacian_weighted</code>, <code>gmx_signless</code>, <code>gmx_signless_weighted</code>, <code>gmx_transition</code></li>
<li>igraph (Python): <code>gmx_modularity</code>, <code>gmx_modularity_weighted</code></li>
<li>rustworkx: <code>gmx_adjacency</code>, <code>gmx_adjacency_weighted</code></li>
<li>scikit-network: <code>gmx_signless</code>, <code>gmx_signless_weighted</code>, <code>gmx_transition</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-matrix_operators-pyigraph"></a>**[igraph (Python)](../../tools/pyigraph.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> igraph enters an undirected self-loop twice in the matrix and in the degree (Newman's convention), the entry once. Without such a loop the two agree. igraph (Python) 1.0.0 was run. Of 54 comparisons with the reference value 51 agree and 3 differ, on cut\_node\_multi and multi\_loops\_und. **Reason incomplete:** the convention is not named, and the reason is still in the words of the comparison set-up.
- <a id="why-matrix_operators-graphtool"></a>**[graph-tool](../../tools/graphtool.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> graph-tool enters an undirected self-loop twice (Newman's convention, as its documentation says); the entry enters it once. Without such a loop the two agree. graph-tool writes 2 at the node of a self-loop, whose column the entry leaves empty as NetworkX does; other columns agree. graph-tool leaves the self-loops out of the normalized Laplacian (its documented formula has D on the diagonal and -A off it): 1 on the diagonal where D^-1/2 (D - A) D^-1/2 has 1 - a\_vv / d\_v. An undirected self-loop also counts twice in d (Newman's convention, documented), once in the entry. graph-tool 4.6 was run. Of 366 comparisons with the reference value 346 agree and 20 differ, on cut\_node\_multi, multi\_loops\_dir, multi\_loops\_und, real\_small\_bea\_use71 and real\_small\_state\_migration. **Reason incomplete:** the convention is not named, and the reason is still in the words of the comparison set-up.
- <a id="why-matrix_operators-rustworkx"></a>**[rustworkx](../../tools/rustworkx.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> rustworkx adds the second and every further self-loop of a node of an undirected graph twice (F210, a defect), but once where the loops before it cancel to 0. With one loop at a node, and on every directed network, the two agree. rustworkx 0.18.1 was run. Of 56 comparisons with the reference value 53 agree and 3 differ, on cut\_node\_multi and multi\_loops\_und. **Reason incomplete:** the convention is not named, and the reason is still in the words of the comparison set-up.
- <a id="why-matrix_operators-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: UCINET is commercial, closed-source software for Windows. Listed in: published help pages and program documentation.

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet), [csardi2006igraph](../../references.html#csardi2006igraph), [hagberg2008exploring](../../references.html#hagberg2008exploring), [peixoto2014graphtool](../../references.html#peixoto2014graphtool), [tool_graspologic](../../references.html#tool_graspologic), [tool_rustworkx](../../references.html#tool_rustworkx), [tool_sknetwork](../../references.html#tool_sknetwork)
{% endraw %}
