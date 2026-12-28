---
title: "influenceR"
layout: default
parent: Tools
---

{% raw %}

# influenceR

<div class="table-wrapper"><table><thead><tr><th>Field</th><th>Value</th></tr></thead><tbody><tr><td>Identifier</td><td><code>influencer</code></td></tr><tr><td>Language</td><td>R</td></tr><tr><td>Version tested</td><td>0.1.5</td></tr><tr><td>License</td><td>GPL-2.0-or-later</td></tr><tr><td>Homepage</td><td><https://cran.r-project.org/package=influenceR></td></tr><tr><td>Role</td><td>run-not-compared</td></tr><tr><td>Citation</td><td><a href="../references.html#tool_influencer">tool_influencer</a></td></tr></tbody></table></div>

## How it was run

Called from R on igraph objects (harness/oracles/r\_influencer.R). No manifest entry names it, so none of its values is compared.

## Findings

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../findings.html#f076">F076</a></td><td>convention</td><td>influenceR betweenness counts each undirected pair twice, and bridging halves the published value</td></tr><tr><td><a href="../findings.html#f243">F243</a></td><td>defect</td><td>Burt's constraint multiplies the wrong tie strengths along indirect paths</td></tr></tbody></table></div>
{% endraw %}
