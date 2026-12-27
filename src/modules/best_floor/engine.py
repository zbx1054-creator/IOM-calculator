"""Best Floor To Farm (Ore & Veins) calculation engine — exact port of V3.4.6 spreadsheet."""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from typing import Any

from src.core.paths import get_data_path
from src.core.state import AppState


def _f(val: Any, default: float = 0.0) -> float:
    try:
        return float(val)
    except (TypeError, ValueError):
        return default


def _b(val: Any, default: bool = False) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return val != 0
    if isinstance(val, str):
        return val.strip().lower() in ("true", "1", "yes", "y")
    return default


def _clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def load_best_floor_data() -> dict[str, Any]:
    with open(get_data_path("best_floor_data.json"), "r", encoding="utf-8") as f:
        return json.load(f)


def floor_world(floor: int) -> int:
    if floor <= 42:
        return 1
    if floor <= 72:
        return 2
    if floor <= 102:
        return 3
    return 4


def floor_ores(floor: int) -> tuple[int, int, float, float]:
    """Return (ore_a_idx_1based, ore_b_idx_1based, share_a, share_b)."""
    # Excel ROUND(floor/2, 0) rounds half up: (floor + 1) // 2
    ore_a = (floor + 1) // 2 + max(0, (floor - 13) // 6)
    ore_b = ore_a + 1
    share_a, share_b = (0.8, 0.2) if (floor % 2 == 1) else (0.5, 0.5)
    return ore_a, ore_b, share_a, share_b


def compute_floor_modifier(floor: int, rules: list[dict[str, Any]]) -> dict[str, Any]:
    golden_override: float | None = None
    rainbow_mult = 1.0
    golden_ore_mult = 1.0
    prismatic_delta = 0.0
    portal_mult = 1.0
    speed_mult = 1.0
    notes: list[str] = []

    for r in rules:
        if r["from_floor"] <= floor <= r["to_floor"]:
            if r.get("golden_floor_override") is not None:
                val = float(r["golden_floor_override"])
                golden_override = val if golden_override is None else max(golden_override, val)
            rainbow_mult *= float(r.get("rainbow_multi_mult", 1.0))
            golden_ore_mult *= float(r.get("golden_ore_multi_mult", 1.0))
            prismatic_delta += float(r.get("prismatic_chance_delta", 0.0))
            portal_mult *= float(r.get("portal_chance_mult", 1.0))
            speed_mult *= float(r.get("game_speed_mult", 1.0))
            if r.get("note"):
                notes.append(r["note"])

    is_negative = (
        golden_override is not None
        or abs(rainbow_mult - 1.0) > 1e-12
        or abs(golden_ore_mult - 1.0) > 1e-12
        or abs(prismatic_delta) > 1e-12
        or abs(portal_mult - 1.0) > 1e-12
    )
    return {
        "golden_floor_override": golden_override,
        "rainbow_multi_mult": rainbow_mult,
        "golden_ore_multi_mult": golden_ore_mult,
        "prismatic_chance_delta": prismatic_delta,
        "portal_chance_mult": portal_mult,
        "game_speed_mult": speed_mult,
        "is_negative": is_negative,
        "notes": notes,
    }


def w4_speed_modifier_from_quests(quests_done: float, brackets: list[dict[str, Any]]) -> float:
    for br in brackets:
        if quests_done >= br["min_quests"]:
            return float(br["modifier"])
    return 0.8


@dataclass
class BestFloorParams:
    """All editable/JSON-backed inputs for Best Ore & Best Veins."""
    # General
    worlds_unlocked: int = 1
    current_floor: int = 1
    game_speed_multi: float = 1.0  # Base game speed (floor modifiers stripped)
    w3_speed_notice: bool = False
    w4_speed_modifier: float = 0.8
    ores_per_screen: float = 10.0

    # Floor & Ore multipliers (chances stored as 0..1 ratios)
    ore_income_multi: float = 1.0
    golden_floor_chance: float = 0.0
    golden_floor_multi: float = 1.0
    rainbow_floor_chance: float = 0.0
    rainbow_floor_multi: float = 1.0
    galactic_floor_chance: float = 0.0
    galactic_floor_multi: float = 1.0
    prismatic_floor_chance: float = 0.0
    prismatic_floor_chance_raw: float = 0.0
    prismatic_floor_multi: float = 1.0
    golden_ore_chance: float = 0.0
    golden_ore_multi: float = 1.0
    rainbow_ore_chance: float = 0.0
    rainbow_ore_multi: float = 1.0

    # Void Portal
    void_portal_chance: float = 0.0
    void_portal_chance_raw: float = 0.0
    void_portal_base_multi: float = 1.0
    void_portal_multi: float = 0.0
    golden_void_portal_chance: float = 0.0
    golden_void_portal_multi: float = 1.0
    rainbow_void_portal_chance: float = 0.0
    rainbow_void_portal_multi: float = 1.0
    galactic_void_portal_chance: float = 0.0
    galactic_void_portal_multi: float = 1.0

    # Drones & Steak (for reminders/checks)
    void_drone_owned: bool = False
    void_drone_equipped: bool = False
    void_drone_fueled: bool = False
    minotaur_drone_owned: bool = False
    minotaur_drone_equipped: bool = False
    minotaur_drone_fueled: bool = False
    veinseeker_drone_equipped: bool = False
    veinseeker_drone_fueled: bool = False
    golden_steak_active: bool = False
    golden_steak_remaining_sec: float = 0.0

    # Veins
    vein_spawn_rate_multi: float = 1.0
    vein_income_multi: float = 1.0
    golden_vein_chance: float = 0.0
    golden_vein_multi: float = 1.0
    rainbow_vein_chance: float = 0.0
    rainbow_vein_multi: float = 1.0
    gleaming_vein_chance: float = 0.0
    gleaming_vein_multi: float = 1.0
    vein_unlocked_count: int = 21
    vein_2x_count: int = 0
    veinmorpher_morph_chance: float = 0.0
    veinmorpher_golden_chance: float = 0.0

    # Bombs & Crafting (JSON-driven, overridable)
    free_craft_chance: float = 0.0
    craft_2x_chance: float = 0.0
    craft_3x_chance: float = 0.0
    craft_5x_chance: float = 0.0
    craft_10x_chance: float = 0.0
    craft_20x_chance: float = 0.0
    craft_100x_chance: float = 0.0
    bar_craft_cost_multi: float = 1.0
    bop_make_gold_chance: float = 0.0
    bop_multi: float = 1.0
    transmuter_multi: float = 1.0
    transmuter_apply_bop_chance: float = 0.0

    bomb_damage: float = 0.0
    bomb_additional_multi: float = 0.0
    bomb_crit_chance: float = 0.0
    bomb_crit_multi: float = 1.0
    bomb_super_crit_chance: float = 0.0
    bomb_super_crit_multi: float = 1.0
    bomb_ultra_crit_chance: float = 0.0
    bomb_ultra_crit_multi: float = 1.0
    bomb_omega_crit_chance: float = 0.0
    bomb_omega_crit_multi: float = 1.0

    # Metadata
    is_json_loaded: bool = False
    json_version: str = ""


