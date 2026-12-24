"""A check of a symmetric eigendecomposition that does not rely on the solver that made it.

The definition oracles of the spectrum and eigenvector entries take their eigenvalues from
numpy's symmetric eigensolver (LAPACK), and so, in the end, does every tool they are compared
with. Two sides that agree then show that they built the same matrix, not that the eigenvalues
are right. `certified_eigh` closes that: it returns the solver's eigenpairs only after bounding
their distance from the exact ones by matrix products alone.

The bound. Let M be symmetric, V the computed vectors (columns), L the computed values, and

    R = M V - V diag(L)        (the residuals)
    G = V'V - I                (the departure from orthonormality), g = ||G|| < 1.

Write V = Q P, Q orthogonal and P = (V'V)^(1/2) (polar decomposition), so ||P - I|| <= g and
||P^-1|| <= 1 / (1 - g). Then M Q = (V diag(L) + R) P^-1 gives

    Q'M Q = P diag(L) P^-1 + Q'R P^-1 = diag(L) + F,
    ||F|| <= (||R|| + 2 max|L| g) / (1 - g).

Q'M Q has the eigenvalues of M, so by Weyl's theorem the k-th smallest eigenvalue of M is within
||F|| of the k-th smallest of L: every eigenvalue, with its multiplicity, is certified to that
bound. The norms are taken as Frobenius norms (upper bounds of the spectral norms), and the
rounding of forming R and G in double precision, at most (n + 2) u (||M|| ||V|| + max|L| ||V||)
and (n + 2) u ||V||^2 in the same norms, is added. A solver that returned wrong values, or
vectors that are not eigenvectors, fails the bound whatever its own error estimate says.

For a simple eigenvalue whose distance to the rest of the spectrum is d, the angle between its
computed and exact vector is at most ||F|| / (d - ||F||) (Davis and Kahan).
"""
from __future__ import annotations

import numpy as np

U = 2.0 ** -53
# The certified bound must be below this multiple of the matrix's scale (its largest absolute
# row sum, at least 1) for the values to be written: a hundred times tighter than the entries'
# tolerances of 1e-9.
CERTIFIED = 1e-11


def eigen_bound(m: np.ndarray, vals: np.ndarray, vecs: np.ndarray) -> float:
    """The bound ||F|| above on every eigenvalue of the symmetric m, from its computed pairs;
    inf where the vectors are too far from orthonormal to bound anything."""
    n = m.shape[0]
    if n == 0:
        return 0.0
    r = m @ vecs - vecs * vals
    g = vecs.T @ vecs - np.eye(n)
    top = float(np.abs(vals).max())
    nv = float(np.linalg.norm(vecs))
    nr = float(np.linalg.norm(r)) + (n + 2) * U * (float(np.linalg.norm(m)) + top) * nv
    ng = float(np.linalg.norm(g)) + (n + 2) * U * nv * nv
    if not ng < 0.5:
        return float("inf")
    return (nr + 2 * top * ng) / (1 - ng)


def certified_eigh(m: np.ndarray):
    """(values ascending, vectors, bound) of the symmetric matrix m from numpy.linalg.eigh, or a
    RuntimeError when the bound exceeds CERTIFIED times the matrix's scale: an eigenvalue that is
    not certified is not written."""
    vals, vecs = np.linalg.eigh(m)
    bound = eigen_bound(m, vals, vecs)
    scale = max(1.0, float(np.abs(m).sum(axis=1).max(initial=0.0)))
    if not bound <= CERTIFIED * scale:
        raise RuntimeError(f"eigenvalues of a {m.shape[0]} x {m.shape[0]} matrix certified only to {bound:.3g} "
                           f"(scale {scale:.3g}): not written")
    return vals, vecs, bound


def certified_eigvalsh(m: np.ndarray) -> np.ndarray:
    """numpy.linalg.eigvalsh(m), returned once certified_eigh's bound covers it: the values-only
    driver may differ from the certified values in the last bits, and that difference is added."""
    vals = np.linalg.eigvalsh(m)
    cert, _vecs, bound = certified_eigh(m)
    scale = max(1.0, float(np.abs(m).sum(axis=1).max(initial=0.0)))
    total = bound + float(np.abs(vals - cert).max(initial=0.0))
    if not total <= CERTIFIED * scale:
        raise RuntimeError(f"eigenvalues certified only to {total:.3g} (scale {scale:.3g}): not written")
    return vals
