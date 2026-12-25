---
title: "Structural equivalence"
layout: default
parent: "Roles and positions"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Structural equivalence {#concept-top}

Family: [Roles and positions](index.html). Subfamily: Equivalence and clustering. Concept id: `structural_equivalence`. 3 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\), \(n=|V|\); every edge has a source and a target</td></tr><tr><td>\(x_{ik}\)</td><td>tie value from \(i\) to \(k\)</td></tr><tr><td>\(K_{ij}=V\setminus\{i,j\}\)</td><td>the other nodes: the entries for \(i\) and \(j\) themselves are left out</td></tr></tbody></table></div>

## Definition {#concept-definition}

Pairwise structural equivalence of all nodes: Euclidean distance, correlation or Hamming distance between their tie profiles.

*Definition partly written:* cat\_correlation\_diagonal\_distance\_equivalence\_etc\_euclidean\_hamming\_jaccard\_manhattan\_matches\_measures\_options\_profile\_row\_similarities\_structural and equivalence\_extra (UCINET: profile similarities and distances such as Jaccard, matches, Manhattan, overlaps, cross-products and coverage) are documented only and never run; their formulas are not recorded in the sources.

<div class="formula-block"><p class="formula-name"><strong>Structural equivalence (Lorrain and White 1971)</strong> <span class="applies">applies to: any</span></p><div class="formula">\[i\sim j\iff x_{ik}=x_{jk}\ \text{and}\ x_{ki}=x_{kj}\ \ \forall k\in K_{ij}\]</div><p class="formula-where">Two nodes are structurally equivalent when they have identical ties to every other node (and, for directed ties, identical incoming ties).</p></div>

<div class="formula-block"><p class="formula-name"><strong>Euclidean distance between profiles</strong> <span class="applies">applies to: any</span></p><div class="formula">\[d_{ij}=\sqrt{\sum_{k\in K_{ij}}\bigl[(x_{ik}-x_{jk})^2+(x_{ki}-x_{kj})^2\bigr]}\]</div><p class="formula-where">0 exactly for structurally equivalent nodes; row and column profiles are both used for directed data.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Correlation of profiles (Burt 1976)</strong> <span class="applies">applies to: any</span></p><div class="formula">\[r_{ij}=\mathrm{corr}\bigl((x_{ik},x_{ki})_{k\in K_{ij}},(x_{jk},x_{kj})_{k\in K_{ij}}\bigr)\]</div><p class="formula-where">Pearson correlation between the stacked row and column profiles; 0/0 when a profile is constant.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Hamming distance</strong> <span class="applies">applies to: any</span></p><div class="formula">\[h_{ij}=\sum_{k\in K_{ij}}\bigl[\mathbb 1(x_{ik}\ne x_{jk})+\mathbb 1(x_{ki}\ne x_{kj})\bigr]\]</div><p class="formula-where">Number of disagreeing entries.</p></div>

## Worked example {#concept-example}

A network with the edges a with c, b with c, c with d.

a, b and d have the same neighbor, c, and are equivalent: the distance between their profiles is 0. If a and b were also tied to each other, their rows would differ in the places of a and b themselves, and tools differ on whether these places count.

