"""Calculation engine for IOM Star Gain Checklist V2.0.6."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from src.core.paths import get_data_path
from src.core.state import AppState


def load_star_gain_data() -> dict[str, Any]:
    path = get_data_path("star_gain_data.json")
    return json.loads(path.read_text(encoding="utf-8"))


FARMING_MODE_MULT: dict[str, float] = {
    "Offline": 0.85,
    "Online": 1.0,
    "Spooning": 1.25,
}

CARD_TIERS = ["n/a", "Base", "Gild", "Poly", "Infernal"]

CATEGORY_LABELS_ZH: dict[str, str] = {
    "CARDS": "卡牌 (Cards)",
    "OBELISK": "方尖碑 (Obelisk)",
    "BASE_UPGRADES": "基础升级 (Base Upgrades)",
    "CONTRACTS": "契约升级 (Contracts)",
    "DRONE_LEVELS": "无人机套装等级 (Drone Levels)",
    "DRONE_GRADES": "无人机燃料等级 (Drone Grades)",
    "STARGAZING": "观星升级 (Stargazing)",
    "IDOLS": "神像 (Idols)",
    "FISHING": "钓鱼 (Fishing)",
    "CHALLENGES": "挑战 (Challenges)",
    "PETS": "宠物 (Pets)",
    "GENERATOR": "发电机 (Generator)",
    "SKILLS": "技能树 (Skills)",
    "RELICS": "遗物 (Relics)",
    "STATUES": "雕像 (Statues)",
    "ITEMS": "消耗品 (Items)",
    "BLACK_HOLE": "黑洞 (Black Hole)",
    "WORLD_QUESTS": "世界任务 (World Quests)",
    "WORKSHOP": "工坊 (Workshop)",
    "ARCANIST": "奥术师 (Arcanist)",
    "INFERNALS": "地狱卡牌 (Infernals)",
}


def compute_w4_debuff(world_4_quests: int) -> float:
    q = int(world_4_quests)
    if q < 1:
        return 0.2
    if q < 4:
        return 0.3
    if q < 7:
        return 0.4
    if q < 12:
        return 0.5
    if q < 15:
        return 0.6
    if q < 23:
        return 0.7
    return 0.8


def floor_speed_multiplier(
    floor: int,
    w3_debuff: float,
    w4_debuff: float,
    floor_penalties: dict[str, float],
) -> float:
    """Matches `floors!M` = world_speed * floor_speed."""
    if floor <= 72:
        world_mult = 1.0
    elif floor <= 102:
        world_mult = w3_debuff
    else:
        world_mult = w4_debuff
    fl_mult = float(floor_penalties.get(str(floor), 1.0))
    return world_mult * fl_mult


def calc_elixir_buff_pct(
    crit_chance: float,
    crit_multi: float,
    suit_level: int,
    fuel_grade: int,
    game_speed: float,
    weight: float = 0.1,
    base_duration_min: float = 3.0,
) -> float:
    """Matches `ELIXIR_BUFF` lambda, clamped to [0, 1]."""
    gs = max(0.01, float(game_speed))
    cc = min(100.0, max(0.0, float(crit_chance))) / 100.0
    crit_eff = (1.0 - cc) + float(crit_multi) * cc
    cooldown_s = max(1.0, (360.0 - 15.0 * suit_level) / gs)
    buff_totals = (3600.0 / cooldown_s) * crit_eff
    buff_suit = (weight * buff_totals) * base_duration_min / gs
    fuel_duration = (0.6 + 0.06 * fuel_grade) * base_duration_min
    buff_fuel = (buff_totals * weight * fuel_duration) / gs
    total_mins = buff_suit + buff_fuel
    return min(1.0, max(0.0, total_mins / 60.0))


def calc_raw_star_gain_per_min(
    star_spawn_rate: float,
    floors_per_min: float,
    game_speed: float,
    double_chance: float,
    triple_chance: float,
    supernova_chance: float,
    supergiant_chance: float,
    all_star_multi: float,
    supernova_multi: float,
    supergiant_multi: float,
    novagiant_multi: float,
    radiant_chance: float,
    radiant_multi: float,
) -> float:
    """Exact match to `CALC_RAW_STAR_GAIN` lambda."""
    real_rate = (star_spawn_rate / 50.0) * floors_per_min * game_speed
    d = min(100.0, max(0.0, double_chance)) / 100.0
    t = min(100.0, max(0.0, triple_chance)) / 100.0
    spawn_mult = (1.0 - d) * (1.0 - t) + 2.0 * d * (1.0 - t) + 3.0 * (1.0 - d) * t + 6.0 * d * t
    spawns = real_rate * spawn_mult

    sn = min(100.0, max(0.0, supernova_chance)) / 100.0
    sg = min(100.0, max(0.0, supergiant_chance)) / 100.0
    variant_mult = (
        (1.0 - sn) * (1.0 - sg)
        + sn * (1.0 - sg) * supernova_multi
        + (1.0 - sn) * sg * supergiant_multi
        + sn * sg * supernova_multi * supergiant_multi * novagiant_multi
    )
    rad = min(100.0, max(0.0, radiant_chance)) / 100.0
    rad_mult = (1.0 - rad) + rad * radiant_multi
    return spawns * all_star_multi * variant_mult * rad_mult


def calc_raw_superstar_gain_per_min(
    star_spawn_rate: float,
    superstar_spawn_rate: float,
    floors_per_min: float,
    game_speed: float,
    super_triple_chance: float,
    super_ten_chance: float,
    super_supernova_chance: float,
    super_supergiant_chance: float,
    all_star_multi: float,
    super_supernova_multi: float,
    super_supergiant_multi: float,
    novagiant_multi: float,
    super_radiant_chance: float,
    super_radiant_multi: float,
) -> float:
    """Exact match to `CALC_RAW_SUPERSTAR_GAIN` lambda."""
    real_rate = ((star_spawn_rate / 50.0) * floors_per_min * game_speed) * (superstar_spawn_rate / 100.0)
    t3 = min(100.0, max(0.0, super_triple_chance)) / 100.0
    t10 = min(100.0, max(0.0, super_ten_chance)) / 100.0
    spawn_mult = (1.0 - t3) * (1.0 - t10) + 3.0 * t3 * (1.0 - t10) + 10.0 * (1.0 - t3) * t10 + 30.0 * t3 * t10
    spawns = real_rate * spawn_mult

    sn = min(100.0, max(0.0, super_supernova_chance)) / 100.0
    sg = min(100.0, max(0.0, super_supergiant_chance)) / 100.0
    variant_mult = (
        (1.0 - sn) * (1.0 - sg)
        + sn * (1.0 - sg) * super_supernova_multi
        + (1.0 - sn) * sg * super_supergiant_multi
        + sn * sg * super_supernova_multi * super_supergiant_multi * novagiant_multi
    )
    rad = min(100.0, max(0.0, super_radiant_chance)) / 100.0
    rad_mult = (1.0 - rad) + rad * super_radiant_multi
    return spawns * all_star_multi * variant_mult * rad_mult


def card_tier_multiplier(tier: str, poly_multi: float, infernal_multi: float) -> float:
    if tier == "Base":
        return 1.5
    if tier == "Gild":
        return 2.0
    if tier == "Poly":
        return poly_multi
    if tier == "Infernal":
        return infernal_multi
    return 1.0


def format_duration_hours(hours: float) -> str:
    if hours <= 0 or not (hours < 1e9):
        return "0h 00m"
    total_mins = int(round(hours * 60.0))
    days, rem_m = divmod(total_mins, 1440)
    hrs, mins = divmod(rem_m, 60)
    if days > 0:
        return f"{days}d {hrs}h {mins:02d}m"
    return f"{hrs}h {mins:02d}m"


@dataclass
class StarGainInputs:
    # Core stats (from JSON or overrides)
    star_spawn_rate: float = 8.98304
    auto_catch: float = 100.0
    double_spawn_chance: float = 100.0
    triple_spawn_chance: float = 22.0
    super_spawn_rate: float = 30.91864
    super_triple_chance: float = 20.0
    super_ten_chance: float = 15.0
    supernova_chance: float = 52.75
    supernova_multi: float = 471.26
    super_supernova_chance: float = 8.3
    super_supernova_multi: float = 57.024
    supergiant_chance: float = 18.4
    supergiant_multi: float = 16.65
    super_supergiant_chance: float = 5.3
    super_supergiant_multi: float = 6.105
    all_star_multi: float = 3.10838
    novagiant_combo_multi: float = 1.58224
    game_speed: float = 5.02203
    current_floor: int = 74
    radiant_chance: float = 0.0
    radiant_multi: float = 10.0
    super_radiant_chance: float = 0.0
    super_radiant_multi: float = 10.0
    # Elixir & Drones & Progress
    elixir_suit: int = 15
    elixir_grade: int = 35
    elixir_crit_chance: float = 10.0
    elixir_crit_multi: float = 3.0
    starburst_suit: int = 15
    starburst_grade: int = 55
    midas_grade: int = 49
    obelisk_level: int = 64
    worlds_unlocked: int = 3
    world_4_quests: int = 0
    # Export-time active flags (used to strip export-time buffs before applying user toggles)
    export_2x_spawn_buff: bool = False
    export_3x_super_buff: bool = False
    export_starburst_eq: bool = False
    export_starburst_fueled: bool = False
    export_midas_enhanced: bool = True
    export_midas_fueled: bool = False
    export_golden_starfruit: bool = False
    export_starfruit_active: bool = False
    export_icecream_active: bool = False
    export_golden_candy: bool = False
    export_candy_active: bool = False
    w3_debuff: float = 1.0
    # Card bonuses
    geoduck_bonus: bool = False
    happy_bot_quest: int = 4
    happy_bot_skin_b: bool = True
    iap_poly_vp: bool = False
    iap_3q_bundle: bool = False
    infernal_star_multi: float = 12.0
    card_tier: str = "Poly"
    # Active farming configuration
    ctrl_f_following: bool = True
    elixir_equipped: bool = True
    starburst_equipped: bool = True
    midas_equipped: bool = False
    full_2x_spawn_buff: bool = False
    full_3x_super_buff: bool = False
    starfruit_active: bool = True
    icecream_active: bool = True
    candy_active: bool = False
    farming_mode: str = "Offline"
    floors_per_min: float = 48.0
    followed_star: str = "Aries"
    target_floor: int = 26
    # "What If?" Contract & Divine overrides (None -> keep current)
    cur_contract_ss_spawn: int = 17
    cur_contract_ss_sn: int = 22
    cur_contract_s_sg: int = 17
    cur_contract_ss_sg: int = 17
    cur_contract_all_star: int = 0
    cur_contract_radiant: int = 0
    cur_divine_sn_multi: int = 0
    contract_cap_increase: int = 12
    whatif_ss_spawn: int = 17
    whatif_ss_sn: int = 22
    whatif_s_sg: int = 17
    whatif_ss_sg: int = 17
    whatif_all_star: int = 0
    whatif_radiant: int = 0
    whatif_divine_sn_multi: int = 0
    # Black Hole & Card/Shard calculators
    bh_star1: str = "Aries"
    bh_star1_start: float = 0.0
    bh_star1_need: float = 1e6
    bh_star2: str = "Taurus"
    bh_star2_start: float = 0.0
    bh_star2_need: float = 1e6
    card_calc_star: str = "Aries"
    card_calc_goal: str = "Card"  # "Card" | "Poly Shard" | "Infernal"


@dataclass
class ChecklistItemStatus:
    id: str
    category: str
    req_obelisk: int
    req_world: int
    upgrade: str
    relevant_stat: str
    is_manual: bool
    current_level: int
    cap: int
    remaining: int
    affects_stars: bool
    affects_super: bool
    json_key: str


@dataclass
class StarGainResult:
    inputs: StarGainInputs
    full_game_speed: float
    target_floor_speed_mult: float
    poly_star_multi: float
    card_bonus: float
    elixir_2x_pct: float
    elixir_3x_pct: float
    effective_star_spawn_rate: float
    effective_triple_chance: float
    effective_super_spawn_rate: float
    effective_supernova_chance: float
    effective_all_star_multi: float
    star_gain_per_hour: float
    super_star_gain_per_hour: float
    followed_star_ctrl_f_floor: int
    # What If?
    whatif_star_gain_per_hour: float
    whatif_super_star_gain_per_hour: float
    whatif_star_delta_pct: float
    whatif_super_delta_pct: float
    # Black Hole calculator
    bh1_rate_per_hour: float
    bh1_hours: float
    bh1_time_str: str
    bh2_rate_per_hour: float
    bh2_hours: float
    bh2_time_str: str
    bh_total_hours: float
    bh_total_time_str: str
    # Card/Shard calculator
    card_calc_rate_per_hour: float
    card_calc_amount_needed: float
    card_calc_hours: float
    card_calc_time_str: str
    card_calc_ctrl_f_floor: int
    # Checklist summary
    checklist_rows: list[ChecklistItemStatus]
    total_items: int
    completed_items: int
    remaining_items: int


def _read_checklist_item_level(
    item: dict[str, Any],
    state: AppState,
    manual_levels: dict[str, int],
) -> tuple[int, int]:
    """Return (current_level, effective_cap) for a checklist item."""
    base_cap = int(item.get("cap", 1) or 1)
    cat = item["category"]
    jk = item.get("json_key") or ""
    jidx = item.get("json_index")
    upg = item.get("upgrade", "")

    # Dynamic cap adjustment for contracts & drone levels
    eff_cap = base_cap
    if state.has_json:
        if cat == "CONTRACTS":
            eff_cap = base_cap + int(state.get_raw_stat("contract_cap_increase", 0) or 0)
        elif cat == "DRONE_LEVELS":
            eff_cap = max(base_cap, int(state.get_raw_stat("drone_suit_cap", base_cap) or base_cap))

    if item.get("is_manual") or not jk:
        cur = int(manual_levels.get(item["id"], 0))
        return max(0, cur), max(eff_cap, cur)

    if not state.has_json:
        cur = int(manual_levels.get(item["id"], 0))
        return max(0, cur), max(eff_cap, cur)

    raw = state.get_raw_stat(jk)
    cur = 0
    if isinstance(raw, list) and jidx is not None:
        idx0 = int(jidx) - 1
        if 0 <= idx0 < len(raw) and isinstance(raw[idx0], (int, float)):
            val = int(raw[idx0])
            # Tribute items like D1T2 / D1T3 check threshold tier
            if jk == "fishing_legendary_tribute_levels_array" and base_cap == 1:
                m = re.search(r"T(\d+)$", upg)
                tier = int(m.group(1)) if m else 1
                cur = 1 if val >= tier else 0
            else:
                cur = val
    elif isinstance(raw, (int, float)):
        val = int(raw)
        if jk in ("obelisk_level", "black_hole_level", "world_4_quest_progress") and jidx is not None:
            cur = 1 if val >= int(jidx) else 0
        elif jk.startswith("statue_") and base_cap == 1:
            if "Plat" in upg:
                cur = 1 if val >= 3 else 0
            elif "Gilded" in upg:
                cur = 1 if val >= 2 else 0
            else:
                cur = 1 if val >= 1 else 0
        else:
            cur = val

    # Allow effective cap to grow if player unlocked cap upgrades beyond base_cap (e.g., drone grades, stars)
    eff_cap = max(eff_cap, cur)
    return max(0, cur), eff_cap


def extract_base_inputs(state: AppState, data: dict[str, Any] | None = None) -> StarGainInputs:
    data = data or load_star_gain_data()
    iap_poly = bool(state.get_iap("poly_potency_vp", False))
    iap_3q = bool(state.get_iap("three_quarter_bundle", False))
    if not state.has_json:
        return StarGainInputs(iap_poly_vp=iap_poly, iap_3q_bundle=iap_3q)

    def _f(k: str, d: float) -> float:
        v = state.get_raw_stat(k)
        return float(v) if isinstance(v, (int, float)) else d

    def _b(k: str, d: bool = False) -> bool:
        v = state.get_raw_stat(k)
        return bool(v) if isinstance(v, bool) else d

    def _arr(k: str, idx1: int, d: float = 0.0) -> float:
        v = state.get_raw_array_item(k, idx1 - 1, d)
        return float(v) if isinstance(v, (int, float)) else d

    w4q = int(_f("world_4_quest_progress", 0.0))
    cur_c_ss_spawn = int(_arr("contracts_array", 17, 0))
    cur_c_ss_sn = int(_arr("contracts_array", 20, 0))
    cur_c_s_sg = int(_arr("contracts_array", 25, 0))
    cur_c_ss_sg = int(_arr("contracts_array", 26, 0))
    cur_c_all_star = int(_arr("contracts_array", 29, 0))
    cur_c_rad = int(_arr("contracts_array", 32, 0))
    cur_div_sn = int(_arr("relics_array", 29, 0))
    cap_inc = int(_f("contract_cap_increase", 0.0))

    return StarGainInputs(
        star_spawn_rate=_f("star_spawn_rate", 8.0),
        auto_catch=_f("star_auto_catch_chance", 100.0),
        double_spawn_chance=_f("star_double_spawn_chance", 0.0),
        triple_spawn_chance=_f("star_triple_spawn_chance", 0.0),
        super_spawn_rate=_f("super_star_spawn_multi", 10.0),
        super_triple_chance=_f("super_star_triple_chance", 0.0),
        super_ten_chance=_f("super_star_10x_chance", 0.0),
        supernova_chance=_f("star_supernova_chance", 0.0),
        supernova_multi=_f("star_supernova_multi", 10.0),
        super_supernova_chance=_f("super_star_supernova_chance", 0.0),
        super_supernova_multi=_f("super_star_supernova_multi", 10.0),
        supergiant_chance=_f("star_supergiant_chance", 0.0),
        supergiant_multi=_f("star_supergiant_multi", 1.0),
        super_supergiant_chance=_f("super_star_supergiant_chance", 0.0),
        super_supergiant_multi=_f("super_star_supergiant_multi", 1.0),
        all_star_multi=_f("all_star_multi", 1.0),
        novagiant_combo_multi=_f("novagiant_combo_multi", 1.0),
        game_speed=_f("game_speed_multi", 1.0),
        current_floor=int(_f("current_floor", 1.0)),
        radiant_chance=_f("star_radiant_chance", 0.0),
        radiant_multi=_f("star_radiant_multi", 10.0),
        super_radiant_chance=_f("super_star_radiant_chance", 0.0),
        super_radiant_multi=_f("super_star_radiant_multi", 10.0),
        elixir_suit=int(_arr("drones_suit_level_array", 4, 0)),
        elixir_grade=int(_f("elixir_fuel_grade", 0.0)),
        elixir_crit_chance=_f("elixir_crit_chance", 0.0),
        elixir_crit_multi=_f("elixir_crit_multi", 1.0),
        starburst_suit=int(_arr("drones_suit_level_array", 5, 0)),
        starburst_grade=int(_f("starburst_fuel_grade", 0.0)),
        midas_grade=int(_f("midas_fuel_grade", 0.0)),
        obelisk_level=int(_f("obelisk_level", 1.0)),
        worlds_unlocked=int(_f("worlds_unlocked", 1.0)),
        world_4_quests=w4q,
        export_2x_spawn_buff=_arr("lootbug_and_elixir_uptime_array", 4, 0.0) > 0,
        export_3x_super_buff=_arr("lootbug_and_elixir_uptime_array", 8, 0.0) > 0,
        export_starburst_eq=_b("is_drone_starburst_equipped", False),
        export_starburst_fueled=_b("is_drone_starburst_equipped_and_fueled", False),
        export_midas_enhanced=_arr("fishing_notices_array", 20, 0.0) > 0,
        export_midas_fueled=_b("is_drone_midas_equipped_and_fueled", False),
        export_golden_starfruit=_arr("challenge_upgrades_array", 37, 0.0) >= 1,
        export_starfruit_active=_arr("item_uptime_array", 16, 0.0) > 0,
        export_icecream_active=_arr("item_uptime_array", 20, 0.0) > 0,
        export_golden_candy=w4q >= 20,
        export_candy_active=_arr("item_uptime_array", 27, 0.0) > 0,
        w3_debuff=1.0 if _arr("fishing_notices_array", 15, 0.0) > 0 else 0.7,
        geoduck_bonus=_arr("fishing_legendary_tribute_levels_array", 7, 0.0) >= 2,
        happy_bot_quest=int(_arr("pet_quest_array", 9, 0)),
        happy_bot_skin_b=_arr("pet_skin_set_b_array", 9, 0.0) >= 1,
        iap_poly_vp=iap_poly,
        iap_3q_bundle=iap_3q,
        cur_contract_ss_spawn=cur_c_ss_spawn,
        cur_contract_ss_sn=cur_c_ss_sn,
        cur_contract_s_sg=cur_c_s_sg,
        cur_contract_ss_sg=cur_c_ss_sg,
        cur_contract_all_star=cur_c_all_star,
        cur_contract_radiant=cur_c_rad,
        cur_divine_sn_multi=cur_div_sn,
        contract_cap_increase=cap_inc,
        whatif_ss_spawn=cur_c_ss_spawn,
        whatif_ss_sn=cur_c_ss_sn,
        whatif_s_sg=cur_c_s_sg,
        whatif_ss_sg=cur_c_ss_sg,
        whatif_all_star=cur_c_all_star,
        whatif_radiant=cur_c_rad,
        whatif_divine_sn_multi=cur_div_sn,
    )


def build_effective_inputs(state: AppState, data: dict[str, Any] | None = None) -> tuple[StarGainInputs, StarGainInputs]:
    data = data or load_star_gain_data()
    base = extract_base_inputs(state, data)
    kwargs = {}
    for field_name in base.__dataclass_fields__:
        bval = getattr(base, field_name)
        eff_val, _ = state.get_effective(f"sg.{field_name}", bval)
        if isinstance(bval, bool):
            kwargs[field_name] = bool(eff_val)
        elif isinstance(bval, int):
            kwargs[field_name] = int(eff_val)
        elif isinstance(bval, float):
            kwargs[field_name] = float(eff_val)
        else:
            kwargs[field_name] = str(eff_val)
    return StarGainInputs(**kwargs), base


def _best_floor_for_star(
    star_entry: dict[str, Any],
    w3_debuff: float,
    w4_debuff: float,
    floor_penalties: dict[str, float],
) -> tuple[int, float]:
    best_f = int(star_entry["ctrl_f_floor"])
    best_m = -1.0
    for f in star_entry.get("spawn_floors", [best_f]):
        m = floor_speed_multiplier(int(f), w3_debuff, w4_debuff, floor_penalties)
        if m > best_m:
            best_m = m
            best_f = int(f)
    return best_f, max(0.01, best_m)


def compute_star_gain(
    inp: StarGainInputs,
    state: AppState | None = None,
    data: dict[str, Any] | None = None,
) -> StarGainResult:
    data = data or load_star_gain_data()
    penalties = data.get("floor_speed_penalties", {})
    stars_by_name = {s["name"]: s for s in data["stars"]}

    w4_debuff = compute_w4_debuff(inp.world_4_quests)
    cur_fl_mult = max(0.05, floor_speed_multiplier(inp.current_floor, inp.w3_debuff, w4_debuff, penalties))
    full_gs = inp.game_speed / cur_fl_mult

    # Poly Star Multi (matches stats!B84)
    geo_bonus = 1.25 if inp.geoduck_bonus else 1.0
    happy_bonus = (1.02 + inp.happy_bot_quest * 0.02) if inp.happy_bot_skin_b else 1.0
    poly_vp = 1.15 if inp.iap_poly_vp else 1.0
    three_q = 1.10 if inp.iap_3q_bundle else 1.0
    poly_multi = 4.0 * geo_bonus * happy_bonus * poly_vp * three_q
    card_bonus = card_tier_multiplier(inp.card_tier, poly_multi, inp.infernal_star_multi)

    # Elixir Buff Uptime % (matches ELIXIR_BUFF)
    elixir_2x_pct = calc_elixir_buff_pct(
        inp.elixir_crit_chance, inp.elixir_crit_multi, inp.elixir_suit, inp.elixir_grade, full_gs * cur_fl_mult
    )
    elixir_3x_pct = elixir_2x_pct  # Same weight=0.1, duration=3.0

    # Strip export-time buffs, then apply active simulation toggles
    starburst_spawn_bonus = 1.0 + (15.0 + 3.0 * inp.starburst_grade) / 100.0
    base_star_spawn = inp.star_spawn_rate
    if inp.export_2x_spawn_buff:
        base_star_spawn /= 2.0
    if inp.export_starburst_fueled:
        base_star_spawn /= starburst_spawn_bonus

    sb_mult = starburst_spawn_bonus if inp.starburst_equipped else 1.0
    if inp.full_2x_spawn_buff:
        eff_star_spawn = base_star_spawn * 2.0 * sb_mult
    elif inp.elixir_equipped:
        eff_star_spawn = base_star_spawn * (elixir_2x_pct * 2.0 + (1.0 - elixir_2x_pct)) * sb_mult
    else:
        eff_star_spawn = base_star_spawn * sb_mult

    # Triple spawn chance (Starburst suit bonus = 6 + suit_level)
    sb_triple_bonus = 6.0 + inp.starburst_suit
    base_triple = inp.triple_spawn_chance - (sb_triple_bonus if inp.export_starburst_eq else 0.0)
    eff_triple = max(0.0, base_triple + (sb_triple_bonus if inp.starburst_equipped else 0.0))

    # Super Star Spawn Rate (Ice Cream = 2.5x, Elixir 3x buff)
    base_super_spawn = inp.super_spawn_rate
    if inp.export_icecream_active:
        base_super_spawn /= 2.5
    if inp.export_3x_super_buff:
        base_super_spawn /= 3.0
    eff_super_spawn = base_super_spawn * (2.5 if inp.icecream_active else 1.0)

    # Supernova Chance (Starfruit +10% or Golden Starfruit +20%)
    sf_sn_bonus = 20.0 if inp.export_golden_starfruit else 10.0
    base_sn = inp.supernova_chance - (sf_sn_bonus if inp.export_starfruit_active else 0.0)
    eff_sn = max(0.0, base_sn + (sf_sn_bonus if inp.starfruit_active else 0.0))

    # All Star Multi (Midas Enhanced + Starfruit + Cosmic Candy)
    midas_bonus = (1.0 + (inp.midas_grade * 0.5) / 100.0) if inp.export_midas_enhanced else 1.0
    sf_all_bonus = 1.6 if inp.export_golden_starfruit else 1.3
    candy_bonus = 5.0 if inp.export_golden_candy else 3.0
    base_all_star = inp.all_star_multi
    if inp.export_midas_enhanced and inp.export_midas_fueled:
        base_all_star /= midas_bonus
    if inp.export_starfruit_active:
        base_all_star /= sf_all_bonus
    if inp.export_candy_active:
        base_all_star /= candy_bonus
    eff_all_star = (
        base_all_star
        * (midas_bonus if inp.midas_equipped else 1.0)
        * (sf_all_bonus if inp.starfruit_active else 1.0)
        * (candy_bonus if inp.candy_active else 1.0)
    )

    # Followed star & floor speed multiplier
    followed_star_obj = stars_by_name.get(inp.followed_star, data["stars"][0])
    target_fl_mult = floor_speed_multiplier(inp.target_floor, inp.w3_debuff, w4_debuff, penalties)

    farming_mult = FARMING_MODE_MULT.get(inp.farming_mode, 0.85)
    auto_catch_mult = 1.0 if inp.starburst_equipped else min(1.0, max(0.0, inp.auto_catch / 100.0))
    follow_mult = 1.0 if inp.ctrl_f_following else 0.2

    def _compute_pair(
        super_spawn: float,
        ss_sn_ch: float,
        s_sg_ch: float,
        ss_sg_ch: float,
        all_star: float,
        s_rad_m: float,
        ss_rad_m: float,
        s_sn_m: float,
        ss_sn_m: float,
        fl_mult: float,
    ) -> tuple[float, float]:
        raw_star = calc_raw_star_gain_per_min(
            star_spawn_rate=eff_star_spawn,
            floors_per_min=inp.floors_per_min,
            game_speed=full_gs,
            double_chance=inp.double_spawn_chance,
            triple_chance=eff_triple,
            supernova_chance=eff_sn,
            supergiant_chance=s_sg_ch,
            all_star_multi=all_star,
            supernova_multi=s_sn_m,
            supergiant_multi=inp.supergiant_multi,
            novagiant_multi=inp.novagiant_combo_multi,
            radiant_chance=inp.radiant_chance,
            radiant_multi=s_rad_m,
        )
        star_hr = raw_star * 60.0 * auto_catch_mult * farming_mult * card_bonus * fl_mult * follow_mult

        raw_ss = calc_raw_superstar_gain_per_min(
            star_spawn_rate=eff_star_spawn,
            superstar_spawn_rate=super_spawn,
            floors_per_min=inp.floors_per_min,
            game_speed=full_gs,
            super_triple_chance=inp.super_triple_chance,
            super_ten_chance=inp.super_ten_chance,
            super_supernova_chance=ss_sn_ch,
            super_supergiant_chance=ss_sg_ch,
            all_star_multi=all_star,
            super_supernova_multi=ss_sn_m,
            super_supergiant_multi=inp.super_supergiant_multi,
            novagiant_multi=inp.novagiant_combo_multi,
            super_radiant_chance=inp.super_radiant_chance,
            super_radiant_multi=ss_rad_m,
        )
        if inp.full_3x_super_buff:
            ss_base_hr = raw_ss * 3.0 * 60.0
        elif inp.elixir_equipped:
            ss_base_hr = raw_ss * 60.0 * (elixir_3x_pct * 3.0 + (1.0 - elixir_3x_pct))
        else:
            ss_base_hr = raw_ss * 60.0
        ss_hr = ss_base_hr * farming_mult * fl_mult * follow_mult * auto_catch_mult
        return star_hr, ss_hr

    star_hr, ss_hr = _compute_pair(
        eff_super_spawn,
        inp.super_supernova_chance,
        inp.supergiant_chance,
        inp.super_supergiant_chance,
        eff_all_star,
        inp.radiant_multi,
        inp.super_radiant_multi,
        inp.supernova_multi,
        inp.super_supernova_multi,
        target_fl_mult,
    )

    # "What If?" Contracts & Divines delta calculation
    wi_super_spawn = eff_super_spawn * (1.0 + 0.03 * inp.whatif_ss_spawn) / max(1e-9, 1.0 + 0.03 * inp.cur_contract_ss_spawn)
    wi_ss_sn = max(0.0, inp.super_supernova_chance + 0.15 * (inp.whatif_ss_sn - inp.cur_contract_ss_sn))
    wi_s_sg = max(0.0, inp.supergiant_chance + 0.20 * (inp.whatif_s_sg - inp.cur_contract_s_sg))
    wi_ss_sg = max(0.0, inp.super_supergiant_chance + 0.10 * (inp.whatif_ss_sg - inp.cur_contract_ss_sg))
    wi_all_star = eff_all_star * (1.0 + 0.0065 * inp.whatif_all_star) / max(1e-9, 1.0 + 0.0065 * inp.cur_contract_all_star)
    wi_rad_ratio = (1.0 + 0.01 * inp.whatif_radiant) / max(1e-9, 1.0 + 0.01 * inp.cur_contract_radiant)
    # Divine Supernova Multipliers: +15% per level (multiplicative)
    wi_div_ratio = (1.0 + 0.15 * inp.whatif_divine_sn_multi) / max(1e-9, 1.0 + 0.15 * inp.cur_divine_sn_multi)

    wi_star_hr, wi_ss_hr = _compute_pair(
        wi_super_spawn,
        wi_ss_sn,
        wi_s_sg,
        wi_ss_sg,
        wi_all_star,
        inp.radiant_multi * wi_rad_ratio,
        inp.super_radiant_multi * wi_rad_ratio,
        inp.supernova_multi * wi_div_ratio,
        inp.super_supernova_multi * wi_div_ratio,
        target_fl_mult,
    )
    wi_star_delta = ((wi_star_hr / star_hr) - 1.0) * 100.0 if star_hr > 0 else 0.0
    wi_ss_delta = ((wi_ss_hr / ss_hr) - 1.0) * 100.0 if ss_hr > 0 else 0.0

    # Black Hole 2-Star Calculator (uses best floor for each selected star)
    def _star_rate_for(star_name: str) -> tuple[float, int]:
        st = stars_by_name.get(star_name, data["stars"][0])
        _, best_m = _best_floor_for_star(st, inp.w3_debuff, w4_debuff, penalties)
        r_star, _ = _compute_pair(
            eff_super_spawn,
            inp.super_supernova_chance,
            inp.supergiant_chance,
            inp.super_supergiant_chance,
            eff_all_star,
            inp.radiant_multi,
            inp.super_radiant_multi,
            inp.supernova_multi,
            inp.super_supernova_multi,
            best_m,
        )
        return r_star, int(st["ctrl_f_floor"])

    bh1_rate, _ = _star_rate_for(inp.bh_star1)
    bh1_rem = max(0.0, inp.bh_star1_need - inp.bh_star1_start)
    bh1_hrs = (bh1_rem / bh1_rate) if bh1_rate > 0 else 0.0

    bh2_rate, _ = _star_rate_for(inp.bh_star2)
    bh2_rem = max(0.0, inp.bh_star2_need - inp.bh_star2_start)
    bh2_hrs = (bh2_rem / bh2_rate) if bh2_rate > 0 else 0.0
    bh_tot_hrs = bh1_hrs + bh2_hrs

    # Card / Poly Shard / Infernal Calculator
    cc_star_obj = stars_by_name.get(inp.card_calc_star, data["stars"][0])
    cc_rate, cc_ctrl_f = _star_rate_for(inp.card_calc_star)
    if inp.card_calc_goal == "Poly Shard":
        cc_need = float(cc_star_obj.get("poly_shard_odds", 0.0))
    elif inp.card_calc_goal == "Infernal":
        cc_need = float(cc_star_obj.get("infernal_odds", 0.0))
    else:
        cc_need = float(cc_star_obj.get("card_odds", 0.0))
    cc_hrs = (cc_need / cc_rate) if cc_rate > 0 else 0.0

    # Checklist status (all 180 items)
    manual_levels = (state.get_manual("star_gain_checklist", {}) or {}) if state else {}
    checklist_rows: list[ChecklistItemStatus] = []
    completed = 0
    for item in data["checklist_items"]:
        cur, cap = _read_checklist_item_level(item, state, manual_levels) if state else (0, int(item.get("cap", 1)))
        rem = max(0, cap - cur)
        if rem == 0:
            completed += 1
        checklist_rows.append(
            ChecklistItemStatus(
                id=item["id"],
                category=item["category"],
                req_obelisk=int(item.get("req_obelisk", 0) or 0),
                req_world=int(item.get("req_world", 1) or 1),
                upgrade=item["upgrade"],
                relevant_stat=item.get("relevant_stat", ""),
                is_manual=bool(item.get("is_manual", False)),
                current_level=cur,
                cap=cap,
                remaining=rem,
                affects_stars=bool(item.get("affects_stars", False)),
                affects_super=bool(item.get("affects_super", False)),
                json_key=item.get("json_key", ""),
            )
        )

    return StarGainResult(
        inputs=inp,
        full_game_speed=full_gs,
        target_floor_speed_mult=target_fl_mult,
        poly_star_multi=poly_multi,
        card_bonus=card_bonus,
        elixir_2x_pct=elixir_2x_pct,
        elixir_3x_pct=elixir_3x_pct,
        effective_star_spawn_rate=eff_star_spawn,
        effective_triple_chance=eff_triple,
        effective_super_spawn_rate=eff_super_spawn,
        effective_supernova_chance=eff_sn,
        effective_all_star_multi=eff_all_star,
        star_gain_per_hour=star_hr,
        super_star_gain_per_hour=ss_hr,
        followed_star_ctrl_f_floor=int(followed_star_obj["ctrl_f_floor"]),
        whatif_star_gain_per_hour=wi_star_hr,
        whatif_super_star_gain_per_hour=wi_ss_hr,
        whatif_star_delta_pct=wi_star_delta,
        whatif_super_delta_pct=wi_ss_delta,
        bh1_rate_per_hour=bh1_rate,
        bh1_hours=bh1_hrs,
        bh1_time_str=format_duration_hours(bh1_hrs),
        bh2_rate_per_hour=bh2_rate,
        bh2_hours=bh2_hrs,
        bh2_time_str=format_duration_hours(bh2_hrs),
        bh_total_hours=bh_tot_hrs,
        bh_total_time_str=format_duration_hours(bh_tot_hrs),
        card_calc_rate_per_hour=cc_rate,
        card_calc_amount_needed=cc_need,
        card_calc_hours=cc_hrs,
        card_calc_time_str=format_duration_hours(cc_hrs),
        card_calc_ctrl_f_floor=cc_ctrl_f,
        checklist_rows=checklist_rows,
        total_items=len(checklist_rows),
        completed_items=completed,
        remaining_items=len(checklist_rows) - completed,
    )
