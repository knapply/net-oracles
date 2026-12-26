---
title: "Navigable small-world graph"
layout: default
parent: "Generators and rewiring"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Navigable small-world graph {#concept-top}

Family: [Generators and rewiring](index.html). Subfamily: Small-world, lattice and geometric models. Concept id: `navigable_small_world`. 2 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(d(u,v)\)</td><td>number of steps between two points of the lattice</td></tr><tr><td>\(p,q,r\)</td><td>reach of the local contacts, number of long-range contacts and the exponent</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Definition partly written:* The random part is given as the paper states it; only the part without chance was run here.

<div class="formula-block"><p class="formula-name"><strong>Local contacts</strong> <span class="applies">applies to: directed</span></p><div class="formula">\[(u,v)\in E\iff 1\le d(u,v)\le p\]</div><p class="formula-where">\(d\) counts lattice steps (Kleinberg 2000).</p></div>

<div class="formula-block"><p class="formula-name"><strong>Long-range contacts</strong> <span class="applies">applies to: directed</span></p><div class="formula">\[\Pr(u\to v)=\frac{d(u,v)^{-r}}{\sum_{w\ne u}d(u,w)^{-r}}\]</div><p class="formula-where">Each node draws \(q\) further contacts with these probabilities. With \(q=0\) the network is fixed.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#cat_navigable_small_world">Navigable small world graph</a></td><td><code>cat_navigable_small_world</code></td><td>1</td><td>The same model under another function.</td></tr><tr><td><a href="#gen_navigable_small_world">Navigable small-world generator</a></td><td><code>gen_navigable_small_world</code></td><td>2</td><td>Run here with \(q=0\).</td></tr></tbody></table></div>

## References {#concept-references}

- [kleinberg2000smallworld](../../references.html#kleinberg2000smallworld) Kleinberg, J. (2000) The Small-World Phenomenon: An Algorithmic Perspective. *Proceedings of the 32nd Annual ACM Symposium on Theory of Computing*, 163–170.

## Navigable small world graph {#cat_navigable_small_world}

Measure id: `cat_navigable_small_world`. Original family: Generators and rewiring.

<p><strong>Definition.</strong> The same model under another function.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_navigable_small_world-networkx">details</a></td><td><code>navigable_small_world_graph</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_navigable_small_world-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworkX 3.7 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: networkx public API (algorithms, generators, linalg, readwrite).

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)

## Navigable small-world generator {#gen_navigable_small_world}

Measure id: `gen_navigable_small_world`. Original family: Generators and rewiring.

<p><strong>Definition.</strong> Run here with \(q=0\).</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: there is only one comparison, and it agrees. <a href="#why-gen_navigable_small_world-networkx">details</a></td><td></td><td></td></tr><tr><td><a href="../../tools/jgrapht.html">JGraphT</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-gen_navigable_small_world-jgrapht">details</a></td><td><code>KleinbergSmallWorldGraphGenerator</code></td><td>API listing</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>gen_navigable_small_world</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-gen_navigable_small_world-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworkX 3.7 was run, but no comparison settles whether its value is right. It agrees on pair, which is the only comparison made; the state needs at least 2. Of 1 comparison with the reference value 1 agrees and 0 differ.
- <a id="why-gen_navigable_small_world-jgrapht"></a>**[JGraphT](../../tools/jgrapht.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. JGraphT 1.5.2 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: JGraphT 1.5.2 javadoc: all classes and interfaces (org.jgrapht.\*).

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring), [michail2020jgrapht](../../references.html#michail2020jgrapht)
{% endraw %}
