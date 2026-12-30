"""What a search for shortest paths costs in fractions, told before it is made (core_definition_oracle.py, partitions_exact.py)."""
from __future__ import annotations

import heapq

MOST = 6_000_000_000            # betweenness: 10 to 25 s
WORK_OF_A_SUM = 1000            # a sum of two short fractions, in the same unit


def of_searches(adj) -> int:
    """What the distances from every node cost where the lengths have no common unit (reciprocals of many weights, each of which
    brings a denominator of its own), told before any is made: a distance over h edges has up to h times the digits of a
    length, and is added and compared once an arc and once a node between. The h are those of a search in double precision.
    In products of two numbers of 64 bits, which the cost of a sum in fractions goes with."""
    bits = max((x.numerator.bit_length() + x.denominator.bit_length() for row in adj for _, x in row), default=0)
    near = [[(b, float(x)) for b, x in row] for row in adj]
    work = 0
    for s in range(len(adj)):
        far, heap, done = {s: 0.0}, [(0.0, 0, s)], set()
        while heap:
            d, h, v = heapq.heappop(heap)
            if v in done:
                continue
            done.add(v)
            work += (h + len(near[v])) * (WORK_OF_A_SUM + ((h * bits) ** 2 >> 12))
            for w, length in near[v]:
                if w not in far or d + length < far[w]:
                    far[w] = d + length
                    heapq.heappush(heap, (far[w], h + 1, w))
        if work > MOST:
            break
    return work
