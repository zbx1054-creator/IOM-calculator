"""Application entry point for IOM-Calculator."""
from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from src.core.assets import AssetManager
from src.core.i18n import I18nManager
from src.core.state import AppState
from src.modules import build_default_registry
from src.ui.main_window import MainWindow
from src.ui.theme import build_stylesheet


def main() -> int:
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName("IOM-Calculator")
    app.setStyleSheet(build_stylesheet())

    state = AppState()
    i18n = I18nManager()
    assets = AssetManager()
    registry = build_default_registry()

    win = MainWindow(state=state, i18n=i18n, registry=registry, assets=assets)
    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
