#!/usr/bin/env python3
"""Golden values from NetworkX (Hagberg, Schult, and Swart 2008) for
manifest/generators_ext.yaml (encodings in the area's definition oracle, case
tables and node numbering in derived/generators_ext.py): the named graph
generators, Pruefer coding, graphicality tests, complement and the four graph
products. The lattices label nodes by pairs; the integer is the rank of the
pair in lexicographic order.

    python3 oracles/generators_ext_networkx_oracle.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import networkx as nx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import unit  # noqa: E402
from derived import generators_ext as D  # noqa: E402

ORACLE = "networkx"
AREA = "generators_ext"


def relabel_ranks(g):
    """Integer graph with the nodes numbered by the rank of their label."""
    order = {node: i for i, node in enumerate(sorted(g.nodes))}
    return g.number_of_nodes(), [(order[a], order[b]) for a, b in g.edges()]


def from_graph(g, directed=False):
    nodes, edges = relabel_ranks(g)
    return D.pack(nodes, D.normalize(edges, directed))


def nx_graph(n, edges, directed):
    g = nx.DiGraph() if directed else nx.Graph()
    g.add_nodes_from(range(n))
    g.add_edges_from(edges)
    return g


def product(op, first, second):
    (na, ea, da), (nb, eb, db) = D.graph(first), D.graph(second)
    g, h = nx_graph(na, ea, da), nx_graph(nb, eb, db)
    f = {0: nx.cartesian_product, 1: nx.tensor_product, 2: nx.strong_product,
         3: nx.lexicographic_product}[op]
    p = f(g, h)
    edges = [(a[0] * nb + a[1], b[0] * nb + b[1]) for a, b in p.edges()]
    return D.pack(na * nb, D.normalize(edges, da))


def compute(params):
    fn, family = params["fn"], params.get("family")
    out = []
    if family == "windmill":
        for copies, size in D.WINDMILL:
            out += from_graph(nx.windmill_graph(copies, size))
    elif family == "binomial_tree":
        for order in D.BINOMIAL_TREE:
            out += from_graph(nx.binomial_tree(order))
    elif family == "interval":
        for case in D.INTERVAL:
            g = nx.interval_graph(case)
            ranks = {iv: i for i, iv in enumerate(sorted(case))}
            out += D.pack(len(case), D.normalize([(ranks[a], ranks[b]) for a, b in g.edges()],
                                                 False))
    elif family == "navigable_small_world":
        for n, p, dim in D.NAVIGABLE_EXACT:
            g = nx.navigable_small_world_graph(n, p=p, q=0, r=2, dim=dim)
            out += from_graph(g, directed=True)
    elif family == "barbell":
        for m1, m2 in D.BARBELL:
            out += from_graph(nx.barbell_graph(m1, m2))
    elif family == "lollipop":
        for m, n in D.LOLLIPOP:
            out += from_graph(nx.lollipop_graph(m, n))
    elif family == "generalized_petersen":
        for n, k in D.PETERSEN:
            out += from_graph(nx.generalized_petersen_graph(n, k))
    elif family == "turan":
        for n, r in D.TURAN:
            out += from_graph(nx.turan_graph(n, r))
    elif family == "lcf":
        for n, shifts, repeats in D.LCF:
            out += from_graph(nx.LCF_graph(n, shifts, repeats))
    elif family == "dgm":
        for g in D.DGM:
            out += from_graph(nx.dorogovtsev_goltsev_mendes_graph(g))
    elif family == "hexagonal":
        for m, n, periodic in D.HEXAGONAL:
            out += from_graph(nx.hexagonal_lattice_graph(m, n, periodic=periodic,
                                                         with_positions=False))
    elif family == "triangular":
        for m, n, periodic in D.TRIANGULAR:
            out += from_graph(nx.triangular_lattice_graph(m, n, periodic=periodic,
                                                          with_positions=False))
    elif family == "prufer_decode":
        for sequence in D.PRUFER_DECODE:
            out += from_graph(nx.from_prufer_sequence(sequence))
    elif family == "prufer_encode":
        for sequence in D.PRUFER_ENCODE:
            sequence = list(nx.to_prufer_sequence(nx.from_prufer_sequence(sequence)))
            out += [(len(sequence),)] + [(int(v),) for v in sequence]
    elif family == "graphical":
        for sequence in D.GRAPHICAL:
            eg, hh = nx.is_graphical(sequence, "eg"), nx.is_graphical(sequence, "hh")
            assert eg == hh
            out.append((int(eg),))
    elif family == "havel_hakimi":
        for sequence in D.realization_cases(family):
            g = nx.havel_hakimi_graph(sequence)
            out.append(D.realization_checks(sequence, g.number_of_nodes(), list(g.edges()), False))
    elif family == "kleitman_wang":
        for inn, outd in D.realization_cases(family):
            g = nx.directed_havel_hakimi_graph(inn, outd)
            out.append(D.realization_checks((inn, outd), g.number_of_nodes(), list(g.edges()), True))
    elif family == "digraphical":
        for inn, outd in D.DIGRAPHICAL:
            out.append((int(nx.is_digraphical(inn, outd)),))
    elif family == "complement":
        for name, loops in D.COMPLEMENT:
            if bool(loops) != bool(params.get("loops", False)):
                continue
            n, edges, directed = D.graph(name)
            out += from_graph(nx.complement(nx_graph(n, edges, directed)), directed)
    elif family == "product":
        for first, second in D.PRODUCT_PAIRS:
            if D.graph(first)[2] == D.graph(second)[2]:
                out += product(params["op"], first, second)
    else:
        raise ValueError(family or fn)
    return out


def version() -> str:
    return f"networkx {nx.__version__}"


def cell(variant, spec, fx):
    o = spec["oracles"][ORACLE]
    if "only_on" in o and fx.name not in o["only_on"]:
        return None
    return compute(spec["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
