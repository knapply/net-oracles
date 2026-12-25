---
title: "Open triad term"
layout: default
parent: "Statistical fitting"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Open triad term {#concept-top}

Family: [Statistical fitting](index.html). Subfamily: ERGM terms. Concept id: `ergm_open_triad`. 1 measure.

## Definition {#concept-definition}

Open triad term. Entries grouped here: Opentriad.

*Definition not yet written.* Documented by name only; the sources record the tool function or effect name and no definition, and no primary paper was checked.

## Opentriad {#cat_opentriad}

Measure id: `cat_opentriad`. Original family: Cohesion and subgroups.

**Definition.** Opentriad.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/ergm.html">ergm (statnet)</a></td><td><a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a></td><td></td><td>Wrong on some inputs: The change statistic of opentriad is off by 2^32 (F234). <a href="#why-cat_opentriad-ergm">details</a></td><td><code>opentriad</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_opentriad-ergm"></a>**[ergm (statnet)](../../tools/ergm.html)** <a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> ergm (statnet) gives a wrong result on some inputs. The change statistic of opentriad is off by 2^32 (F234). Each finding has a program that shows it, with what it prints and the versions it was run on. ergm (statnet) 4.12.0 was run for the comparisons. Apart from the program of the finding the measure was not compared with the reference value. Findings: [F234](../../findings.html#f234). **State by the comparisons alone** (reported in docs): Not compared yet. ergm (statnet) 4.12.0 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: network, ergm and tergm exported functions and help titles; ergm term list from search.ergmTerms().

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f234">F234</a></td><td>ergm (statnet)</td><td>defect</td><td>The change statistic of opentriad is off by 2^32</td></tr></tbody></table></div>

**Tools cited:** [hunter2008ergm](../../references.html#hunter2008ergm)
{% endraw %}
