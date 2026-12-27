"""Unit tests verifying Let's Go Fishing V3.3.3 formulas against cached spreadsheet values."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.core.state import AppState
from src.modules.fishing.engine import (
    FishingInputs,
    compute_fishing,
    extract_base_inputs,
    load_fishing_data,
)

SAMPLE_JSON = Path(
    r"C:\Users\Administrator\.gemini\antigravity\brain\18d41416-8a36-467d-af87-a5bd40b16949\scratch\sheets\sample_01.json"
)


class TestFishingEngine(unittest.TestCase):
    def test_baseline_matches_spreadsheet_cached_values_exact(self) -> None:
        """Verify baseline zero-upgrade state against cached cells in Obefish / Calculations / Fish Farming Cards."""
        data = load_fishing_data()
        inp = FishingInputs()
        res = compute_fishing(inp, data)

        # Calculations!R3, R36, Fish Farming Cards!B50, B52
        self.assertAlmostEqual(res.stats.rod_power, 10.0, places=5)
        self.assertAlmostEqual(res.stats.active_fish_per_time, 1.0 / 30.0, places=6)
        self.assertAlmostEqual(res.stats.lootbug_ticks_hr, 0.08485714286, places=6)
        self.assertAlmostEqual(res.stats.total_ticks_hr, 60.08485714, places=5)

        # Fish Farming Cards!D15 (Guppy/hr), D24 (Guppy/sushi), D22 (Sushi for Guppy Card)
        guppy = res.fish_rows[0]
        self.assertAlmostEqual(guppy.fish_per_hour, 1.201697143, places=5)
        self.assertAlmostEqual(guppy.fish_per_sushi, 1.8, places=5)
        self.assertAlmostEqual(guppy.sushi_for_card, 833.8056553, places=2)

        # Obefish!K5 (Fishing Rod lvl 1 growth = +20%), O5 (8.3215h), AA29 (6 sushi for 10 Guppy)
        u_rod = res.upgrade_rows[0]
        self.assertAlmostEqual(u_rod.growth_pct, 20.0, places=4)
        self.assertAlmostEqual(u_rod.expected_hours, 8.321564264, places=4)
        self.assertEqual(u_rod.rank, 1)
        self.assertEqual(res.target_sushi_needed, 6)

        # Gem totals match Obefish S5 (185500 for Lake), S24 (15549944 for Fish Multi enhance)
        self.assertEqual(res.legendary_rows[0].dock_gems_total, 185500)
        self.assertEqual(res.skill_gems_total, 19000 * 2 + 23750 * 2 + 47625 * 2)

    def test_sample_json_extraction_and_calculations(self) -> None:
        if not SAMPLE_JSON.exists():
            self.skipTest("Sample JSON not present")
        with tempfile.TemporaryDirectory() as td:
            st = AppState(Path(td) / "state.json")
            st.import_json(SAMPLE_JSON.read_text(encoding="utf-8"))
            data = load_fishing_data()
            inp = extract_base_inputs(st, data)
            self.assertEqual(inp.upgrades[0], 59)
            self.assertEqual(inp.enhances[0], 40)
            self.assertEqual(inp.st_fwf, 3)
            self.assertEqual(inp.st_cg, 3)
            self.assertTrue(inp.abyss_t1_done)
            res = compute_fishing(inp, data)
            self.assertGreater(res.stats.rod_power, 100000.0)
            self.assertGreater(res.stats.drone_cap, 200)
            self.assertGreater(res.gild_tribute_gems_spent, 500000)
            self.assertEqual(len(res.fish_rows), 44)
            self.assertEqual(len(res.legendary_rows), 11)


if __name__ == "__main__":
    unittest.main()
