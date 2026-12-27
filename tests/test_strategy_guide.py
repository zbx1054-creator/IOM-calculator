"""Unit tests for the OB0-OB74 Strategy Guide module."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.modules.strategy_guide.engine import (
    count_search_matches,
    ensure_external_guide_exists,
    find_section_for_obelisk,
    load_guide_markdown,
    markdown_to_themed_html,
    parse_guide_sections,
    reset_to_bundled_guide,
    save_external_guide,
)


class TestStrategyGuideEngine(unittest.TestCase):
    def test_bundled_guide_loads_and_parses_12_sections(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            md, src, _ = load_guide_markdown(Path(td))
            self.assertEqual(src, "bundled")
            self.assertIn("OB0 - OB74", md)
            sections = parse_guide_sections(md)
            self.assertEqual(len(sections), 12)
            self.assertEqual(sections[1].ob_min, 0)
            self.assertEqual(sections[1].ob_max, 23)
            self.assertEqual(sections[-1].ob_min, 72)
            self.assertEqual(sections[-1].ob_max, 74)

    def test_obelisk_stage_matching(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            md, _, _ = load_guide_markdown(Path(td))
            sections = parse_guide_sections(md)
            self.assertIn("OB0 - OB23", find_section_for_obelisk(sections, 12).title)
            self.assertIn("OB37 - OB41", find_section_for_obelisk(sections, 38).title)
            self.assertIn("OB64 - OB65", find_section_for_obelisk(sections, 64).title)
            self.assertIn("OB72 - OB74", find_section_for_obelisk(sections, 80).title)

    def test_external_hot_reload_and_reset(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            udir = Path(td)
            ext = ensure_external_guide_exists(udir)
            self.assertTrue(ext.exists())
            save_external_guide("# Custom\n\n## 阶段一：OB0 - OB10\n测试内容", udir)
            md, src, _ = load_guide_markdown(udir)
            self.assertEqual(src, "external")
            self.assertIn("测试内容", md)
            restored = reset_to_bundled_guide(udir)
            self.assertIn("OB0 - OB74", restored)
            _, src2, _ = load_guide_markdown(udir)
            self.assertEqual(src2, "bundled")

    def test_markdown_renderer_and_search_highlight(self) -> None:
        sample = "# 标题\n\n> 提示 `code`\n\n## 阶段一：OB0 - OB23\n* **加粗** 与 `Ctrl+F`\n"
        rendered = markdown_to_themed_html(sample, highlight_query="加粗")
        self.assertIn("<a name='sec_0'></a><h2>", rendered)
        self.assertIn("<blockquote>", rendered)
        self.assertIn("<code>Ctrl+F</code>", rendered)
        self.assertIn("<span class='hl'>加粗</span>", rendered)
        self.assertEqual(count_search_matches(sample, "加粗"), 1)


if __name__ == "__main__":
    unittest.main()
