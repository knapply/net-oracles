---
title: "Static fitness and static power-law models"
layout: default
parent: "Generators and rewiring"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Static fitness and static power-law models {#concept-top}

Family: [Generators and rewiring](index.html). Subfamily: Degree-sequence models. Concept id: `static_fitness`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(f_i\)</td><td>fitness of node \(i\)</td></tr><tr><td>\(L\)</td><td>number of edges to add</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Definition partly written:* The static model is written from the paper; the static power-law form of the tool (fitness \\(i^{-\\alpha}\\)) is named only.

<div class="formula-block"><p class="formula-name"><strong>Static model (Goh, Kahng and Kim 2001)</strong> <span class="applies">applies to: undirected, simple</span></p><div class="formula">\[P_i=\frac{f_i}{\sum_jf_j},\quad f_i=i^{-\mu}\ \ (0\le\mu&lt;1);\ \ \text{repeat }L\text{ times: pick }i\ne j\text{ with probabilities }P_i,P_j\text{, add the edge if absent}\]</div><p class="formula-where">Node fitness fixed in advance gives a power-law degree tail of exponent \(1+1/\mu\). A generator returns a random sample, so a result is reproducible only for a fixed seed and random generator; tools use different generators.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#gen_static_fitness">Static fitness and static power-law generators</a></td><td><code>gen_static_fitness</code></td><td>1</td><td>Fitness-weighted edge placement; with fitness \(i^{-\mu}\) it is the static power-law model.</td></tr></tbody></table></div>

## References {#concept-references}

- [goh2001universal](../../references.html#goh2001universal) Goh, K.I.; Kahng, B.; Kim, D. (2001) Universal Behavior of Load Distribution in Scale-Free Networks. *Physical Review Letters*, 87(27), 278701. doi:10.1103/PhysRevLett.87.278701

## Static fitness and static power-law generators {#gen_static_fitness}

Measure id: `gen_static_fitness`. Original family: Generators and rewiring.

<p><strong>Definition.</strong> Fitness-weighted edge placement; with fitness \(i^{-\mu}\) it is the static power-law model.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-gen_static_fitness-igraph">details</a></td><td><code>sample_fitness; sample_fitness_pl</code></td><td>API listing</td></tr><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-gen_static_fitness-pyigraph">details</a></td><td><code>Static_Fitness; Static_Power_Law</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-gen_static_fitness-igraph"></a>**[igraph (R)](../../tools/igraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (R) 2.3.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package igraph: exported functions and help titles.
- <a id="why-gen_static_fitness-pyigraph"></a>**[igraph (Python)](../../tools/pyigraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (Python) 1.0.0 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: python-igraph Graph methods and module functions.

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph)
{% endraw %}