def extract_base_params(state: AppState, data: dict[str, Any] | None = None) -> BestFloorParams:
    """Build baseline BestFloorParams directly from the imported game JSON (or clean defaults)."""
    data = data or load_best_floor_data()
    p = BestFloorParams()
    if not state.has_json:
        return p

    p.is_json_loaded = True
    p.json_version = state.game_version
    g = state.get_raw_stat
    ga = state.get_raw_array_item

    p.worlds_unlocked = max(1, min(4, int(_f(g("worlds_unlocked", 1), 1))))
    p.current_floor = max(1, min(132, int(_f(g("current_floor", 1), 1))))
    p.w3_speed_notice = _f(ga("fishing_notices_array", 14, 0)) >= 1.0
    w4_quests = _f(g("world_4_quest_progress", 0))
    p.w4_speed_modifier = w4_speed_modifier_from_quests(w4_quests, data["w4_speed_brackets"])

    # Strip floor speed penalties from raw game_speed_multi (Best Ore!V28)
    raw_speed = _f(g("game_speed_multi", 1.0), 1.0)
    cur_mod = compute_floor_modifier(p.current_floor, data["floor_modifiers"])
    w3_div = 0.7 if (73 <= p.current_floor <= 102 and not p.w3_speed_notice) else 1.0
    w4_div = (1.0 - p.w4_speed_modifier) if (103 <= p.current_floor <= 132) else 1.0
    fl_div = cur_mod["game_speed_mult"] or 1.0
    p.game_speed_multi = raw_speed / w3_div / (w4_div or 1.0) / fl_div

    p.ores_per_screen = _f(g("ores_per_screen", 10.0), 10.0)
    p.ore_income_multi = _f(g("ore_income_multi", 1.0), 1.0)

    p.golden_floor_chance = _clamp(_f(g("golden_floor_chance", 0.0)) / 100.0, 0.0, 1.0)
    p.golden_floor_multi = _f(g("golden_floor_multi", 1.0), 1.0)
    p.rainbow_floor_chance = _clamp(_f(g("rainbow_floor_chance", 0.0)) / 100.0, 0.0, 1.0)
    p.rainbow_floor_multi = _f(g("rainbow_floor_multi", 1.0), 1.0)
    p.galactic_floor_chance = _clamp(_f(g("galactic_floor_chance", 0.0)) / 100.0, 0.0, 1.0)
    p.galactic_floor_multi = _f(g("galactic_floor_multi", 1.0), 1.0)
    p.prismatic_floor_chance_raw = _f(g("prismatic_floor_chance", 0.0)) / 100.0
    p.prismatic_floor_chance = _clamp(p.prismatic_floor_chance_raw, 0.0, 1.0)
    p.prismatic_floor_multi = _f(g("prismatic_floor_multi", 1.0), 1.0)

    p.golden_ore_chance = _clamp(_f(g("golden_ore_chance", 0.0)) / 100.0, 0.0, 1.0)
    p.golden_ore_multi = _f(g("golden_ore_multi", 1.0), 1.0)
    p.rainbow_ore_chance = _clamp(_f(g("rainbow_ore_chance", 0.0)) / 100.0, 0.0, 1.0)
    p.rainbow_ore_multi = _f(g("rainbow_ore_multi", 1.0), 1.0)

    # Drones
    p.void_drone_owned = _f(ga("drones_suit_owned_array", 7, 0)) >= 1.0
    p.void_drone_equipped = _b(g("is_drone_void_equipped", False))
    p.void_drone_fueled = _b(g("is_drone_void_equipped_and_fueled", False))
    p.minotaur_drone_owned = _f(ga("drones_suit_owned_array", 10, 0)) >= 1.0
    p.minotaur_drone_equipped = _b(g("is_drone_minotaur_equipped", False))
    p.minotaur_drone_fueled = _b(g("is_drone_minotaur_equipped_and_fueled", False))
    p.veinseeker_drone_equipped = _b(g("is_drone_veinseeker_equipped", False))
    p.veinseeker_drone_fueled = _b(g("is_drone_veinseeker_equipped_and_fueled", False))

    # Golden Steak
    steak_time = _f(ga("item_uptime_array", 25, 0.0))
    p.golden_steak_active = steak_time > 0
    if p.golden_steak_active:
        spd_factor = raw_speed * (2.0 if 107 <= p.current_floor <= 108 else 1.0)
        p.golden_steak_remaining_sec = steak_time / max(spd_factor, 1e-9)

    # Void Portal (Best Ore!V19..V27)
    p.void_portal_chance_raw = _f(g("void_portal_chance", 0.0)) / 100.0
    p.void_portal_chance = _clamp(p.void_portal_chance_raw, 0.0, 1.0)
    p.void_portal_base_multi = _f(g("void_portal_base_multi", 1.0), 1.0)
    if p.void_portal_chance <= 0:
        p.void_portal_multi = 0.0
    elif not p.void_drone_fueled:
        p.void_portal_multi = 1.0
    else:
        p.void_portal_multi = _f(g("void_portal_multi", 0.0), 0.0)

    p.golden_void_portal_chance = _clamp(_f(g("golden_void_portal_chance", 0.0)) / 100.0, 0.0, 1.0)
    p.golden_void_portal_multi = _f(g("golden_void_portal_multi", 1.0), 1.0)
    p.rainbow_void_portal_chance = _clamp(_f(g("rainbow_void_portal_chance", 0.0)) / 100.0, 0.0, 1.0)
    p.rainbow_void_portal_multi = _f(g("rainbow_void_portal_multi", 1.0), 1.0)
    p.galactic_void_portal_chance = _clamp(_f(g("galactic_void_portal_chance", 0.0)) / 100.0, 0.0, 1.0)
    p.galactic_void_portal_multi = _f(g("galactic_void_portal_multi", 1.0), 1.0)

    # Veins
    p.vein_spawn_rate_multi = _f(g("vein_spawn_rate_multi", 1.0), 1.0)
    p.vein_income_multi = _f(g("vein_income_multi", 1.0), 1.0)
    p.golden_vein_chance = _clamp(_f(g("golden_vein_chance", 0.0)) / 100.0, 0.0, 1.0)
    p.golden_vein_multi = _f(g("golden_vein_multi", 1.0), 1.0)
    p.rainbow_vein_chance = _clamp(_f(g("rainbow_vein_chance", 0.0)) / 100.0, 0.0, 1.0)
    p.rainbow_vein_multi = _f(g("rainbow_vein_multi", 1.0), 1.0)
    p.gleaming_vein_chance = _clamp(_f(g("gleaming_vein_chance", 0.0)) / 100.0, 0.0, 1.0)
    p.gleaming_vein_multi = _f(g("gleaming_vein_multi", 1.0), 1.0)

    v_res = g("vein_researched_array", 21)
    p.vein_unlocked_count = len(v_res) if isinstance(v_res, list) else int(_f(v_res, 21))
    v_2x = g("vein_2x_spawn_array", 0)
    p.vein_2x_count = len(v_2x) if isinstance(v_2x, list) else int(_f(v_2x, 0))

    # Crafting & Bombs
    p.free_craft_chance = _clamp(_f(g("free_craft_chance", 0.0)) / 100.0, 0.0, 0.9999)
    p.craft_2x_chance = _clamp(_f(g("double_craft_chance", 0.0)) / 100.0, 0.0, 1.0)
    p.craft_3x_chance = _clamp(_f(g("triple_craft_chance", 0.0)) / 100.0, 0.0, 1.0)
    p.craft_5x_chance = _clamp(_f(g("craft_5x_chance", 0.0)) / 100.0, 0.0, 1.0)
    p.craft_10x_chance = _clamp(_f(g("craft_10x_chance", 0.0)) / 100.0, 0.0, 1.0)
    p.craft_20x_chance = _clamp(_f(g("craft_20x_chance", 0.0)) / 100.0, 0.0, 1.0)
    p.craft_100x_chance = _clamp(_f(g("craft_100x_chance", 0.0)) / 100.0, 0.0, 1.0)
    p.bar_craft_cost_multi = _f(g("bar_craft_cost_multi", 1.0), 1.0)
    p.bop_make_gold_chance = _clamp(_f(g("bomb_of_plenty_make_gold_chance", 0.0)) / 100.0, 0.0, 1.0)
    p.bop_multi = _f(g("bomb_of_plenty_multi", 1.0), 1.0)
    p.transmuter_multi = _f(g("bomb_transmuter_multi", 1.0), 1.0)
    p.transmuter_apply_bop_chance = _clamp(_f(g("bomb_trans_apply_bop_chance", 0.0)) / 100.0, 0.0, 1.0)

    p.bomb_damage = _f(g("bomb_damage", 0.0))
    p.bomb_additional_multi = _f(g("bomb_additional_multiplier", 0.0))
    p.bomb_crit_chance = _clamp(_f(g("bomb_crit_chance", 0.0)) / 100.0, 0.0, 1.0)
    p.bomb_crit_multi = _f(g("bomb_crit_damage", 1.0), 1.0)
    p.bomb_super_crit_chance = _clamp(_f(g("bomb_super_crit_chance", 0.0)) / 100.0, 0.0, 1.0)
    p.bomb_super_crit_multi = _f(g("bomb_super_crit_damage", 1.0), 1.0)
    p.bomb_ultra_crit_chance = _clamp(_f(g("bomb_ultra_crit_chance", 0.0)) / 100.0, 0.0, 1.0)
    p.bomb_ultra_crit_multi = _f(g("bomb_ultra_crit_damage", 1.0), 1.0)
    p.bomb_omega_crit_chance = _clamp(_f(g("bomb_omega_crit_chance", 0.0)) / 100.0, 0.0, 1.0)
    p.bomb_omega_crit_multi = _f(g("bomb_omega_crit_damage", 1.0), 1.0)

    return p


