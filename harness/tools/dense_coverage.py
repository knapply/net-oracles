#!/usr/bin/env python3
"""How many groups the `dense` check of runner/layers.py decides, tool by tool, on the lane
fixtures (the evidence of harness/randomized.md, "Leiden: three sources, judged on the guarantees
and the objective").

    python3 harness/tools/dense_coverage.py TOOL[,TOOL...] OBJECTIVE RESOLUTION u|w
    e.g. python3 harness/tools/dense_coverage.py ig_leiden,leidenalg,nk_leiden modularity 1.0 u
         python3 harness/tools/dense_coverage.py nx_leiden,ig_louvain modularity 1.0 u

For each lane fixture and each tool of harness/tools/seed_laws.py it takes the partitions of seeds
0..SEEDS-1 (environment SEEDS, default 40) and counts the groups: `dense` and `not dense` (decided),
`open` (not decided), `subsets` (the groups of at most 12 nodes, which the subsets alone decide),
and `not dense, large` (groups of more than 12 nodes decided not dense). Every tree the search
returns is checked by layers.dense_tree_problem; the longest time one group took is printed.

Not run by any job: a research tool whose output the text cites.
"""
import collections
import os
import sys
import time

os.environ.setdefault("SEEDS", "40")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seed_laws  # noqa: E402
from runner import layers  # noqa: E402

SEEDS = int(os.environ["SEEDS"])
SLACK = 1e-10


def main():
    tools, objective, res, weighted = sys.argv[1].split(","), sys.argv[2], float(sys.argv[3]), sys.argv[4] == "w"
    total = {t: collections.Counter() for t in tools}
    for gid, og in seed_laws.fixtures(weighted).items():
        g = layers.SimpleGraph.from_objects_graph(og, weighted)
        for tool in tools:
            c, cache, longest = collections.Counter(), {}, 0.0
            for s in range(SEEDS):
                try:
                    lab = [float(x) for x in seed_laws.TOOLS[tool](og, weighted, s, objective, res)]
                except Exception:           # a tool that refuses the input
                    c["refused"] += 1
                    continue
                for nodes in layers.groups_of(lab).values():
                    key = tuple(sorted(nodes))
                    if key not in cache:
                        t0 = time.monotonic()
                        ans, tree = layers.dense_tree(g, nodes, objective, res, SLACK)
                        longest = max(longest, time.monotonic() - t0)
                        if tree is not None:
                            why = layers.dense_tree_problem(g, nodes, tree, objective, res, SLACK)
                            assert not why, (gid, tool, why)
                        cache[key] = ans
                    ans = cache[key]
                    c["groups"] += 1
                    c["subsets"] += len(nodes) <= layers.DENSE_MAX
                    c[{True: "dense", False: "not dense", None: "open"}[ans]] += 1
                    c["not dense, large"] += ans is False and len(nodes) > layers.DENSE_MAX
            total[tool].update(c)
            print(f"{gid:24s} {tool:10s} {dict(sorted(c.items()))} longest {longest:.2f} s", flush=True)
    for tool in tools:
        c = total[tool]
        n = max(c["groups"], 1)
        print(f"{tool}: {dict(sorted(c.items()))}; the subsets alone decide {100 * c['subsets'] / n:.1f}%, "
              f"decided now {100 * (n - c['open']) / n:.1f}%")


if __name__ == "__main__":
    main()
