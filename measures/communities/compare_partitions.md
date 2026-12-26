---
title: "Compare partitions"
layout: default
parent: "Communities"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Compare partitions {#concept-top}

Family: [Communities](index.html). Subfamily: Partition comparison and operations. Concept id: `compare_partitions`. 6 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(X,Y\)</td><td>two partitions of the same \(n\) elements, with classes \(x_i\) and \(y_j\)</td></tr><tr><td>\(n_{ij}=|x_i\cap y_j|\)</td><td>contingency table</td></tr><tr><td>\(a_i=\sum_jn_{ij},\ b_j=\sum_in_{ij}\)</td><td>class sizes</td></tr><tr><td>\(H(X)=-\sum_i\frac{a_i}{n}\ln\frac{a_i}{n}\)</td><td>entropy of a partition</td></tr><tr><td>\(I(X;Y)=\sum_{ij}\frac{n_{ij}}{n}\ln\frac{n\,n_{ij}}{a_ib_j}\)</td><td>mutual information</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Definition partly written:* cat\_community\_same (NetworKit), cat\_distance\_partition (BCT) and cat\_information\_mutual\_reduced (graph-tool's reduced mutual information) are documented only and were never run; their definitions are not recorded in the sources.

<div class="formula-block"><p class="formula-name"><strong>Rand index (Rand 1971)</strong> <span class="applies">applies to: pair</span></p><div class="formula">\[R=\frac{\binom n2+2\sum_{ij}\binom{n_{ij}}2-\sum_i\binom{a_i}2-\sum_j\binom{b_j}2}{\binom n2}\]</div><p class="formula-where">Fraction of element pairs on which the two partitions agree (same class in both or different classes in both); defined for \(n\ge2\).</p></div>

<div class="formula-block"><p class="formula-name"><strong>Adjusted Rand index (Hubert and Arabie 1985)</strong> <span class="applies">applies to: pair</span></p><div class="formula">\[\mathrm{ARI}=\frac{\sum_{ij}\binom{n_{ij}}2-\bigl[\sum_i\binom{a_i}2\sum_j\binom{b_j}2\bigr]/\binom n2}{\tfrac12\bigl[\sum_i\binom{a_i}2+\sum_j\binom{b_j}2\bigr]-\bigl[\sum_i\binom{a_i}2\sum_j\binom{b_j}2\bigr]/\binom n2}\]</div><p class="formula-where">Rand index corrected for chance: 1 for identical partitions, about 0 for independent ones, possibly negative. The denominator is 0 when both partitions are all-singletons or one-class (and for \(n&lt;2\)): 0/0.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Normalized mutual information (Danon et al. 2005)</strong> <span class="applies">applies to: pair</span></p><div class="formula">\[\mathrm{NMI}=\frac{2I(X;Y)}{H(X)+H(Y)}\]</div><p class="formula-where">1 for identical partitions; 0/0 when both partitions are trivial (\(H=0\)).</p></div>

<div class="formula-block"><p class="formula-name"><strong>Variation of information (Meila 2007)</strong> <span class="applies">applies to: pair</span></p><div class="formula">\[\mathrm{VI}=H(X)+H(Y)-2I(X;Y)\]</div><p class="formula-where">A metric on partitions, 0 for identical ones.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Adjusted mutual information (Vinh, Epps and Bailey 2010)</strong> <span class="applies">applies to: pair</span></p><div class="formula">\[\mathrm{AMI}=\frac{I-\mathbb E[I]}{\tfrac12(H(X)+H(Y))-\mathbb E[I]}\]</div><p class="formula-where">Mutual information corrected for chance by its expectation under random partitions with the same class sizes.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#compare_partitions">Compare partitions</a></td><td><code>compare_partitions</code></td><td>3</td><td>A similarity or distance between two partitions of the same nodes (the adjusted Rand index among the methods; Rand, normalized mutual information and variation of information are others).</td></tr><tr><td><a href="#cat_information_mutual">Mutual information</a></td><td><code>cat_information_mutual</code></td><td>1</td><td>Documented for graph-tool as the mutual information \(I(X;Y)\) of two partitions.</td></tr><tr><td><a href="#cat_distance_partition">Partition distance</a></td><td><code>cat_distance_partition</code></td><td>1</td><td>Documented for BCT as a partition distance; not recorded in detail.</td></tr><tr><td><a href="#cat_information_mutual_reduced">Reduced mutual information</a></td><td><code>cat_information_mutual_reduced</code></td><td>1</td><td>Documented for graph-tool as reduced mutual information; not recorded in detail.</td></tr><tr><td><a href="#cat_community_same">Same Community Index</a></td><td><code>cat_community_same</code></td><td>1</td><td>Documented for NetworKit as the same-community index; not recorded in detail.</td></tr><tr><td><a href="#cat_information_variation">Variation information</a></td><td><code>cat_information_variation</code></td><td>1</td><td>Documented for graph-tool as the variation of information.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/igraph.html">igraph (R)</a></th><th><a href="../../tools/pyigraph.html">igraph (Python)</a></th><th><a href="../../tools/graphtool.html">graph-tool</a></th><th><a href="../../tools/networkit.html">NetworKit</a></th><th><a href="../../tools/bct.html">BCT (Octave)</a></th><th><a href="../../tools/cdlib.html">cdlib</a></th></tr></thead><tbody><tr><td title="The graph has no nodes (n = 0)."><strong>Empty graph</strong></td><td class="def">No elements: the indices are not defined.</td><td><a class="st st-w st-nov" href="#why-compare_partitions-igraph" title="igraph raises an error for fewer than two nodes; the reference reports NaN.">no value</a></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">\(n=1\): \(\binom n2=0\), ARI is 0/0 (a library may report 1 for identical partitions).</td><td><a class="st st-w st-nov" href="#why-compare_partitions-igraph" title="igraph raises an error for fewer than two nodes; the reference reports NaN.">no value</a></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has exactly two nodes."><strong>Two nodes</strong></td><td class="def">With two elements the two all-singleton or the two one-class partitions are identical but the ARI formula is 0/0.</td><td><a class="st st-w st-conv" href="../../findings.html#f036" title="on two nodes both fixed partitions are all singletons, so the two are identical and Hubert and Arabie&#x27;s formula is 0/0; the reference reports 1, the value for every other pair of identical partitions (as scikit-learn&#x27;s adjusted_rand_score() does), and igraph NaN igraph raises an error for fewer than two nodes;">differs</a></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="A group, source set, target set or sample that is empty, a single node, or the whole node set."><strong>Degenerate group or subset input</strong></td><td class="def">Trivial partitions (singletons or one class) make the ARI denominator 0 when both are trivial; NMI is 0/0 when both have zero entropy.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Not applicable.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="A free parameter (attenuation, damping, decay, exponent, walk length) outside the range for which the series or fixed point is defined or convergent."><strong>Parameter outside its valid range</strong></td><td class="def">The partitions must cover the same elements.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Empty graph</summary><ul><li><strong>igraph (R)</strong>: no value. igraph raises an error for fewer than two nodes; the reference reports NaN. <em>(conventions.json compare_partitions / compare_adjusted_rand)</em></li></ul></details><details><summary>Single node</summary><ul><li><strong>igraph (R)</strong>: no value. igraph raises an error for fewer than two nodes; the reference reports NaN. <em>(conventions.json compare_partitions / compare_adjusted_rand)</em></li></ul></details><details><summary>Two nodes</summary><ul><li><strong>igraph (R)</strong>: differs. on two nodes both fixed partitions are all singletons, so the two are identical and Hubert and Arabie's formula is 0/0; the reference reports 1, the value for every other pair of identical partitions (as scikit-learn's adjusted_rand_score() does), and igraph NaN igraph raises an error for fewer than two nodes; <em>(conventions.json compare_partitions / compare_adjusted_rand)</em></li></ul></details><details><summary>Degenerate group or subset input</summary><ul><li>No tool entries.</li></ul></details><details><summary>Ties and equal values</summary><ul><li>No tool entries.</li></ul></details><details><summary>Parameter outside its valid range</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [rand1971objective](../../references.html#rand1971objective) Rand, W.M. (1971) Objective Criteria for the Evaluation of Clustering Methods. *Journal of the American Statistical Association*, 66(336), 846–850. doi:10.1080/01621459.1971.10482356
- [hubert1985comparing](../../references.html#hubert1985comparing) Hubert, L.; Arabie, P. (1985) Comparing Partitions. *Journal of Classification*, 2(1), 193–218. doi:10.1007/BF01908075
- [danon2005comparing](../../references.html#danon2005comparing) Danon, L.; Díaz-Guilera, A.; Duch, J.; Arenas, A. (2005) Comparing Community Structure Identification. *Journal of Statistical Mechanics: Theory and Experiment*, 2005(09), P09008. doi:10.1088/1742-5468/2005/09/P09008
- [meila2007comparing](../../references.html#meila2007comparing) Meilă, M. (2007) Comparing Clusterings—An Information Based Distance. *Journal of Multivariate Analysis*, 98(5), 873–895. doi:10.1016/j.jmva.2006.11.013
- [vinh2010information](../../references.html#vinh2010information) Vinh, N.X.; Epps, J.; Bailey, J. (2010) Information Theoretic Measures for Clusterings Comparison: Variants, Properties, Normalization and Correction for Chance. *Journal of Machine Learning Research*, 11, 2837–2854. https://www.jmlr.org/papers/v11/vinh10a.html

## Compare partitions {#compare_partitions}

**One source on some networks:** `compare_adjusted_rand` on 1 of 41, `compare_ami` on 2 of 41.

Measure id: `compare_partitions`. Original family: Communities.

<p><strong>Definition.</strong> A similarity or distance between two partitions of the same nodes (the adjusted Rand index among the methods; Rand, normalized mutual information and variation of information are others).</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (undefined values): On two nodes, each in a group of its own, the adjusted Rand index is 0 / 0: igraph returns NaN, the reference value 1, as for every other pair of identical partitions. <a href="#why-compare_partitions-igraph">details</a></td><td><code>compare; split_join_distance</code></td><td></td></tr><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-compare_partitions-pyigraph">details</a></td><td><code>compare_communities; split_join_distance</code></td><td>API listing</td></tr><tr><td><a href="../../tools/networkit.html">NetworKit</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-compare_partitions-networkit">details</a></td><td><code>AdjustedRandIndex; AdjustedRandMeasure; GraphStructuralRandMeasure; JaccardMeasure; NMIDistance; NodeStructuralRandMeasure; OverlappingNMIDistance; compareCommunities</code></td><td>API listing</td></tr><tr><td><a href="../../tools/cdlib.html">cdlib</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (undefined values): For partitions of a single node the adjusted Rand index is 0 / 0: cdlib returns 1, the reference value and igraph NaN. <a href="#why-compare_partitions-cdlib">details</a> Before comparing, our script takes a step (<code>compare_vi</code>): multiplied by ln 2. cdlib itself returns the value with logarithms to base 2, where the reference value uses natural ones.</td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 10 (entries of the manifest, by tool)</summary>
<ul>
<li>cdlib: <code>compare_adjusted_rand</code>, <code>compare_ami</code>, <code>compare_nmi</code>, <code>compare_rand</code>, <code>compare_vi</code></li>
<li>igraph (R): <code>compare_adjusted_rand</code>, <code>compare_nmi</code>, <code>compare_rand</code>, <code>compare_split_join</code>, <code>compare_vi</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-compare_partitions-igraph"></a>**[igraph (R)](../../tools/igraph.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> On two nodes, each in a group of its own, the adjusted Rand index is 0 / 0: igraph returns NaN, the reference value 1, as for every other pair of identical partitions. Partitions of no nodes are undefined for the reference value, while igraph returns a value, and for fewer than two nodes igraph's Rand index stops with an error. igraph (R) 2.3.4 was run. Of 183 comparisons with the reference value 182 agree and 1 differs, on pair. Findings: [F036](../../findings.html#f036).
- <a id="why-compare_partitions-pyigraph"></a>**[igraph (Python)](../../tools/pyigraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (Python) 1.0.0 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: python-igraph Graph methods and module functions.
- <a id="why-compare_partitions-networkit"></a>**[NetworKit](../../tools/networkit.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworKit 11.3 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: NetworKit public classes and functions.
- <a id="why-compare_partitions-cdlib"></a>**[cdlib](../../tools/cdlib.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> For partitions of a single node the adjusted Rand index is 0 / 0: cdlib returns 1, the reference value and igraph NaN. cdlib 0.4.1 was run. Of 185 comparisons with the reference value 184 agree and 1 differs, on single\_node. Findings: [F037](../../findings.html#f037).

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>compare_adjusted_rand</code></td><td>igraph (R)</td><td>any</td><td>no-value-on-some-inputs</td><td>(no value) one_node, (no value) null_graph</td><td>defaults</td><td>abs 1e-14, rel 1e-12</td><td><code>compare(a, b, method = 'adjusted.rand')</code></td><td>igraph raises an error for fewer than two nodes, where the measure is 0 / 0.</td></tr><tr><td><code>compare_adjusted_rand</code></td><td>cdlib</td><td>any</td><td>differs</td><td>one_node, two_nodes, three_nodes</td><td>defaults</td><td>abs 1e-14, rel 1e-12</td><td><code>cdlib.evaluation.adjusted_rand_index(blocks, stripes)</code></td><td>For partitions of one element cdlib (through scikit-learn) returns 1.0; the adjusted Rand index is 0/0 there, and the reference, like igraph, reports it undefined.</td></tr><tr><td><code>compare_ami</code></td><td>cdlib</td><td>any</td><td>differs</td><td>one_node, two_nodes, three_nodes</td><td></td><td>abs 1e-12, rel 1e-09</td><td><code>cdlib.evaluation.adjusted_mutual_information(blocks, stripes)</code></td><td>On one, two and three nodes (and on no larger number) both fixed partitions are all single nodes, where the adjusted value is 0 / 0. cdlib (through scikit-learn) returns 1, its value for identical partitions; no second tool gives one, and compare_adjusted_rand has no value there either.</td></tr><tr><td><code>compare_nmi</code></td><td>igraph (R)</td><td>any</td><td>no-value-on-some-inputs</td><td>(no value) null_graph</td><td>defaults</td><td>abs 1e-14, rel 1e-12</td><td><code>compare(a, b, method = 'nmi')</code></td><td>Two partitions of no nodes: the reference reports undefined, igraph a value.</td></tr><tr><td><code>compare_nmi</code></td><td>cdlib</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 1e-14, rel 1e-12</td><td><code>cdlib.evaluation.normalized_mutual_information(blocks, stripes)</code></td><td></td></tr><tr><td><code>compare_rand</code></td><td>igraph (R)</td><td>any</td><td>no-value-on-some-inputs</td><td></td><td>defaults</td><td>abs 1e-14, rel 1e-12</td><td><code>compare(a, b, method = 'rand')</code></td><td>igraph raises an error for fewer than two nodes; the reference reports NaN.</td></tr><tr><td><code>compare_rand</code></td><td>cdlib</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 1e-14, rel 1e-12</td><td><code>cdlib.evaluation.rand_index(blocks, stripes)</code></td><td></td></tr><tr><td><code>compare_split_join</code></td><td>igraph (R)</td><td>any</td><td>no-value-on-some-inputs</td><td>(no value) null_graph</td><td>defaults</td><td>abs 0, rel 0</td><td><code>sum(split_join_distance(a, b))</code></td><td>Two partitions of no nodes: the reference reports undefined, igraph a value.</td></tr><tr><td><code>compare_vi</code></td><td>igraph (R)</td><td>any</td><td>no-value-on-some-inputs</td><td>(no value) null_graph</td><td>defaults</td><td>abs 1e-14, rel 1e-12</td><td><code>compare(a, b, method = 'vi')</code></td><td>Two partitions of no nodes: the reference reports undefined, igraph a value.</td></tr><tr><td><code>compare_vi</code></td><td>cdlib</td><td>any</td><td>agrees, after a step: multiplied by ln 2</td><td></td><td></td><td>abs 1e-14, rel 1e-12</td><td><code>cdlib.evaluation.variation_of_information(blocks, stripes) times ln 2 (cdlib takes logarithms to base 2, this entry natural ones)</code></td><td></td></tr></tbody></table></div>

**Harness files:** [harness/manifest/communities.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/communities.yaml); [harness/golden/cdlib/](https://github.com/knapply/net-oracles/tree/main/harness/golden/cdlib/); [harness/golden/igraph/](https://github.com/knapply/net-oracles/tree/main/harness/golden/igraph/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>compare_adjusted_rand</code></td><td>igraph (R)</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_communities.R">r_communities.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/igraph/karate/compare_adjusted_rand.csv">karate</a></td></tr><tr><td><code>compare_adjusted_rand</code></td><td>cdlib</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/cdlib_oracle.py">cdlib_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/cdlib/karate/compare_adjusted_rand.csv">karate</a></td></tr><tr><td><code>compare_ami</code></td><td>cdlib</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/cdlib_oracle.py">cdlib_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/cdlib/karate/compare_ami.csv">karate</a></td></tr><tr><td><code>compare_nmi</code></td><td>igraph (R)</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_communities.R">r_communities.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/igraph/karate/compare_nmi.csv">karate</a></td></tr><tr><td><code>compare_nmi</code></td><td>cdlib</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/cdlib_oracle.py">cdlib_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/cdlib/karate/compare_nmi.csv">karate</a></td></tr><tr><td><code>compare_rand</code></td><td>igraph (R)</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_communities.R">r_communities.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/igraph/karate/compare_rand.csv">karate</a></td></tr><tr><td><code>compare_rand</code></td><td>cdlib</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/cdlib_oracle.py">cdlib_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/cdlib/karate/compare_rand.csv">karate</a></td></tr><tr><td><code>compare_split_join</code></td><td>igraph (R)</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_communities.R">r_communities.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/igraph/karate/compare_split_join.csv">karate</a></td></tr><tr><td><code>compare_vi</code></td><td>igraph (R)</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_communities.R">r_communities.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/igraph/karate/compare_vi.csv">karate</a></td></tr><tr><td><code>compare_vi</code></td><td>cdlib</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/cdlib_oracle.py">cdlib_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/cdlib/karate/compare_vi.csv">karate</a></td></tr></tbody></table></div>

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f036">F036</a></td><td>igraph (R)</td><td>convention</td><td>Adjusted Rand index is NaN on all-singleton partitions</td></tr><tr><td><a href="../../findings.html#f037">F037</a></td><td>cdlib</td><td>convention</td><td>Adjusted Rand index is 1 on degenerate partitions</td></tr></tbody></table></div>

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph), [staudt2016networkit](../../references.html#staudt2016networkit), [tool_cdlib](../../references.html#tool_cdlib)

## Mutual information {#cat_information_mutual}

Measure id: `cat_information_mutual`. Original family: Generators and rewiring.

<p><strong>Definition.</strong> Documented for graph-tool as the mutual information \(I(X;Y)\) of two partitions.</p>

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/graphtool.html">graph-tool</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_information_mutual-graphtool">details</a></td><td><code>mutual_information</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_information_mutual-graphtool"></a>**[graph-tool](../../tools/graphtool.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. graph-tool 4.1 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: graph-tool public classes and functions.

**Tools cited:** [peixoto2014graphtool](../../references.html#peixoto2014graphtool)

## Partition distance {#cat_distance_partition}

Measure id: `cat_distance_partition`. Original family: Communities.

<p><strong>Definition.</strong> Documented for BCT as a partition distance; not recorded in detail.</p>

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/bct.html">BCT (Octave)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_distance_partition-bct">details</a></td><td><code>partition_distance</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_distance_partition-bct"></a>**[BCT (Octave)](../../tools/bct.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. BCT (Octave) 2019-03-03 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: bctpy public functions (the Python port of the Brain Connectivity Toolbox function set).

**Tools cited:** [rubinov2010complex](../../references.html#rubinov2010complex)

## Reduced mutual information {#cat_information_mutual_reduced}

Measure id: `cat_information_mutual_reduced`. Original family: Generators and rewiring.

<p><strong>Definition.</strong> Documented for graph-tool as reduced mutual information; not recorded in detail.</p>

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/graphtool.html">graph-tool</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_information_mutual_reduced-graphtool">details</a></td><td><code>reduced_mutual_information</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_information_mutual_reduced-graphtool"></a>**[graph-tool](../../tools/graphtool.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. graph-tool 4.1 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: graph-tool public classes and functions.

**Tools cited:** [peixoto2014graphtool](../../references.html#peixoto2014graphtool)

## Same Community Index {#cat_community_same}

Measure id: `cat_community_same`. Original family: Communities.

<p><strong>Definition.</strong> Documented for NetworKit as the same-community index; not recorded in detail.</p>

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkit.html">NetworKit</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_community_same-networkit">details</a></td><td><code>SameCommunityIndex</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_community_same-networkit"></a>**[NetworKit](../../tools/networkit.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworKit 11.3 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: NetworKit public classes and functions.

**Tools cited:** [staudt2016networkit](../../references.html#staudt2016networkit)

## Variation information {#cat_information_variation}

Measure id: `cat_information_variation`. Original family: Generators and rewiring.

<p><strong>Definition.</strong> Documented for graph-tool as the variation of information.</p>

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/graphtool.html">graph-tool</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_information_variation-graphtool">details</a></td><td><code>variation_information</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_information_variation-graphtool"></a>**[graph-tool](../../tools/graphtool.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. graph-tool 4.1 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: graph-tool public classes and functions.

**Tools cited:** [peixoto2014graphtool](../../references.html#peixoto2014graphtool)
{% endraw %}