def apply_overrides(base: BestFloorParams, state: AppState) -> BestFloorParams:
    """Apply reality manual values and simulation overrides (`bf.*`) onto baseline params."""
    eff = BestFloorParams(**base.__dict__)
    for field_name in base.__dataclass_fields__:
        key = f"bf.{field_name}"
        bval = getattr(base, field_name)
        val, _is_ov = state.get_effective(key, bval)
        if isinstance(bval, bool):
            coerced = bool(val)
        elif isinstance(bval, int):
            coerced = int(round(float(val)))
        elif isinstance(bval, float):
            coerced = float(val)
        else:
            coerced = val
        if coerced != bval:
            setattr(eff, field_name, coerced)
            if field_name == "void_portal_chance":
                eff.void_portal_chance_raw = max(float(coerced), eff.void_portal_chance_raw if float(coerced) >= 1.0 else float(coerced))
            elif field_name == "prismatic_floor_chance":
                eff.prismatic_floor_chance_raw = float(coerced)
    return eff


def check_ore_oneshot(ore: dict[str, Any], p: BestFloorParams) -> bool:
    """Exact port of Floors!AY2:AY87."""
    if not p.is_json_loaded and p.bomb_damage <= 0:
        return True
    effective_bomb_dmg = p.bomb_damage * min(1.0 + p.bomb_additional_multi, 99999.0)
    red = float(ore.get("damage_reduction", 0.0))
    tier = ore.get("crit_tier_needed", "")
    bd = effective_bomb_dmg * (1.0 - red)
    bdc = bd * p.bomb_crit_multi
    bds = bdc * p.bomb_super_crit_multi
    bdu = bds * p.bomb_ultra_crit_multi
    bdo = bdu * p.bomb_omega_crit_multi
    hp = float(ore["health"])

    if tier == "Super" and p.bomb_super_crit_chance < 1.0:
        return False
    if tier == "Ultra" and p.bomb_ultra_crit_chance < 1.0:
        return False
    if tier == "Omega" and p.bomb_omega_crit_chance < 1.0:
        return False

    if bd > hp:
        return True
    if p.bomb_crit_chance >= 1.0 and bdc > hp:
        return True
    if p.bomb_super_crit_chance >= 1.0 and bds > hp:
        return True
    if p.bomb_ultra_crit_chance >= 1.0 and bdu > hp:
        return True
    if p.bomb_omega_crit_chance >= 1.0 and bdo > hp:
        return True
    return False


