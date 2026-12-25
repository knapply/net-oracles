---
title: "Sparse-matrix orderings and bandwidth"
layout: default
parent: "Matrices and spectra"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Sparse-matrix orderings and bandwidth {#concept-top}

Family: [Matrices and spectra](index.html). Subfamily: Graph matrices. Concept id: `matrix_bandwidth`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(n=|V|\)</td><td>number of nodes</td></tr><tr><td>\(m=|E|\)</td><td>number of edges</td></tr><tr><td>\(\pi\)</td><td>ordering of the nodes, a bijection \(V\to\{1,\dots,n\}\)</td></tr><tr><td>\(\beta_\pi\)</td><td>bandwidth of \(A\) under \(\pi\)</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Definition partly written:* The wavefront measure and the particular orderings of each tool are known by name only; only the bandwidth is defined.

<div class="formula-block"><p class="formula-name"><strong>Bandwidth (Cuthill and McKee 1969)</strong> <span class="applies">applies to: undirected</span></p><div class="formula">\[\beta_\pi(G)=\max_{uv\in E}\,|\pi(u)-\pi(v)|\]</div><p class="formula-where">Largest distance from the diagonal of a non-zero entry of \(A\) when rows and columns are ordered by \(\pi\); orderings such as reverse Cuthill-McKee try to make it small. Minimizing it over all \(\pi\) is hard, so tools return a heuristic ordering.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#matrix_bandwidth">Sparse-matrix orderings and bandwidth/wavefront</a></td><td><code>matrix_bandwidth</code></td><td>1</td><td>Collective entry for sparse-matrix orderings and their bandwidth and wavefront; the bandwidth is written above.</td></tr></tbody></table></div>

## References {#concept-references}

- [cuthill1969reducing](../../references.html#cuthill1969reducing) Cuthill, E.; McKee, J. (1969) Reducing the bandwidth of sparse symmetric matrices. *Proceedings of the 1969 24th National Conference of the ACM*, 157–172. doi:10.1145/800195.805928

## Sparse-matrix orderings and bandwidth/wavefront {#matrix_bandwidth}

Measure id: `matrix_bandwidth`. Original family: Matrices and spectra.

<p><strong>Definition.</strong> Collective entry for sparse-matrix orderings and their bandwidth and wavefront; the bandwidth is written above.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/boost.html">Boost Graph Library</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-matrix_bandwidth-boost">details</a></td><td><code>aver_wavefront; bandwidth; cuthill_mckee_ordering; ith_bandwidth; ith_wavefront; king_ordering; max_wavefront; minimum_degree_ordering; rms_wavefront; sloan_ordering</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-matrix_bandwidth-boost"></a>**[Boost Graph Library](../../tools/boost.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. Boost Graph Library 1.92 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: Boost Graph Library 1.90 documentation: table of contents (algorithms and random-graph tools) plus algorithm headers it omits.

**Tools cited:** [siek2002boost](../../references.html#siek2002boost)
{% endraw %}
