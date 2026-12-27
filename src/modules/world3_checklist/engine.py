"""World 3 Checklist engine: loads structured items, tracks progress, and evaluates rich JSON milestones."""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from src.core.paths import get_data_path
from src.core.state import AppState


# Exact gem cost parameters for fishing_enhance_array[0..14]
_FISHING_ENH_COSTS: list[tuple[int, int, int | None]] = [
    (500, 500, 99999),
    (750, 500, None),
    (850, 750, None),
    (1000, 750, None),
    (1150, 850, None),
    (1250, 950, None),
    (1450, 1050, None),
    (1750, 1125, None),
    (1950, 1325, None),
    (2450, 1775, None),
    (15000, 5000, None),
    (4450, 3475, None),
    (5550, 4250, None),
    (7550, 4950, None),
    (9550, 6250, None),
]

_FISHING_ENH_OTHER_MAX: list[tuple[int, int]] = [
    (1, 25), (2, 20), (3, 20), (4, 25), (5, 20), (6, 20),
    (7, 20), (8, 20), (9, 20), (10, 10), (11, 20), (12, 20), (13, 20),
]


def load_world3_data() -> dict[str, Any]:
    with open(get_data_path("world3_checklist_data.json"), "r", encoding="utf-8") as f:
        return json.load(f)


@dataclass
class SectionProgress:
    section_id: str
    done: int
    total: int

    @property
    def ratio(self) -> float:
        return (self.done / self.total) if self.total > 0 else 0.0


def _eval_rule(chk: dict[str, Any], state: AppState) -> bool | None:
    rtype = chk.get("type", "scalar")

    if rtype == "all":
        results = [_eval_rule(sub, state) for sub in chk.get("checks", [])]
        if any(r is None for r in results):
            return None
        return all(bool(r) for r in results)

    if rtype == "statue_count":
        set_num = int(chk.get("set", 2))
        min_tier = int(chk.get("min_tier", 2))
        req_count = int(chk.get("count", 9))
        found = 0
        got = 0
        for i in range(9):
            raw = state.get_raw_stat(f"statue_{i}_set{set_num}")
            if isinstance(raw, (int, float)):
                found += 1
                if int(raw) >= min_tier:
                    got += 1
        if found == 0:
            return None
        return got >= req_count

    if rtype == "array_all_gte":
        arr = state.get_raw_stat(chk["key"])
        if not isinstance(arr, list):
            return None
        start = int(chk.get("start", 0))
        end = int(chk.get("end", len(arr)))
        if len(arr) < end:
            return False
        gte = float(chk["gte"])
        return all(isinstance(arr[i], (int, float)) and float(arr[i]) >= gte for i in range(start, end))

    if rtype == "fishing_enh_gems":
        arr = state.get_raw_stat("fishing_enhance_array")
        if not isinstance(arr, list):
            return None
        spent = 0
        for idx, (base_g, step_g, cap_g) in enumerate(_FISHING_ENH_COSTS):
            lvl = int(arr[idx]) if idx < len(arr) and isinstance(arr[idx], (int, float)) else 0
            for k in range(max(0, lvl)):
                c = base_g + step_g * k
                if cap_g is not None:
                    c = min(c, cap_g)
                spent += c
        return spent >= float(chk["gte"])

    if rtype == "fishing_enh_others_max":
        arr = state.get_raw_stat("fishing_enhance_array")
        if not isinstance(arr, list) or len(arr) < 14:
            return None
        return all(int(arr[idx]) >= max_l for idx, max_l in _FISHING_ENH_OTHER_MAX)

    # Scalar or array index check
    key = chk.get("key")
    if not key:
        return None
    if "index" in chk:
        arr = state.get_raw_stat(key)
        idx = int(chk["index"])
        if not isinstance(arr, list) or idx >= len(arr):
            return None
        raw = arr[idx]
    else:
        raw = state.get_raw_stat(key)

    if raw is None:
        return None
    try:
        val = float(raw)
    except (TypeError, ValueError):
        return None
    if "gte" in chk:
        return val >= float(chk["gte"])
    return None


def has_json_check(item: dict[str, Any]) -> bool:
    return bool(item.get("json_check"))


def evaluate_json_hint(item: dict[str, Any], state: AppState) -> bool | None:
    """Return True if JSON confirms milestone reached, False if not yet, None if no auto-check."""
    chk = item.get("json_check")
    if not chk or not state.has_json:
        return None
    return _eval_rule(chk, state)


def compute_progress(data: dict[str, Any], checked_map: dict[str, bool]) -> tuple[int, int, dict[str, SectionProgress]]:
    total_done = 0
    total_count = 0
    by_section: dict[str, SectionProgress] = {}

    for sec in data["sections"]:
        sec_done = 0
        sec_total = 0
        for item in sec["items"]:
            if item.get("is_group"):
                continue
            sec_total += 1
            if checked_map.get(item["id"], False):
                sec_done += 1
        by_section[sec["id"]] = SectionProgress(sec["id"], sec_done, sec_total)
        total_done += sec_done
        total_count += sec_total

    return total_done, total_count, by_section


def sync_json_milestones(data: dict[str, Any], state: AppState) -> int:
    """Auto-check items whose JSON milestone is confirmed reached. Returns count newly checked."""
    checked = dict(state.get_manual("world3_checklist", {}))
    newly = 0
    for sec in data["sections"]:
        for item in sec["items"]:
            if item.get("is_group"):
                continue
            if not checked.get(item["id"], False) and evaluate_json_hint(item, state) is True:
                checked[item["id"]] = True
                newly += 1
    if newly:
        state.set_manual("world3_checklist", checked)
    return newly
