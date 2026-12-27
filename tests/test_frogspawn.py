import unittest

from src.modules.frogspawn.engine import FrogspawnParams, calculate_frogspawn


class TestFrogspawnEngine(unittest.TestCase):
    def test_baseline_matches_spreadsheet_cached_values_exact(self):
        """Verify every single row against Public Frogspawn Calculator!Main Calc B2:D11."""
        p = FrogspawnParams()  # Default base: loot_multi=1, gem_multi=1, capacity=5, all chances=0
        res = calculate_frogspawn(p)

        expected = {
            "gems": (51.52284264, 51.52284264, 257.6142132),
            "relics": (5.076142132, 5.076142132, 25.38071066),
            "fuel": (4.568527919, 4.568527919, 22.84263959),
            "t2_items": (0.2436548223, 0.2436548223, 1.218274112),
            "sushi": (0.3908629442, 0.3908629442, 1.954314721),
            "blue_cow": (0.2131979695, 0.2131979695, 1.065989848),
            "skill_points": (0.02030456853, 0.02030456853, 0.1015228426),
            "lanterns": (0.002538071066, 0.002538071066, 0.01269035533),
            "frogspawn": (0.002538071066, 0.002538071066, 0.01269035533),
            "frogurt": (0.002538071066, 0.002538071066, 0.01269035533),
        }
        by_id = {r.reward_id: r for r in res.rows}
        for rid, (ef, es, efs) in expected.items():
            row = by_id[rid]
            self.assertAlmostEqual(row.avg_per_frog, ef, places=6, msg=f"{rid} avg/frog")
            self.assertAlmostEqual(row.avg_per_spawn, es, places=6, msg=f"{rid} avg/spawn")
            self.assertAlmostEqual(row.avg_per_frogspawn, efs, places=6, msg=f"{rid} avg/fspawn")

    def test_rarity_caps_and_spawn_multipliers(self):
        p = FrogspawnParams(
            lootfrog_loot_multi=50.0,
            lootfrog_golden_chance=100.0,
            lootfrog_golden_multi=3.0,
            lootfrog_big_chance=100.0,
            lootfrog_big_multi=2.0,
            lootfrog_massive_chance=100.0,
            lootfrog_massive_multi=2.0,
            lootfrog_triple_spawn_chance=50.0,  # 1 + 2*0.5 = 2.0
            lootfrog_10x_spawn_chance=10.0,     # 1 + 9*0.1 = 1.9
            lootfrog_capacity=10.0,
        )
        res = calculate_frogspawn(p)
        self.assertAlmostEqual(res.spawn_multiplier, 3.8, places=6)
        self.assertAlmostEqual(res.frogs_per_frogspawn, 38.0, places=6)
        by_id = {r.reward_id: r for r in res.rows}
        # Weight sum = 197; under 100% g_huge: lanterns capped at 9, frogspawn capped at 6, frogurt capped at 3
        self.assertAlmostEqual(by_id["lanterns"].avg_per_frog, 9.0 / 197.0, places=8)
        self.assertAlmostEqual(by_id["frogspawn"].avg_per_frog, 6.0 / 197.0, places=8)
        self.assertAlmostEqual(by_id["frogurt"].avg_per_frog, 3.0 / 197.0, places=8)


if __name__ == "__main__":
    unittest.main()
