#!/usr/bin/env python3
# oracle-env: powerlaw
"""Golden values from the powerlaw package (Alstott, Bullmore, and Plenz
2014) for power-law fits of degree distributions: the exponent, the
Kolmogorov-Smirnov distance and the cut-off. Inputs and encodings:
harness/manifest/graph_theory.yaml. The package is run as a black box with the exact
discrete maximum likelihood (`estimate_discrete=False`), not its
closed-form approximation.

    ~/oracle-envs/powerlaw/bin/python oracles/graph_theory_powerlaw_oracle.py
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

try:
    import numpy as np
    import powerlaw
except ImportError:  # the tool is not installed here
    print("powerlaw is not installed")
    sys.exit(3)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import unit  # noqa: E402

ORACLE = "powerlaw"
AREA = "graph_theory"


def degrees(fx):
    d = [0] * fx.n
    for a, b in zip(fx.src, fx.tgt):
        d[a] += 1
        d[b] += 1
    return d


def fit(positive, **kwargs):
    return powerlaw.Fit(np.array(positive, dtype=float), verbose=False, **kwargs)


def fixed_cut_off(positive, xmin, discrete):
    """The power law fitted at a given cut-off. The package looks for the exponent between 0 and 3
    unless it is told otherwise, and returns a point near 3 where the likelihood is largest further
    out, so it is given the range [1, 1000]."""
    kwargs = {"estimate_discrete": False} if discrete else {}
    return fit(positive, xmin=xmin, discrete=discrete,
               parameter_ranges={"alpha": [1.0, 1000.0]}, **kwargs).power_law


def bounded_cut_off(positive, alpha_max):
    """The package's cut-off among those whose exponent is at most alpha_max; refused where it says
    that no fit is in its range (its noise_flag). It turns down a fit within 0.01 of the end of the
    range, so a range that ends 0.01 above alpha_max keeps exactly the exponents up to alpha_max.
    Its search never tries the largest value of its range, by default the largest degree, and drops
    the next one as well; an open range leaves every degree but the largest. With two distinct
    degrees one cut-off is left, which the package fits but does not search."""
    kwargs = {"discrete": True, "estimate_discrete": False,
              "parameter_ranges": {"alpha": [1.0, alpha_max + 0.01]}}
    distinct = sorted(set(positive))
    if len(distinct) == 2:
        cut = float(distinct[0])
        flagged = fit(positive, xmin=cut, **kwargs).power_law.noise_flag
    else:
        result = fit(positive, xmin=(1.0, np.inf), **kwargs)
        flagged, cut = result.noise_flag, float(result.xmin)
    if flagged:
        raise unit.Refused("powerlaw flags that no fit is in its range (noise_flag)")
    return cut


def version() -> str:
    return f"powerlaw {powerlaw.__version__}"


def cell(variant, v, fx):
    e = v["params"]
    positive = [x for x in degrees(fx) if x >= 1]
    if e["fn"] == "gt_plfit_xmin":
        if len(set(positive)) < 2:
            raise unit.Refused("no cut-off with two distinct degrees in its tail")
        return [bounded_cut_off(positive, e["alpha_max"])]
    if not any(x > e["xmin"] for x in positive):
        raise unit.Refused("no degree above the cut-off: the likelihood has no maximum")
    law = fixed_cut_off(positive, float(e["xmin"]), e.get("discrete", True))
    if law.noise_flag:      # its optimizer did not end: the exponent and D = 1 it holds are no answer
        raise unit.Refused("powerlaw flags the fit as failed (noise_flag)")
    if e["fn"] == "gt_plfit_loglik":
        # The log-likelihood of the tail at the fitted exponent: the sum of the package's
        # per-observation log-likelihoods over its own data.
        value = float(np.sum(law.loglikelihoods(law.data)))
    else:
        value = float({"gt_plfit_alpha": law.alpha, "gt_plfit_distance": law.D}[e["fn"]])
    if math.isnan(value):
        raise unit.Refused("the package returns nan")
    return [value]


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
