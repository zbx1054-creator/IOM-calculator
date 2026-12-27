"""OB0-OB74 Progression Strategy Guide plugin module entry."""
from __future__ import annotations

import json
from pathlib import Path

from src.core.registry import ModuleDescriptor


def get_descriptor() -> ModuleDescriptor:
    manifest = json.loads((Path(__file__).parent / "manifest.json").read_text(encoding="utf-8"))

    def _factory(state, i18n, assets):
        from src.modules.strategy_guide.ui import StrategyGuideView

        return StrategyGuideView(state, i18n, assets)

    return ModuleDescriptor(
        module_id=manifest["module_id"],
        title_zh=manifest["title_zh"],
        title_en=manifest["title_en"],
        description_zh=manifest["description_zh"],
        description_en=manifest["description_en"],
        icon_name=manifest["icon"],
        version=manifest["version"],
        source_sheet=manifest["source_sheet"],
        category=manifest["category"],
        factory=_factory,
        default_order=manifest.get("default_order", 1),
    )