def _void_portal_breakdown(p: BestFloorParams) -> dict[str, float]:
    vp_c = _clamp(p.void_portal_chance, 0.0, 1.0)
    g_c = _clamp(p.golden_void_portal_chance, 0.0, 1.0)
    r_c = _clamp(p.rainbow_void_portal_chance, 0.0, 1.0)
    gal_c = _clamp(p.galactic_void_portal_chance, 0.0, 1.0)

    p_none = 1.0 - vp_c
    p_gal = vp_c * g_c * r_c * gal_c
    p_rain = vp_c * g_c * r_c - p_gal
    p_gold = vp_c * g_c - (p_rain + p_gal)
    p_norm = vp_c - (p_gold + p_rain + p_gal)

    m_norm = p.void_portal_multi * p.void_portal_base_multi
    m_gold = m_norm * p.golden_void_portal_multi
    m_rain = m_gold * p.rainbow_void_portal_multi
    m_gal = m_rain * p.galactic_void_portal_multi

    portal_value_per_rock = p_norm * m_norm + p_gold * m_gold + p_rain * m_rain + p_gal * m_gal
    avg_void_mult = p_none * 1.0 + portal_value_per_rock
    avg_portal_only = (portal_value_per_rock / vp_c) if vp_c > 0 else 0.0
    return {
        "p_none": p_none,
        "p_norm": p_norm,
        "p_gold": p_gold,
        "p_rain": p_rain,
        "p_gal": p_gal,
        "m_norm": m_norm,
        "m_gold": m_gold,
        "m_rain": m_rain,
        "m_gal": m_gal,
        "portal_value_per_rock": portal_value_per_rock,
        "avg_void_mult": avg_void_mult,
        "avg_portal_only": avg_portal_only,
    }


