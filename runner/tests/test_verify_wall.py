"""The wall limit of a candidate cell follows its fixture's tier (verify.WALL_S), reaches the
limits the executor enforces, and is not the candidate's to choose."""
import json
import os
import shutil
import tempfile
import unittest
from unittest import mock

from runner import candidate as candmod, config, plan as planmod, run as rm, selftest, verify


class WallTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        two = mock.patch.dict(verify._TABLES, lineage=selftest.sized_lineage())
        two.start()
        self.addCleanup(two.stop)

    def plan(self, tier, cand_extra=""):
        refs_dir, cand, sd = selftest._sized_world(self.tmp)
        meta_path = os.path.join(sd, "fixtures-sized", "s1", "meta.json")
        with open(meta_path) as f:
            meta = json.load(f)
        meta["size"] = tier
        with open(meta_path, "w") as f:
            json.dump(meta, f)
        lim_path = os.path.join(sd, "sizes", "limits.yaml")
        with open(lim_path) as f:
            text = f.read()
        with open(lim_path, "w") as f:
            f.write(text.replace("tiers: [mid]", "tiers: [mid, large]"))
        if cand_extra:
            with open(os.path.join(cand, "candidate.toml"), "a") as f:
                f.write(cand_extra)
        selftest._seal_asset(sd)
        cfg = config.load()
        run = {"id": "t", "commit": "c", "started": "x", "cache": "miss", "origin_run": None}
        b = verify.build(candmod.load(cand), refs_dir, "pin", {}, run, emit=lambda s: None, sized=[sd])
        self.assertEqual(b.sized_graphs, {"s1"})                # the sessions held to pool.sized_jobs
        self.b = b
        plan = verify.make_plan(b, planmod.host_context(cfg))
        ex = verify.SessionExecutor(cfg, None, out_dir=os.path.join(self.tmp, "o"), run_id="t",
                                    emit=lambda s: None, commit="c")
        return {c.graph["id"]: ex.limits_for(c) for c in plan.cells}

    def test_wall_by_tier(self):
        self.assertEqual(verify.WALL_S, {"small": 600.0, "mid": 600.0, "large": 1800.0})
        for tier in ("mid", "large"):
            shutil.rmtree(self.tmp)
            os.makedirs(self.tmp)
            walls = self.plan(tier)
            self.assertEqual(walls["s1"]["wall_s"], verify.WALL_S[tier], tier)
            small = [lim["wall_s"] for g, lim in walls.items() if g != "s1"]
            self.assertTrue(small)
            self.assertEqual(set(small), {600.0})
            # the other limits are the configuration's, untouched
            self.assertEqual(walls["s1"]["stall_s"], config.load()["limits"]["stall_s"])

    def test_the_assets_tier_is_loaded(self):
        """The tiers a run loaded (which pins it can judge) take the asset's own tier (SIZED.json)
        besides its fixtures' tiers."""
        self.plan("large")
        self.assertEqual(self.b.sized_tiers, {"mid", "large"})

    def test_candidate_cannot_set_its_wall(self):
        walls = self.plan("mid", '\n[limits]\nwall_s = 99999.0\n')
        self.assertEqual({lim["wall_s"] for lim in walls.values()}, {600.0})

    def test_unknown_tier_is_refused(self):
        with self.assertRaises(ValueError):
            verify.wall_for("huge")
        with self.assertRaises(ValueError):
            verify.wall_for(None)

    def test_the_wall_is_what_the_child_is_held_to(self):
        # run_group hands limits_for(cell) to the child; rpc fails past lim["wall_s"] as timeout
        import sys, time
        src = os.path.join(self.tmp, "slow.py")
        with open(src, "w") as f:
            f.write("import sys\nsys.stdin.readline()\nwhile True: pass\n")
        c = rm.Child([sys.executable, src], {}, self.tmp, os.path.join(self.tmp, "e.log"),
                     {"sample_s": 0.05, "stall_s": 60.0, "wall_s": 1.0, "mem_mb": 100000},
                     time.monotonic(), lambda cpu: None)
        self.addCleanup(c.kill)
        with self.assertRaises(rm.CellFail) as cm:
            c.rpc({"op": "call"})
        self.assertEqual(str(cm.exception.status), "timeout")
        self.assertIn("wall limit of 1 s reached", cm.exception.detail)


if __name__ == "__main__":
    unittest.main()
