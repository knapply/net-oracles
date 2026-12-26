---
title: "EoN"
layout: default
parent: Tools
---

{% raw %}

# EoN

<div class="table-wrapper"><table><thead><tr><th>Field</th><th>Value</th></tr></thead><tbody><tr><td>Identifier</td><td><code>eon</code></td></tr><tr><td>Language</td><td>Python</td></tr><tr><td>Version tested</td><td>2.0</td></tr><tr><td>License</td><td>MIT</td></tr><tr><td>Homepage</td><td><https://epidemicsonnetworks.readthedocs.io/></td></tr><tr><td>Role</td><td>checked</td></tr><tr><td>Citation</td><td><a href="../references.html#tool_eon">tool_eon</a></td></tr></tbody></table></div>

## How it was run

Called from Python on NetworkX graphs (harness/oracles/epidemics\_eon\_oracle.py), its random generator wrapped (finding F300).

## Coverage

<div class="table-wrapper"><table><thead><tr><th>State</th><th>Measures</th></tr></thead><tbody><tr><td><a class="st st-t st-nj" href="../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>2</td></tr></tbody></table></div>

Every state other than checked, agrees has a reason, shown in the last column and in full on the measure's page. The states are defined on [How entries are labelled](../method.html).

## Measures

<div class="table-wrapper"><table><thead><tr><th>Family</th><th>Subfamily</th><th>Concept</th><th>Measure (variant)</th><th>State</th><th>API names</th><th>Why, if not agrees, and any step before the comparison</th></tr></thead><tbody><tr><td>Temporal and events</td><td>Diffusion simulation</td><td><a href="../measures/temporal-and-events/epidemic_simulation.html">Epidemic simulation (SIR, SIS, SEIR)</a></td><td><a href="../measures/temporal-and-events/epidemic_simulation.html#cat_sir">Sir</a></td><td><a class="st st-t st-nj" href="../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td></td><td>Not judged yet: the tool is run for this measure, and its values are still to be judged. <a href="../measures/temporal-and-events/epidemic_simulation.html#why-cat_sir-eon">details</a></td></tr><tr><td>Temporal and events</td><td>Diffusion simulation</td><td><a href="../measures/temporal-and-events/epidemic_simulation.html">Epidemic simulation (SIR, SIS, SEIR)</a></td><td><a href="../measures/temporal-and-events/epidemic_simulation.html#epidemic_sis_simulation">SIS in continuous time</a></td><td><a class="st st-t st-nj" href="../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td><code>Gillespie_simple_contagion</code></td><td>Not judged yet: the tool is run for this measure, and its values are still to be judged. <a href="../measures/temporal-and-events/epidemic_simulation.html#why-epidemic_sis_simulation-eon">details</a></td></tr></tbody></table></div>

## Findings

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../findings.html#f300">F300</a></td><td>defect</td><td>Gillespie_simple_contagion fails with TypeError as soon as the transmission carries a weight</td></tr></tbody></table></div>
{% endraw %}
