---
title: "concorR"
layout: default
parent: Tools
---

{% raw %}

# concorR

<div class="table-wrapper"><table><thead><tr><th>Field</th><th>Value</th></tr></thead><tbody><tr><td>Identifier</td><td><code>concorr</code></td></tr><tr><td>Language</td><td>R</td></tr><tr><td>Version tested</td><td>0.2.1</td></tr><tr><td>License</td><td>GPL (&gt;= 2)</td></tr><tr><td>Homepage</td><td><https://cran.r-project.org/package=concorR></td></tr><tr><td>Role</td><td>checked</td></tr><tr><td>Citation</td><td><a href="../references.html#tool_concorr">tool_concorr</a></td></tr></tbody></table></div>

## How it was run

Called from R on the 0/1 matrix of each fixture, as a black box.

## Coverage

<div class="table-wrapper"><table><thead><tr><th>State</th><th>Measures</th></tr></thead><tbody><tr><td><a class="st st-t st-defect" href="../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a></td><td>1</td></tr></tbody></table></div>

Every state other than checked, agrees has a reason, shown in the last column and in full on the measure's page. The states are defined on [How entries are labelled](../method.html).

## Measures

<div class="table-wrapper"><table><thead><tr><th>Family</th><th>Subfamily</th><th>Concept</th><th>Measure (variant)</th><th>State</th><th>API names</th><th>Why, if not agrees, and any step before the comparison</th></tr></thead><tbody><tr><td>Roles and positions</td><td>Blockmodels</td><td><a href="../measures/roles-and-positions/concor.html">CONCOR</a></td><td><a href="../measures/roles-and-positions/concor.html#concor">Concor</a></td><td><a class="st st-t st-defect" href="../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a></td><td></td><td>Wrong on some inputs: concor returns no block for the nodes whose correlation with the first node is missing (F160). <a href="../measures/roles-and-positions/concor.html#why-concor-concorr">details</a></td></tr></tbody></table></div>

## Findings

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../findings.html#f160">F160</a></td><td>defect</td><td>concor returns no block for the nodes whose correlation with the first node is missing</td></tr><tr><td><a href="../findings.html#f161">F161</a></td><td>convention</td><td>A correlation that does not exist is kept missing and left out of the later correlations; only isolates are set apart</td></tr></tbody></table></div>
{% endraw %}
