"""Two entries whose text lets every right answer stand are judged by the property of the answer on every network, not only
where one tool's choice is seen to change; a wrong answer still fails there. The path of a tournament is asked on the tournament only."""
import os
import unittest

from runner import config, declared, objects, references as refs

REFS = os.path.join(config.REPO, "harness")
TWO = objects.Graph(7, False, [(0, 1, 1.0), (1, 2, 1.0), (2, 0, 1.0), (3, 4, 1.0), (4, 5, 1.0), (5, 3, 1.0)])      # two_triangles_isolate
PATH = objects.Graph(4, False, [(0, 1, 1.0), (1, 2, 1.0), (2, 3, 1.0)])


def holds(check, g, flat):
    return declared.has_property(check, g, {}, flat)[0]


class OtherRightAnswer(unittest.TestCase):
    def test_the_blocks_cover_every_network(self):
        spec = {k: s for _a, k, s in refs.load_manifest(REFS)}
        for key in ("max_weight_clique_nodes", "gt_tsp_christofides_tour"):
            block = spec[key]["oracles"]["networkx"]
            self.assertEqual(block["differs_when"], ["undirected"], key)
            self.assertTrue(block["everywhere"] and block["expect"][0]["property"], key)
        for key in ("steiner_mehlhorn", "steiner_mehlhorn_weighted"):
            for tool in ("networkx", "rustworkx"):
                block = spec[key]["oracles"][tool]
                self.assertEqual((block["differs_when"], block["expect"]), (["undirected"], [{"property": "steiner_mehlhorn_valid"}]), (key, tool))
        hampath = spec["st_hampath"]["oracles"]
        self.assertEqual([hampath[o].get("only_on") for o in ("definition", "networkx")], [["pair"], ["pair"]])

    def test_the_clique_in_any_order_and_no_other(self):
        """Node v weighs (7 v) mod 5 - 1: -1, 1, 3, 0, 2, -1, 1; the best clique is {1, 2}, weight 4."""
        self.assertIs(holds("max_weight_clique_valid", TWO, [1.0, 2.0]), True)
        self.assertIs(holds("max_weight_clique_valid", TWO, [2.0, 1.0]), True)
        for wrong in ([2.0], [3.0, 4.0], [1.0, 2.0, 4.0], [0.0, 1.0, 2.0], []):
            self.assertIs(holds("max_weight_clique_valid", TWO, wrong), False, wrong)

    def test_the_tour_either_way_round_and_no_other(self):
        """A path of 4 nodes: there and back is 6 long, twice the tree."""
        self.assertIs(holds("christofides_tour_valid", PATH, [6.0, 0.0, 1.0, 2.0, 3.0, 0.0]), True)
        self.assertIs(holds("christofides_tour_valid", PATH, [6.0, 0.0, 3.0, 2.0, 1.0, 0.0]), True)
        for wrong in ([5.0, 0.0, 1.0, 2.0, 3.0, 0.0], [6.0, 0.0, 1.0, 2.0, 0.0], [6.0, 1.0, 2.0, 3.0, 0.0, 1.0],
                      [8.0, 0.0, 2.0, 1.0, 3.0, 0.0]):
            self.assertIs(holds("christofides_tour_valid", PATH, wrong), False, wrong)

    def test_no_tour_where_there_is_none(self):
        none = float("nan")
        self.assertIs(holds("christofides_tour_valid", TWO, [none]), True)
        self.assertIs(holds("christofides_tour_valid", PATH, [none]), False)
        for wrong in ([0.0], [14.0, *map(float, range(7)), 0.0], [none, none], []):
            self.assertIs(holds("christofides_tour_valid", TWO, wrong), False, wrong)


if __name__ == "__main__":
    unittest.main()
