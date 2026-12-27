"""Frogspawn / Lootfrog expected rewards engine — exact port of Public Frogspawn Calculator."""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from src.core.paths import get_data_path
from src.core.state import AppState


def _f(val: Any, default: float = 0.0) -> float:
    try:
        return float(val)
    except (TypeError, ValueError):
        return default


def load_frogspawn_data() -> dict[str, Any]:
    with open(get_data_path("frogspawn_data.json"), "r", encoding="utf-8") as f:
        return json.load(f)


@dataclass
class FrogspawnParams:
    """All chances stored as percentage numbers (0..100) matching the game JSON and spreadsheet."""
    lootfrog_loot_multi: float = 1.0
    lootfrog_gem_multi: float = 1.0  # Manual input in spreadsheet (Main Calc!B16)
    lootfrog_golden_chance: float = 0.0
    lootfrog_golden_multi: float = 1.0
    lootfrog_big_chance: float = 0.0
    lootfrog_big_multi: float = 1.0
    lootfrog_massive_chance: float = 0.0
    lootfrog_massive_multi: float = 1.0
    lootfrog_triple_spawn_chance: float = 0.0
    lootfrog_10x_spawn_chance: float = 0.0
    lootfrog_capacity: float = 5.0


def extract_base_params(state: AppState) -> FrogspawnParams:
    p = FrogspawnParams()
    if not state.has_json:
        return p
    g = state.get_raw_stat
    p.lootfrog_loot_multi = _f(g("lootfrog_loot_multi", 1.0), 1.0)
    p.lootfrog_golden_chance = _f(g("lootfrog_golden_chance", 0.0), 0.0)
    p.lootfrog_golden_multi = _f(g("lootfrog_golden_multi", 1.0), 1.0)
    p.lootfrog_big_chance = _f(g("lootfrog_big_chance", 0.0), 0.0)
    p.lootfrog_big_multi = _f(g("lootfrog_big_multi", 1.0), 1.0)
    p.lootfrog_massive_chance = _f(g("lootfrog_massive_chance", 0.0), 0.0)
    p.lootfrog_massive_multi = _f(g("lootfrog_massive_multi", 1.0), 1.0)
    p.lootfrog_triple_spawn_chance = _f(g("lootfrog_triple_spawn_chance", 0.0), 0.0)
    p.lootfrog_10x_spawn_chance = _f(g("lootfrog_10x_spawn_chance", 0.0), 0.0)
    p.lootfrog_capacity = _f(g("lootfrog_capacity", 5.0), 5.0)
    return p


def apply_overrides(base: FrogspawnParams, state: AppState) -> FrogspawnParams:
    eff = FrogspawnParams(**base.__dict__)
    for field_name in base.__dataclass_fields__:
        val, is_ov = state.get_effective(f"frog.{field_name}", getattr(base, field_name))
        if is_ov:
            setattr(eff, field_name, float(val))
    return eff


@dataclass
class FrogRewardRow:
    reward_id: str
    en_name: str
    icon: str
    avg_per_frog: float
    avg_per_spawn: float
    avg_per_frogspawn: float


@dataclass
class FrogspawnResult:
    spawn_multiplier: float
    frogs_per_frogspawn: float
    variant_chances: dict[str, float]
    rows: list[FrogRewardRow]


def calculate_frogspawn(p: FrogspawnParams, data: dict[str, Any] | None = None) -> FrogspawnResult:
    """Exact port of `Avg Base Rewards` + `Main Calc` sheets."""
    data = data or load_frogspawn_data()
    entries = data["drop_entries"]
    total_weight = sum(float(e["weight"]) for e in entries)

    g_c = max(0.0, min(100.0, p.lootfrog_golden_chance)) / 100.0
    b_c = max(0.0, min(100.0, p.lootfrog_big_chance)) / 100.0
    m_c = max(0.0, min(100.0, p.lootfrog_massive_chance)) / 100.0

    # Variant probabilities (Avg Base Rewards!C17:H17)
    chances = {
        "basic": (1.0 - g_c) * (1.0 - b_c),
        "g_basic": g_c * (1.0 - b_c),
        "big": (1.0 - g_c) * b_c * (1.0 - m_c),
        "g_big": g_c * b_c * (1.0 - m_c),
        "huge": (1.0 - g_c) * b_c * m_c,
        "g_huge": g_c * b_c * m_c,
    }

    lm = p.lootfrog_loot_multi
    gm = p.lootfrog_golden_multi
    bm = p.lootfrog_big_multi
    mm = p.lootfrog_massive_multi

    per_entry_avg_frog: dict[str, float] = {}
    for e in entries:
        base = float(e["base"]) * (p.lootfrog_gem_multi if e.get("uses_gem_multi") else 1.0)
        caps = e.get("caps")

        v_basic = base * lm
        v_g_basic = base * lm * gm
        v_big = base * lm * bm
        v_g_big = base * lm * gm * bm
        v_huge = base * lm * bm * mm
        v_g_huge = base * lm * gm * bm * mm

        if caps:
            v_basic = min(v_basic, float(caps["basic"]))
            v_g_basic = min(v_g_basic, float(caps["basic"]))
            v_big = min(v_big, float(caps["big"]))
            v_g_big = min(v_g_big, float(caps["big"]))
            v_huge = min(v_huge, float(caps["huge"]))
            v_g_huge = min(v_g_huge, float(caps["huge"]))

        avg_total = (
            v_basic * chances["basic"]
            + v_g_basic * chances["g_basic"]
            + v_big * chances["big"]
            + v_g_big * chances["g_big"]
            + v_huge * chances["huge"]
            + v_g_huge * chances["g_huge"]
        )
        per_entry_avg_frog[e["id"]] = avg_total * float(e["weight"]) / total_weight

    # Main Calc!C2 & D2
    spawn_mult = (1.0 + 2.0 * p.lootfrog_triple_spawn_chance / 100.0) * (1.0 + 9.0 * p.lootfrog_10x_spawn_chance / 100.0)
    frogs_per_fspawn = spawn_mult * p.lootfrog_capacity

    rows: list[FrogRewardRow] = []
    for r in data["rewards_summary_order"]:
        avg_frog = sum(per_entry_avg_frog[eid] for eid in r["entries"])
        avg_spawn = avg_frog * spawn_mult
        avg_fspawn = avg_spawn * p.lootfrog_capacity
        rows.append(FrogRewardRow(
            reward_id=r["id"],
            en_name=r["en"],
            icon=r["icon"],
            avg_per_frog=avg_frog,
            avg_per_spawn=avg_spawn,
            avg_per_frogspawn=avg_fspawn,
        ))

    return FrogspawnResult(
        spawn_multiplier=spawn_mult,
        frogs_per_frogspawn=frogs_per_fspawn,
        variant_chances=chances,
        rows=rows,
    )
