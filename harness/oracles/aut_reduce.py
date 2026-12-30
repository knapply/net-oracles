"""What the automorphism oracles share: the seeded relabelings, the reversed and the perturbed network, the node
colours that the manifest names, and the form of the answers. What nauty is given is in nauty_reduce.py; the definition oracle
works on count matrices, and the NetworkX oracle on graphs of its own."""

from __future__ import annotations


def user_colors(n: int, kind: str) -> list[int]:
    return [0] * n if kind == "none" else [v % 2 for v in range(n)]


def first_appearance(labels) -> list[int]:
    seen: dict = {}
    return [seen.setdefault(x, len(seen)) for x in labels]


def limbs16(value: int) -> list[int]:
    out = []
    while value:
        out.append(value & 0xFFFF)
        value >>= 16
    return out or [1]


def relabeled(n: int, pairs, directed: bool, seed: str):
    """Nodes renamed by a seeded shuffle, edges shuffled and (undirected) flipped:
    returns (perm, pairs) with perm[v] the new name of node v."""
    import random
    rng = random.Random(seed)
    perm = list(range(n))
    rng.shuffle(perm)
    out = []
    for a, b in pairs:
        a, b = perm[a], perm[b]
        if not directed and rng.random() < 0.5:
            a, b = b, a
        out.append((a, b))
    rng.shuffle(out)
    return perm, out


def rev_pairs(n: int, pairs):
    return list(range(n - 1, -1, -1)), [(n - 1 - a, n - 1 - b) for a, b in pairs][::-1]


def perturbed_pairs(n: int, pairs):
    return list(range(n)), list(pairs)[1:] + [(0, n - 1)]
