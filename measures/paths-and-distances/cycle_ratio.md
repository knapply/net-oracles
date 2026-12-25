---
title: "Minimum and maximum cycle ratio"
layout: default
parent: "Paths and distances"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Minimum and maximum cycle ratio {#concept-top}

Family: [Paths and distances](index.html). Subfamily: Path enumeration and counting. Concept id: `cycle_ratio`. 1 measure.

## Definition {#concept-definition}

Minimum and maximum cycle ratio. Entries grouped here: Minimum/maximum cycle ratio and mean cycle.

*Definition not yet written.* Documented only (Boost and JGraphT minimum and maximum cycle ratio and mean cycle), never run; the sources give the name and the tool's function, not a formula, and no verified bibliography entry for the original definition is available.

## Minimum/maximum cycle ratio and mean cycle {#cycle_ratio}

Measure id: `cycle_ratio`. Original family: Paths and distances.

**Definition.** Minimum/maximum cycle ratio and mean cycle.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td></td><td></td></tr><tr><td><a href="../../tools/jgrapht.html">JGraphT</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cycle_ratio-jgrapht">details</a></td><td><code>HowardMinimumMeanCycle</code></td><td>API listing</td></tr><tr><td><a href="../../tools/boost.html">Boost Graph Library</a></td><td><a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a></td><td>the definition</td><td>Wrong on some inputs: maximum_ and minimum_cycle_mean (and _ratio) say that a network has no cycle where one cycle of a single arc carries all the cost, or every cost is 0 (F201); minimum_ and maximum_cycle_mean (and _ratio) stop up to 0.005 from the right value, whatever the scale of the costs (F370). <a href="#why-cycle_ratio-boost">details</a> Before comparing, our script takes a step (<code>cr_mean_max</code>, <code>cr_mean_min</code>, <code>cr_mean_weighted_max</code>, <code>cr_mean_weighted_min</code>, <code>cr_ratio_max</code>, <code>cr_ratio_min</code>): infinity and NaN written as no value. Boost Graph Library itself returns an infinite or undefined number for a network without a cycle.</td><td><code>howard_cycle_ratio; maximum_cycle_ratio; minimum_cycle_ratio</code></td><td></td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cycle_ratio-jgrapht"></a>**[JGraphT](../../tools/jgrapht.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. JGraphT 1.5.2 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: JGraphT 1.5.2 javadoc: all classes and interfaces (org.jgrapht.\*).
- <a id="why-cycle_ratio-boost"></a>**[Boost Graph Library](../../tools/boost.html)** <a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Boost Graph Library gives a wrong result on some inputs. maximum\_ and minimum\_cycle\_mean (and \_ratio) say that a network has no cycle where one cycle of a single arc carries all the cost, or every cost is 0 (F201); minimum\_ and maximum\_cycle\_mean (and \_ratio) stop up to 0.005 from the right value, whatever the scale of the costs (F370). Each finding has a program that shows it, with what it prints and the versions it was run on. Boost Graph Library 1.92 was run for the comparisons. Of 74 comparisons with the reference value 74 agree and 0 differ. The networks compared do not meet the defect. Findings: [F201](../../findings.html#f201), [F370](../../findings.html#f370).

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f201">F201</a></td><td>Boost Graph Library</td><td>defect</td><td>maximum_ and minimum_cycle_mean (and _ratio) say that a network has no cycle where one cycle of a single arc carries all the cost, or every cost is 0</td></tr><tr><td><a href="../../findings.html#f370">F370</a></td><td>Boost Graph Library</td><td>defect</td><td>minimum_ and maximum_cycle_mean (and _ratio) stop up to 0.005 from the right value, whatever the scale of the costs</td></tr></tbody></table></div>

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring), [michail2020jgrapht](../../references.html#michail2020jgrapht), [siek2002boost](../../references.html#siek2002boost)
{% endraw %}
