"""Unit tests verifying Contract / Damage Calc 2.0 formulas against cached spreadsheet values."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.core.state import AppState
from src.modules.contract_damage.engine import (
    ContractDamageInputs,
    compute_contract_damage,
    extract_base_inputs,
    load_contract_data,
    upgrade_points_needed,
)

SAMPLE_JSON = Path(
    r"C:\Users\Administrator\.gemini\antigravity\brain\18d41416-8a36-467d-af87-a5bd40b16949\scratch\sheets\sample_01.json"
)


class TestContractDamageEngine(unittest.TestCase):
    def test_average_points_and_prestige_percentile_matches_sheet(self) -> None:
        # Sheet cached values: B3=19, C3=68, D3=76, E3=12, F3=13.26, contracts=5003, earned=1390000
        inp = ContractDamageInputs(
            base_points=19.0,
            chance_2x=68.0,
            chance_3x=76.0,
            chance_5x=12.0,
            chance_10x=13.26,
            contracts_completed=5003,
            points_earned=1390000.0,
        )
        res = compute_contract_damage(inp)
        self.assertAlmostEqual(res.expected_mult, 13.7432478, places=5)
        self.assertAlmostEqual(res.avg_points_per_contract, 261.1217081, places=4)
        self.assertAlmostEqual(res.std_points_per_contract, 598.0934851, places=4)
        self.assertAlmostEqual(res.expected_total_points, 1306391.906, delta=1.0)
        self.assertAlmostEqual(res.percentile, 0.9759, places=2)
        self.assertFalse(res.should_prestige_again)

    def test_pickaxe_damage_projection_matches_sheet(self) -> None:
        # Sheet cached values: C14=3.26e29, C15=3199, J5=3 (idx 0), J11=5 (idx 6), J32=15 (idx 23), C4=11, C7=True
        levels = [0] * 33
        levels[0] = 3
        levels[6] = 5
        levels[23] = 15
        inp = ContractDamageInputs(
            current_pd=3.26e29,
            contracts_pd=3199,
            contract_cap_upgrade=11,
            w3_statue=True,
            current_levels=levels,
            desired_levels=list(levels),
        )
        res = compute_contract_damage(inp)
        self.assertAlmostEqual(res.base_pd / 1e27, 1.51639, places=3)
        proj_0 = next(p for p in res.damage_projections if p.extra_contracts == 0)
        self.assertAlmostEqual(proj_0.potential_pd / 1e30, 1.33793, places=3)
        self.assertGreater(proj_0.mult_vs_current, 4.0)

    def test_upgrade_cost_fixed_and_exponential(self) -> None:
        data = load_contract_data()
        u0 = data["upgrades"][0]  # Fixed costs: [10, 500, 1500, ...]
        self.assertEqual(upgrade_points_needed(u0, 0, 1, 1.0), 10)
        self.assertEqual(upgrade_points_needed(u0, 0, 2, 1.0), 510)
        self.assertEqual(upgrade_points_needed(u0, 1, 3, 0.5), 1000)
        u1 = data["upgrades"][1]  # Base 14, 1.3^(lvl-1)
        # lvl 1 = 14, lvl 2 = ceil(14*1.3) = 19 -> sum = 33
        self.assertEqual(upgrade_points_needed(u1, 0, 2, 1.0), 33)

    def test_sample_json_extraction(self) -> None:
        if not SAMPLE_JSON.exists():
            self.skipTest("Sample JSON not present")
        with tempfile.TemporaryDirectory() as td:
            st = AppState(Path(td) / "state.json")
            st.import_json(SAMPLE_JSON.read_text(encoding="utf-8"))
            inp = extract_base_inputs(st)
            self.assertEqual(inp.base_points, 15.0)
            self.assertEqual(inp.chance_2x, 58.0)
            self.assertEqual(inp.contract_cap_upgrade, 12)
            self.assertAlmostEqual(inp.upgrade_cost_mult, 0.170624, places=5)
            self.assertEqual(len(inp.current_levels), 33)
            self.assertEqual(inp.current_levels[1], 17)
            res = compute_contract_damage(inp)
            self.assertGreater(res.avg_points_per_contract, 50.0)


if __name__ == "__main__":
    unittest.main()
