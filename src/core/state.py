"""Dual-layer state manager: Game JSON base + Simulation overrides + Snapshots + Persistent checklists."""
from __future__ import annotations

import copy
import json
import time
from pathlib import Path
from typing import Any, Callable

from .paths import get_user_data_dir


class JsonParseError(ValueError):
    pass


def parse_game_json(raw_text: str) -> dict[str, Any]:
    """Parse Idle Obelisk Miner `exportstats` JSON (formatted or minified)."""
    text = (raw_text or "").strip()
    if not text:
        raise JsonParseError("JSON 内容为空")
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise JsonParseError(f"JSON 语法解析失败：{exc}") from exc

    if not isinstance(data, dict):
        raise JsonParseError("JSON 根节点必须是对象 {...}")

    # Support either {"version": "...", "stats": {...}} or a direct stats dict
    if "stats" in data and isinstance(data["stats"], dict):
        stats = data["stats"]
        version = str(data.get("version", "unknown"))
        export_time = data.get("time")
    else:
        stats = data
        version = str(data.get("version", "unknown"))
        export_time = data.get("time")

    if len(stats) < 5:
        raise JsonParseError("未检测到有效的游戏属性字段（stats 过少），请确认复制了完整的 EXPORTSTATS 导出内容")

    return {
        "version": version,
        "time": export_time,
        "imported_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "stats": stats,
    }


ACCOUNT_IAP_DEFAULTS: dict[str, Any] = {
    "founder_tier": "F2P",
    "poly_potency_vp": False,
    "three_quarter_bundle": False,
    "fish_bundle": False,
    "legendary_hauler_bundle": False,
    "halfway_package": False,
}


