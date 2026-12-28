---
title: "Logistic MR-QAP"
layout: default
parent: "Inference (QAP, null models)"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Logistic MR-QAP {#concept-top}

Family: [Inference (QAP, null models)](index.html). Subfamily: QAP and permutation tests. Concept id: `logistic_qap`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(y\)</td><td>vectorized dependent matrix</td></tr><tr><td>\(x_1,\dots,x_p\)</td><td>vectorized independent matrices</td></tr><tr><td>\(\beta\)</td><td>coefficients</td></tr><tr><td>\(\pi\)</td><td>node permutation, applied to rows and columns of a matrix together</td></tr><tr><td>\(p_{ij}\)</td><td>modelled probability of a tie from \(i\) to \(j\)</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Definition partly written:* The logistic likelihood is the standard one; no primary paper for logistic MR-QAP was checked, so the permutation scheme is stated only by analogy with MR-QAP and has no citation of its own.

<div class="formula-block"><p class="formula-name"><strong>Logistic model of the dyads (as in logistic regression)</strong> <span class="applies">applies to: any</span></p><div class="formula">\[\operatorname{logit}p_{ij}=\beta_0+\sum_{k=1}^p\beta_kx_{k,ij},\qquad \ell(\beta)=\sum_{i\ne j}\bigl[y_{ij}\log p_{ij}+(1-y_{ij})\log(1-p_{ij})\bigr]\]</div><p class="formula-where">For a binary dependent matrix; the maximum likelihood estimate does not exist when the tie indicator is perfectly separated by the independent matrices. Significance is judged against node permutations, as for MR-QAP.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#lr_qap">Logistic MR-QAP</a></td><td><code>lr_qap</code></td><td>2</td><td>Binary-dependent version of the MR-QAP regression: logistic likelihood above, permutation p-values.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/sna.html">sna</a></th><th><a href="../../tools/ucinet.html">UCINET</a></th></tr></thead><tbody><tr><td title="Edges with weight 0."><strong>Zero weights</strong></td><td class="def">A dependent matrix with no ties (or all ties) has no finite maximum likelihood estimate: the likelihood is monotone.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Zero weights</summary><ul><li>No tool entries.</li></ul></details></div>

## Logistic MR-QAP {#lr_qap}

**Not established for every form.** `lr_qap_exact`, `lr_qap_y_exact`: no tool returns this value: both sides are scripts written here.

**One source on some networks:** `lr_qap` on 1 of 35, `lr_qap_p` on 1 of 35.

Measure id: `lr_qap`. Original family: Inference (QAP, null models).

<p><strong>Definition.</strong> Binary-dependent version of the MR-QAP regression: logistic likelihood above, permutation p-values.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/sna.html">sna</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (undefined values): Where every pair of nodes is tied, or none is, the likelihood has no finite maximum: the reference value is undefined there, while sna returns p-values all the same. <a href="#why-lr_qap-sna">details</a></td><td><code>netlogit</code></td><td></td></tr><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared: UCINET is commercial software for Windows and was never run here. <a href="#why-lr_qap-ucinet">details</a></td><td><code>LR-QAP (logistic, 6.763 help file, 6.839 three times faster)</code></td><td>published documentation</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 8 (entries of the manifest, by tool)</summary>
<ul>
<li>sna: <code>lr_qap</code>, <code>lr_qap_p</code>, <code>lr_qap_p_netlogit</code>, <code>lr_qap_y_p</code>, <code>lr_qap_y_p_netlogit</code></li>
<li>stats (a second source, not a surveyed tool): <code>lr_qap_exact</code>, <code>lr_qap_null</code>, <code>lr_qap_y_exact</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-lr_qap-sna"></a>**[sna](../../tools/sna.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Where every pair of nodes is tied, or none is, the likelihood has no finite maximum: the reference value is undefined there, while sna returns p-values all the same. On the other networks the two agree within the error of the 1,000 permutations. The p-values compared are counted by our script from netlogit's own draws and statistics, a draw equal to the observed value up to rounding counted as equal; netlogit compares exactly, so on a network with such ties its own p-values follow the processor (on cycle7\_dir 0.139 on one runner and 0.152 on another). They are recorded beside ours where no draw ties. sna 2.8 was run. Of 112 comparisons with the reference value 103 agree and 9 differ, on complete5\_dir, complete6 and empty.
- <a id="why-lr_qap-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: UCINET is commercial, closed-source software for Windows. Listed in: published help pages and program documentation.

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet), [butts2008sna](../../references.html#butts2008sna)
{% endraw %}
