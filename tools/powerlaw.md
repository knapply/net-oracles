---
title: "powerlaw"
layout: default
parent: Tools
---

{% raw %}

# powerlaw

<div class="table-wrapper"><table><thead><tr><th>Field</th><th>Value</th></tr></thead><tbody><tr><td>Identifier</td><td><code>powerlaw</code></td></tr><tr><td>Language</td><td>Python</td></tr><tr><td>Version tested</td><td>2.0.0</td></tr><tr><td>License</td><td>MIT</td></tr><tr><td>Homepage</td><td><https://pypi.org/project/powerlaw/></td></tr><tr><td>Role</td><td>checked</td></tr><tr><td>Citation</td><td><a href="../references.html#alstott2014powerlaw">alstott2014powerlaw</a></td></tr></tbody></table></div>

## How it was run

Imported in CPython and given the degrees of a network as a list; the exact maximum likelihood of the discrete power law (estimate\_discrete=False), not its closed-form approximation.

## Coverage

<div class="table-wrapper"><table><thead><tr><th>State</th><th>Measures</th></tr></thead><tbody><tr><td><a class="st st-t st-defect" href="../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a></td><td>1</td></tr></tbody></table></div>

Every state other than checked, agrees has a reason, shown in the last column and in full on the measure's page. The states are defined on [How entries are labelled](../method.html).

## Measures

<div class="table-wrapper"><table><thead><tr><th>Family</th><th>Subfamily</th><th>Concept</th><th>Measure (variant)</th><th>State</th><th>API names</th><th>Why, if not agrees, and any step before the comparison</th></tr></thead><tbody><tr><td>Statistical fitting</td><td>Model fitting</td><td><a href="../measures/statistical-fitting/power_law_fit.html">Power-law fit of a degree distribution</a></td><td><a href="../measures/statistical-fitting/power_law_fit.html#power_law_fit">Power-law fit of a degree distribution</a></td><td><a class="st st-t st-defect" href="../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a></td><td><code>powerlaw.Fit</code></td><td>Wrong on some inputs: the Kolmogorov-Smirnov distance D leaves out the gap at the data points, so it can be too small and the cut-off chosen by it another one (F371). <a href="../measures/statistical-fitting/power_law_fit.html#why-power_law_fit-powerlaw">details</a></td></tr></tbody></table></div>

## Findings

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../findings.html#f371">F371</a></td><td>defect</td><td>the Kolmogorov-Smirnov distance D leaves out the gap at the data points, so it can be too small and the cut-off chosen by it another one</td></tr></tbody></table></div>
{% endraw %}