The numbers are worked out from the definition, not taken from a tool.

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#structural_equivalence">Structural equivalence</a></td><td><code>structural_equivalence</code></td><td>3</td><td>The pairwise dissimilarity or similarity of all node pairs (Euclidean, correlation or Hamming) over the profiles with the two nodes' own entries excluded.</td></tr><tr><td><a href="#equivalence_extra">Equivalence measures: matches, positive matches, overlaps, cross-products, coverage</a></td><td><code>equivalence_extra</code></td><td>1</td><td>UCINET's matches, positive matches, overlaps, cross-products and coverage measures between profiles; documented only.</td></tr><tr><td><a href="#cat_correlation_diagonal_distance_equivalence_etc_euclidean_hamming_jaccard_manhattan_matches_measures_options_profile_row_similarities_structural">Structural equivalence: profile (correlation, Euclidean, etc ), similarities and distance measures (Jaccard, matches, Hamming, Manhattan), diagonal options (Row</a></td><td><code>cat_correlation_diagonal_distance_equivalence_etc_euclidean_hamming_jaccard_manhattan_matches_measures_options_profile_row_similarities_structural</code></td><td>1</td><td>UCINET's structural equivalence menu: profile correlation and Euclidean distance, similarity and distance measures (Jaccard, matches, Hamming, Manhattan) and diagonal options; documented only.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/sna.html">sna</a></th><th><a href="../../tools/ucinet.html">UCINET</a></th><th><a href="../../tools/blockmodeling.html">blockmodeling</a></th></tr></thead><tbody><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">No pair: no distance.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has fewer nodes than a normalizing constant or a term of the formula needs (for example n &lt; 3 when dividing by (n-1)(n-2)), so a division by zero or an empty sum arises."><strong>Too few nodes for the formula</strong></td><td class="def">With two nodes \(K_{ij}=\emptyset\): the Euclidean and Hamming distances are 0 and the correlation is 0/0.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has exactly two nodes."><strong>Two nodes</strong></td><td class="def">\(K_{ij}\) is empty: distance 0, correlation 0/0.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="At least one node has no edge to any other node (degree 0), in a graph that has other edges."><strong>Isolated nodes</strong></td><td class="def">Two isolates have identical (all-zero) profiles: distance 0, correlation 0/0.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">The diagonal entries \(x_{ii},x_{jj},x_{ij},x_{ji}\) are outside \(K_{ij}\) in the definition above; loops therefore do not enter.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">Row and column profiles are both used, so the distance of asymmetric data differs from that of a symmetric reading; symmetric data double the same terms.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><a class="st st-w st-conv" href="../../findings.html#f084" title="On a symmetric matrix (every undirected fixture and complete5_dir) blockmodeling::sedist agrees with the reference.">differs</a></td></tr><tr><td title="How edge weights enter: as lengths (costs) in path measures, as strengths (capacities, tie intensities) in degree, flow and spectral measures, or ignored."><strong>Edge weights</strong></td><td class="def">Valued data enter through the squared differences or the correlation.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Every pair of distinct nodes is joined by an edge. All nodes are structurally equivalent."><strong>Complete graph</strong></td><td class="def">All profiles are equal off the diagonal: distance 0.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Single node</summary><ul><li>No tool entries.</li></ul></details><details><summary>Too few nodes for the formula</summary><ul><li>No tool entries.</li></ul></details><details><summary>Two nodes</summary><ul><li>No tool entries.</li></ul></details><details><summary>Isolated nodes</summary><ul><li>No tool entries.</li></ul></details><details><summary>Self-loops</summary><ul><li>No tool entries.</li></ul></details><details><summary>Undirected versus directed input</summary><ul><li><strong>blockmodeling</strong>: differs. On a symmetric matrix (every undirected fixture and complete5_dir) blockmodeling::sedist agrees with the reference. <em>(conventions.json structural_equivalence / structural_equivalence_euclidean)</em></li></ul></details><details><summary>Edge weights</summary><ul><li>No tool entries.</li></ul></details><details><summary>Complete graph</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [lorrain1971structural](../../references.html#lorrain1971structural) Lorrain, F.; White, H.C. (1971) Structural Equivalence of Individuals in Social Networks. *Journal of Mathematical Sociology*, 1(1), 49–80. doi:10.1080/0022250X.1971.9989788
- [burt1976positions](../../references.html#burt1976positions) Burt, R.S. (1976) Positions in Networks. *Social Forces*, 55(1), 93–122. doi:10.2307/2577097
- [breiger1975algorithm](../../references.html#breiger1975algorithm) Breiger, R.L.; Boorman, S.A.; Arabie, P. (1975) An Algorithm for Clustering Relational Data with Applications to Social Network Analysis and Comparison with Multidimensional Scaling. *Journal of Mathematical Psychology*, 12(3), 328–383. doi:10.1016/0022-2496(75)90028-0

## Structural equivalence {#structural_equivalence}

Measure id: `structural_equivalence`. Original family: Roles and positions.

**Definition.** Pairwise structural equivalence of all nodes: Euclidean distance, correlation or Hamming distance between their tie profiles.

<p><strong>What is computed.</strong> The pairwise dissimilarity or similarity of all node pairs (Euclidean, correlation or Hamming) over the profiles with the two nodes' own entries excluded.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/sna.html">sna</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td><code>sedist</code></td><td></td></tr><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared: UCINET is commercial software for Windows and was never run here. <a href="#why-structural_equivalence-ucinet">details</a></td><td><code>SE</code></td><td>published documentation</td></tr><tr><td><a href="../../tools/blockmodeling.html">blockmodeling</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (direction): On a network that is not symmetric blockmodeling also compares the entries of the two nodes themselves; the reference value, like sna, leaves them out. <a href="#why-structural_equivalence-blockmodeling">details</a></td><td><code>sedist</code></td><td></td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-structural_equivalence-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: UCINET is commercial, closed-source software for Windows. Listed in: published help pages and program documentation.
- <a id="why-structural_equivalence-blockmodeling"></a>**[blockmodeling](../../tools/blockmodeling.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> On a network that is not symmetric blockmodeling also compares the entries of the two nodes themselves; the reference value, like sna, leaves them out. On symmetric networks the two agree. blockmodeling 1.1.8 was run. Of 48 comparisons with the reference value 30 agree and 18 differ, on cycle7\_dir, gnp\_dir\_dense, gnp\_dir\_sparse, multi\_loops\_dir, pair, real\_small\_bea\_use71 and 8 more. Findings: [F084](../../findings.html#f084).

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>structural_equivalence_correlation</code></td><td>sna</td><td>any</td><td>no-value-on-some-inputs</td><td></td><td></td><td>abs 1e-12, rel 1e-12</td><td><code>sna::sedist(m, method = 'correlation')</code></td><td>sna::sedist() fails on a network with one node.</td></tr><tr><td><code>structural_equivalence_euclidean</code></td><td>sna</td><td>any</td><td>no-value-on-some-inputs</td><td></td><td></td><td>abs 1e-12, rel 1e-12</td><td><code>sna::sedist(m, method = 'euclidean')</code></td><td>sna::sedist() fails on a network with one node.</td></tr><tr><td><code>structural_equivalence_euclidean</code></td><td>blockmodeling</td><td>any</td><td>differs</td><td>directed</td><td>direction</td><td>abs 1e-12, rel 1e-12</td><td><code>blockmodeling::sedist(m, method = 'euclidean')</code></td><td>On a symmetric matrix (every undirected fixture and complete5_dir) blockmodeling::sedist agrees with the reference. On an asymmetric one it compares full row and column profiles including the entries for the two nodes themselves (k = i, j), where the reference, like sna::sedist, leaves them out; node 0 against node 1 on cycle7_dir is 2 against sqrt(2), and on pair 0 against sqrt(2). The oracle script does not call blockmodeling on a network of one node: sedist compares pairs of nodes, and there is no pair.</td></tr><tr><td><code>structural_equivalence_euclidean_weighted</code></td><td>sna</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 1e-12, rel 1e-12</td><td><code>sna::sedist(valued m, method = 'euclidean')</code></td><td></td></tr><tr><td><code>structural_equivalence_euclidean_weighted</code></td><td>blockmodeling</td><td>any</td><td>differs</td><td>directed</td><td>direction</td><td>abs 1e-12, rel 1e-12</td><td><code>blockmodeling::sedist(W, method = 'euclidean')</code></td><td>On a symmetric matrix (every undirected fixture and complete5_dir) blockmodeling::sedist agrees with the reference. On an asymmetric one it compares full row and column profiles including the entries for the two nodes themselves (k = i, j), where the reference, like sna::sedist, leaves them out; node 0 against node 1 on cycle7_dir is 2 against sqrt(2), and on pair 0 against sqrt(2).</td></tr><tr><td><code>structural_equivalence_hamming</code></td><td>sna</td><td>any</td><td>no-value-on-some-inputs</td><td></td><td></td><td>abs 0, rel 0</td><td><code>sna::sedist(m, method = 'hamming')</code></td><td>sna::sedist() fails on a network with one node.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/positions.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/positions.yaml); [harness/golden/blockmodeling/](https://github.com/knapply/net-oracles/tree/main/harness/golden/blockmodeling/); [harness/golden/sna/](https://github.com/knapply/net-oracles/tree/main/harness/golden/sna/)

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f084">F084</a></td><td>blockmodeling</td><td>convention</td><td>Profiles keep the entries for the two nodes themselves on asymmetric matrices</td></tr></tbody></table></div>

**References:** [breiger1975algorithm](../../references.html#breiger1975algorithm), [burt1976positions](../../references.html#burt1976positions), [lorrain1971structural](../../references.html#lorrain1971structural)

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet), [butts2008sna](../../references.html#butts2008sna), [ziberna2007generalized](../../references.html#ziberna2007generalized)

## Equivalence measures: matches, positive matches, overlaps, cross-products, coverage {#equivalence_extra}

Measure id: `equivalence_extra`. Original family: Roles and positions.

<p><strong>Definition.</strong> UCINET's matches, positive matches, overlaps, cross-products and coverage measures between profiles; documented only.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared: UCINET is commercial software for Windows and was never run here. <a href="#why-equivalence_extra-ucinet">details</a></td><td></td><td>published documentation</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-equivalence_extra-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: UCINET is commercial, closed-source software for Windows. Listed in: published help pages and program documentation.

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet)

## Structural equivalence: profile (correlation, Euclidean, etc ), similarities and distance measures (Jaccard, matches, Hamming, Manhattan), diagonal options (Row {#cat_correlation_diagonal_distance_equivalence_etc_euclidean_hamming_jaccard_manhattan_matches_measures_options_profile_row_similarities_structural}

Measure id: `cat_correlation_diagonal_distance_equivalence_etc_euclidean_hamming_jaccard_manhattan_matches_measures_options_profile_row_similarities_structural`. Original family: Paths and distances.

<p><strong>Definition.</strong> UCINET's structural equivalence menu: profile correlation and Euclidean distance, similarity and distance measures (Jaccard, matches, Hamming, Manhattan) and diagonal options; documented only.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared: UCINET is commercial software for Windows and was never run here. <a href="#why-cat_correlation_diagonal_distance_equivalence_etc_euclidean_hamming_jaccard_manhattan_matches_measures_options_profile_row_similarities_structural-ucinet">details</a></td><td><code>Structural equivalence: profile (correlation, Euclidean, etc.), similarities and distance measures (Jaccard, matches, Hamming, Manhattan), diagonal options (Row</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_correlation_diagonal_distance_equivalence_etc_euclidean_hamming_jaccard_manhattan_matches_measures_options_profile_row_similarities_structural-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: UCINET is commercial, closed-source software for Windows. Listed in: published help pages and program documentation.

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet)
{% endraw %}
