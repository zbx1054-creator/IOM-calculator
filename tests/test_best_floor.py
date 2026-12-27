import json
import tempfile
import unittest
from pathlib import Path

from src.core.state import AppState
from src.modules.best_floor.engine import (
    BestFloorParams,
    calculate_best_ore,
    calculate_best_vein,
    check_ore_oneshot,
    extract_base_params,
    floor_ores,
    load_best_floor_data,
)


class TestBestFloorEngine(unittest.TestCase):
    def setUp(self):
        self.data = load_best_floor_data()

    def test_floor_ore_mapping_matches_spreadsheet(self):
        # Verified against Floors!A2:F133
        self.assertEqual(floor_ores(1), (1, 2, 0.8, 0.2))
        self.assertEqual(floor_ores(2), (1, 2, 0.5, 0.5))
        self.assertEqual(floor_ores(19), (11, 12, 0.8, 0.2))
        self.assertEqual(floor_ores(132), (85, 86, 0.5, 0.5))

    def test_default_tin_matches_cached_sheet_values(self):
        # Spreadsheet cached defaults: Best Ore!C20=1, D20=0.8, E20=0.6, C21=2, D21=0.5, X38=23040, X39=14400
        p = BestFloorParams()
        res = calculate_best_ore("Tin", p, data=self.data)
        self.assertFalse(res.use_void_drone)
        self.assertEqual(len(res.rankings), 2)
        self.assertEqual(res.rankings[0].floor, 1)
        self.assertAlmostEqual(res.rankings[0].value_pct, 0.8, places=6)
        self.assertAlmostEqual(res.rankings[0].raw_value, 23040.0, places=3)
        self.assertAlmostEqual(res.rankings[0].increase_vs_below, 0.6, places=6)
        self.assertEqual(res.rankings[1].floor, 2)
        self.assertAlmostEqual(res.rankings[1].value_pct, 0.5, places=6)
        self.assertAlmostEqual(res.rankings[1].raw_value, 14400.0, places=3)

    def test_default_stone_vein_matches_cached_sheet_values(self):
        # Spreadsheet cached defaults: Best Veins!C20="1-8", D20=1.0, AJ2=192.0, V61=1/15
        p = BestFloorParams()
        res = calculate_best_vein("Stone Vein", p, data=self.data)
        self.assertFalse(res.use_void_drone)
        self.assertAlmostEqual(res.veins_per_screen, 1.0 / 15.0, places=8)
        self.assertEqual(res.rankings[0].floors_label, "1-8")
        self.assertAlmostEqual(res.rankings[0].value_pct, 1.0, places=6)
        self.assertAlmostEqual(res.rank1_veins_per_hour, 192.0, places=4)

    def test_void_portal_and_real_json_extraction(self):
        with tempfile.TemporaryDirectory() as td:
            st = AppState(Path(td) / "s.json")
            st.import_json(json.dumps({
                "version": "v2.2.64",
                "stats": {
                    "worlds_unlocked": 3,
                    "current_floor": 75,
                    "game_speed_multi": 5.0,
                    "fishing_notices_array": [0] * 14 + [1.0],
                    "ores_per_screen": 14,
                    "ore_income_multi": 100.0,
                    "golden_floor_chance": 80.0,
                    "golden_floor_multi": 5.0,
                    "void_portal_chance": 60.0,
                    "void_portal_base_multi": 2.0,
                    "void_portal_multi": 50.0,
                    "is_drone_void_equipped": True,
                    "is_drone_void_equipped_and_fueled": True,
                    "drones_suit_owned_array": [1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0],
                    "vein_researched_array": 16,
                    "vein_2x_spawn_array": 16,
                    "vein_spawn_rate_multi": 10.0,
                    "vein_income_multi": 20.0,
                    "bomb_damage": 1e15,
                    "bomb_crit_chance": 100.0,
                    "bomb_crit_damage": 5.0,
                    "bomb_super_crit_chance": 100.0,
                    "bomb_super_crit_damage": 5.0,
                    "bomb_of_plenty_multi": 10.0,
                    "bomb_transmuter_multi": 5.0,
                    "bar_craft_cost_multi": 0.4,
                },
            }))
            p = extract_base_params(st, self.data)
            self.assertTrue(p.is_json_loaded)
            self.assertTrue(p.w3_speed_notice)
            self.assertTrue(p.void_drone_fueled)
            self.assertEqual(p.vein_unlocked_count, 16)

            ore_res = calculate_best_ore("Tin", p, data=self.data)
            self.assertTrue(ore_res.use_void_drone)
            self.assertGreater(len(ore_res.rankings), 0)
            self.assertIn(ore_res.recommended_bomb, ("Bomb of Plenty", "Transmuter Bomb"))

            vein_res = calculate_best_vein("Stone Vein", p, data=self.data)
            self.assertTrue(vein_res.use_void_drone)
            self.assertGreater(vein_res.rank1_veins_per_hour, 0)

    def test_oneshot_crit_tier_gate(self):
        # Ore#27 Lapis requires Super crit tier
        lapis = next(o for o in self.data["ores"] if o["name"] == "Lapis")
        p = BestFloorParams(
            is_json_loaded=True,
            bomb_damage=1e30,
            bomb_super_crit_chance=0.5,  # < 100%, should fail even with huge damage
        )
        self.assertFalse(check_ore_oneshot(lapis, p))
        p.bomb_super_crit_chance = 1.0
        self.assertTrue(check_ore_oneshot(lapis, p))


if __name__ == "__main__":
    unittest.main()
