---
title: "Ego composition and heterogeneity"
layout: default
parent: "Ego networks"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Ego composition and heterogeneity {#concept-top}

**Not established: one source.** [Ego composition: alter shares, Blau and Shannon heterogeneity, IQV](#ego_composition): see the first lines there.

Family: [Ego networks](index.html). Subfamily: Ego measures. Concept id: `ego_composition`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(A_v\)</td><td>set of alters of ego \(v\), with \(|A_v|=s\)</td></tr><tr><td>\(p_c\)</td><td>share of alters in category \(c\) of a categorical attribute: \(|\{u\in A_v: x_u=c\}|/s\)</td></tr><tr><td>\(K\)</td><td>number of categories</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Definition partly written:* Formulas for alter shares, the Blau index and Shannon entropy are the standard definitions; the measure's own variants (index of qualitative variation normalisation, handling of missing attribute values) are not recorded in the sources.

<div class="formula-block"><p class="formula-name"><strong>Blau heterogeneity</strong> <span class="applies">applies to: any</span></p><div class="formula">\[H_{\mathrm{Blau}}=1-\sum_{c=1}^{K}p_c^2\]</div><p class="formula-where">Probability that two randomly drawn alters (with replacement) are in different categories; needs \(s\ge1\).</p></div>

<div class="formula-block"><p class="formula-name"><strong>Shannon heterogeneity</strong> <span class="applies">applies to: any</span></p><div class="formula">\[H_{\mathrm{Shannon}}=-\sum_{c:\,p_c&gt;0}p_c\ln p_c\]</div><p class="formula-where">Entropy of the alter composition; 0 for a single category.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Index of qualitative variation</strong> <span class="applies">applies to: any</span></p><div class="formula">\[\mathrm{IQV}=\frac{1-\sum_c p_c^2}{1-1/K}\]</div><p class="formula-where">Blau index divided by its maximum \(1-1/K\); needs \(K\ge2\).</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#ego_composition">Ego composition: alter shares, Blau and Shannon heterogeneity, IQV</a></td><td><code>ego_composition</code></td><td>3</td><td>The alter category shares \(p_c\) and the three heterogeneity indices above, computed for one categorical attribute of the alters.</td></tr></tbody></table></div>

## References {#concept-references}

- [perry2018egocentric](../../references.html#perry2018egocentric) Perry, B.L.; Pescosolido, B.A.; Borgatti, S.P. (2018) Egocentric Network Analysis: Foundations, Methods, and Models. doi:10.1017/9781316443255

## Ego composition: alter shares, Blau and Shannon heterogeneity, IQV {#ego_composition}

**Not established: one source.** No tool returns this value: the tools give parts of it, and a script written here computes the rest (`ego_composition`, `ego_composition_in`, `ego_composition_out`).

Measure id: `ego_composition`. Original family: Ego networks.

<p><strong>Definition.</strong> The alter category shares \(p_c\) and the three heterogeneity indices above, computed for one categorical attribute of the alters.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: one source. It is equal only to a restatement of itself or to our own formula on its output. <a href="#why-ego_composition-networkx">details</a></td><td></td><td></td></tr><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared: UCINET is commercial software for Windows and was never run here. <a href="#why-ego_composition-ucinet">details</a></td><td></td><td>published documentation</td></tr><tr><td><a href="../../tools/egor.html">egor</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-ego_composition-egor">details</a></td><td></td><td>documentation</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 3 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>ego_composition</code>, <code>ego_composition_in</code>, <code>ego_composition_out</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-ego_composition-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworkX 3.7 was run, but no comparison settles whether its value is right. Its value equals the reference on complete5\_dir, complete6, cycle7\_dir, davis\_twomode, empty, florentine and 31 more, but the value there is computed by a script written here from what the tool gives, with the definition's own formula: the two are one source, and their equality is no agreement.
- <a id="why-ego_composition-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: UCINET is commercial, closed-source software for Windows. Listed in: published help pages and program documentation.
- <a id="why-ego_composition-egor"></a>**[egor](../../tools/egor.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. egor 1.25.10 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: documentation of egor.

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet), [hagberg2008exploring](../../references.html#hagberg2008exploring), [tool_egor](../../references.html#tool_egor)
{% endraw %}
