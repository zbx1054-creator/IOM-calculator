import json
import tempfile
import unittest
from pathlib import Path

from src.core.state import AppState
from src.modules.world3_checklist.engine import (
    compute_progress,
    load_world3_data,
    sync_json_milestones,
)


class TestWorld3Checklist(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
