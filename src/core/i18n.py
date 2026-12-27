"""Bilingual localization engine: Chinese default with hover English tooltips and toggleable inline parentheses."""
from __future__ import annotations

import json
from typing import Callable

from .paths import get_data_path


class I18nManager:
    """
    Modes:
      - 'zh_hover': Display pure Chinese; English original appears in hover tooltip.
      - 'zh_en':    Display Chinese + English in parentheses for enabled categories, e.g. `锡矿 (Tin)`.
      - 'en':       Display original English game terms.
    """

    MODE_ZH_HOVER = "zh_hover"
    MODE_ZH_EN = "zh_en"
    MODE_EN = "en"

    def __init__(self, glossary_path=None) -> None:
        path = glossary_path or get_data_path("i18n", "glossary.json")
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        self.categories: dict[str, dict[str, str]] = raw.get("categories", {})
        self.terms: dict[str, dict[str, str]] = raw.get("terms", {})
        # Case-insensitive index for lookups
        self._ci_index: dict[str, str] = {k.lower(): k for k in self.terms}

        self.mode: str = self.MODE_ZH_HOVER
        self.expanded_categories: dict[str, bool] = {
            "ore": True,
            "vein": True,
            "item": True,
            "upgrade": True,
            "stat": False,
        }
        self._listeners: list[Callable[[], None]] = []

    def subscribe(self, callback: Callable[[], None]) -> None:
        if callback not in self._listeners:
            self._listeners.append(callback)

    def unsubscribe(self, callback: Callable[[], None]) -> None:
        if callback in self._listeners:
            self._listeners.remove(callback)

    def _notify(self) -> None:
        for cb in list(self._listeners):
            cb()

    def load_settings(self, data: dict) -> None:
        mode = data.get("mode")
        if mode in (self.MODE_ZH_HOVER, self.MODE_ZH_EN, self.MODE_EN):
            self.mode = mode
        cats = data.get("expanded_categories")
        if isinstance(cats, dict):
            for k in self.expanded_categories:
                if k in cats:
                    self.expanded_categories[k] = bool(cats[k])

    def export_settings(self) -> dict:
        return {
            "mode": self.mode,
            "expanded_categories": dict(self.expanded_categories),
        }

    def set_mode(self, mode: str) -> None:
        if mode in (self.MODE_ZH_HOVER, self.MODE_ZH_EN, self.MODE_EN) and mode != self.mode:
            self.mode = mode
            self._notify()

    def set_category_expanded(self, category: str, enabled: bool) -> None:
        if category in self.expanded_categories and self.expanded_categories[category] != enabled:
            self.expanded_categories[category] = enabled
            self._notify()

    def lookup(self, en_key: str) -> tuple[str, str, str]:
        """Return (zh, canonical_en, category)."""
        entry = self.terms.get(en_key)
        canonical = en_key
        if entry is None:
            canon = self._ci_index.get(en_key.lower())
            if canon:
                entry = self.terms[canon]
                canonical = canon
        if entry is None:
            return en_key, en_key, "other"
        return entry.get("zh", canonical), canonical, entry.get("cat", "other")

    def term(self, en_key: str, zh_fallback: str | None = None, category_override: str | None = None) -> str:
        """Format a game term according to current mode and category expansion toggles."""
        zh, canonical_en, cat = self.lookup(en_key)
        if zh == canonical_en and zh_fallback:
            zh = zh_fallback
        if category_override:
            cat = category_override

        if self.mode == self.MODE_EN:
            return canonical_en
        if self.mode == self.MODE_ZH_EN and self.expanded_categories.get(cat, True):
            if zh.lower() == canonical_en.lower():
                return zh
            return f"{zh} ({canonical_en})"
        return zh

    def tooltip(self, en_key: str, json_key: str | None = None, extra_zh: str | None = None) -> str:
        """Build a clean bilingual hover tooltip showing the game's original English term."""
        zh, canonical_en, _ = self.lookup(en_key)
        lines = []
        if self.mode == self.MODE_EN:
            lines.append(f"中文：{zh}")
        else:
            lines.append(f"游戏英文原名：{canonical_en}")
        if json_key:
            lines.append(f"JSON 字段：{json_key}")
        if extra_zh:
            lines.append(extra_zh)
        return "\n".join(lines)

    def text(self, zh: str, en: str, category: str = "ui") -> str:
        """Translate arbitrary UI/checklist string with optional English expansion."""
        if self.mode == self.MODE_EN:
            return en
        if self.mode == self.MODE_ZH_EN and self.expanded_categories.get(category, False):
            return f"{zh} ({en})"
        return zh
