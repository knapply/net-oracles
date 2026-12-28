---
title: "signnet"
layout: default
parent: Tools
---

{% raw %}

# signnet

<div class="table-wrapper"><table><thead><tr><th>Field</th><th>Value</th></tr></thead><tbody><tr><td>Identifier</td><td><code>signnet</code></td></tr><tr><td>Language</td><td>R</td></tr><tr><td>Version tested</td><td>1.1.0</td></tr><tr><td>License</td><td>MIT</td></tr><tr><td>Homepage</td><td><https://cran.r-project.org/package=signnet></td></tr><tr><td>Role</td><td>checked</td></tr><tr><td>Citation</td><td><a href="../references.html#tool_signnet">tool_signnet</a></td></tr></tbody></table></div>

## How it was run

Called from R on the signed simple graph of each fixture; installed into a private library for the run.

## Coverage

<div class="table-wrapper"><table><thead><tr><th>State</th><th>Measures</th></tr></thead><tbody><tr><td><a class="st st-t st-conv" href="../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>1</td></tr><tr><td><a class="st st-t st-docs" href="../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td>1</td></tr></tbody></table></div>

Every state other than checked, agrees has a reason, shown in the last column and in full on the measure's page. The states are defined on [How entries are labelled](../method.html).

## Measures

<div class="table-wrapper"><table><thead><tr><th>Family</th><th>Subfamily</th><th>Concept</th><th>Measure (variant)</th><th>State</th><th>API names</th><th>Why, if not agrees, and any step before the comparison</th></tr></thead><tbody><tr><td>Signed and multilayer</td><td>Signed networks</td><td><a href="../measures/signed-and-multilayer/pn_centrality.html">Positive-negative centrality</a></td><td><a href="../measures/signed-and-multilayer/pn_centrality.html#pn_centrality">Positive-negative centrality (signed ties)</a></td><td><a class="st st-t st-conv" href="../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td></td><td>Different convention (direction): On a directed network signnet solves another system of equations: a node's value for sent ties is built from the values for received ties of the nodes it sends to, and back (F162). <a href="../measures/signed-and-multilayer/pn_centrality.html#why-pn_centrality-signnet">details</a></td></tr><tr><td>Signed and multilayer</td><td>Signed networks</td><td><a href="../measures/signed-and-multilayer/structural_balance.html">Structural balance and frustration</a></td><td><a href="../measures/signed-and-multilayer/structural_balance.html#signed_balance">Structural balance, frustration index, signed blockmodels</a></td><td><a class="st st-t st-docs" href="../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="../measures/signed-and-multilayer/structural_balance.html#why-signed_balance-signnet">details</a></td></tr></tbody></table></div>

## Findings

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../findings.html#f162">F162</a></td><td>convention</td><td>pn_index on a directed graph couples sent and received ties</td></tr></tbody></table></div>
{% endraw %}
