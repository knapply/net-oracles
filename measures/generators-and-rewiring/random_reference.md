---
title: "Random reference graph"
layout: default
parent: "Generators and rewiring"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Random reference graph {#concept-top}

Family: [Generators and rewiring](index.html). Subfamily: Rewiring and randomization. Concept id: `random_reference`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(E\)</td><td>edge set</td></tr><tr><td>\(\deg_E(v)\)</td><td>degree of node \(v\)</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Definition partly written:* Only the degree-preserving rewiring is written (Maslov and Sneppen 2002, as used by Sporns and Zwi 2004); the number of rewiring rounds and the lattice-reference variant are not written.

<div class="formula-block"><p class="formula-name"><strong>Random reference by degree-preserving rewiring (Maslov and Sneppen 2002; Sporns and Zwi 2004)</strong> <span class="applies">applies to: undirected, simple</span></p><div class="formula">\[\text{repeat the double edge swap }\{(a,b),(c,d)\}\to\{(a,d),(c,b)\}\ \text{ about }\text{niter}\cdot|E|\ \text{times}\]</div><p class="formula-where">The graph is randomized while all degrees stay fixed. A generator returns a random sample, so a result is reproducible only for a fixed seed and random generator; tools use different generators.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#cat_random_reference">Random reference</a></td><td><code>cat_random_reference</code></td><td>1</td><td>Rewiring above, in rounds proportional to the number of edges; the round count is a parameter.</td></tr></tbody></table></div>

## References {#concept-references}

- [maslov2002specificity](../../references.html#maslov2002specificity) Maslov, S.; Sneppen, K. (2002) Specificity and Stability in Topology of Protein Networks. *Science*, 296(5569), 910–913. doi:10.1126/science.1065103
- [sporns2004small](../../references.html#sporns2004small) Sporns, O.; Zwi, J.D. (2004) The Small World of the Cerebral Cortex. *Neuroinformatics*, 2(2), 145–162. doi:10.1385/NI:2:2:145

## Random reference {#cat_random_reference}

Measure id: `cat_random_reference`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> Rewiring above, in rounds proportional to the number of edges; the round count is a parameter.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_random_reference-networkx">details</a></td><td><code>random_reference</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_random_reference-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworkX 3.7 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: networkx public API (algorithms, generators, linalg, readwrite).

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
