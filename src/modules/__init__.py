"""Plugin module registry bootstrap. Add new calculator modules here to register automatically."""
from __future__ import annotations

from src.core.registry import ModuleRegistry
from src.modules import best_floor, frogspawn, gem_calculator, world3_checklist


def build_default_registry() -> ModuleRegistry:
    reg = ModuleRegistry()
    for mod in (gem_calculator, best_floor, frogspawn, world3_checklist):
        reg.register(mod.get_descriptor())
    return reg
