"""Which nonnegative eigenvectors a reducible nonnegative matrix has for its spectral radius.

For a nonnegative matrix A with spectral radius rho > 0, write the strongly connected classes
of its graph (an arc i -> j where A[i, j] > 0) and call a class tied when the Perron root of its
own block is rho. The nonnegative left eigenvectors of rho (x A = rho x, x >= 0) are the
nonnegative combinations of one vector per tied class from which no other tied class can be
reached (Frobenius 1912; Schneider, "The influence of the marked reduced graph of a
nonnegative matrix on the Jordan form and on related properties: a survey", Linear Algebra and
its Applications 84, 1986, Theorem 3.1, where such a class is called distinguished). The reason
in two lines: x_j = sum_i x_i A[i, j] / rho, so x is positive exactly on the nodes its class
reaches; on a class C it reaches, x_C (rho I - A_CC) is the inflow, which is nonnegative and
not zero, and that has a nonnegative solution only if the root of C is below rho.

So the nonnegative eigenvector is unique up to scale exactly when one tied class cannot reach
another tied class, however many classes are tied: two triangles apart have two such classes
and no unique vector, while the arcs 0 <-> 1, 1 -> 2, 2 <-> 3 have two tied classes of which
the first feeds the second, and the one nonnegative left eigenvector is (0, 0, 1, 1). That
vector is the Perron vector of the block of the nodes the last class reaches, in which that
class alone has root rho, and 0 on every other node.

For the eigenvector of the other side (A x = rho x) pass the transpose.
"""
from __future__ import annotations


def reached(a, start):
    """The nodes reached from the nodes of `start` along arcs i -> j with a[i, j] > 0, `start`
    included, sorted."""
    seen = set(start)
    stack = list(start)
    while stack:
        i = stack.pop()
        for j in range(a.shape[0]):
            if a[i, j] > 0 and j not in seen:
                seen.add(j)
                stack.append(j)
    return sorted(seen)


def final_classes(a, tied):
    """Of the tied classes (lists of nodes), those from which no other tied class is reached,
    each with the nodes it reaches: [(class, support)]. One entry: the nonnegative left
    eigenvector of rho is unique up to scale and positive exactly on `support`. More: it is
    not unique."""
    out = []
    for cls in tied:
        support = reached(a, cls)
        inside = set(support)
        if not any(other is not cls and other[0] in inside for other in tied):
            out.append((cls, support))
    return out