@dataclass
class OreRankRow:
    rank: int
    floor: int
    world: int
    ore_a_name: str
    ore_b_name: str
    value_pct: float
    raw_value: float
    increase_vs_below: float | None
    can_oneshot: bool
    is_negative_floor: bool
    modifier_notes: list[str] = field(default_factory=list)


@dataclass
class BestOreResult:
    selected_ore: dict[str, Any]
    use_void_drone: bool
    recommended_bomb: str  # "Bomb of Plenty" | "Transmuter Bomb" | ""
    bop_score: float
    transmuter_score: float
    can_oneshot_selected: bool
    can_oneshot_top5: bool
    rankings: list[OreRankRow]
    warnings: list[str]
    reminders: list[str]
    perfect_base: float
    perfect_void: float
    avg_void_mult: float


def calculate_best_ore(
    ore_name: str,
    p: BestFloorParams,
    show_w4_for_lower: bool = False,
    data: dict[str, Any] | None = None,
) -> BestOreResult:
    data = data or load_best_floor_data()
    ores = data["ores"]
    ore_by_name = {o["name"]: o for o in ores}
    sel_ore = ore_by_name.get(ore_name, ores[0])
    sel_idx = int(sel_ore["index"])

    vp = _void_portal_breakdown(p)
    floors_per_hr_const = float(data["floors_per_hour_base"])
    rules = data["floor_modifiers"]

    # Expected floor multiplier on a clean floor (Best Ore!AA4:AB11)
    g0 = p.golden_floor_chance
    r0 = p.rainbow_floor_chance
    gal0 = p.galactic_floor_chance
    pr0 = p.prismatic_floor_chance
    clean_floor_mult_no_ore = (
        p.ore_income_multi
        * ((1.0 - g0) + g0 * p.golden_floor_multi)
        * ((1.0 - r0) + r0 * p.rainbow_floor_multi * ((1.0 - gal0) + gal0 * p.galactic_floor_multi * ((1.0 - pr0) + pr0 * p.prismatic_floor_multi)))
    )
    go_exp = (1.0 - p.golden_ore_chance) + p.golden_ore_chance * p.golden_ore_multi
    ro_exp = (1.0 - p.golden_ore_chance) + p.golden_ore_chance * p.golden_ore_multi * ((1.0 - p.rainbow_ore_chance) + p.rainbow_ore_chance * p.rainbow_ore_multi)
    best_ore_variant = max(go_exp, ro_exp)

    perfect_base = p.ores_per_screen * clean_floor_mult_no_ore * best_ore_variant * (floors_per_hr_const * p.game_speed_multi)
    perfect_void = p.ores_per_screen * (vp["p_none"] * 1.0 + vp["portal_value_per_rock"] / sel_idx) * clean_floor_mult_no_ore * best_ore_variant * (floors_per_hr_const * p.game_speed_multi)

    # Precompute ore one-shot status
    oneshot_by_idx = {int(o["index"]): check_ore_oneshot(o, p) for o in ores}
    ore_name_by_idx = {int(o["index"]): o["name"] for o in ores}

    world_cap = int(data["world_floor_caps"][str(max(1, min(4, p.worlds_unlocked)))])
    cap = min(world_cap, 132 if (show_w4_for_lower or sel_idx > 66) else 102)

    base_candidates = []
    void_candidates = []

    for fl in range(1, 133):
        w = floor_world(fl)
        oa, ob, sa, sb = floor_ores(fl)
        mod = compute_floor_modifier(fl, rules)

        g = mod["golden_floor_override"] if mod["golden_floor_override"] is not None else p.golden_floor_chance
        pz = p.prismatic_floor_chance if mod["prismatic_chance_delta"] == 0 else _clamp(p.prismatic_floor_chance_raw + mod["prismatic_chance_delta"], 0.0, 1.0)
        k_mult = mod["golden_ore_multi_mult"]
        j_mult = mod["rainbow_multi_mult"]

        ore_var = max(
            (1.0 - p.golden_ore_chance) + p.golden_ore_chance * p.golden_ore_multi * k_mult,
            (1.0 - p.golden_ore_chance) + p.golden_ore_chance * p.golden_ore_multi * k_mult * ((1.0 - p.rainbow_ore_chance) + p.rainbow_ore_chance * p.rainbow_ore_multi),
        )
        fl_mult = (
            ore_var
            * p.ore_income_multi
            * ((1.0 - g) + g * p.golden_floor_multi)
            * ((1.0 - p.rainbow_floor_chance) + p.rainbow_floor_chance * j_mult * p.rainbow_floor_multi * (
                (1.0 - p.galactic_floor_chance) + p.galactic_floor_chance * p.galactic_floor_multi * (
                    (1.0 - pz) + pz * p.prismatic_floor_multi
                )
            ))
        )

        w_speed = 1.0
        if w == 3:
            w_speed = 1.0 if p.w3_speed_notice else 0.7
        elif w == 4:
            w_speed = 1.0 - p.w4_speed_modifier
        fl_per_hr = floors_per_hr_const * p.game_speed_multi * mod["game_speed_mult"] * w_speed

        vp_raw = p.void_portal_chance if p.void_portal_chance < 1.0 else max(p.void_portal_chance_raw, 1.0)
        r_void = 1.0 if p.void_portal_chance <= 0 else min(mod["portal_chance_mult"] * vp_raw, 1.0) / p.void_portal_chance

        sel_ore_share = (sa if oa == sel_idx else 0.0) + (sb if ob == sel_idx else 0.0)
        sel_portal_share = (sa / oa if oa >= sel_idx else 0.0) + (sb / ob if ob >= sel_idx else 0.0)

        base_val = p.ores_per_screen * sel_ore_share * fl_mult * fl_per_hr
        void_val = p.ores_per_screen * ((1.0 - r_void * p.void_portal_chance) * sel_ore_share + r_void * vp["portal_value_per_rock"] * sel_portal_share) * fl_mult * fl_per_hr
        fl_oneshot = oneshot_by_idx.get(oa, True) and oneshot_by_idx.get(ob, True)

        info = {
            "floor": fl,
            "world": w,
            "ore_a": ore_name_by_idx.get(oa, ""),
            "ore_b": ore_name_by_idx.get(ob, ""),
            "base_val": base_val,
            "void_val": void_val,
            "oneshot": fl_oneshot,
            "is_negative": mod["is_negative"],
            "notes": mod["notes"],
        }
        if base_val > 0 and fl <= world_cap:
            base_candidates.append(info)
        if void_val > 0 and fl <= cap:
            void_candidates.append(info)

    base_candidates.sort(key=lambda x: (-x["base_val"], x["floor"]))
    void_candidates.sort(key=lambda x: (-x["void_val"], x["floor"]))

    best_base_val = base_candidates[0]["base_val"] if base_candidates else 0.0
    best_void_val = void_candidates[0]["void_val"] if void_candidates else 0.0

    # Should use Void Drone? (Best Ore!E11)
    if p.void_portal_chance > 0:
        use_void = best_void_val > best_base_val
    else:
        use_void = p.void_drone_owned if p.is_json_loaded else (p.worlds_unlocked >= 2)

    chosen = void_candidates[:20] if use_void else base_candidates[:2]
    denom = perfect_void if use_void else perfect_base

    rankings: list[OreRankRow] = []
    for i, item in enumerate(chosen):
        raw = item["void_val"] if use_void else item["base_val"]
        pct = (raw / denom) if denom > 0 else 0.0
        rankings.append(OreRankRow(
            rank=i + 1,
            floor=item["floor"],
            world=item["world"],
            ore_a_name=item["ore_a"],
            ore_b_name=item["ore_b"],
            value_pct=pct,
            raw_value=raw,
            increase_vs_below=None,
            can_oneshot=item["oneshot"],
            is_negative_floor=item["is_negative"],
            modifier_notes=item["notes"],
        ))
    for i in range(len(rankings) - 1):
        nxt = rankings[i + 1].value_pct
        if nxt > 0:
            rankings[i].increase_vs_below = rankings[i].value_pct / nxt - 1.0

    # BoP vs Transmuter Bomb (Best Ore!Y64:Y71)
    y65 = p.golden_ore_chance * (1.0 - p.rainbow_ore_chance)
    y66 = p.golden_ore_chance * p.rainbow_ore_chance
    y64 = 1.0 - (y65 + y66)
    y67 = y64 * 1.0 + y65 * p.golden_ore_multi + y66 * p.golden_ore_multi * p.rainbow_ore_multi

    bop_gold = p.golden_ore_chance + (1.0 - p.golden_ore_chance) * p.bop_make_gold_chance
    z65 = bop_gold * (1.0 - p.rainbow_ore_chance)
    z66 = bop_gold * p.rainbow_ore_chance
    z64 = 1.0 - (z65 + z66)
    z67 = z64 * 1.0 + z65 * p.golden_ore_multi + z66 * p.golden_ore_multi * p.rainbow_ore_multi

    craft_mult = (
        (1.0 / max(1.0 - p.free_craft_chance, 1e-6))
        * (1.0 + min(p.craft_2x_chance, 1.0) * 1.0)
        * (1.0 + min(p.craft_3x_chance, 1.0) * 2.0)
        * (1.0 + min(p.craft_5x_chance, 1.0) * 4.0)
        * (1.0 + min(p.craft_10x_chance, 1.0) * 9.0)
        * (1.0 + min(p.craft_20x_chance, 1.0) * 19.0)
        * (1.0 + min(p.craft_100x_chance, 1.0) * 99.0)
    )
    bar_cost = max(float(sel_ore["base_bar_cost"]) * p.bar_craft_cost_multi, 1e-9)
    bop_score = p.bop_multi * craft_mult / bar_cost * z67
    t_c = p.transmuter_apply_bop_chance
    trans_score = (
        p.bop_multi * craft_mult / bar_cost * (1.0 - t_c)
        + y67 * p.transmuter_multi * (1.0 - t_c)
        + p.bop_multi * z67 * craft_mult / bar_cost * t_c
        + z67 * p.bop_multi * p.transmuter_multi * t_c
    )
    rec_bomb = ("Transmuter Bomb" if trans_score > bop_score else "Bomb of Plenty") if (p.is_json_loaded or p.bop_multi > 1 or p.transmuter_multi > 1) else ""

    can_oneshot_sel = oneshot_by_idx.get(sel_idx, True)
    can_oneshot_top5 = all(r.can_oneshot for r in rankings[:5]) if p.is_json_loaded else True

    warnings: list[str] = []
    reminders: list[str] = []
    if p.is_json_loaded:
        if not can_oneshot_sel:
            warnings.append("你的炸弹当前无法 100% 秒杀所选矿石。")
        if not can_oneshot_top5:
            warnings.append("前 5 推荐楼层中存在无法炸弹秒杀的矿石，列表已扩展展示更多备选楼层。")
        cur_mod = compute_floor_modifier(p.current_floor, rules)
        if cur_mod["is_negative"]:
            reminders.append(f"导出 JSON 时位于第 {p.current_floor} 层（含负面矿石词条），建议切至无词条楼层后重新导出。")
        if not p.void_drone_owned:
            reminders.append("尚未解锁虚空无人机（方尖碑 23 级解锁），解锁后刷矿效率将大幅提升。")
        elif not p.void_drone_equipped:
            reminders.append("已解锁虚空无人机但未装备，建议装备后重新导出。")
        elif not p.void_drone_fueled:
            reminders.append("虚空无人机未供油！供油后传送门倍率将显著提升。")
        if p.minotaur_drone_owned and not p.minotaur_drone_equipped:
            reminders.append("已解锁米诺陶无人机但未装备，装备可大幅提升虚空传送门收益。")
        elif p.minotaur_drone_owned and not p.minotaur_drone_fueled:
            reminders.append("米诺陶无人机未供油！")
        if not p.golden_steak_active and p.golden_ore_chance > 0:
            with_steak = (1.0 - p.golden_ore_chance) + p.golden_ore_chance * (p.golden_ore_multi * 3.0)
            reminders.append(f"导出时未激活黄金牛排，激活后黄金矿期望倍率将从 {go_exp:.2f}x 提升至 {with_steak:.2f}x。")

    return BestOreResult(
        selected_ore=sel_ore,
        use_void_drone=use_void,
        recommended_bomb=rec_bomb,
        bop_score=bop_score,
        transmuter_score=trans_score,
        can_oneshot_selected=can_oneshot_sel,
        can_oneshot_top5=can_oneshot_top5,
        rankings=rankings,
        warnings=warnings,
        reminders=reminders,
        perfect_base=perfect_base,
        perfect_void=perfect_void,
        avg_void_mult=vp["avg_void_mult"],
    )


