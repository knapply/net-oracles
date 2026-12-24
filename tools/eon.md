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

## Findings

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../findings.html#f300">F300</a></td><td>defect</td><td>Gillespie_simple_contagion fails with TypeError as soon as the transmission carries a weight</td></tr></tbody></table></div>
{% endraw %}