class AppState:
    """
    Three-layer source of truth for the entire calculator:
      1. `json_base`: parsed game JSON (`version`, `stats`, `imported_at`) — real game data
      2. `manual_data`: permanent non-JSON user data:
         - `account_iap`: permanent IAP purchases shared across all modules
         - `reality_values`: permanent manual fields edited in Reality Mode
         - checklists, bomb rotations, module preferences
      3. `profiles` (`overrides`): temporary/saved simulation overrides active only in Simulation Mode
    """

    DEFAULT_PROFILE = "默认模拟方案"
    MODE_REALITY = "reality"
    MODE_SIMULATION = "simulation"

    def __init__(self, storage_path: Path | None = None) -> None:
        self.storage_path: Path = storage_path or (get_user_data_dir() / "iom_state.json")
        self.json_base: dict[str, Any] | None = None
        self.profiles: dict[str, dict[str, Any]] = {
            self.DEFAULT_PROFILE: {"overrides": {}, "created_at": time.strftime("%Y-%m-%d %H:%M:%S")}
        }
        self.active_profile: str = self.DEFAULT_PROFILE
        self.manual_data: dict[str, Any] = {
            "world3_checklist": {},
            "best_floor_ui": {"selected_ore": "Tin", "selected_vein": "Stone Vein", "show_w4": False},
            "account_iap": dict(ACCOUNT_IAP_DEFAULTS),
            "reality_values": {},
        }
        self.preferences: dict[str, Any] = {
            "notation": "standard",
            "i18n": {},
            "modules_order": [],
            "modules_disabled": [],
            "auto_save_reality": True,
        }
        self._mode: str = self.MODE_REALITY
        self._sim_session_dirty: bool = False
        self._listeners: list[Callable[[str], None]] = []
        self.load()

    # --- Observer pattern ---
    def subscribe(self, callback: Callable[[str], None]) -> None:
        if callback not in self._listeners:
            self._listeners.append(callback)

    def unsubscribe(self, callback: Callable[[str], None]) -> None:
        if callback in self._listeners:
            self._listeners.remove(callback)

    def _emit(self, event: str) -> None:
        for cb in list(self._listeners):
            cb(event)

    # --- Persistence ---
    def load(self) -> None:
        if not self.storage_path.exists():
            return
        try:
            data = json.loads(self.storage_path.read_text(encoding="utf-8"))
        except Exception:
            return
        self.json_base = data.get("json_base")
        profiles = data.get("profiles")
        if isinstance(profiles, dict) and profiles:
            self.profiles = profiles
        ap = data.get("active_profile")
        if ap in self.profiles:
            self.active_profile = ap
        else:
            self.active_profile = next(iter(self.profiles))
        if isinstance(data.get("manual_data"), dict):
            self.manual_data.update(data["manual_data"])
        # Ensure nested defaults exist
        iap = dict(ACCOUNT_IAP_DEFAULTS)
        if isinstance(self.manual_data.get("account_iap"), dict):
            iap.update(self.manual_data["account_iap"])
        self.manual_data["account_iap"] = iap
        if not isinstance(self.manual_data.get("reality_values"), dict):
            self.manual_data["reality_values"] = {}
        if isinstance(data.get("preferences"), dict):
            self.preferences.update(data["preferences"])

    def save(self) -> None:
        payload = {
            "schema_version": 1,
            "json_base": self.json_base,
            "profiles": self.profiles,
            "active_profile": self.active_profile,
            "manual_data": self.manual_data,
            "preferences": self.preferences,
        }
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.storage_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.storage_path)

    # --- JSON Base Layer ---
    @property
    def has_json(self) -> bool:
        return self.json_base is not None and isinstance(self.json_base.get("stats"), dict)

    @property
    def game_version(self) -> str:
        return str(self.json_base.get("version", "未导入")) if self.has_json else "未导入"

    @property
    def stats_count(self) -> int:
        return len(self.json_base["stats"]) if self.has_json else 0

    def import_json(self, raw_text: str, reset_overrides: bool = False) -> dict[str, Any]:
        parsed = parse_game_json(raw_text)
        self.json_base = parsed
        if reset_overrides:
            self.profiles[self.active_profile]["overrides"] = {}
        self.save()
        self._emit("json_imported")
        return parsed

    def clear_json(self) -> None:
        self.json_base = None
        self.save()
        self._emit("json_imported")

    def get_raw_stat(self, key: str, default: Any = None) -> Any:
        if not self.has_json:
            return default
        return self.json_base["stats"].get(key, default)

    def get_raw_array_item(self, key: str, index: int, default: Any = 0) -> Any:
        arr = self.get_raw_stat(key)
        if isinstance(arr, list) and 0 <= index < len(arr):
            return arr[index]
        return default

    # --- Reality vs Simulation Mode & Permanent IAP/Manual Layer ---
    @property
    def mode(self) -> str:
        return self._mode

    @property
    def is_simulation_mode(self) -> bool:
        return self._mode == self.MODE_SIMULATION

    @property
    def has_unsaved_sim_changes(self) -> bool:
        return self.is_simulation_mode and (self._sim_session_dirty or len(self.current_overrides) > 0)

    @property
    def auto_save_reality(self) -> bool:
        return bool(self.preferences.get("auto_save_reality", True))

    def set_auto_save_reality(self, enabled: bool) -> None:
        self.preferences["auto_save_reality"] = bool(enabled)
        self.save()
        self._emit("preference_changed")

    def enter_simulation_mode(self) -> None:
        if self._mode == self.MODE_SIMULATION:
            return
        self._mode = self.MODE_SIMULATION
        self._sim_session_dirty = False
        self._emit("mode_changed")

    def exit_simulation_mode(self, save_changes: bool = False) -> None:
        if not save_changes:
            self.current_overrides.clear()
        self._mode = self.MODE_REALITY
        self._sim_session_dirty = False
        self.save()
        self._emit("mode_changed")

    def get_iap(self, key: str, default: Any = None) -> Any:
        iap = self.manual_data.setdefault("account_iap", dict(ACCOUNT_IAP_DEFAULTS))
        if key in iap:
            return iap[key]
        return ACCOUNT_IAP_DEFAULTS.get(key, default)

    def set_iap(self, key: str, value: Any) -> None:
        iap = self.manual_data.setdefault("account_iap", dict(ACCOUNT_IAP_DEFAULTS))
        iap[key] = value
        if self.auto_save_reality:
            self.save()
        self._emit("iap_changed")

    def get_reality(self, key: str, default: Any = None) -> Any:
        rv = self.manual_data.setdefault("reality_values", {})
        return rv.get(key, default)

    def set_reality(self, key: str, value: Any, default_base: Any = None) -> None:
        rv = self.manual_data.setdefault("reality_values", {})
        if default_base is not None and _values_equal(value, default_base):
            rv.pop(key, None)
        else:
            rv[key] = value
        if self.auto_save_reality:
            self.save()
        self._emit("reality_changed")

    def save_reality_now(self) -> None:
        self.save()
        self._emit("reality_changed")

    # --- Dual-layer Override System ---
    @property
    def current_overrides(self) -> dict[str, Any]:
        return self.profiles[self.active_profile].setdefault("overrides", {})

    def get_effective(self, key: str, base_value: Any) -> tuple[Any, bool]:
        """Return (effective_value, is_overridden). In Reality mode, returns permanent reality value without sim overrides."""
        rv = self.manual_data.get("reality_values", {})
        reality_val = rv.get(key, base_value)
        if not self.is_simulation_mode:
            return reality_val, False
        ov = self.current_overrides
        if key in ov:
            return ov[key], True
        return reality_val, False

    def set_override(self, key: str, value: Any, base_value: Any = None) -> None:
        if not self.is_simulation_mode:
            self.set_reality(key, value, default_base=base_value)
            return
        rv = self.manual_data.get("reality_values", {})
        eff_base = rv.get(key, base_value)
        ov = self.current_overrides
        if eff_base is not None and _values_equal(value, eff_base):
            ov.pop(key, None)
        else:
            ov[key] = value
        self._sim_session_dirty = True
        self._emit("override_changed")

    def clear_override(self, key: str) -> None:
        if not self.is_simulation_mode:
            rv = self.manual_data.setdefault("reality_values", {})
            if key in rv:
                del rv[key]
                if self.auto_save_reality:
                    self.save()
                self._emit("reality_changed")
            return
        if key in self.current_overrides:
            del self.current_overrides[key]
            self._sim_session_dirty = True
            self._emit("override_changed")

    def clear_overrides_by_prefix(self, prefix: str) -> int:
        if not self.is_simulation_mode:
            return 0
        ov = self.current_overrides
        keys = [k for k in ov if k.startswith(prefix)]
        for k in keys:
            del ov[k]
        if keys:
            self._sim_session_dirty = True
            self._emit("override_changed")
        return len(keys)

    def clear_all_overrides(self) -> None:
        self.current_overrides.clear()
        self._sim_session_dirty = False
        self.save()
        self._emit("override_changed")

    def count_overrides(self, prefix: str | None = None) -> int:
        if not self.is_simulation_mode:
            return 0
        ov = self.current_overrides
        if prefix is None:
            return len(ov)
        return sum(1 for k in ov if k.startswith(prefix))

    # --- Profiles / Snapshots ---
    def list_profiles(self) -> list[str]:
        return list(self.profiles.keys())

    def switch_profile(self, name: str) -> None:
        if name in self.profiles and name != self.active_profile:
            self.active_profile = name
            self.save()
            self._emit("profile_changed")

    def create_profile(self, name: str, clone_current: bool = True) -> None:
        clean = name.strip()
        if not clean:
            raise ValueError("方案名称不能为空")
        if clean in self.profiles:
            raise ValueError(f"方案“{clean}”已存在")
        overrides = copy.deepcopy(self.current_overrides) if clone_current else {}
        self.profiles[clean] = {
            "overrides": overrides,
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        self.active_profile = clean
        self.save()
        self._emit("profile_changed")

    def delete_profile(self, name: str) -> None:
        if name not in self.profiles:
            return
        if len(self.profiles) <= 1:
            raise ValueError("至少需要保留一个模拟方案")
        del self.profiles[name]
        if self.active_profile == name:
            self.active_profile = next(iter(self.profiles))
        self.save()
        self._emit("profile_changed")

    # --- Manual Data & Preferences ---
    def get_manual(self, section: str, default: Any = None) -> Any:
        return self.manual_data.get(section, default)

    def set_manual(self, section: str, value: Any, emit_event: str = "manual_changed") -> None:
        self.manual_data[section] = value
        self.save()
        self._emit(emit_event)

    @property
    def notation(self) -> str:
        return self.preferences.get("notation", "standard")

    def set_notation(self, notation: str) -> None:
        if notation in ("standard", "scientific") and notation != self.notation:
            self.preferences["notation"] = notation
            self.save()
            self._emit("preference_changed")


def _values_equal(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return bool(a) is bool(b)
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b)) < 1e-9
    return a == b
