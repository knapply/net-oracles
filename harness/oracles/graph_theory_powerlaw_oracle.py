#!/usr/bin/env python3
# oracle-env: powerlaw
"""Golden values from the powerlaw package (Alstott, Bullmore, and Plenz
2014) for power-law fits of degree distributions: the exponent, the
Kolmogorov-Smirnov distance and the cut-off. Inputs and encodings:
the candidate's adapter. The package is run as a black box with the exact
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


def fit(fx, xmin, discrete):
    positive = [x for x in degrees(fx) if x >= 1]
    if xmin and not any(x > xmin for x in positive):
        raise unit.Refused("no degree above the cut-off: the likelihood has no maximum")
    if not xmin and len(set(positive)) < 2:
        raise unit.Refused("no cut-off with two distinct degrees in its tail")
    kwargs = {"discrete": discrete, "verbose": False}
    if discrete:
        kwargs["estimate_discrete"] = False
    if xmin:
        kwargs["xmin"] = xmin
    return powerlaw.Fit(np.array(positive, dtype=float), **kwargs)


ATTRIBUTE = {"gt_plfit_alpha": "alpha", "gt_plfit_alpha_continuous": "alpha",
             "gt_plfit_distance": "D", "gt_plfit_xmin_bounded": "xmin", "gt_plfit_loglik": "loglik"}


def version() -> str:
    return f"powerlaw {powerlaw.__version__}"


def cell(variant, v, fx):
    e = v["params"]
    xmin = float(e["xmin"]) if e.get("xmin") else None
    result = fit(fx, xmin, e.get("discrete", True))
    attribute = ATTRIBUTE[variant]
    try:
        getattr(result.power_law, "alpha")
    except ValueError:
        # The tool finds no data in the fitted range (its own
        # xmin search leaves nothing above xmin): no value here.
        return None
    # Fitted parameters live on the power_law distribution; xmin
    # (and, in older releases, alpha) on the fit itself.
    if attribute == "loglik":
        # The log-likelihood of the tail at the fitted exponent: the sum of
        # the package's per-observation log-likelihoods over its own data.
        pl = result.power_law
        value = float(np.sum(pl.loglikelihoods(pl.data)))
    elif attribute == "D" or hasattr(result.power_law, attribute):
        value = getattr(result.power_law, attribute)
    else:
        value = getattr(result, attribute)
    if math.isnan(value):
        raise unit.Refused("the package returns nan")
    return [float(value)]


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
