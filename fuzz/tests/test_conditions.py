"""fuzz/conditions.py: each condition that a line of silent.tsv or stops.tsv may name, on networks that meet it and that do not."""
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import conditions as c  # noqa: E402


def met(n, edges, weights=None, directed=False):
    return c.met(c.CONDITIONS, n, directed, edges, weights)


PATH, LOOP = [(0, 1), (1, 2)], [(0, 0)]
# condition: (networks that meet it, networks next to them that do not)
CASES = {
    "no_tie": ([(1, LOOP), (3, [])], [(2, [(0, 1)])]),
    "no_tie_first_bare": ([(1, []), (3, []), (2, [(1, 1)])], [(0, []), (3, PATH), (1, LOOP)]),
    "ties_on_one_side": ([(3, [(0, 2)])], [(3, PATH), (3, []), (1, LOOP)]),
    "all_weights_0": ([(3, PATH, [0, 0])], [(3, PATH, [0, 1]), (3, PATH), (3, [], [])]),
    "tie_weights_0": ([(2, [(0, 1), (0, 0)], [0, 5]), (1, LOOP, [2])], [(2, [(0, 1)], [1]), (2, [(0, 1)])]),
    "no_weight_above_0": ([(3, PATH, [0, -1])], [(3, PATH, [0, 1])]),
    "weights_sum_to_0": ([(3, PATH, [1, -1])], [(3, PATH, [1, -2])]),
    "edges_sum_to_0": ([(3, PATH, [1, -1])], [(3, [], []), (3, PATH, [1, 1])]),
    "pair_sums_to_0": ([(2, [(0, 1), (1, 0)], [1, -1])], [(3, PATH, [1, -1])]),
    "pair_sums_below_0": ([(2, [(0, 1), (1, 0)], [1, -3])], [(2, [(0, 1), (1, 0)], [-1, 3]), (2, [(0, 1)])]),
    "strength_0": ([(3, PATH, [1, -1])], [(3, PATH, [1, 1])]),
    "strength_below_0": ([(3, PATH, [1, -2])], [(3, PATH, [1, 1])]),
    "tie_weight_0": ([(3, PATH, [1, 0])], [(3, [*PATH, (0, 0)], [1, 1, 0])]),
    "tie_weight_below_0": ([(3, PATH, [1, -1])], [(3, [*PATH, (0, 0)], [1, 1, -1])]),
    "connected": ([(3, PATH), (1, [])], [(3, [(0, 1)]), (0, [])]),
    "apart_without_0": ([(3, PATH, [1, 0])], [(3, [*PATH, (2, 0)], [1, 0, 1]), (3, PATH, [1, 1])]),
    "triangle": ([(3, [*PATH, (2, 0)])], [(3, [*PATH, (2, 2)]), (4, [*PATH, (2, 3), (3, 0)])]),
    "reaches_at_0": ([(2, [(0, 1)], [0])], [(2, [(0, 1)], [1])]),
    "negative_closed_walk": ([(2, [(0, 1)], [-1]), (1, LOOP, [-1]), (2, [(0, 1), (1, 0)], [2, -3], True)],
                             [(2, [(0, 1)], [-1], True), (2, [(0, 1), (1, 0)], [2, -2], True)]),
    "negative_closed_walk_ties": ([(2, [(0, 1)], [-1])], [(1, LOOP, [-1])]),
    "negative_closed_walk_strength": ([(2, [(0, 1), (1, 0)], [2, -1], True)], [(2, [(0, 1), (1, 0)], [2, -3], True)]),
    "not_from_basal": ([(2, [(0, 1), (1, 0)], None, True), (2, [(0, 0), (0, 1)], None, True)], [(2, [(0, 1)], None, True), (2, [(0, 1)])]),
    "not_from_basal_ties": ([(2, [(0, 1), (1, 0)], None, True)], [(2, [(0, 0), (0, 1)], None, True)]),
    "not_from_basal_weighted": ([(2, [(0, 1), (1, 0)], [1, 2], True)], [(2, [(0, 1), (1, 0)], [1, 0], True)]),
    "returned_arc": ([(2, [(0, 1), (1, 0)], None, True)], [(2, [(0, 1), (0, 1)], None, True), (2, [(0, 1), (1, 0)])]),
    "acyclic": ([(3, PATH, None, True)], [(3, [*PATH, (2, 0)], None, True), (1, LOOP, None, True), (3, PATH)]),
    "nilpotent_iteration_unfinished": ([(3, PATH, None, True), (50, [(0, v) for v in range(1, 50)], None, True)],
                                       [(2050, [(0, v) for v in range(1, 2050)], None, True), (3, [], None, True), (3, PATH),
                                        (3, [*PATH, (2, 0)], None, True)]),
    "error_model_without_maximum": ([(5, [(v, c) for v in range(5) if v != c], None, True) for c in (0, 1, 2, 4)]
                                    + [(5, [(c, v) for v in range(5) if v != c], None, True) for c in (0, 1, 2, 4)]
                                    + [(5, [(0, 4), (0, 4), (1, 4), (2, 4), (3, 4), (2, 2)], None, True)],
                                    [(5, [(v, 3) for v in (0, 1, 2, 4)], None, True), (5, [(3, v) for v in (0, 1, 2, 4)], None, True),
                                     (5, [(4, 0), (4, 1), (4, 3)], None, True), (5, [(0, 1), (2, 1), (2, 3), (4, 3)], None, True), (5, [(0, 4), (1, 4), (3, 4)], None, True),
                                     (5, [(v, 4) for v in range(4)]), (5, [*((v, 4) for v in range(4)), (4, 0)], None, True), (3, [], None, True)]),
    # fifteen groups of three nodes, every two of different groups tied: 3^15 cliques of 15 nodes, and with fourteen 3^14 of 14
    "cliques_of_120_million_members": ([(45, [(a, b) for a in range(45) for b in range(a) if a // 3 != b // 3])],
                                       [(42, [(a, b) for a in range(42) for b in range(a) if a // 3 != b // 3]), (48, [(a, b) for a in range(48) for b in range(a)]), (0, [])]),
    # a star of 327 nodes, 327 without a tie, 327 all tied, 900 with two ties in three left out; a star of 326, a ring of 400,
    # a pair in two of 400 tied
    "clique_and_independent_set_of_327": ([(327, [(0, v) for v in range(1, 327)]), (327, []), (327, [(a, b) for a in range(327) for b in range(a)], None, True),
                                           (900, [(v, v + 1) for v in range(899) if v % 3 == 0], None, True)],
                                          [(326, [(0, v) for v in range(1, 326)]), (400, [(v, (v + 1) % 400) for v in range(400)]),
                                           (400, [(a, b) for a in range(400) for b in range(a) if random.Random(a * 400 + b).random() < 0.5]), (0, [])]),
    # 92 nodes and 2,476 edges: 4,951 events, 8,372 pairs, two types (82.9 million); 66 nodes and 3,542 arcs (60.8 million); the same without
    # types would be 41.5 million, as 92 nodes and 1,238 edges are with them; loops are no events
    "typed_event_numbers_of_60_million": ([(92, [(a, b) for a in range(92) for b in range(a)][:2476]),
                                           (66, [(a, b) for a in range(66) for b in range(66) if a != b][:3542], None, True)],
                                          [(92, [(a, b) for a in range(92) for b in range(a)][:1238]), (92, [(0, 0)] * 9000), (0, [])]),
    # two pairs tied both ways and an arc from one to the other (s014_mutual of seed 20261230400), two rings of three and an arc,
    # three pairs in a row; the pairs without the arc, one part larger than the other, a path, a ring, the same without directions
    "leading_parts_in_a_row": ([(5, [(4, 0), (0, 4), (3, 1), (1, 3), (3, 4)], None, True),
                                (6, [(0, 1), (1, 2), (2, 0), (3, 4), (4, 5), (5, 3), (3, 0)], None, True),
                                (6, [(0, 1), (1, 0), (2, 3), (3, 2), (4, 5), (5, 4), (2, 0), (4, 2)], None, True)],
                               [(5, [(4, 0), (0, 4), (3, 1), (1, 3)], None, True),
                                (5, [(4, 0), (0, 4), (3, 1), (1, 3), (3, 4), (0, 2), (2, 0), (4, 2), (2, 4)], None, True),
                                (3, PATH, None, True), (3, [*PATH, (2, 0)], None, True), (5, [(4, 0), (0, 4), (3, 1), (1, 3), (3, 4)]),
                                (5, [(4, 0), (0, 4), (0, 4), (3, 1), (1, 3), (3, 4)], None, True), (0, [], None, True)]),
    # 100 nodes, 93 % of the pairs tied without a pattern; half of them; 90 nodes and a pattern whose 18 cliques are counted; all tied; 45 pairs left out: 2^45 cliques
    "dense_beyond_counting": ([(102, [(a, b) for a in range(100) for b in range(a) if pow(a * b + 7, 3, 1009) % 11])],
                              [(100, [(a, b) for a in range(100) for b in range(a) if pow(a * b + 7, 3, 1009) % 2]),
                               (90, [(a, b) for a in range(90) for b in range(a) if (a * a + b * b + a * b) % 5]),
                               (90, [(a, b) for a in range(90) for b in range(a)]), (90, [(a, b) for a in range(90) for b in range(a) if a != b + 45]),
                               (2, [(0, 1)]), (1, LOOP), (0, [])]),
    # 220 nodes, four in five of the pairs tied without a pattern; half of the pairs of 100; all of 90; 45 pairs left out of them
    "cliques_beyond_counting": ([(220, [(a, b) for a in range(220) for b in range(a) if pow(a * b + 7, 3, 1009) % 5])],
                                [(100, [(a, b) for a in range(100) for b in range(a) if pow(a * b + 7, 3, 1009) % 2]),
                                 (90, [(a, b) for a in range(90) for b in range(a)]), (90, [(a, b) for a in range(90) for b in range(a) if a != b + 45]),
                                 (2, [(0, 1)]), (1, LOOP), (0, [])]),
    # all 66 ties among 12 nodes, 10 ways on at each; the 132 arcs; two sets of 8 nodes that share one, 6 ways on at each; ten nodes' arcs; 66 arcs without a cycle
    "ways_round_2_36": ([(13, [(a, b) for a in range(12) for b in range(a)] + [(0, 12)]), (12, [(a, b) for a in range(12) for b in range(12) if a != b], None, True)],
                        [(15, [(a, b) for a in range(8) for b in range(a)] + [(a, b) for a in range(7, 15) for b in range(7, a)]),
                         (10, [(a, b) for a in range(10) for b in range(10) if a != b] * 3, None, True), (12, [(a, b) for a in range(12) for b in range(a)], None, True),
                         (90, [(k, k + 1) for k in range(89)]), (3, []), (0, [])]),
    # all arcs among 26 nodes but one, 649; 552 among 24 and 552 among 24 others, joined one way; 1,225 arcs without a cycle; an undirected network
    "strong_part_of_500_arcs": ([(25, [(a, b) for a in range(24) for b in range(24) if a != b and (a, b) != (3, 4)] + [(0, 24)], None, True)],     # 551
                                [(220, [(k, (k + d) % 220) for k in range(220) for d in (1, 2, 5)], None, True),        # 660, three a node
                                 (24, [(a, b) for a in range(24) for b in range(24) if a != b and {a, b} != {3, 4}], None, True),       # 550, all both ways
                                 (24, [(a, b) for a in range(24) for b in range(24) if a != b], None, True),
                                 (23, [(a, b) for a in range(23) for b in range(23) if a != b and not (a < 7 and b == a + 1)], None, True),        # 499
                                 (0, [], None, True)]),
    "strong_part_of_620_arcs": ([(27, [(a, b) for a in range(26) for b in range(26) if a != b and (a, b) != (3, 4)] + [(0, 26)], None, True),
                                 (26, [(a, b) for a in range(26) for b in range(26) if a != b and {a, b} != {3, 4}], None, True)],       # 648, all both ways
                                [(220, [(k, (k + d) % 220) for k in range(220) for d in (1, 2, 5)], None, True),
                                 (48, [(a, b) for a in range(48) for b in range(48) if a != b and (a // 24 == b // 24 or a < b and a % 9 == 0)], None, True),
                                 (50, [(a, b) for a in range(50) for b in range(a)], None, True), (50, [(a, b) for a in range(50) for b in range(a)]), (0, [], None, True),
                                 (25, [(a, b) for a in range(25) for b in range(25) if (a, b) != (3, 4)], None, True),
                                 (30, [(a, b) for a in range(30) for b in range(30) if a != b], None, True),       # complete
                                 (31, [(a, b) for a in range(30) for b in range(30) if a != b] + [(0, 30)], None, True)]),
    # 8 even nodes and 7 odd ones without an edge; as many of each; an odd number of nodes; too few of them
    "isolates_change_parity": ([(24, [(1, 3), (3, 5), (5, 7), (7, 9), (9, 0), (0, 2), (2, 4), (4, 1)])],
                               [(24, [(0, 1), (2, 3), (4, 5)]), (23, [(1, 3), (3, 5)]), (8, [(0, 2), (2, 1)]), (3, [])]),
    "mean_degree_over_80": ([(90, [(a, b) for a in range(82) for b in range(a)])], [(81, [(a, b) for a in range(81) for b in range(a)] + [(0, 1), (2, 2)])]),
    "degeneracy_over_60": ([(62, [(a, b) for a in range(62) for b in range(a)])], [(61, [(a, b) for a in range(61) for b in range(a)])]),
    "one_path": ([(3, PATH), (2, [(1, 0), (0, 1)]), (4, [(0, 1), (2, 1), (2, 3), (3, 3)], None, True)],
                 [(3, [*PATH, (2, 0)]), (4, [(0, 1), (0, 2), (0, 3)]), (4, PATH), (1, []), (5, [(0, 1), (2, 3), (3, 4), (4, 2)])]),
    "one_arc": ([(2, [(0, 1)], None, True), (3, [(1, 1), (0, 2), (0, 2)], [1, 2, 3], True), (3, PATH, [0, 5], True)],
                [(2, [(0, 1)]), (3, PATH, None, True), (2, [(0, 1), (1, 0)], None, True), (2, [(0, 1), (0, 1)], [0, 6], True), (3, [], None, True), (1, LOOP, None, True)]),
    # a path of 200 whose arcs weigh 2,000 and 0.2 in turns: 10^2 for two of them, halved each, so 10^198 for the 99 pairs of arcs; of 60 nodes, 10^58; of 20, 10^18; of 10, 10^8
    "attenuated_walks_swell_at_080": ([(200, [(k, k + 1) for k in range(199)], [2000 if k % 2 else 0.2 for k in range(199)], True),
                                       (30, [(k, k + 1) for k in range(29)], [2.0] * 29, True)],                       # 1.6 ** 28 / 30 at the most
                                      [(30, [(k, k + 1) for k in range(29)], [1.2] * 29, True), (3, [(0, 1)], None, True), (0, [], [], True)]),
    # a ring of 200 whose weights are 1e-6 for 100 arcs and 1e6 for the next 100: the bounds close in by a little at each step
    "radius_not_enclosed": ([(200, [(k, (k + 1) % 200) for k in range(200)], [1e-6 if k < 100 else 1e6 for k in range(200)], True)],
                            [(200, [(k, (k + 1) % 200) for k in range(200)], None, True), (200, [(k, k + 1) for k in range(199)], [1e6] * 199, True), (3, PATH), (0, [], [], True)]),
    "attenuated_walks_swell": ([(200, [(k, k + 1) for k in range(199)], [2000 if k % 2 else 0.2 for k in range(199)], True),
                                (60, [(k, k + 1) for k in range(59)], [2000 if k % 2 else 0.2 for k in range(59)], True),
                                (20, [(k, k + 1) for k in range(19)], [2000 if k % 2 else 0.2 for k in range(19)], True)],
                               [(10, [(k, k + 1) for k in range(9)], [2000 if k % 2 else 0.2 for k in range(9)], True), (0, [], [], True),
                                (200, [(k, k + 1) for k in range(199)], None, True), (200, [(k, k + 1) for k in range(199)], [2000] * 199),
                                (200, [(k, (k + 1) % 200) for k in range(200)], [2000] * 200, True)]),
    "attenuated_walks_grow": ([(151, [(k, k + 1) for k in range(150)], [3] * 150, True), (40, [(k, k + 1) for k in range(39)], [3] * 39, True)],
                              [(151, [(k, k + 1) for k in range(150)], None, True), (151, [(k, k + 1) for k in range(150)], [2] * 150, True),
                               (31, [(k, k + 1) for k in range(30)], [3] * 30, True), (151, [(k, k + 1) for k in range(150)], [3] * 150),
                               (151, [(k, (k + 1) % 151) for k in range(151)], [3] * 151, True)]),
    "acyclic_with_an_arc": ([(3, PATH, None, True)], [(3, [], None, True), (3, [*PATH, (2, 0)], None, True), (3, PATH)]),
    "first_without_tie": ([(3, [(1, 2)]), (1, LOOP)], [(3, PATH), (2, [(1, 0)], None, True), (0, [])]),
    "no_arc_from_even": ([(3, [(1, 2), (1, 0)], None, True), (4, [(1, 3)])], [(3, PATH, None, True), (3, [(1, 2)])]),
    "no_edge_at_even": ([(4, [(1, 3)], None, True), (2, [])], [(3, [(1, 2)], None, True), (3, [(1, 2)])]),
    "out_strength_0": ([(2, [(0, 1)], [0], True), (3, PATH, [1, -1])], [(2, [(0, 1)], [1], True), (3, PATH, [1, 2]), (3, PATH)]),
    "crossed_once_in_1e9_steps": ([(3, PATH, [1, 1e-9]), (3, PATH, [1, 0]), (3, [*PATH, (2, 0)], [1, 1e-10, 1e-9]), (4, [(0, 1), (2, 3)], [1, 1e-9]),
                                   (3, PATH, [1, 0], True), (2, [(0, 1)], [0])],
                                  [(3, PATH, [1, 2.1e-9]), (3, [*PATH, (2, 0)], [1, 1e-10, 1]), (3, PATH), (3, [], []), (2, [(0, 1), (0, 0)], [1, 0]), (1, LOOP, [0]),
                                   (3, PATH, [1, -1])]),
    "weights_1e7_apart": ([(3, PATH, [1, 1e7]), (3, PATH, [-1e-4, 2e3])], [(3, PATH, [1, 9.9e6]), (3, PATH, [0, 1e9])]),
    "length_below_1e-9_of_a_distance": ([(3, PATH, [1, 2e9]), (3, [*PATH, (0, 1)], [5e9, 6e9, 1])],
                                        [(3, PATH, [1, 9e8]), (3, PATH, [0, 1e9]), (3, [*PATH, (0, 1)], [1, 9e8, 5e9]),
                                         (4, [(0, 1), (2, 3)], [1, 9e8])]),
    "negative_closed_walk_from_ends": ([(3, PATH, [1, -1]), (4, [(1, 2), (2, 1), (0, 1)], [1, -2, 1], True)],
                                       [(4, [(1, 2), (2, 1), (1, 0)], [1, -2, 1], True), (3, PATH, [1, -1], True), (4, [(1, 2)], [-1])]),
    "ring_of_length_0": ([(3, PATH, [1, 0]), (4, [(0, 1), (1, 2), (2, 1)], [5, 1, -1], True)],
                         [(3, PATH, [0, 1]), (3, PATH, [1, 0], True), (3, PATH, [1, 1]), (4, [(0, 1), (2, 3)], [1, 0]),
                          (4, [(0, 3), (3, 1), (1, 2), (2, 1)], [1, 1, 1, 0], True)]),
    "ring_of_length_0_to_last": ([(3, PATH, [1, 0])], [(4, [(0, 1), (1, 2), (0, 3)], [1, 0, 1]), (3, PATH, [0, 1]), (4, PATH, [1, 0])]),
    "walk_gets_stuck": ([(3, PATH, [1, 1], True), (2, [(0, 1)], [0])],
                        [(3, PATH, [1, 1]), (3, [(0, 0), (1, 2)], [1, 0]), (3, PATH, [-1, 1], True), (3, [(0, 0), (0, 1)], [1e9, 1], True),
                         (8, [(i, i + 1) for i in range(7)], [1] * 7, True)]),
    "flat_profile": ([(3, PATH), (4, [(a, b) for a in range(4) for b in range(a)]), (4, [*PATH, (2, 3)]), (6, [(0, 1), (1, 2), (2, 0), (2, 3)])],
                     [(6, [(i, (i + 1) % 6) for i in range(6)]), (7, [(i, (i + 1) % 6) for i in range(6)]), (3, [])]),
}


class Conditions(unittest.TestCase):
    def test_each_condition_on_networks_with_and_without_it(self):
        self.assertEqual(set(CASES), set(c.CONDITIONS))
        for name, (yes, no) in CASES.items():
            for want, nets in ((True, yes), (False, no)):
                for net in nets:
                    self.assertEqual(name in met(*net), want, (name, net if len(net[1]) < 9 else net[0]))

    def test_what_a_script_says_of_its_network(self):
        apart, none = "declined: more than one component", "declined: no edges: there is no neighbour to average over"
        for word, net, wrong in ((apart, (3, PATH, [1, 0]), False), (apart, (3, PATH, [1, 1]), True), (apart, (3, [(0, 1)]), False),
                                 (none, (4, [(3, 1)], None, True), False), (none, (4, [(1, 0)], None, True), False), (none, (4, [(3, 1)]), False),
                                 (none, (4, [(3, 0)]), True), (none, (4, [(0, 2)], None, True), True), (none, (4, []), False),
                                 ("declined: no edges", (4, [(3, 1)]), True), ("declined: no ties", (4, [(3, 1)]), True),
                                 # the first of several reasons, of which one is enough
                                 ("declined: no ties, a model that fits, or a flat likelihood: no estimate", (4, [(3, 1)]), False),
                                 ("declined: no ties or no nodes", (4, [(3, 1)]), False),
                                 ("declined: more than 200 nodes", (3, PATH), True), ("declined: more than 2 nodes", (3, PATH), False),
                                 ("declined: more than 2 nodes, not bipartite and no short odd hole found", (2, [(0, 1)]), True),
                                 ("declined: more than 2 edges", (3, PATH), True), ("declined: more than 1 edges: too many cycles", (3, PATH), False),
                                 # a count of the work is no count of the nodes (a path of 427 nodes, seed 20261230400)
                                 ("declined: more than 25000000 nodes between the pairs on their shortest paths", (3, PATH), False),
                                 ("declined: more than 4000000 nodes on the shortest paths of the pairs", (3, PATH), False)):
            n, edges, weights, directed = [*net, None, False][:4] if len(net) == 2 else [*net, False][:4]
            self.assertEqual(c.untrue([word], n, directed is True, edges, weights), {word} if wrong else set(), (word, net))

    def test_the_hierarchy_says_which_0_it_divides_by(self):
        """The triangle of weights 2, 2 and -1: no node's ties add up to 0, and every constraint is 0. A path of 1 and -1: the ties of
        its middle do. Either reason said of the other network, or of one with a constraint, is wrong; on drawn networks the script's
        reason is true wherever it gives one."""
        import random
        sys.path.insert(0, str(Path(c.__file__).resolve().parents[1] / "harness" / "oracles"))
        import roles_definition_oracle as roles
        from types import SimpleNamespace

        def said(n, edges, weights):
            fx = SimpleNamespace(n=n, directed=False, src=[a for a, _b in edges], tgt=[b for _a, b in edges], weights=weights)
            try:
                roles.hierarchy(fx, True)
            except roles.unit.Declined as e:
                return f"declined: {e}"
            return None
        ring, path = (3, [(0, 1), (0, 2), (1, 2)], [2.0, 2.0, -1.0]), (3, PATH, [1.0, -1.0])
        whole, none = said(*ring), said(*path)
        self.assertIn("constraint", whole)
        self.assertIn("add up to 0", none)
        for word, right, others in ((whole, ring, (path, (3, PATH, [1.0, -2.0]))), (none, path, (ring, (3, PATH, [1.0, -2.0])))):
            self.assertEqual(c.untrue([word], right[0], False, *right[1:]), set())
            for net in others:
                self.assertEqual(c.untrue([word], net[0], False, *net[1:]), {word}, (word, net))
        rng, seen = random.Random(5), set()
        for _ in range(3000):
            n = rng.randint(3, 5)
            edges = [(a, b) for a in range(n) for b in range(a) if rng.random() < 0.7]
            weights = [float(rng.choice((2, 1, -1, 0.5, -2))) for _e in edges]
            word = said(n, edges, weights)
            if word:
                seen.add(word)
                self.assertEqual(c.untrue([word], n, False, edges, weights), set(), (word, n, edges, weights))
        self.assertEqual(seen, {whole, none})


if __name__ == "__main__":
    unittest.main()
