---
title: "Krackhardt graph-theoretic dimensions"
layout: default
parent: "Descriptive statistics"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Krackhardt graph-theoretic dimensions {#concept-top}

Family: [Descriptive statistics](index.html). Subfamily: Efficiency, compactness and hierarchy. Concept id: `krackhardt_dimensions`. 1 measure.

## Definition {#concept-definition}

Krackhardt graph-theoretic dimensions. Entries grouped here: Krackhardt graph-theoretic dimensions (connectedness, hierarchy, efficiency, LUBness).

*Definition not yet written.* Documented only (sna and UCINET Krackhardt graph-theoretic dimensions), never run; the sources give the name and the tool's function, not a formula, and no verified bibliography entry for the original definition is available.

## Krackhardt graph-theoretic dimensions (connectedness, hierarchy, efficiency, LUBness) {#krackhardt_dimensions}

Measure id: `krackhardt_dimensions`. Original family: Descriptive statistics.

**Definition.** Krackhardt graph-theoretic dimensions (connectedness, hierarchy, efficiency, LUBness).

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Why, if not agrees</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td></td><td></td><td></td></tr><tr><td><a href="../../tools/sna.html">sna</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>Different convention (pairs joined both ways, several components and least upper bound): Hierarchy: sna documents the share of one-way pairs among the pairs joined in either direction, each counted once; the reference value counts ordered pairs, so a pair joined both ways weighs twice. <a href="#why-krackhardt_dimensions-sna">details</a></td><td><code>connectedness; lubness</code></td><td></td></tr><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td>Not compared: UCINET is commercial software for Windows and was never run here. <a href="#why-krackhardt_dimensions-ucinet">details</a></td><td><code>Fragmentation, Krackhardt graph-theoretic dimensions (connectedness, hierarchy, efficiency, LUBness)</code></td><td>published documentation</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-krackhardt_dimensions-sna"></a>**[sna](../../tools/sna.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Hierarchy: sna documents the share of one-way pairs among the pairs joined in either direction, each counted once; the reference value counts ordered pairs, so a pair joined both ways weighs twice. Efficiency: the two differ when the network has several components. Connectedness of one node: sna gives 1, the reference value NaN. Least upper bound: sna's help page defines it as the bound every other bound reaches, which is the reference value's rule, but sna takes the bound that reaches every other one, and its counts differ from its documented rule on 341 of 5,660 directed networks. sna 2.8 was run. Of 74 comparisons with the reference value 57 agree and 17 differ.
- <a id="why-krackhardt_dimensions-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: UCINET is commercial, closed-source software for Windows. Listed in: published help pages and program documentation.

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet), [butts2008sna](../../references.html#butts2008sna), [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
