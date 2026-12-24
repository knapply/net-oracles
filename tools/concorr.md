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

## Findings

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../findings.html#f160">F160</a></td><td>defect</td><td>concor returns no block for the nodes whose correlation with the first node is missing</td></tr><tr><td><a href="../findings.html#f161">F161</a></td><td>convention</td><td>A correlation that does not exist is kept missing and left out of the later correlations; only isolates are set apart</td></tr></tbody></table></div>
{% endraw %}
