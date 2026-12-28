---
title: "CONCOR"
layout: default
parent: "Roles and positions"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# CONCOR {#concept-top}

Family: [Roles and positions](index.html). Subfamily: Blockmodels. Concept id: `concor`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\), \(n=|V|\); every edge has a source and a target</td></tr><tr><td>\(M^{(0)}\)</td><td>matrix of correlations between the tie profiles (rows) of the nodes</td></tr><tr><td>\(M^{(t+1)}=\mathrm{corr}(M^{(t)})\)</td><td>the matrix of Pearson correlations between the columns of the previous matrix</td></tr></tbody></table></div>

## Definition {#concept-definition}

CONCOR blocks: repeated splits of the nodes by iterated correlation of their correlation matrix, numbered from 1.

*Definition partly written:* UCINET's CONCOR was never run: the stopping rule, the treatment of the diagonal and the handling of several relations in its implementation are not recorded in the sources.

<div class="formula-block"><p class="formula-name"><strong>CONCOR (Breiger, Boorman and Arabie 1975)</strong> <span class="applies">applies to: any</span></p><div class="formula">\[M^{(t+1)}_{ij}=\frac{\sum_k\bigl(M^{(t)}_{ki}-\bar M^{(t)}_i\bigr)\bigl(M^{(t)}_{kj}-\bar M^{(t)}_j\bigr)}{\sqrt{\sum_k\bigl(M^{(t)}_{ki}-\bar M^{(t)}_i\bigr)^2\sum_k\bigl(M^{(t)}_{kj}-\bar M^{(t)}_j\bigr)^2}}\]</div><p class="formula-where">Iterated correlation converges to a matrix of entries \(\pm1\); the nodes are split into two blocks by the sign pattern, and each block is split again by repeating the procedure on its submatrix. A column with zero variance makes the correlation 0/0.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#concor">Concor</a></td><td><code>concor</code></td><td>2</td><td>Blocks obtained by repeated splitting by iterated correlation, numbered from 1; the formula above is the iteration step.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/ucinet.html">UCINET</a></th><th><a href="../../tools/concorr.html">concorR</a></th></tr></thead><tbody><tr><td title="The graph has fewer nodes than a normalizing constant or a term of the formula needs (for example n &lt; 3 when dividing by (n-1)(n-2)), so a division by zero or an empty sum arises."><strong>Too few nodes for the formula</strong></td><td class="def">With fewer than three nodes a correlation between profiles over the remaining entries is 0/0.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="At least one node has no edge to any other node (degree 0), in a graph that has other edges."><strong>Isolated nodes</strong></td><td class="def">A node with no ties (and a profile of constant entries) has zero variance: its correlations are 0/0.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Entries that are exactly 0 after convergence have no sign: which side they belong to is not fixed by the definition.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Too few nodes for the formula</summary><ul><li>No tool entries.</li></ul></details><details><summary>Isolated nodes</summary><ul><li>No tool entries.</li></ul></details><details><summary>Ties and equal values</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [breiger1975algorithm](../../references.html#breiger1975algorithm) Breiger, R.L.; Boorman, S.A.; Arabie, P. (1975) An Algorithm for Clustering Relational Data with Applications to Social Network Analysis and Comparison with Multidimensional Scaling. *Journal of Mathematical Psychology*, 12(3), 328–383. doi:10.1016/0022-2496(75)90028-0
- [burt1976positions](../../references.html#burt1976positions) Burt, R.S. (1976) Positions in Networks. *Social Forces*, 55(1), 93–122. doi:10.2307/2577097

## Concor {#concor}

**One source on some networks:** `concor` on 11 of 40, `concor_depth2` on 13 of 39.

Measure id: `concor`. Original family: Roles and positions.

**Definition.** CONCOR blocks: repeated splits of the nodes by iterated correlation of their correlation matrix, numbered from 1.

<p><strong>What is computed.</strong> Blocks obtained by repeated splitting by iterated correlation, numbered from 1; the formula above is the iteration step.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared: UCINET is commercial software for Windows and was never run here. <a href="#why-concor-ucinet">details</a></td><td><code>CONCOR, hierarchical clustering, blockmodels, optimization; ccsplit</code></td><td>published documentation</td></tr><tr><td><a href="../../tools/concorr.html">concorR</a></td><td><a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a></td><td>the definition</td><td>Wrong on some inputs: concor returns no block for the nodes whose correlation with the first node is missing (F160). <a href="#why-concor-concorr">details</a></td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 4 (entries of the manifest, by tool)</summary>
<ul>
<li>concorR: <code>concor</code>, <code>concor_depth2</code>, <code>concor_missing</code>, <code>concor_missing_depth2</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-concor-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: UCINET is commercial, closed-source software for Windows. Listed in: published help pages and program documentation.
- <a id="why-concor-concorr"></a>**[concorR](../../tools/concorr.html)** <a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> concorR gives a wrong result on some inputs. concor returns no block for the nodes whose correlation with the first node is missing (F160). Each finding has a program that shows it, with what it prints and the versions it was run on. concorR 0.2.1 was run for the comparisons. Of 57 comparisons with the reference value 51 agree and 6 differ. Findings: [F160](../../findings.html#f160). **State by the comparisons alone** (checked, differs by convention): Another rule for a correlation that does not exist. With the two nodes' own entries left out, the profile of one of them can be constant (its only ties are with the other node, or it is tied to every other node), and its correlation with the other is 0/0. What CONCOR does then is a choice, which this catalogue makes for itself. The definition takes such a correlation as 0 and sets a node whose whole profile is constant apart; concorR 0.2.1 keeps the correlation missing, leaves it out of the later correlations (pairwise complete) and sets apart only the isolates. That rule, written out in the definition oracle (concor\_missing, concor\_missing\_depth2), gives concorR's blocks on every fixture where concorR has an answer, so the rule accounts for the difference. On the listed fixtures the two rules give different blocks; on the other fixtures with such pairs (florentine has 4, les\_miserables 17) they give the same blocks. concorR 0.2.1 was run. Of 57 comparisons with the reference value 51 agree and 6 differ, on multi\_loops\_dir, real\_small\_borders\_europe, real\_small\_glottolog\_chibchan and real\_small\_go\_slim. **Reason incomplete:** the convention is not named, and the reason is still in the words of the comparison set-up.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>concor</code></td><td>concorR</td><td>any</td><td>differs</td><td></td><td></td><td>abs 0, rel 0</td><td><code>concorR::concor(list(m), nsplit = 1), m the 0/1 matrix without loops (self_ties = FALSE, cutoff and max_iter at their defaults)</code></td><td>Another rule for a correlation that does not exist. With the two nodes' own entries left out, the profile of one of them can be constant (its only ties are with the other node, or it is tied to every other node), and its correlation with the other is 0/0. What CONCOR does then is a choice, which this catalogue makes for itself. The definition takes such a correlation as 0 and sets a node whose whole profile is constant apart; concorR 0.2.1 keeps the correlation missing, leaves it out of the later correlations (pairwise complete) and sets apart only the isolates. That rule, written out in the definition oracle (concor_missing, concor_missing_depth2), gives concorR's blocks on every fixture where concorR has an answer, so the rule accounts for the difference. On the listed fixtures the two rules give different blocks; on the other fixtures with such pairs (florentine has 4, les_miserables 17) they give the same blocks.</td></tr><tr><td><code>concor_depth2</code></td><td>concorR</td><td>any</td><td>differs</td><td></td><td></td><td>abs 0, rel 0</td><td><code>concorR::concor(list(m), nsplit = 2), m the 0/1 matrix without loops (self_ties = FALSE, cutoff and max_iter at their defaults)</code></td><td>Another rule for a correlation that does not exist. With the two nodes' own entries left out, the profile of one of them can be constant (its only ties are with the other node, or it is tied to every other node), and its correlation with the other is 0/0. What CONCOR does then is a choice, which this catalogue makes for itself. The definition takes such a correlation as 0 and sets a node whose whole profile is constant apart; concorR 0.2.1 keeps the correlation missing, leaves it out of the later correlations (pairwise complete) and sets apart only the isolates. That rule, written out in the definition oracle (concor_missing, concor_missing_depth2), gives concorR's blocks on every fixture where concorR has an answer, so the rule accounts for the difference. On the listed fixtures the two rules give different blocks; on the other fixtures with such pairs (florentine has 4, les_miserables 17) they give the same blocks.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/positions.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/positions.yaml); [harness/golden/concorr/](https://github.com/knapply/net-oracles/tree/main/harness/golden/concorr/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>concor</code></td><td>concorR</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_positions.R">r_positions.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/concorr/karate/concor.csv">karate</a></td></tr><tr><td><code>concor_depth2</code></td><td>concorR</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_positions.R">r_positions.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/concorr/karate/concor_depth2.csv">karate</a></td></tr></tbody></table></div>

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f160">F160</a></td><td>concorR</td><td>defect</td><td>concor returns no block for the nodes whose correlation with the first node is missing</td></tr><tr><td><a href="../../findings.html#f161">F161</a></td><td>concorR</td><td>convention</td><td>A correlation that does not exist is kept missing and left out of the later correlations; only isolates are set apart</td></tr></tbody></table></div>

**References:** [breiger1975algorithm](../../references.html#breiger1975algorithm), [burt1976positions](../../references.html#burt1976positions)

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet), [tool_concorr](../../references.html#tool_concorr)
{% endraw %}
