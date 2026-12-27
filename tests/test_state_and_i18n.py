import tempfile
import unittest
from pathlib import Path

from src.core.formatting import format_delta, format_duration, format_number, format_percent
from src.core.i18n import I18nManager
from src.core.state import AppState, JsonParseError


class TestCoreStateAndI18n(unittest.TestCase):
    def test_formatting(self):
        self.assertEqual(format_number(1500), "1.5k")
        self.assertEqual(format_number(2_500_000), "2.5m")
        self.assertEqual(format_number(1.08e21), "1.08sx")
        self.assertEqual(format_number(1500, notation="scientific"), "1.50e+03")
        self.assertEqual(format_percent(0.125), "12.5%")
        self.assertEqual(format_delta(120, 100), "+20.0%")
        self.assertEqual(format_duration(90061), "1d 1h")

    def test_i18n_modes_and_categories(self):
        i18n = I18nManager()
        # Default zh_hover: pure Chinese text, English in tooltip
        self.assertEqual(i18n.term("Tin"), "锡矿")
        self.assertIn("Tin", i18n.tooltip("Tin"))

        # zh_en: inline parentheses for enabled categories
        i18n.set_mode(I18nManager.MODE_ZH_EN)
        self.assertEqual(i18n.term("Tin"), "锡矿 (Tin)")
        self.assertEqual(i18n.term("Stone Vein"), "岩石矿脉 (Stone Vein)")
        # Stat category disabled by default
        self.assertEqual(i18n.term("Game Speed Multi"), "游戏速度倍率")
        i18n.set_category_expanded("stat", True)
        self.assertEqual(i18n.term("Game Speed Multi"), "游戏速度倍率 (Game Speed Multi)")

        # Pure English
        i18n.set_mode(I18nManager.MODE_EN)
        self.assertEqual(i18n.term("Tin"), "Tin")

    def test_state_dual_layer_and_profiles(self):
        with tempfile.TemporaryDirectory() as td:
            st = AppState(Path(td) / "state.json")
            with self.assertRaises(JsonParseError):
                st.import_json("not json")

            sample = '{"version":"v2.2.64","stats":{"obelisk_level":64,"worlds_unlocked":3,"game_speed_multi":5.0,"ores_per_screen":14,"lootfrog_capacity":8}}'
            st.import_json(sample)
            self.assertTrue(st.has_json)
            self.assertEqual(st.game_version, "v2.2.64")

            # Permanent IAP & Reality mode persistence
            st.set_iap("poly_potency_vp", True)
            st.set_override("frog.gem_multi", 2.5, base_value=1.0)  # Reality mode -> saved permanently!
            self.assertEqual(st.get_effective("frog.gem_multi", 1.0), (2.5, False))

            # Switch into Simulation Mode -> test overrides & snapshots
            st.enter_simulation_mode()
            self.assertTrue(st.is_simulation_mode)
            st.set_override("frog.lootfrog_capacity", 12.0, base_value=8.0)
            val, is_ov = st.get_effective("frog.lootfrog_capacity", 8.0)
            self.assertEqual(val, 12.0)
            self.assertTrue(is_ov)

            # Create second profile snapshot
            st.create_profile("满配假设", clone_current=True)
            st.set_override("frog.lootfrog_capacity", 20.0, base_value=8.0)
            self.assertEqual(st.get_effective("frog.lootfrog_capacity", 8.0)[0], 20.0)

            st.switch_profile(AppState.DEFAULT_PROFILE)
            self.assertEqual(st.get_effective("frog.lootfrog_capacity", 8.0)[0], 12.0)

            # Exit Simulation Mode WITHOUT saving -> returns cleanly to pure Reality data while preserving IAP & manual reality values
            st.exit_simulation_mode(save_changes=False)
            self.assertFalse(st.is_simulation_mode)
            self.assertEqual(st.get_effective("frog.lootfrog_capacity", 8.0), (8.0, False))
            self.assertEqual(st.get_effective("frog.gem_multi", 1.0), (2.5, False))
            self.assertTrue(st.get_iap("poly_potency_vp"))

            # Re-importing JSON with reset_overrides=True still preserves IAP & reality manual values!
            st.import_json(sample, reset_overrides=True)
            self.assertTrue(st.get_iap("poly_potency_vp"))
            self.assertEqual(st.get_effective("frog.gem_multi", 1.0), (2.5, False))

            # Persistence reload
            st2 = AppState(Path(td) / "state.json")
            self.assertEqual(st2.game_version, "v2.2.64")
            self.assertIn("满配假设", st2.list_profiles())
            self.assertTrue(st2.get_iap("poly_potency_vp"))
            self.assertEqual(st2.get_effective("frog.gem_multi", 1.0), (2.5, False))


if __name__ == "__main__":
    unittest.main()
