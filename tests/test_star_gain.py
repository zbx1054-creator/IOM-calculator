"""Unit tests verifying Star Gain Checklist V2.0.6 formulas & checklist parsing."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.core.state import AppState
from src.modules.star_gain.engine import (
    StarGainInputs,
    calc_elixir_buff_pct,
    calc_raw_star_gain_per_min,
    calc_raw_superstar_gain_per_min,
    compute_star_gain,
    extract_base_inputs,
    load_star_gain_data,
)

SAMPLE_JSON = Path(
    r"C:\Users\Administrator\.gemini\antigravity\brain\18d41416-8a36-467d-af87-a5bd40b16949\scratch\sheets\sample_01.json"
)


class TestStarGainEngine(unittest.TestCase):
    def test_raw_star_and_superstar_formulas(self) -> None:
        # Simple analytical check:
        # real_rate = (50/50)*10*2 = 20 spawns/min
        # double=100%, triple=0% -> 2x spawns = 40
        # supernova=50% (10x), supergiant=0% -> variant = 0.5*1 + 0.5*10 = 5.5
        # all_star_multi=2, radiant=10% (10x) -> rad_mult = 0.9 + 1.0 = 1.9
        # total = 40 * 2 * 5.5 * 1.9 = 836.0
        raw = calc_raw_star_gain_per_min(
            star_spawn_rate=50.0,
            floors_per_min=10.0,
            game_speed=2.0,
            double_chance=100.0,
            triple_chance=0.0,
            supernova_chance=50.0,
            supergiant_chance=0.0,
            all_star_multi=2.0,
            supernova_multi=10.0,
            supergiant_multi=5.0,
            novagiant_multi=2.0,
            radiant_chance=10.0,
            radiant_multi=10.0,
        )
        self.assertAlmostEqual(raw, 836.0, places=6)

        # Super star analytical check:
        # real_rate = 20 * (50/100) = 10
        # triple=100%, ten=0% -> 30 spawns
        # sn=0, sg=0, all_star=2, rad=0 -> 60.0
        raw_ss = calc_raw_superstar_gain_per_min(
            star_spawn_rate=50.0,
            superstar_spawn_rate=50.0,
            floors_per_min=10.0,
            game_speed=2.0,
            super_triple_chance=100.0,
            super_ten_chance=0.0,
            super_supernova_chance=0.0,
            super_supergiant_chance=0.0,
            all_star_multi=2.0,
            super_supernova_multi=10.0,
            super_supergiant_multi=5.0,
            novagiant_multi=2.0,
            super_radiant_chance=0.0,
            super_radiant_multi=10.0,
        )
        self.assertAlmostEqual(raw_ss, 60.0, places=6)

    def test_elixir_buff_pct_bounds(self) -> None:
        pct = calc_elixir_buff_pct(10.0, 3.0, 15, 35, 5.0)
        self.assertGreater(pct, 0.0)
        self.assertLessEqual(pct, 1.0)

    def test_data_integrity_and_sample_json(self) -> None:
        data = load_star_gain_data()
        self.assertEqual(len(data["stars"]), 23)
        self.assertEqual(data["stars"][13]["poly_shard_odds"], 1_000_000.0)
        self.assertEqual(data["stars"][22]["infernal_odds"], 200_000_000_000_000.0)
        self.assertEqual(len(data["checklist_items"]), 180)

        if not SAMPLE_JSON.exists():
            self.skipTest("Sample JSON not present")
        with tempfile.TemporaryDirectory() as td:
            st = AppState(Path(td) / "state.json")
            st.import_json(SAMPLE_JSON.read_text(encoding="utf-8"))
            inp = extract_base_inputs(st, data)
            self.assertEqual(inp.obelisk_level, 64)
            self.assertEqual(inp.elixir_suit, 15)
            self.assertEqual(inp.starburst_suit, 15)
            # Simulate raising What If? contracts
            inp.whatif_all_star = inp.cur_contract_all_star + 5
            res = compute_star_gain(inp, st, data)
            self.assertGreater(res.star_gain_per_hour, 1e6)
            self.assertGreater(res.super_star_gain_per_hour, 1e4)
            self.assertGreater(res.whatif_star_delta_pct, 3.0)
            self.assertEqual(res.total_items, 180)
            self.assertGreater(res.completed_items, 30)
            self.assertGreater(res.remaining_items, 20)


if __name__ == "__main__":
    unittest.main()
