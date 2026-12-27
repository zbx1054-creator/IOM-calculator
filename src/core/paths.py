"""Resource and portable user-data path resolution (dev & PyInstaller onefile safe)."""
from __future__ import annotations

import os
import sys
from pathlib import Path


def get_bundle_root() -> Path:
    """Return root directory containing bundled `data/` and `assets/`."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent.parent


def get_app_dir() -> Path:
    """Return directory of the running executable (or project root in dev)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent.parent


def get_data_path(*parts: str) -> Path:
    return get_bundle_root().joinpath("data", *parts)


def get_asset_path(*parts: str) -> Path:
    return get_bundle_root().joinpath("assets", *parts)


def get_user_data_dir() -> Path:
    """Prefer portable `iom_calc_data` next to the exe if writable, else AppData."""
    portable = get_app_dir() / "iom_calc_data"
    try:
        portable.mkdir(parents=True, exist_ok=True)
        probe = portable / ".write_test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return portable
    except OSError:
        appdata = Path(os.environ.get("APPDATA", Path.home())) / "IOM-Calculator"
        appdata.mkdir(parents=True, exist_ok=True)
        return appdata
