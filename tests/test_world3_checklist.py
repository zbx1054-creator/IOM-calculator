import json
import tempfile
import unittest
from pathlib import Path

from src.core.state import AppState
from src.modules.world3_checklist.engine import (
    compute_progress,
    evaluate_json_hint,
    has_json_check,
    load_world3_data,
    sync_json_milestones,
)


class TestWorld3Checklist(unittest.TestCase):
    def test_has_80_json_auto_checks(self):
        data = load_world3_data()
        auto_count = sum(
            1
            for sec in data["sections"]
            for item in sec["items"]
            if not item.get("is_group") and has_json_check(item)
        )
        self.assertEqual(auto_count, 80)

    def test_progress_and_json_milestone_sync(self):
        data = load_world3_data()
        done, total, by_sec = compute_progress(data, {})
        self.assertEqual(done, 0)
        self.assertGreater(total, 100)
        self.assertEqual(len(by_sec), 5)

        with tempfile.TemporaryDirectory() as td:
            st = AppState(Path(td) / "s.json")
            st.import_json(json.dumps({
                "version": "v2.2.64",
                "stats": {
                    "obelisk_level": 64,
                    "black_hole_level": 5,
                    "worlds_unlocked": 3,
                    "game_speed_multi": 5.0,
                    "ores_per_screen": 14,
                },
            }))
            newly = sync_json_milestones(data, st)
            # Should auto-check BH 1, BH 2, BH 3-5, OB 64 (4 items)
            self.assertEqual(newly, 4)
            checked = st.get_manual("world3_checklist", {})
            self.assertTrue(checked.get("w3_m15"))
            self.assertTrue(checked.get("w3_m16"))
            self.assertTrue(checked.get("w3_m39"))
            self.assertTrue(checked.get("w3_m54"))
            self.assertFalse(checked.get("w3_m79", False))

    def test_rich_json_rules_legendary_statues_skills_enhances(self):
        data = load_world3_data()
        items_by_id = {
            item["id"]: item
            for sec in data["sections"]
            for item in sec["items"]
            if not item.get("is_group")
        }

        # Build a rich W3-progress save hitting statues, legendary fish, skills, DCs, enhances, butterfly
        skill_nodes = [0] * 70
        for idx in (57, 59, 60, 61, 62):
            skill_nodes[idx] = 3
        challenges = [0] * 40
        for idx in (27, 35, 36):
            challenges[idx] = 1
        pets = [0] * 20
        pets[14] = 1
        skins = [0] * 20
        skins[14] = 1
        super_stars = [0] * 12
        super_stars[9] = 15
        notices = [0] * 30
        notices[22] = 7

        stats = {
            "obelisk_level": 70,
            "black_hole_level": 10,
            "worlds_unlocked": 3,
            "game_speed_multi": 5.0,
            "ores_per_screen": 14,
            "skill_tree_nodes_array": skill_nodes,
            "challenge_upgrades_array": challenges,
            "pet_array": pets,
            "pet_skin_set_a_array": skins,
            "stars_super_star_upgrades_array": super_stars,
            "fishing_notices_array": notices,
            "fishing_legendary_tribute_levels_array": [3, 3, 3, 3, 3, 3, 3, 3, 2],
            "fishing_legendary_card_levels_array": [4, 4, 4, 4, 2, 1, 0, 0],
            "fishing_regular_card_array": [4] * 24,
            "fishing_upgrades_array": [0] * 12 + [1, 0, 20],
            "fishing_enhance_array": [10, 25, 20, 20, 25, 20, 20, 20, 20, 20, 10, 20, 20, 20, 5],
        }
        # 5 plat W2/W3 statues, 4 gilded -> 9 gilded total, 5 plat total
        for i in range(9):
            stats[f"statue_{i}_set2"] = 3 if i < 5 else 2

        with tempfile.TemporaryDirectory() as td:
            st = AppState(Path(td) / "s2.json")
            st.import_json(json.dumps({"version": "v2.2.64", "stats": stats}))

            # Verify every specialized rule type
            # Butterfly pet + skin (array index)
            self.assertTrue(evaluate_json_hint(items_by_id["w3_m75"], st))
            self.assertTrue(evaluate_json_hint(items_by_id["w3_m77"], st))
            # All 9 gilded W3 statues & 5 plat W3 statues (statue_count)
            self.assertTrue(evaluate_json_hint(items_by_id["w3_m08"], st))
            self.assertTrue(evaluate_json_hint(items_by_id["w3_m27"], st))
            # All 9 plat W3 statues should be False since only 5 are plat
            self.assertFalse(evaluate_json_hint(items_by_id["w3_m57"], st))
            # All 24 regular fish infernal cards (array_all_gte)
            self.assertTrue(evaluate_json_hint(items_by_id["w3_m68"], st))
            # Fishing enhance others max (fishing_enh_others_max)
            self.assertTrue(evaluate_json_hint(items_by_id["w4_fe3"], st))
            # High gem spend on fishing enhances (fishing_enh_gems)
            self.assertTrue(evaluate_json_hint(items_by_id["w3_m19"], st))
            # Compound all rule (w4_ft1: first 8 legendary T2 + 9th T1)
            self.assertTrue(evaluate_json_hint(items_by_id["w4_ft1"], st))
            # DC9 & DC10 (challenge_upgrades_array)
            self.assertTrue(evaluate_json_hint(items_by_id["w4_ch1"], st))
            self.assertTrue(evaluate_json_hint(items_by_id["w4_ch2"], st))

            newly = sync_json_milestones(data, st)
            self.assertGreaterEqual(newly, 60)
            # Re-syncing is idempotent
            self.assertEqual(sync_json_milestones(data, st), 0)


if __name__ == "__main__":
    unittest.main()
