"""Plugin module registry enabling modular discovery, toggling, and custom sidebar ordering."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Any


@dataclass
class ModuleDescriptor:
    module_id: str
    title_zh: str
    title_en: str
    description_zh: str
    description_en: str
    icon_name: str
    version: str
    source_sheet: str
    category: str
    factory: Callable[[Any, Any, Any], Any]
    can_disable: bool = True
    default_order: int = 100


class ModuleRegistry:
    def __init__(self) -> None:
        self._modules: dict[str, ModuleDescriptor] = {}

    def register(self, descriptor: ModuleDescriptor) -> None:
        self._modules[descriptor.module_id] = descriptor

    def get(self, module_id: str) -> ModuleDescriptor | None:
        return self._modules.get(module_id)

    def all_modules(self, order: list[str] | None = None) -> list[ModuleDescriptor]:
        items = list(self._modules.values())
        if not order:
            return sorted(items, key=lambda m: (m.default_order, m.module_id))
        rank = {mid: i for i, mid in enumerate(order)}
        return sorted(items, key=lambda m: (rank.get(m.module_id, 10000 + m.default_order), m.module_id))

    def visible_modules(self, order: list[str] | None = None, disabled: list[str] | None = None) -> list[ModuleDescriptor]:
        disabled_set = set(disabled or [])
        return [
            m for m in self.all_modules(order)
            if (not m.can_disable) or (m.module_id not in disabled_set)
        ]
