import unittest

from src.modules.gem_calculator.engine import (
    GemCalcParams,
    calculate_divine_chests,
    calculate_gem_summary,
    calculate_gift_averages,
    calculate_rodys_relic_dlc,
    load_gem_calc_data,
)


class TestGemCalculatorEngine(unittest.TestCase):
    def setUp(self):
        self.data = load_gem_calc_data()

    def test_divine_chest_matches_spreadsheet_exact(self):
        # Cached values from DivineChest Calc!D1=110000, D2=13, D3=305000, D5, B10, B23, D23
        res = calculate_divine_chests(110000, 13, 305000.0, self.data)
        self.assertEqual(res.rerolls_available, 1525)
        self.assertEqual(res.next_target, 14)
        self.assertAlmostEqual(res.table[0].one_roll_prob, 0.9877237405, places=6)
        self.assertAlmostEqual(res.next_one_roll_prob, 0.0002011195938, places=8)
        self.assertAlmostEqual(res.next_budget_prob, 0.2642, places=3)
        self.assertEqual(res.recommended_avg_gems, 994600.0)
        self.assertEqual(res.verdict_code, "skip")

        # High budget should recommend "go"
        res_go = calculate_divine_chests(110000, 10, 500000.0, self.data)
        self.assertEqual(res_go.verdict_code, "go")
        self.assertGreaterEqual(res_go.likely_divines, 11)

    def test_rodys_relic_dlc_matches_spreadsheet_exact(self):
        # Cached values from Rodys Relic DLC!B3=370000, C3=18, I2..I12, J3..J6, F8, C5
        p = GemCalcParams(
            total_relic_chests=370000,
            current_divines=18,
            free_bomb_chance=0.20,
            gem_bomb_chance=0.049,
            cherry_3x_chance=0.14,
            d20_refills=58.0,
            chest_items_count=18.0,
            purchase_large_resource_packs=True,
        )
        seq = self.data["rotation_presets"]["default_d20"]["sequence"]
        summary = calculate_gem_summary(p, seq, self.data)
        dlc = calculate_rodys_relic_dlc(p, summary, self.data)

        self.assertAlmostEqual(dlc.free_bomb_mult, 1.25, places=6)
        self.assertAlmostEqual(dlc.gem_per_bomb, 0.06125, places=6)
        self.assertAlmostEqual(dlc.cherry_gems_per_bomb, 0.0784, places=6)
        self.assertAlmostEqual(dlc.battery_gems_per_bomb, 0.04042670218, places=6)
        self.assertAlmostEqual(dlc.d20_gems_per_bomb, 0.05439817045, places=6)
        self.assertAlmostEqual(dlc.magnet_per_chest, 0.4788, places=6)
        self.assertAlmostEqual(dlc.bombs_per_chest, 9.576, places=6)
        self.assertAlmostEqual(dlc.gem_per_chest, 2.24533138, places=6)
        self.assertAlmostEqual(dlc.relics_until_max_divines, 2255000.0, places=2)
        self.assertEqual(dlc.odds_table[0][0], 32)
        self.assertAlmostEqual(dlc.odds_table[0][1], 0.1036824312, places=6)

    def test_mycalc_summary_and_bomb_rotation_match_spreadsheet(self):
        # Parameters matching YourMiner cached save (Obelisk 64, F2P, Bear+Frogger+Elixir equipped & fueled)
        p = GemCalcParams(
            founder_tier="F2P",
            obelisk_level=64,
            worlds_unlocked=3,
            black_hole_level=4,
            game_speed_multi=5.022,
            item_duration_multi=5.1778,
            bomb_recharge_speed=46.6588,
            free_bomb_chance=0.20,
            bomb_capacity=233589.0,
            bomb_cap_multiplier=3.8608,
            cherry_3x_chance=0.14,
            gem_bomb_chance=0.049,
            d20_refills=58.0,
            card_gem=3.0,
            card_cherry=3.0,
            card_battery=3.0,
            card_d20=3.0,
            card_founders=0.0,
            has_veinmorpher=True,
            has_megabomb=True,
            has_transmuter=True,
            chest_items_count=18.0,
            freebie_gems=18.0,
            freebie_jackpot_chance=0.085,
            freebie_refresh_chance=0.06,
            freebie_bank_cap=76.0,
            freebie_cooldown=364.0,
            soprano_level=3,
            stonks_chance=0.01,
            stonks_multi=1.2,
            super_stonks_chance=0.03,
            super_stonks_multi=2.0,
            ultra_stonks_chance=0.0,
            ultra_stonks_multi=25.0,
            lootbug_spawn_rate=3.051170732,
            lootbug_triple_chance=1.0,  # capped at 100%
            lootbug_golden_chance=0.29,
            lootbug_bank_cap=53.0,
            lootbug_cost_reduction=4.0,
            lootbug_loot_multi=2.0833,
            buy_item_chests=False,
            buy_relic_chests=True,
            buy_2x_speed=False,
            buy_10x_bomb=True,
            buy_arch_seconds=True,
            buy_fish_ticks=True,
            fuel_duration_multi=2.8047,
            fuel_save_chance=0.325,
            bear_equipped=True,
            bear_fueled=True,
            bear_suit_level=15,
            bear_fuel_grade=25,
            frogger_equipped=True,
            frogger_fueled=True,
            frogger_suit_level=15,
            frogger_fuel_grade=27,
            elixir_equipped=True,
            elixir_fueled=True,
            elixir_suit_level=15,
            elixir_fuel_grade=35,
            elixir_crit_chance=0.10,
            elixir_crit_multi=3.0,
        )
        seq = self.data["rotation_presets"]["default_d20"]["sequence"]
        res = calculate_gem_summary(p, seq, self.data)

        # Verify against MyCalc cached outputs!
        self.assertAlmostEqual(res.gems_from_freebies, 1255.060854, places=2)
        self.assertAlmostEqual(res.gems_from_stonks, 130.6166191, places=2)
        self.assertAlmostEqual(res.gifts_per_hour, 0.7397381342, places=4)
        self.assertAlmostEqual(res.bomb_rotation.gems_per_hour, 8402.564389, delta=15.0)
        self.assertAlmostEqual(res.bomb_rotation.battery_cap_per_hour, 130.6819226, delta=0.5)
        self.assertGreater(res.total_gems_per_hour, 9000.0)
        self.assertGreater(res.total_relics_per_hour, 60.0)

    def test_gift_averages_drop_mult_and_outputs(self):
        p = GemCalcParams(
            obelisk_level=64,
            worlds_unlocked=3,
            black_hole_level=4,
            bomb_capacity=233589.0,
            sticker_gems=23,
            sticker_relics=10,
            sticker_fuel=16,
            sticker_skill_bits=12,
            sticker_cherry=6,
            sticker_sushi=6,
            sticker_steak=6,
            sticker_candy=1,
            sticker_frogspawn=2,
        )
        res = calculate_gift_averages(p, self.data)
        self.assertAlmostEqual(res.drop_multiplier, 1.12156, places=6)
        self.assertGreater(len(res.rows), 10)
        gems_row = next(r for r in res.rows if r.reward_en == "Gems")
        self.assertGreater(gems_row.avg_per_gift, 2000.0)

    def test_reality_mode_manual_edits_apply_and_persist(self):
        import tempfile
        from pathlib import Path
        from src.core.state import AppState
        from src.modules.best_floor.engine import apply_overrides as bf_apply, extract_base_params as bf_base
        from src.modules.frogspawn.engine import apply_overrides as frog_apply, extract_base_params as frog_base
        from src.modules.gem_calculator.engine import apply_overrides as gem_apply, extract_base_params as gem_base

        with tempfile.TemporaryDirectory() as td:
            p_path = Path(td) / "state.json"
            st = AppState(p_path)
            self.assertFalse(st.is_simulation_mode)

            # Edit Gem Calculator manual fields in Reality Mode
            gb = gem_base(st, self.data)
            st.set_override("gem.gem_bomb_chance", 0.065, base_value=gb.gem_bomb_chance)
            st.set_override("gem.d20_refills", 72, base_value=gb.d20_refills)
            st.set_override("gem.has_10x_bomb_buff_in_json", True, base_value=gb.has_10x_bomb_buff_in_json)

            eff_g = gem_apply(gb, st)
            self.assertAlmostEqual(eff_g.gem_bomb_chance, 0.065, places=6)
            self.assertEqual(eff_g.d20_refills, 72.0)
            self.assertTrue(eff_g.has_10x_bomb_buff_in_json)

            # Edit Best Floor & Frogspawn fields in Reality Mode
            bb = bf_base(st)
            st.set_override("bf.void_portal_chance", 0.25, base_value=bb.void_portal_chance)
            eff_b = bf_apply(bb, st)
            self.assertAlmostEqual(eff_b.void_portal_chance, 0.25, places=6)

            fb = frog_base(st)
            st.set_override("frog.lootfrog_capacity", 12.0, base_value=fb.lootfrog_capacity)
            eff_f = frog_apply(fb, st)
            self.assertAlmostEqual(eff_f.lootfrog_capacity, 12.0, places=6)

            # Reload from disk and verify permanence
            st2 = AppState(p_path)
            eff_g2 = gem_apply(gem_base(st2, self.data), st2)
            self.assertAlmostEqual(eff_g2.gem_bomb_chance, 0.065, places=6)
            self.assertEqual(eff_g2.d20_refills, 72.0)
            self.assertTrue(eff_g2.has_10x_bomb_buff_in_json)

    def test_empty_rotation_and_drone_three_states(self):
        p = GemCalcParams(
            obelisk_level=45,
            worlds_unlocked=2,
            game_speed_multi=3.0,
            bomb_recharge_speed=5.0,
            bomb_capacity=5000.0,
            elixir_equipped=False,
            elixir_fueled=False,
        )
        # Empty rotation should cleanly produce 0 bomb gems without division by zero
        r_empty = calculate_gem_summary(p, [], self.data)
        self.assertEqual(r_empty.bomb_rotation.sequence, [])
        self.assertEqual(r_empty.gems_from_bombs, 0.0)

        # Elixir equipped (unfueled) gives 0 fuel cost and boosts 10x/2x buffs
        seq = self.data["rotation_presets"]["default_d20"]["sequence"]
        r_off = calculate_gem_summary(p, seq, self.data)
        p_eq = GemCalcParams(**p.__dict__)
        p_eq.elixir_equipped = True
        p_eq.elixir_fueled = False
        r_eq = calculate_gem_summary(p_eq, seq, self.data)
        self.assertEqual(r_eq.drone_fuel_gem_cost, 0.0)
        self.assertGreater(r_eq.buff_10x_bomb_min_per_hr, r_off.buff_10x_bomb_min_per_hr)

        # Elixir fueled incurs fuel cost and increases 10x/2x buffs further
        p_fl = GemCalcParams(**p_eq.__dict__)
        p_fl.elixir_fueled = True
        r_fl = calculate_gem_summary(p_fl, seq, self.data)
        self.assertGreater(r_fl.drone_fuel_gem_cost, 0.0)
        self.assertGreater(r_fl.buff_10x_bomb_min_per_hr, r_eq.buff_10x_bomb_min_per_hr)


if __name__ == "__main__":
    unittest.main()
