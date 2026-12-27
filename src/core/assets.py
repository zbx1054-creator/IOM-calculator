"""Cached pixel-art icon and pixmap loader."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPixmap

from .paths import get_asset_path


class AssetManager:
    def __init__(self) -> None:
        self._pixmap_cache: dict[tuple[str, int], QPixmap] = {}
        self._icon_cache: dict[tuple[str, int], QIcon] = {}

    def pixmap(self, rel_path: str, size: int = 24) -> QPixmap:
        key = (rel_path, size)
        if key in self._pixmap_cache:
            return self._pixmap_cache[key]
        full = get_asset_path("icons", *rel_path.split("/"))
        pm = QPixmap(str(full)) if full.exists() else QPixmap()
        if not pm.isNull() and size > 0:
            pm = pm.scaled(size, size, Qt.KeepAspectRatio, Qt.FastTransformation)
        self._pixmap_cache[key] = pm
        return pm

    def icon(self, rel_path: str, size: int = 24) -> QIcon:
        key = (rel_path, size)
        if key in self._icon_cache:
            return self._icon_cache[key]
        pm = self.pixmap(rel_path, size)
        ic = QIcon(pm) if not pm.isNull() else QIcon()
        self._icon_cache[key] = ic
        return ic
