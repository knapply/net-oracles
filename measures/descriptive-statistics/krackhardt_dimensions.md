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

*Definition not yet written.* Connectedness, hierarchy and efficiency as sna documents them: 1 less the violations over the largest possible number of them. The source, Krackhardt's (1994) chapter, was not read, so the values are held to sna's documentation and have no established answer. UCINET's version is documented only and was not run.

## Krackhardt graph-theoretic dimensions (connectedness, hierarchy, efficiency, LUBness) {#krackhardt_dimensions}

**Not established for every form.** `krackhardt_dimensions`: the reading or the scale is sna's own, which the reference restates.

Measure id: `krackhardt_dimensions`. Original family: Descriptive statistics.

**Definition.** Krackhardt graph-theoretic dimensions (connectedness, hierarchy, efficiency, LUBness).

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Why, if not agrees</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td></td><td></td><td></td></tr><tr><td><a href="../../tools/sna.html">sna</a></td><td><a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a></td><td>Wrong on some inputs: lubness counts pairs that have a least upper bound by its own help page as violations (F260). <a href="#why-krackhardt_dimensions-sna">details</a></td><td><code>connectedness; lubness</code></td><td></td></tr><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td>Not compared: UCINET is commercial software for Windows and was never run here. <a href="#why-krackhardt_dimensions-ucinet">details</a></td><td><code>Fragmentation, Krackhardt graph-theoretic dimensions (connectedness, hierarchy, efficiency, LUBness)</code></td><td>published documentation</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-krackhardt_dimensions-sna"></a>**[sna](../../tools/sna.html)** <a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> sna gives a wrong result on some inputs. lubness counts pairs that have a least upper bound by its own help page as violations (F260). Each finding has a program that shows it, with what it prints and the versions it was run on. sna 2.8 was run for the comparisons. Of 74 comparisons with the reference value 57 agree and 17 differ. Findings: [F260](../../findings.html#f260). **State by the comparisons alone** (checked, differs by convention): Connectedness of one node, where there is no pair to be connected: sna gives 1, the reference value NaN. sna reads a weighted network as ties and no ties, so an edge of weight 0 disappears. Its least upper bounds follow another rule than its help page states (F260). sna 2.8 was run. Of 74 comparisons with the reference value 57 agree and 17 differ, on empty, gnp\_dir\_sparse, gnp\_und\_sparse, multi\_loops\_dir, multi\_loops\_und, real\_small\_bea\_use71 and 7 more.
- <a id="why-krackhardt_dimensions-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: UCINET is commercial, closed-source software for Windows. Listed in: published help pages and program documentation.

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f260">F260</a></td><td>sna</td><td>defect</td><td>lubness counts pairs that have a least upper bound by its own help page as violations</td></tr></tbody></table></div>

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet), [butts2008sna](../../references.html#butts2008sna), [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
