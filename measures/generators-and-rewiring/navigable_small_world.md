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

## Definition {#concept-definition}

Navigable small-world graph. Entries grouped here: Navigable small world graph; Navigable small-world generator.

*Definition not yet written.* Documented by name only; the sources record the tool function and no definition, and no primary paper was checked.

## Variants {#concept-variants}

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th></tr></thead><tbody><tr><td><a href="#cat_navigable_small_world">Navigable small world graph</a></td><td><code>cat_navigable_small_world</code></td><td>1</td></tr><tr><td><a href="#gen_navigable_small_world">Navigable small-world generator</a></td><td><code>gen_navigable_small_world</code></td><td>2</td></tr></tbody></table></div>

## Navigable small world graph {#cat_navigable_small_world}

Measure id: `cat_navigable_small_world`. Original family: Generators and rewiring.

**Definition.** Navigable small world graph.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Why, if not agrees</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td>Not run: listed in the tool's public API listing; no comparison set up for this measure yet. <a href="#why-cat_navigable_small_world-networkx">details</a></td><td><code>navigable_small_world_graph</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_navigable_small_world-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not run for this measure. NetworkX 3.7 was run in this survey on other measures, but no comparison against the reference value has been set up for this one yet (not yet wired up). Documentation source: the tool's public API listing (networkx public API (algorithms, generators, linalg, readwrite)); API names: navigable\_small\_world\_graph.

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)

## Navigable small-world generator {#gen_navigable_small_world}

Measure id: `gen_navigable_small_world`. Original family: Generators and rewiring.

**Definition.** Navigable small-world generator.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Why, if not agrees</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>Not judged: one agreeing comparison only. <a href="#why-gen_navigable_small_world-networkx">details</a></td><td></td><td></td></tr><tr><td><a href="../../tools/jgrapht.html">JGraphT</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td>Not run: listed in the tool's public API listing; no comparison set up for this measure yet. <a href="#why-gen_navigable_small_world-jgrapht">details</a></td><td><code>KleinbergSmallWorldGraphGenerator</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-gen_navigable_small_world-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> No checked state for NetworkX: the cross-tool agreement lane on reference pack 2026.12.6 has no judged row that supports one. One agreeing comparison (pair/gen\_navigable\_small\_world) is all the pack holds for it, and the state checked-agrees needs 2.
- <a id="why-gen_navigable_small_world-jgrapht"></a>**[JGraphT](../../tools/jgrapht.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not run for this measure. JGraphT 1.5.2 was run in this survey on other measures, but no comparison against the reference value has been set up for this one yet (not yet wired up). Documentation source: the tool's public API listing (JGraphT 1.5.2 javadoc: all classes and interfaces (org.jgrapht.\*)); API names: KleinbergSmallWorldGraphGenerator.

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring), [michail2020jgrapht](../../references.html#michail2020jgrapht)
{% endraw %}
