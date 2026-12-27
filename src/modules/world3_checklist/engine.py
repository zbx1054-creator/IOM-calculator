"""World 3 Checklist engine: loads structured items, tracks progress, and evaluates optional JSON milestones."""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from src.core.paths import get_data_path
from src.core.state import AppState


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


def evaluate_json_hint(item: dict[str, Any], state: AppState) -> bool | None:
    """Return True if JSON confirms milestone reached, False if not yet, None if no auto-check."""
    chk = item.get("json_check")
    if not chk or not state.has_json:
        return None
    raw = state.get_raw_stat(chk["key"])
    if raw is None:
        return None
    try:
        val = float(raw)
    except (TypeError, ValueError):
        return None
    if "gte" in chk:
        return val >= float(chk["gte"])
    return None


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