@dataclass
class VeinRankRow:
    rank: int
    floors_label: str
    floors: list[int]
    value_pct: float
    veins_per_hour: float
    increase_vs_below: float | None


@dataclass
class BestVeinResult:
    selected_vein: dict[str, Any]
    use_void_drone: bool
    veins_per_screen: float
    expected_variant_multi: float
    rank1_veins_per_hour: float
    rankings: list[VeinRankRow]
    warnings: list[str]
    reminders: list[str]


def _format_floor_group(floors: list[int]) -> str:
    fs = sorted(floors)
    if len(fs) == 1:
        return str(fs[0])
    if fs[-1] - fs[0] + 1 == len(fs):
        return f"{fs[0]}-{fs[-1]}"
    return ", ".join(str(x) for x in fs)


def calculate_best_vein(
    vein_name: str,
    p: BestFloorParams,
    show_w4_for_lower: bool = False,
    data: dict[str, Any] | None = None,
) -> BestVeinResult:
    data = data or load_best_floor_data()
    veins = data["veins"]
    vein_by_name = {v["name"]: v for v in veins}
    sel_vein = vein_by_name.get(vein_name, veins[0])
    v_idx = int(sel_vein["index"])
    first_fl = int(sel_vein["first_floor"])
    last_fl = int(sel_vein["last_floor"])
    rarity = float(sel_vein["rarity"])
    first_ore = int(sel_vein["first_ore_index"])
    last_ore = int(sel_vein["last_ore_index"])
    v_world = int(sel_vein["world"])

    vp = _void_portal_breakdown(p)
    rules = data["floor_modifiers"]
    floors_per_hr_const = float(data["floors_per_hour_base"])

    # Veins per screen (Best Veins!V61)
    has_2x = p.is_json_loaded and (v_idx <= p.vein_2x_count)
    if p.is_json_loaded and v_idx > p.vein_unlocked_count:
        veins_per_screen = 0.0
    else:
        morph = _clamp(p.veinmorpher_morph_chance, 0.0, 1.0)
        veins_per_screen = morph * p.ores_per_screen + (1.0 - morph) * min(
            p.ores_per_screen,
            p.vein_spawn_rate_multi * (2.0 if has_2x else 1.0) / rarity,
        )

    # Expected variant multi (Best Veins!V62)
    vm_gold = _clamp(p.veinmorpher_golden_chance, 0.0, 1.0)
    gv_c, gv_m = p.golden_vein_chance, p.golden_vein_multi
    rv_c, rv_m = p.rainbow_vein_chance, p.rainbow_vein_multi
    gl_c, gl_m = p.gleaming_vein_chance, p.gleaming_vein_multi
    expected_var = (
        vm_gold * gv_m * (1.0 + gv_c * rv_c * (rv_m - 1.0))
        + (1.0 - vm_gold) * ((1.0 - gv_c) + gv_c * (1.0 - rv_c) * gv_m + gv_c * rv_c * gv_m * rv_m)
    ) * ((1.0 - gl_c) + gl_c * gl_m)

    # Portal weight per ore index 1..86 (Best Veins!AM2:AM87)
    portal_weights = {}
    for oi in range(1, 87):
        if oi < first_ore:
            portal_weights[oi] = 0.0
        elif oi >= last_ore:
            portal_weights[oi] = (last_ore - first_ore + 1) / oi
        else:
            portal_weights[oi] = (oi - first_ore + 1) / oi

    world_cap = int(data["world_floor_caps"][str(max(1, min(4, p.worlds_unlocked)))])
    cap = min(world_cap, 132 if (show_w4_for_lower or v_world == 4) else 102)
    vp_raw = p.void_portal_chance if p.void_portal_chance < 1.0 else max(p.void_portal_chance_raw, 1.0)

    floor_rows = []
    for fl in range(1, cap + 1):
        w = floor_world(fl)
        oa, ob, sa, sb = floor_ores(fl)
        mod = compute_floor_modifier(fl, rules)

        if p.void_portal_chance <= 0:
            ae = mod["portal_chance_mult"]
        elif mod["portal_chance_mult"] * vp_raw >= 1.0:
            ae = 1.0 / p.void_portal_chance
        else:
            ae = mod["portal_chance_mult"] * vp_raw / p.void_portal_chance

        w_speed = 1.0
        if w == 3:
            w_speed = 1.0 if p.w3_speed_notice else 0.7
        elif w == 4:
            w_speed = 1.0 - p.w4_speed_modifier
        screens_hr = floors_per_hr_const * p.game_speed_multi * mod["game_speed_mult"] * w_speed

        in_zone = 1.0 if (first_fl <= fl <= last_fl) else 0.0
        portal_share = (portal_weights.get(oa, 0.0) * sa + portal_weights.get(ob, 0.0) * sb) if p.ores_per_screen > 0 else 0.0

        v_no_void = veins_per_screen * in_zone * screens_hr * p.vein_income_multi * expected_var
        v_with_void = veins_per_screen * ((1.0 - p.void_portal_chance * ae) * in_zone + p.void_portal_chance * ae * portal_share * vp["avg_portal_only"]) * screens_hr * p.vein_income_multi * expected_var
        floor_rows.append((fl, v_no_void, v_with_void))

    best_no_void = max((x[1] for x in floor_rows), default=0.0)
    best_with_void = max((x[2] for x in floor_rows), default=0.0)

    if veins_per_screen <= 0 or first_fl > world_cap:
        use_void = False
    elif p.void_portal_chance > 0:
        use_void = best_with_void > best_no_void
    else:
        use_void = p.void_drone_owned if p.is_json_loaded else (p.worlds_unlocked >= 2)

    perfect_no_void = veins_per_screen * floors_per_hr_const * p.game_speed_multi * p.vein_income_multi * expected_var
    perfect_denom = perfect_no_void * (vp["avg_void_mult"] if use_void else 1.0)

    scored = [(x[2] if use_void else x[1], x[0]) for x in floor_rows if (x[2] if use_void else x[1]) > 0]
    scored.sort(key=lambda t: (-t[0], t[1]))

    # Group tied floors (relative tolerance 1e-9, matching Best Veins!AA23)
    groups: list[tuple[float, list[int]]] = []
    for val, fl in scored:
        if not groups or (groups[-1][0] - val) > 1e-9 * groups[-1][0]:
            groups.append((val, [fl]))
        else:
            groups[-1][1].append(fl)

    rankings: list[VeinRankRow] = []
    for idx, (val, fls) in enumerate(groups[:5]):
        pct = (val / perfect_denom) if perfect_denom > 0 else 0.0
        rankings.append(VeinRankRow(
            rank=idx + 1,
            floors_label=_format_floor_group(fls),
            floors=sorted(fls),
            value_pct=pct,
            veins_per_hour=val,
            increase_vs_below=None,
        ))
    for i in range(len(rankings) - 1):
        nxt = rankings[i + 1].value_pct
        if nxt > 0:
            rankings[i].increase_vs_below = rankings[i].value_pct / nxt - 1.0

    warnings: list[str] = []
    reminders: list[str] = []
    if p.is_json_loaded:
        if v_idx > p.vein_unlocked_count:
            warnings.append("根据你的 JSON，该矿脉尚未研究解锁。")
        if (103 <= p.current_floor <= 106) or (129 <= p.current_floor <= 132):
            reminders.append(f"导出 JSON 时位于第 {p.current_floor} 层（虚空传送门概率降为 0.4x），建议离开 103-106 / 129-132 层后重新导出。")
        if not p.veinseeker_drone_equipped:
            reminders.append("寻脉无人机未装备，装备并供油后重新导出可获得准确矿脉数据。")
        elif not p.veinseeker_drone_fueled:
            reminders.append("寻脉无人机已装备但未供油！")

    return BestVeinResult(
        selected_vein=sel_vein,
        use_void_drone=use_void,
        veins_per_screen=veins_per_screen,
        expected_variant_multi=expected_var,
        rank1_veins_per_hour=rankings[0].veins_per_hour if rankings else 0.0,
        rankings=rankings,
        warnings=warnings,
        reminders=reminders,
    )
