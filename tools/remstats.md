---
title: "remstats / remify"
layout: default
parent: Tools
---

{% raw %}

# remstats / remify

<div class="table-wrapper"><table><thead><tr><th>Field</th><th>Value</th></tr></thead><tbody><tr><td>Identifier</td><td><code>remstats</code></td></tr><tr><td>Language</td><td>R</td></tr><tr><td>Version tested</td><td>remstats 4.1.0, remstimate 3.1.0, remify 4.1.0</td></tr><tr><td>License</td><td>see package DESCRIPTION</td></tr><tr><td>Homepage</td><td><https://cran.r-project.org/package=remstats></td></tr><tr><td>Role</td><td>checked</td></tr><tr><td>Citation</td><td><a href="../references.html#arena2026remstats">arena2026remstats</a></td></tr></tbody></table></div>

## How it was run

Called from R on relational event sequences.

## Coverage

<div class="table-wrapper"><table><thead><tr><th>State</th><th>Measures</th></tr></thead><tbody><tr><td><a class="st st-t st-conv" href="../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>1</td></tr><tr><td><a class="st st-t st-defect" href="../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a></td><td>1</td></tr></tbody></table></div>

Every state other than checked, agrees has a reason, shown in the last column and in full on the measure's page. The states are defined on [How entries are labelled](../method.html).

## Measures

<div class="table-wrapper"><table><thead><tr><th>Family</th><th>Subfamily</th><th>Concept</th><th>Measure (variant)</th><th>State</th><th>API names</th><th>Why, if not agrees, and any step before the comparison</th></tr></thead><tbody><tr><td>Temporal and events</td><td>Relational event models</td><td><a href="../measures/temporal-and-events/rem_fit.html">Relational event model fit</a></td><td><a href="../measures/temporal-and-events/rem_fit.html#rem_fit">Relational event model fit</a></td><td><a class="st st-t st-conv" href="../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td></td><td>Different convention (simultaneous events and the optimizer): Events at the same time enter the likelihood differently: the reference value gives each event a term of its own, remstimate (the package that fits the models of remstats) one term per time point (F093). <a href="../measures/temporal-and-events/rem_fit.html#why-rem_fit-remstats">details</a> Before comparing, our script takes a step (<code>rem_fit_decay</code>): divided by (ln 2 / 5) 2^(-1/5). remstats / remify itself returns coefficients for statistics whose weights lack the factor of the published decay.</td></tr><tr><td>Temporal and events</td><td>Relational event models</td><td><a href="../measures/temporal-and-events/rem_statistic.html">Relational event statistics</a></td><td><a href="../measures/temporal-and-events/rem_statistic.html#rem_statistic">Relational event statistics</a></td><td><a class="st st-t st-defect" href="../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a></td><td></td><td>Wrong on some inputs: recencyContinue leaves the first time point out of the history when events are simultaneous (F092). <a href="../measures/temporal-and-events/rem_statistic.html#why-rem_statistic-remstats">details</a> Before comparing, our script takes a step (<code>rem_inertia_decay</code>, <code>rem_receiver_in_decay</code>, <code>rem_sender_out_decay</code>, <code>rem_shared_out_decay</code>, <code>rem_shared_out_weighted_decay</code>, <code>rem_transitive_decay</code>): multiplied by (ln 2 / 5) 2^(-1/5). remstats / remify itself returns the statistic with weights that lack the factor of the published decay. Before comparing, our script takes a step (<code>rem_transitive_product_decay</code>): the matrix of recent events multiplied by (ln 2 / 5) 2^(-1/5) and then by itself. remstats / remify itself returns the matrix alone, with weights that lack this factor.</td></tr></tbody></table></div>

## Findings

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../findings.html#f092">F092</a></td><td>defect</td><td>recencyContinue leaves the first time point out of the history when events are simultaneous</td></tr><tr><td><a href="../findings.html#f093">F093</a></td><td>convention</td><td>remstimate's ordinal likelihood gives simultaneous events one normalizing term per time point</td></tr><tr><td><a href="../findings.html#f107">F107</a></td><td>limitation</td><td>Binary closure statistics with decay memory forget events whose decay weight underflows</td></tr><tr><td><a href="../findings.html#f250">F250</a></td><td>limitation</td><td>remstimate stops short of the maximum of its own likelihood on some event streams</td></tr></tbody></table></div>
{% endraw %}
