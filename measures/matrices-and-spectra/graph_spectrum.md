---
title: "Graph spectrum"
layout: default
parent: "Matrices and spectra"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Graph spectrum {#concept-top}

Family: [Matrices and spectra](index.html). Subfamily: Spectra. Concept id: `graph_spectrum`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(n=|V|\)</td><td>number of nodes</td></tr><tr><td>\(m=|E|\)</td><td>number of edges</td></tr><tr><td>\(M\)</td><td>a graph matrix (adjacency, Laplacian, normalized Laplacian)</td></tr><tr><td>\(\lambda_1\ge\cdots\ge\lambda_n\)</td><td>eigenvalues of \(M\) with multiplicity</td></tr></tbody></table></div>

## Definition {#concept-definition}



<div class="formula-block"><p class="formula-name"><strong>Spectrum of a graph (Biggs 1993; Chung 1997)</strong> <span class="applies">applies to: undirected</span></p><div class="formula">\[\operatorname{spec}(G)=\{\lambda:\ \det(M-\lambda I)=0\}\ \text{with multiplicities},\quad \sum_i\lambda_i=\operatorname{tr}M\]</div><p class="formula-where">The multiset of eigenvalues of the chosen matrix; real for a symmetric \(M\). Which matrix is meant (adjacency spectrum, Laplacian spectrum, normalized-Laplacian spectrum) changes the result completely.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#graph_spectrum">Graph spectrum (eigenvalues of a graph matrix)</a></td><td><code>graph_spectrum</code></td><td>2</td><td>Eigenvalues of the adjacency, Laplacian or normalized Laplacian matrix, sorted ascending or descending; which one is returned is a property of the tool and its options.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/igraph.html">igraph (R)</a></th><th><a href="../../tools/pyigraph.html">igraph (Python)</a></th></tr></thead><tbody><tr><td title="The graph has no nodes (n = 0)."><strong>Empty graph</strong></td><td class="def">\(n=0\): the empty multiset.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">Adjacency and Laplacian spectra are all 0; the normalized Laplacian spectrum is all 0 by Chung's convention.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">A non-symmetric matrix can have complex eigenvalues; the real spectral theory holds for undirected input.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Multiplicities matter: the spectrum is a multiset, and repeated eigenvalues are expected (for example, a complete graph has one large eigenvalue and \(n-1\) equal ones).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Empty graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Edgeless graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Undirected versus directed input</summary><ul><li>No tool entries.</li></ul></details><details><summary>Ties and equal values</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [biggs1993algebraic](../../references.html#biggs1993algebraic) Biggs, N. (1993) Algebraic Graph Theory. doi:10.1017/CBO9780511608704
- [chung1997spectral](../../references.html#chung1997spectral) Chung, F.R.K. (1997) Spectral Graph Theory. doi:10.1090/cbms/092

## Graph spectrum (eigenvalues of a graph matrix) {#graph_spectrum}

**Not established for every form.** `gsp_signless_laplacian`: no tool returns this value: the tools give parts of it, and a script written here computes the rest.

**One source on some networks:** `gsp_modularity` on 3 of 23.

Measure id: `graph_spectrum`. Original family: Matrices and spectra.

<p><strong>Definition.</strong> Eigenvalues of the adjacency, Laplacian or normalized Laplacian matrix, sorted ascending or descending; which one is returned is a property of the tool and its options.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td><code>adjacency_spectrum; bethe_hessian_spectrum; laplacian_spectrum; magnetic_spectrum; modularity_spectrum; normalized_laplacian_spectrum</code></td><td></td></tr><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-graph_spectrum-igraph">details</a></td><td><code>embed_adjacency_matrix; embed_laplacian_matrix; spectrum</code></td><td>API listing</td></tr><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-graph_spectrum-pyigraph">details</a></td><td><code>eigen_adjacency</code></td><td>API listing</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 6 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>gsp_adjacency</code>, <code>gsp_laplacian</code>, <code>gsp_laplacian_weighted</code>, <code>gsp_modularity</code>, <code>gsp_normalized_laplacian</code>, <code>gsp_signless_laplacian</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-graph_spectrum-igraph"></a>**[igraph (R)](../../tools/igraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (R) 2.3.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package igraph: exported functions and help titles.
- <a id="why-graph_spectrum-pyigraph"></a>**[igraph (Python)](../../tools/pyigraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (Python) 1.0.0 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: python-igraph Graph methods and module functions.

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f237">F237</a></td><td>NetworKit</td><td>limitation</td><td>adjacencyEigenvectors can miss the second copy of a repeated eigenvalue, or an eigenvalue 0, as SciPy's eigsh does</td></tr></tbody></table></div>

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph), [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
