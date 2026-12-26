---
title: "Statistical backbone extraction"
layout: default
parent: "Data transforms"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Statistical backbone extraction {#concept-top}

Family: [Data transforms](index.html). Subfamily: Sparsification and backbones. Concept id: `statistical_backbone`. 12 measures.

## Definition {#concept-definition}



*Definition not yet written.* The sources list thirteen backbone-extraction procedures (SDSM, FDSM, BiCM, fixed row/column/fill, disparity filter, LANS, MLF, fastball) as documented-only entries by name; none of the original papers is among the checked sources, so no formula is written.

## Variants {#concept-variants}

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th></tr></thead><tbody><tr><td><a href="#cat_backbone">Backbone</a></td><td><code>cat_backbone</code></td><td>1</td></tr><tr><td><a href="#backbone_extraction">Backbone extraction (SDSM/BiCM, FDSM, fixed-row/column/fill)</a></td><td><code>backbone_extraction</code></td><td>1</td></tr><tr><td><a href="#cat_bicm">Bicm</a></td><td><code>cat_bicm</code></td><td>1</td></tr><tr><td><a href="#cat_disparity">Disparity</a></td><td><code>cat_disparity</code></td><td>1</td></tr><tr><td><a href="#cat_fastball">Fastball</a></td><td><code>cat_fastball</code></td><td>1</td></tr><tr><td><a href="#cat_fdsm">Fdsm</a></td><td><code>cat_fdsm</code></td><td>1</td></tr><tr><td><a href="#cat_fixedcol">Fixedcol</a></td><td><code>cat_fixedcol</code></td><td>1</td></tr><tr><td><a href="#cat_fixedfill">Fixedfill</a></td><td><code>cat_fixedfill</code></td><td>1</td></tr><tr><td><a href="#cat_fixedrow">Fixedrow</a></td><td><code>cat_fixedrow</code></td><td>1</td></tr><tr><td><a href="#cat_lans">Lans</a></td><td><code>cat_lans</code></td><td>1</td></tr><tr><td><a href="#cat_mlf">Mlf</a></td><td><code>cat_mlf</code></td><td>1</td></tr><tr><td><a href="#cat_sdsm">Sdsm</a></td><td><code>cat_sdsm</code></td><td>1</td></tr></tbody></table></div>

## Backbone {#cat_backbone}

Measure id: `cat_backbone`. Original family: Graph theory and combinatorics.

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/bct.html">BCT (Octave)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_backbone-bct">details</a></td><td><code>backbone_wu</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_backbone-bct"></a>**[BCT (Octave)](../../tools/bct.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. BCT (Octave) 2019-03-03 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: bctpy public functions (the Python port of the Brain Connectivity Toolbox function set).

**Tools cited:** [rubinov2010complex](../../references.html#rubinov2010complex)

## Backbone extraction (SDSM/BiCM, FDSM, fixed-row/column/fill) {#backbone_extraction}

Measure id: `backbone_extraction`. Original family: Two-mode and bipartite.

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/backbone.html">backbone</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-backbone_extraction-backbone">details</a></td><td></td><td>documentation</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-backbone_extraction-backbone"></a>**[backbone](../../tools/backbone.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. backbone 3.0.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: CRAN reference manual of backbone 3.0.4: help topics.

**Tools cited:** [tool_backbone](../../references.html#tool_backbone)

## Bicm {#cat_bicm}

Measure id: `cat_bicm`. Original family: Graph theory and combinatorics.

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/backbone.html">backbone</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_bicm-backbone">details</a></td><td><code>bicm</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_bicm-backbone"></a>**[backbone](../../tools/backbone.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. backbone 3.0.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: CRAN reference manual of backbone 3.0.4: help topics.

**Tools cited:** [tool_backbone](../../references.html#tool_backbone)

## Disparity {#cat_disparity}

Measure id: `cat_disparity`. Original family: Graph theory and combinatorics.

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/backbone.html">backbone</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_disparity-backbone">details</a></td><td><code>disparity</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_disparity-backbone"></a>**[backbone](../../tools/backbone.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. backbone 3.0.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: CRAN reference manual of backbone 3.0.4: help topics.

**Tools cited:** [tool_backbone](../../references.html#tool_backbone)

## Fastball {#cat_fastball}

Measure id: `cat_fastball`. Original family: Graph theory and combinatorics.

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/backbone.html">backbone</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_fastball-backbone">details</a></td><td><code>fastball</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_fastball-backbone"></a>**[backbone](../../tools/backbone.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. backbone 3.0.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: CRAN reference manual of backbone 3.0.4: help topics.

**Tools cited:** [tool_backbone](../../references.html#tool_backbone)

## Fdsm {#cat_fdsm}

Measure id: `cat_fdsm`. Original family: Graph theory and combinatorics.

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/backbone.html">backbone</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_fdsm-backbone">details</a></td><td><code>fdsm</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_fdsm-backbone"></a>**[backbone](../../tools/backbone.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. backbone 3.0.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: CRAN reference manual of backbone 3.0.4: help topics.

**Tools cited:** [tool_backbone](../../references.html#tool_backbone)

## Fixedcol {#cat_fixedcol}

Measure id: `cat_fixedcol`. Original family: Graph theory and combinatorics.

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/backbone.html">backbone</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_fixedcol-backbone">details</a></td><td><code>fixedcol</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_fixedcol-backbone"></a>**[backbone](../../tools/backbone.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. backbone 3.0.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: CRAN reference manual of backbone 3.0.4: help topics.

**Tools cited:** [tool_backbone](../../references.html#tool_backbone)

## Fixedfill {#cat_fixedfill}

Measure id: `cat_fixedfill`. Original family: Graph theory and combinatorics.

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/backbone.html">backbone</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_fixedfill-backbone">details</a></td><td><code>fixedfill</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_fixedfill-backbone"></a>**[backbone](../../tools/backbone.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. backbone 3.0.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: CRAN reference manual of backbone 3.0.4: help topics.

**Tools cited:** [tool_backbone](../../references.html#tool_backbone)

## Fixedrow {#cat_fixedrow}

Measure id: `cat_fixedrow`. Original family: Graph theory and combinatorics.

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/backbone.html">backbone</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_fixedrow-backbone">details</a></td><td><code>fixedrow</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_fixedrow-backbone"></a>**[backbone](../../tools/backbone.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. backbone 3.0.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: CRAN reference manual of backbone 3.0.4: help topics.

**Tools cited:** [tool_backbone](../../references.html#tool_backbone)

## Lans {#cat_lans}

Measure id: `cat_lans`. Original family: Graph theory and combinatorics.

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/backbone.html">backbone</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_lans-backbone">details</a></td><td><code>lans</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_lans-backbone"></a>**[backbone](../../tools/backbone.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. backbone 3.0.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: CRAN reference manual of backbone 3.0.4: help topics.

**Tools cited:** [tool_backbone](../../references.html#tool_backbone)

## Mlf {#cat_mlf}

Measure id: `cat_mlf`. Original family: Graph theory and combinatorics.

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/backbone.html">backbone</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_mlf-backbone">details</a></td><td><code>mlf</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_mlf-backbone"></a>**[backbone](../../tools/backbone.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. backbone 3.0.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: CRAN reference manual of backbone 3.0.4: help topics.

**Tools cited:** [tool_backbone](../../references.html#tool_backbone)

## Sdsm {#cat_sdsm}

Measure id: `cat_sdsm`. Original family: Graph theory and combinatorics.

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/backbone.html">backbone</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_sdsm-backbone">details</a></td><td><code>sdsm</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_sdsm-backbone"></a>**[backbone](../../tools/backbone.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. backbone 3.0.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: CRAN reference manual of backbone 3.0.4: help topics.

**Tools cited:** [tool_backbone](../../references.html#tool_backbone)
{% endraw %}
