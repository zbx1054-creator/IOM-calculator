"""Contract / Damage Calc 2.0 plugin module entry."""
from __future__ import annotations

import json
from pathlib import Path

from src.core.registry import ModuleDescriptor
from src.modules.contract_damage.ui import ContractDamageView


def get_descriptor() -> ModuleDescriptor:
    manifest = json.loads((Path(__file__).parent / "manifest.json").read_text(encoding="utf-8"))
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
        factory=lambda state, i18n, assets: ContractDamageView(state, i18n, assets),
        default_order=manifest.get("default_order", 15),
    )
