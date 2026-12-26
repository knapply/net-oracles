---
title: "Cognitive social structures with accuracy"
layout: default
parent: "Roles and positions"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Cognitive social structures with accuracy {#concept-top}

Family: [Roles and positions](index.html). Subfamily: Scaling and clustering. Concept id: `css_accuracy`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(n\)</td><td>number of people, who are both the nodes and the informants</td></tr><tr><td>\(R_k(i,j)\)</td><td>1 if informant \(k\) reports a tie from \(i\) to \(j\), else 0, for \(i\ne j\)</td></tr><tr><td>\(C(i,j)\)</td><td>the consensus structure the reports are compared with</td></tr></tbody></table></div>

## Definition {#concept-definition}



<div class="formula-block"><p class="formula-name"><strong>Central graph</strong> <span class="applies">applies to: directed</span></p><div class="formula">\[C(i,j)=1\iff\sum_{k}R_k(i,j)\ge n/2\]</div><p class="formula-where">A tie that at least half of the informants report.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Locally aggregated structures</strong> <span class="applies">applies to: directed</span></p><div class="formula">\[C_\cap(i,j)=R_i(i,j)\,R_j(i,j),\qquad C_\cup(i,j)=\max\{R_i(i,j),R_j(i,j)\}\]</div><p class="formula-where">A tie that both of its own ends report, or one of them at least (Krackhardt 1987).</p></div>

<div class="formula-block"><p class="formula-name"><strong>Accuracy of an informant</strong> <span class="applies">applies to: normalized</span></p><div class="formula">\[\mathrm{agreement}_k=\frac{|\{(i,j):R_k(i,j)=C(i,j)\}|}{n(n-1)}\]</div><p class="formula-where">The share of the ordered pairs of different people on which informant \(k\) and the consensus say the same.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Hit rate and false alarm rate</strong> <span class="applies">applies to: normalized</span></p><div class="formula">\[H_k=\frac{\sum_{i\ne j}R_k(i,j)\,C(i,j)}{\sum_{i\ne j}C(i,j)},\qquad F_k=\frac{\sum_{i\ne j}R_k(i,j)\,(1-C(i,j))}{\sum_{i\ne j}(1-C(i,j))}\]</div><p class="formula-where">The share of the consensus ties that \(k\) reports, and the share of the pairs without a consensus tie for which \(k\) reports one.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#css_accuracy">Cognitive social structures with accuracy measures</a></td><td><code>css_accuracy</code></td><td>2</td><td>The consensus structures by five rules (central graph, the two locally aggregated ones, the sender's report alone, the receiver's report alone), and for each informant the agreement, the hit rate and the false alarm rate.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/sna.html">sna</a></th><th><a href="../../tools/ucinet.html">UCINET</a></th></tr></thead><tbody><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">No pair of different people: agreement is 0/0, not defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">A consensus without ties: the hit rate is 0/0, not defined; the false alarm rate is.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Every pair of distinct nodes is joined by an edge. All nodes are structurally equivalent."><strong>Complete graph</strong></td><td class="def">A consensus with every tie: the false alarm rate is 0/0, not defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Single node</summary><ul><li>No tool entries.</li></ul></details><details><summary>Edgeless graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Complete graph</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [krackhardt1987cognitive](../../references.html#krackhardt1987cognitive) Krackhardt, D. (1987) Cognitive Social Structures. *Social Networks*, 9(2), 109–134.

## Cognitive social structures with accuracy measures {#css_accuracy}

**Not established for every form.** `css_accuracy_central`, `css_accuracy_las_intersection`: no tool returns this value: the tools give parts of it, and a script written here computes the rest.

**One source on some networks:** `css_consensus_central` on 1 of 41, `css_consensus_las_intersection` on 1 of 41, `css_consensus_las_union` on 1 of 41, `css_consensus_or_col` on 1 of 41, `css_consensus_or_row` on 1 of 41, `css_consensus_romney_batchelder` on 7 of 39.

Measure id: `css_accuracy`. Original family: Roles and positions.

<p><strong>Definition.</strong> The consensus structures by five rules (central graph, the two locally aggregated ones, the sender's report alone, the receiver's report alone), and for each informant the agreement, the hit rate and the false alarm rate.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/sna.html">sna</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (not named): One informant reports no dyads: the oracle script does not call sna on a network of one node. pair: the consensus is not determined (the posterior of dyad (0, 1) is exactly 1/2: the definition's reason); sna answers 0 0 / 0 0 there. <em>(reason incomplete)</em> <a href="#why-css_accuracy-sna">details</a></td><td><code>consensus</code></td><td></td></tr><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared: UCINET is commercial software for Windows and was never run here. <a href="#why-css_accuracy-ucinet">details</a></td><td><code>Zegers CLI, cultural consonance model, CSS (cognitive social structures) with accuracy measures</code></td><td>published documentation</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 8 (entries of the manifest, by tool)</summary>
<ul>
<li>sna: <code>css_accuracy_central</code>, <code>css_accuracy_las_intersection</code>, <code>css_consensus_central</code>, <code>css_consensus_las_intersection</code>, <code>css_consensus_las_union</code>, <code>css_consensus_or_col</code>, <code>css_consensus_or_row</code>, <code>css_consensus_romney_batchelder</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-css_accuracy-sna"></a>**[sna](../../tools/sna.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> One informant reports no dyads: the oracle script does not call sna on a network of one node. pair: the consensus is not determined (the posterior of dyad (0, 1) is exactly 1/2: the definition's reason); sna answers 0 0 / 0 0 there. sna 2.8 was run. Of 233 comparisons with the reference value 232 agree and 1 differs, on pair. **Reason incomplete:** the convention is not named, and the reason is still in the words of the comparison set-up.
- <a id="why-css_accuracy-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: UCINET is commercial, closed-source software for Windows. Listed in: published help pages and program documentation.

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet), [butts2008sna](../../references.html#butts2008sna)
{% endraw %}
