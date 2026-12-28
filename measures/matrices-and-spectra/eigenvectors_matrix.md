---
title: "Eigenvectors of graph matrices"
layout: default
parent: "Matrices and spectra"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Eigenvectors of graph matrices {#concept-top}

Family: [Matrices and spectra](index.html). Subfamily: Spectra. Concept id: `eigenvectors_matrix`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(M\)</td><td>a graph matrix: adjacency, Laplacian, normalized Laplacian, modularity or other</td></tr><tr><td>\(\lambda_i,\ x_i\)</td><td>eigenvalue and eigenvector, \(Mx_i=\lambda_ix_i\), \(\|x_i\|_2=1\)</td></tr></tbody></table></div>

## Definition {#concept-definition}



<div class="formula-block"><p class="formula-name"><strong>Eigenpairs of a symmetric matrix (Golub and Van Loan 2013)</strong> <span class="applies">applies to: undirected</span></p><div class="formula">\[Mx_i=\lambda_ix_i,\qquad x_i^{\top}x_j=\delta_{ij}\]</div><p class="formula-where">A real symmetric \(M\) has real eigenvalues and an orthonormal set of eigenvectors; each \(x_i\) is determined up to sign, and up to rotation within an eigenspace when \(\lambda_i\) is repeated. A non-symmetric \(M\) (directed input) can have complex eigenpairs.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#eigenvectors_matrix">Eigenvectors of graph matrices</a></td><td><code>eigenvectors_matrix</code></td><td>3</td><td>Eigenvectors of any of the graph matrices; which matrix, how many vectors, the ordering of eigenvalues and the sign rule are properties of the tool.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/networkit.html">NetworKit</a></th><th><a href="../../tools/sknetwork.html">scikit-network</a></th></tr></thead><tbody><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Repeated eigenvalues make the eigenvectors non-unique (any orthonormal basis of the eigenspace); a sign flip is always allowed, so two correct results can differ by sign.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">A non-symmetric matrix has right and left eigenvectors that differ, and possibly complex ones.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Ties and equal values</summary><ul><li>No tool entries.</li></ul></details><details><summary>Undirected versus directed input</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [golub2013matrix](../../references.html#golub2013matrix) Golub, G.H.; Van Loan, C.F. (2013) Matrix Computations.

## Eigenvectors of graph matrices {#eigenvectors_matrix}

**Not established for every form.** `eig_normalized_laplacian`, `eig_normalized_laplacian_lanczos`: no tool returns this value: the tools give parts of it, and a script written here computes the rest.

**One source on some networks:** `eig_adjacency_largest` on 3 of 24, `eig_adjacency_largest_lanczos` on 3 of 24, `eig_adjacency_smallest` on 3 of 24, `eig_laplacian_smallest` on 3 of 24, `eig_laplacian_smallest_lanczos` on 3 of 24, `eig_laplacian_weighted` on 1 of 9, `eig_normalized_embedding` on 3 of 23.

Measure id: `eigenvectors_matrix`. Original family: Matrices and spectra.

<p><strong>Definition.</strong> Eigenvectors of any of the graph matrices; which matrix, how many vectors, the ordering of eigenvalues and the sign rule are properties of the tool.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees after a step</a></td><td>the definition</td><td>Before comparing, our script takes a step (<code>eig_modularity_largest</code>, <code>eig_normalized_laplacian</code>, <code>eig_signless_largest</code>): the matrix solved by our script, the eigenvectors turned to a fixed sign. NetworkX itself returns the matrix alone, no eigenvector.</td><td></td><td></td></tr><tr><td><a href="../../tools/networkit.html">NetworKit</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (not named): NetworKit's adjacency matrix keeps one entry per node pair (a parallel edge overwrites the entry); the definition adds them. <em>(reason incomplete)</em> <a href="#why-eigenvectors_matrix-networkit">details</a> Before comparing, our script takes a step (<code>eig_adjacency_largest</code>, <code>eig_adjacency_largest_lanczos</code>, <code>eig_adjacency_smallest</code>, <code>eig_laplacian_smallest</code>, <code>eig_laplacian_smallest_lanczos</code>, <code>eig_laplacian_weighted</code>): turned to a fixed sign; scaled to unit length. NetworKit itself returns a vector of either sign: the definition leaves the sign free; a vector of another length: the definition leaves the length free.</td><td><code>SpectralCentrality; adjacencyEigenvector; adjacencyEigenvectors; eigenvectors; laplacianEigenvector; laplacianEigenvectors; symmetricEigenvectors</code></td><td>API listing</td></tr><tr><td><a href="../../tools/sknetwork.html">scikit-network</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees after a step</a></td><td>the definition</td><td>Before comparing, our script takes a step (<code>eig_normalized_embedding</code>): turned to a fixed sign; multiplied by the square root of the degree; scaled to unit length; the eigenvalues subtracted from 1. scikit-network itself returns a vector of either sign: the definition leaves the sign free; the eigenvector of the random-walk matrix, not of the symmetric one; a vector of another length: the definition leaves the length free; the eigenvalues of the transition matrix, one minus those of the Laplacian.</td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 13 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworKit: <code>eig_adjacency_largest</code>, <code>eig_adjacency_largest_lanczos</code>, <code>eig_adjacency_smallest</code>, <code>eig_laplacian_smallest</code>, <code>eig_laplacian_smallest_lanczos</code>, <code>eig_laplacian_weighted</code>, <code>eig_signless_largest</code></li>
<li>NetworkX: <code>eig_modularity_largest</code>, <code>eig_modularity_largest_lanczos</code>, <code>eig_normalized_laplacian</code>, <code>eig_normalized_laplacian_lanczos</code>, <code>eig_signless_largest</code></li>
<li>scikit-network: <code>eig_normalized_embedding</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-eigenvectors_matrix-networkit"></a>**[NetworKit](../../tools/networkit.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> NetworKit's adjacency matrix keeps one entry per node pair (a parallel edge overwrites the entry); the definition adds them. NetworKit's adjacency matrix keeps one entry per node pair (a parallel edge overwrites the entry) and SciPy's Laplacian ignores the diagonal of A; the definition adds parallel edges and keeps a loop on the diagonal. On a disconnected network the eigenvalue 0 repeats once per component, and ARPACK's single Krylov sequence returns one copy and then the next eigenvalue (a defect of the shortcut: gnp\_und\_sparse gives 0, 0.117, 0.134 where 0 has multiplicity six); the definition's dense eigendecomposition finds every copy. NetworKit's adjacency matrix keeps one entry per node pair and SciPy's Laplacian ignores the diagonal of A; on a disconnected network ARPACK returns one copy of the repeated eigenvalue 0. Edges of weight 0 disconnect the weighted Laplacian of a connected network in the same way (a 106-node cycle with 24 edges of weight 0 has 0 as an eigenvalue 24 times), and there NetworKit sometimes returns the repeat and sometimes drops it from call to call (O10). NetworKit 11.3 was run. Of 153 comparisons with the reference value 137 agree and 16 differ, on cut\_node\_multi, gnp\_und\_sparse, multi\_loops\_und and twomode\_split. **Reason incomplete:** the convention is not named, and the reason is still in the words of the comparison set-up.

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f460">F460</a></td><td>scikit-network</td><td>limitation</td><td>Spectral without regularization can miss copies of the leading eigenvalue on a disconnected network</td></tr></tbody></table></div>

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring), [staudt2016networkit](../../references.html#staudt2016networkit), [tool_sknetwork](../../references.html#tool_sknetwork)
{% endraw %}
