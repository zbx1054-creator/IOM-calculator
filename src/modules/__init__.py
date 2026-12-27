"""Plugin module registry bootstrap. Add new calculator modules here to register automatically."""
from __future__ import annotations

from src.core.registry import ModuleRegistry
from src.modules import (
    best_floor,
    contract_damage,
    fishing,
    frogspawn,
    gem_calculator,
    star_gain,
    strategy_guide,
    world3_checklist,
)


def build_default_registry() -> ModuleRegistry:
    reg = ModuleRegistry()
    for mod in (
        strategy_guide,
        gem_calculator,
        contract_damage,
        best_floor,
        star_gain,
        fishing,
        frogspawn,
        world3_checklist,
    ):
        reg.register(mod.get_descriptor())
    return reg
