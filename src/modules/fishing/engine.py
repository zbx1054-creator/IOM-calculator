"""Calculation engine for Let's Go Fishing V3.3.3."""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field, replace
from typing import Any

from src.core.paths import get_data_path
from src.core.state import AppState


def load_fishing_data() -> dict[str, Any]:
    return json.loads(get_data_path("fishing_data.json").read_text(encoding="utf-8"))


def format_fishing_duration(hours: float) -> str:
    if hours <= 0 or math.isnan(hours) or math.isinf(hours):
        return "-"
    if hours > 24 * 36500:
        return f"{int(hours / 24):,} days"
    if hours > 24 * 14:
        return f"{int(hours / 24):,} days"
    total_sec = int(round(hours * 3600.0))
    days, rem = divmod(total_sec, 86400)
    hrs, rem = divmod(rem, 3600)
    mins, secs = divmod(rem, 60)
    if days > 0:
        return f"{days}d {hrs:02d}h {mins:02d}m"
    return f"{hrs:02d}:{mins:02d}:{secs:02d}"


def enhance_next_gem_cost(enh: dict[str, Any], current_level: int) -> int:
    cost = int(enh["base_gems"]) + int(enh["step_gems"]) * int(current_level)
    cap = enh.get("cap_gems")
    if cap is not None:
        cost = min(cost, int(cap))
    return cost


def enhance_total_gem_cost(enh: dict[str, Any], up_to_level: int) -> int:
    lvl = max(0, int(up_to_level))
    if lvl == 0:
        return 0
    return sum(enhance_next_gem_cost(enh, i) for i in range(lvl))


@dataclass
class FishingInputs:
    active_dock: str = "Lake"
    obelisk_level: int = 0
    # Fishing upgrades (18) & enhances (15) & skill tree (6)
    upgrades: list[int] = field(default_factory=lambda: [0] * 18)
    enhances: list[int] = field(default_factory=lambda: [0] * 15)
    st_fwf: int = 0  # Fishing With Friends
    st_lpu: int = 0  # Let's Pick Up The Pace
    st_fe: int = 0   # Friendship Ended With Tier 1 Items
    st_wtf: int = 0  # With This Fish I Summon Two More Fish
    st_ms: int = 0   # Motley School
    st_cg: int = 0   # Completionist Gatekeeper
    # Cards & Tributes
    regular_cards: list[int] = field(default_factory=lambda: [0] * 44)
    legendary_cards: list[int] = field(default_factory=lambda: [0] * 11)
    legendary_tributes: list[int] = field(default_factory=lambda: [0] * 11)
    # Misc sources
    bar_upg_drone_base: int = 0
    elixir_3x_tick: bool = False
    relic_5x_tick: int = 0
    iap_fish_bundle: bool = False
    iap_poly_vp: bool = False
    iap_leg_hauler: bool = False
    iap_halfway: bool = False
    ws_drone_power: int = 0
    ws_sushi_ticks: int = 0
    challenge_shiny_10: bool = False
    mr_nibbles_lvl: int = 0
    dr_cool_skin: bool = False
    mr_nibbles_quest: int = 0
    gild_craft: bool = False
    plat_craft: bool = False
    cetus_lvl: int = 0
    ss_fish_mult: int = 0
    bh10_unlocked: bool = False
    idol_astraeus: int = 0
    idol_poseidon: int = 0
    idol_tethys: int = 0
    idol_ares: int = 0
    pike_active: bool = False
    forbidden_sushi_bonus: int = 0
    abyss_t1_done: bool = False
    # Other cards (0..4) & Infernal bonuses (%)
    card_fishing_rod: int = 0
    card_sushi: int = 0
    card_taptap: int = 0
    inf_angler_pct: float = 0.0
    inf_nibbles_pct: float = 0.0
    inf_rod_pct: float = 0.0
    inf_sushi_ticks: float = 0.0
    inf_taptap_pct: float = 0.0
    # Farming / Lootbug / Angler / Gems-per-hour
    game_speed: float = 1.0
    lootbug_spawn_rate: float = 1.0
    lootbug_triple_chance: float = 1.0  # percent (e.g. 1.0 = 1%)
    lootbug_loot_multi: float = 1.0
    active_playtime_hrs: float = 24.0
    angler_equipped: bool = False
    angler_suit_level: int = 0
    angler_fuel_grade: int = 0
    gems_per_hour: float = 0.0
    # Target fish / Sushi calculator
    target_fish_id: int = 0
    target_fish_have: float = 0.0
    target_fish_need: float = 10.0


@dataclass
class DerivedFishingStats:
    rod_power: float
    drone_cap: int
    drone_base_power: float
    drone_power_mult: float
    t2_dock_power: float
    fish_income_mult: float
    shiny_chance: float
    shiny_mult: float
    super_shiny_chance: float
    super_shiny_mult: float
    tick_seconds: float
    double_tick_chance: float
    triple_tick_chance: float
    five_tick_chance: float
    tick_mult: float
    poly_card_multi: float
    sushi_base_ticks: float
    sushi_eff_ticks: float
    clock_ticks_hr: float
    lootbug_ticks_hr: float
    angler_ticks_hr: float
    total_ticks_hr: float
    active_dock_ticks: int
    active_fish_per_time: float  # Calculations!R36
    total_cards_sum: int
    leg_cards_owned: int


@dataclass
class FishFarmRow:
    fish_id: int
    name: str
    dock_index: int
    dock_name: str
    tier: int
    power_rating: float
    card_level: int
    catch_pct: float
    fish_per_success: float
    fish_per_hour: float
    fish_per_sushi: float
    card_status: str  # "Base" | "Gild it" | "Poly" | "Infernal" | "Done"
    card_chance_per_hour: float
    card_avg_hours: float
    card_avg_time_str: str
    sushi_for_card: float


@dataclass
class UpgradeEvalRow:
    category: str  # "fish_upg" | "gem_enh" | "skill"
    index: int
    name: str
    current_level: int
    max_level: int
    unlocked: bool
    is_maxed: bool
    growth_pct: float
    cost_amount: float
    cost_label: str  # fish name or "Gems"
    cost_dock: int | None
    expected_hours: float
    expected_time_str: str
    rating: float
    rank: int | None


@dataclass
class LegendaryRow:
    index: int
    dock_name: str
    name: str
    card_level: int
    tribute_level: int
    tribute_1_reward: str
    tribute_2_reward: str
    card_base: str
    card_gild: str
    card_poly: str
    card_gild_gems: int
    tribute_1_gems: int
    tribute_2_gems: int
    dock_gems_spent: int
    dock_gems_total: int
    tribute_1_costs: list[str]
    tribute_2_costs: list[str]


@dataclass
class FishingResult:
    inputs: FishingInputs
    stats: DerivedFishingStats
    dock_ticks: list[int]
    fish_rows: list[FishFarmRow]
    upgrade_rows: list[UpgradeEvalRow]
    enhance_rows: list[UpgradeEvalRow]
    skill_rows: list[UpgradeEvalRow]
    legendary_rows: list[LegendaryRow]
    # Gem accounting
    gild_tribute_gems_spent: int
    gild_tribute_gems_total: int
    enhance_gems_spent: int
    enhance_gems_total: int
    skill_gems_spent: int
    skill_gems_total: int
    # Target fish / sushi calculator
    target_fish_name: str
    target_fish_per_hour: float
    target_fish_per_sushi: float
    target_hours: float
    target_time_str: str
    target_sushi_needed: int


def _dock_ticks_list(inp: FishingInputs, data: dict[str, Any]) -> list[int]:
    abyss_mult = 0.9 if inp.abyss_t1_done else 1.0
    out: list[int] = []
    for d in data["docks"]:
        idx = int(d["index"])
        base_t = int(d["base_ticks"])
        if idx < 5:
            val = math.floor(base_t * abyss_mult)
        elif idx == 5:  # Abyss
            val = math.floor(max(1, base_t - inp.st_ms * 2) * abyss_mult)
        else:  # T2 Docks
            val = math.floor(max(1, base_t - inp.enhances[10] - inp.st_ms) * abyss_mult)
        out.append(max(1, int(val)))
    return out


def compute_derived_stats(inp: FishingInputs, data: dict[str, Any]) -> tuple[DerivedFishingStats, list[int]]:
    u = inp.upgrades
    e = inp.enhances
    total_cards = sum(inp.regular_cards) + sum(inp.legendary_cards)
    leg_owned = sum(1 for c in inp.legendary_cards if c > 0)

    # Rod Power (Calculations!R3)
    rod_card_m = {0: 1.0, 1: 1.02, 2: 1.05, 3: 1.10}.get(inp.card_fishing_rod, 1.0 + inp.inf_rod_pct / 100.0)
    rod_power = (
        round(10.0 * (1.16 ** u[0]))
        * (1.0 + 0.04 * u[5])
        * (1.0 + 0.05 * e[2])
        * (1.0 + 0.10 * inp.st_ms)
        * rod_card_m
        * (1.0 + (0.10 if inp.iap_halfway else 0.0))
    )

    # Drone Capacity (Calculations!R5)
    ares_drones = 50 if (inp.legendary_cards[10] > 0 and inp.idol_ares > 0) else 0
    drone_cap = int(
        math.floor(
            (u[1] + 2 * u[8] + e[1] + 3 * e[9] + 5 * inp.st_fwf + 5 * inp.st_ms + ares_drones)
            * (1.0 + 0.05 * u[17])
        )
    )

    # Drone Base Power (Calculations!R7)
    poseidon_bonus = (0.25 * inp.idol_poseidon) if (inp.regular_cards[0] >= 3 and inp.pike_active) else 0.0
    drone_base_power = 3.0 + 0.25 * u[10] + poseidon_bonus + 0.10 * inp.bar_upg_drone_base

    # Drone Power Multiplier (Calculations!R9)
    tethys_m = (1.0 + 0.0005 * inp.idol_tethys) if inp.legendary_cards[0] >= 2 else 1.0
    ares_m = (1.0 + 0.0001 * inp.idol_ares) if inp.legendary_cards[10] > 0 else 1.0
    drone_power_mult = (
        (1.0 + 0.06 * u[6])
        * (1.0 + 0.08 * e[4])
        * (1.0 + 0.10 * inp.st_fwf)
        * (1.0 + 0.02 * inp.ws_drone_power)
        * (1.0 + 0.02 * inp.st_cg * leg_owned)
        * tethys_m
        * ares_m
        * (1.05 if inp.obelisk_level >= 50 else 1.0)
    )

    # Tier 2 Dock Power (Calculations!R11)
    nibbles_q_bonus = (inp.mr_nibbles_quest * 0.05 + 0.05) if (inp.mr_nibbles_lvl >= 10 or inp.mr_nibbles_quest > 0 or True) else 0.0
    # Match Calculations!W11 exact default: when C25=0 -> 0*0.05 + 0.05 = 0.05
    if inp.mr_nibbles_quest < 0:
        nibbles_q_bonus = 0.0
    t2_dock_power = (
        (1.0 + 0.05 * u[14] + 0.05 * e[13])
        * (1.0 + 0.03 * inp.st_cg * leg_owned)
        * tethys_m
        * (1.0 + nibbles_q_bonus)
        * (1.25 if inp.bh10_unlocked else 1.0)
        * (1.0 + (0.10 if inp.iap_leg_hauler else 0.0))
        * (1.0 + inp.inf_angler_pct / 100.0)
    )

    # Fish Income Multiplier (Calculations!R14)
    statue_m = 1.4 if inp.plat_craft else (1.25 if inp.gild_craft else 1.0)
    taptap_m = {0: 1.0, 1: 1.01, 2: 1.02, 3: 1.04}.get(inp.card_taptap, 1.0 + inp.inf_taptap_pct / 100.0)
    fish_income_mult = (
        (1.0 + 0.03 * u[4])
        * (1.0 + 0.05 * e[0])
        * statue_m
        * (1.0 + 0.02 * inp.cetus_lvl)
        * (1.0 + 0.03 * inp.st_fwf + 0.01 * inp.st_wtf * total_cards)
        * (1.0 + 0.0125 * inp.ss_fish_mult)
        * (1.0 + (0.10 if inp.iap_leg_hauler else 0.0))
        * (1.05 if inp.obelisk_level >= 42 else 1.0)
        * taptap_m
    )

    # Shiny & Super Shiny
    shiny_chance = min(1.0, 0.005 * u[9] + 0.001 * inp.st_wtf * total_cards + (0.02 if inp.dr_cool_skin else 0.0))
    shiny_mult = (
        5.0
        * (1.0 + 0.05 * u[13])
        * (1.0 + 0.05 * e[8])
        * (1.0 + 0.03 * inp.mr_nibbles_lvl)
        * (1.10 if inp.challenge_shiny_10 else 1.0)
    )
    super_shiny_chance = min(1.0, 0.01 * inp.st_cg * leg_owned + 0.01 * u[15])
    super_shiny_mult = (3.0 + 0.15 * e[12] + (3.0 if inp.abyss_t1_done else 0.0)) * tethys_m

    # Tick speed & multi-tick probabilities
    tick_seconds = max(1.0, (60.0 - 0.5 * u[3] - 0.5 * e[3] - 2.0 * inp.st_lpu) / (3.0 if inp.elixir_3x_tick else 1.0))
    double_tick = min(1.0, 0.005 * u[7] + 0.005 * e[6] + 0.02 * inp.st_lpu + 0.0003 * inp.idol_astraeus + (0.05 if inp.obelisk_level >= 57 else 0.0))
    triple_tick = min(1.0, (0.10 if inp.iap_fish_bundle else 0.0) + 0.0035 * u[11] + 0.004 * e[11] + 0.01 * inp.st_lpu + 0.01 * inp.mr_nibbles_lvl)
    five_tick = min(1.0, 0.02 * inp.relic_5x_tick + (0.03 if inp.iap_leg_hauler else 0.0) + inp.inf_nibbles_pct / 100.0)
    tick_mult = (1.0 + double_tick) * (1.0 + 2.0 * triple_tick) * (1.0 + 4.0 * five_tick)

    # Poly Card Multi (Calculations!V36)
    poly_card_multi = (4.0 + 0.08 * u[16] + 0.10 * e[14]) * (1.15 if inp.iap_poly_vp else 1.0)

    # Sushi Ticks (Fish Farming Cards!B35:B36)
    sushi_card_add = {0: 0.0, 1: 5.0, 2: 10.0, 3: 20.0}.get(inp.card_sushi, inp.inf_sushi_ticks)
    sushi_base_ticks = 90.0 + sushi_card_add + inp.ws_sushi_ticks + min(10, max(0, inp.forbidden_sushi_bonus))
    sushi_eff_ticks = sushi_base_ticks * tick_mult

    # Ticks per Hour (Fish Farming Cards!B49:B52)
    clock_hr = 3600.0 / tick_seconds
    gs = max(0.01, inp.game_speed)
    lb_spawn = max(0.01, inp.lootbug_spawn_rate)
    lb_triple = min(1.0, max(0.0, inp.lootbug_triple_chance / 100.0))
    lootbug_hr = ((1.0 / 24.0) / ((1.0 / 72.0) / gs / lb_spawn) * (3.0 * lb_triple) * (11.0 / 140.0) * (12.0 * inp.lootbug_loot_multi)) * (inp.active_playtime_hrs / 24.0)
    if inp.angler_equipped:
        angler_cd = max(1e-5, (0.013194444444444444 - 0.000462962962962963 * inp.angler_suit_level) / gs)
        angler_hr = (2.0 + 0.04 + 0.04 * inp.angler_fuel_grade) * ((1.0 / 24.0) / angler_cd)
    else:
        angler_hr = 0.0
    total_ticks_hr = (clock_hr + lootbug_hr + angler_hr) * tick_mult

    # Active dock Fish/Time metric (Calculations!R36)
    dock_ticks = _dock_ticks_list(inp, data)
    dock_idx = next((d["index"] for d in data["docks"] if d["name"] == inp.active_dock), 0)
    active_ticks = dock_ticks[dock_idx]
    is_t2 = data["docks"][dock_idx]["tier"] == 2
    s36 = (rod_power + drone_cap * drone_base_power * drone_power_mult) * (t2_dock_power if is_t2 else 1.0)
    t36 = fish_income_mult * (
        (1.0 - shiny_chance)
        + shiny_chance * (1.0 - super_shiny_chance) * shiny_mult
        + shiny_chance * super_shiny_chance * shiny_mult * super_shiny_mult
    )
    u36 = (tick_seconds / tick_mult) * active_ticks
    fish_per_time = s36 * t36 / max(1e-9, u36)

    stats = DerivedFishingStats(
        rod_power=rod_power,
        drone_cap=drone_cap,
        drone_base_power=drone_base_power,
        drone_power_mult=drone_power_mult,
        t2_dock_power=t2_dock_power,
        fish_income_mult=fish_income_mult,
        shiny_chance=shiny_chance,
        shiny_mult=shiny_mult,
        super_shiny_chance=super_shiny_chance,
        super_shiny_mult=super_shiny_mult,
        tick_seconds=tick_seconds,
        double_tick_chance=double_tick,
        triple_tick_chance=triple_tick,
        five_tick_chance=five_tick,
        tick_mult=tick_mult,
        poly_card_multi=poly_card_multi,
        sushi_base_ticks=sushi_base_ticks,
        sushi_eff_ticks=sushi_eff_ticks,
        clock_ticks_hr=clock_hr,
        lootbug_ticks_hr=lootbug_hr,
        angler_ticks_hr=angler_hr,
        total_ticks_hr=total_ticks_hr,
        active_dock_ticks=active_ticks,
        active_fish_per_time=fish_per_time,
        total_cards_sum=total_cards,
        leg_cards_owned=leg_owned,
    )
    return stats, dock_ticks


def extract_base_inputs(state: AppState, data: dict[str, Any] | None = None) -> FishingInputs:
    data = data or load_fishing_data()
    iap_fb = bool(state.get_iap("fish_bundle", False))
    iap_poly = bool(state.get_iap("poly_potency_vp", False))
    iap_lh = bool(state.get_iap("legendary_hauler_bundle", False))
    iap_hw = bool(state.get_iap("halfway_package", False))
    if not state.has_json:
        return FishingInputs(
            iap_fish_bundle=iap_fb,
            iap_poly_vp=iap_poly,
            iap_leg_hauler=iap_lh,
            iap_halfway=iap_hw,
        )

    def _f(k: str, d: float) -> float:
        v = state.get_raw_stat(k)
        return float(v) if isinstance(v, (int, float)) else d

    def _arr(k: str, idx0: int, d: float = 0.0) -> float:
        v = state.get_raw_array_item(k, idx0, d)
        return float(v) if isinstance(v, (int, float)) else d

    upgs = [int(_arr("fishing_upgrades_array", i, 0)) for i in range(18)]
    enhs = [int(_arr("fishing_enhance_array", i, 0)) for i in range(15)]
    reg_cards = [int(_arr("fishing_regular_card_array", i, 0)) for i in range(44)]
    leg_cards = [int(_arr("fishing_legendary_card_levels_array", i, 0)) for i in range(11)]
    leg_tribs = [int(_arr("fishing_legendary_tribute_levels_array", i, 0)) for i in range(11)]

    statue_craft = int(_f("statue_0_set2", 0.0))
    nibbles_lvl = int(_arr("pet_array", 12, 0))
    nibbles_q = int(_arr("pet_quest_array", 12, 0)) if nibbles_lvl >= 10 else 0

    # Pick highest unlocked dock as default active_dock
    t1_boat = upgs[2]
    t2_boat = upgs[12]
    max_dock_idx = min(10, (5 + t2_boat) if t2_boat > 0 else t1_boat)
    default_dock = data["docks"][max_dock_idx]["name"]

    return FishingInputs(
        active_dock=default_dock,
        obelisk_level=int(_f("obelisk_level", 0.0)),
        upgrades=upgs,
        enhances=enhs,
        st_fwf=int(_arr("skill_tree_nodes_array", 42, 0)),
        st_fe=int(_arr("skill_tree_nodes_array", 43, 0)),
        st_lpu=int(_arr("skill_tree_nodes_array", 44, 0)),
        st_wtf=int(_arr("skill_tree_nodes_array", 45, 0)),
        st_ms=int(_arr("skill_tree_nodes_array", 51, 0)),
        st_cg=int(_arr("skill_tree_nodes_array", 52, 0)),
        regular_cards=reg_cards,
        legendary_cards=leg_cards,
        legendary_tributes=leg_tribs,
        bar_upg_drone_base=int(_arr("regular_upgrades_array", 65, 0)),
        elixir_3x_tick=_arr("lootbug_and_elixir_uptime_array", 8, 0.0) > 0,
        relic_5x_tick=int(_arr("relics_array", 28, 0)),
        iap_fish_bundle=iap_fb,
        iap_poly_vp=iap_poly,
        iap_leg_hauler=iap_lh,
        iap_halfway=iap_hw,
        ws_sushi_ticks=int(_arr("workshop_array", 24, 0)),
        ws_drone_power=int(_arr("workshop_array", 25, 0)),
        challenge_shiny_10=_arr("challenge_upgrades_array", 28, 0.0) > 0,
        mr_nibbles_lvl=nibbles_lvl,
        dr_cool_skin=_arr("pet_skin_set_a_array", 12, 0.0) >= 1,
        mr_nibbles_quest=nibbles_q,
        gild_craft=statue_craft >= 2,
        plat_craft=statue_craft >= 3,
        cetus_lvl=int(_arr("stars_star_level_array", 16, 0)),
        ss_fish_mult=int(_arr("stars_super_star_upgrades_array", 15, 0)),
        bh10_unlocked=_f("black_hole_level", 0.0) >= 10,
        idol_astraeus=int(_arr("idols_array", 19, 0)),
        idol_poseidon=int(_arr("idols_array", 9, 0)),
        idol_tethys=int(_arr("idols_array", 23, 0)),
        idol_ares=int(_arr("idols_array", 26, 0)),
        pike_active=_arr("item_uptime_array", 5, 0.0) > 0,
        abyss_t1_done=leg_tribs[5] >= 2,
        game_speed=_f("game_speed_multi", 1.0),
        lootbug_spawn_rate=_f("lootbug_spawn_rate", 1.0),
        lootbug_triple_chance=_f("lootbug_triple_chance", 1.0),
        lootbug_loot_multi=_f("lootbug_loot_multi", 1.0),
        angler_equipped=bool(state.get_raw_stat("is_drone_angler_equipped_and_fueled", False)),
        angler_suit_level=int(_arr("drones_suit_level_array", 8, 0)),
        angler_fuel_grade=int(_f("angler_fuel_grade", 0.0)),
    )


def build_effective_inputs(state: AppState, data: dict[str, Any] | None = None) -> tuple[FishingInputs, FishingInputs]:
    data = data or load_fishing_data()
    base = extract_base_inputs(state, data)

    def _eff(k: str, bval: Any) -> Any:
        v, _ = state.get_effective(f"fish.{k}", bval)
        return v

    upgs = [int(_eff(f"upg_{i}", base.upgrades[i])) for i in range(18)]
    enhs = [int(_eff(f"enh_{i}", base.enhances[i])) for i in range(15)]
    kwargs: dict[str, Any] = {
        "upgrades": upgs,
        "enhances": enhs,
        "regular_cards": list(base.regular_cards),
        "legendary_cards": list(base.legendary_cards),
        "legendary_tributes": list(base.legendary_tributes),
    }
    for fname in base.__dataclass_fields__:
        if fname in kwargs:
            continue
        bval = getattr(base, fname)
        v = _eff(fname, bval)
        if isinstance(bval, bool):
            kwargs[fname] = bool(v)
        elif isinstance(bval, int):
            kwargs[fname] = int(v)
        elif isinstance(bval, float):
            kwargs[fname] = float(v)
        else:
            kwargs[fname] = str(v)
    return FishingInputs(**kwargs), base


def compute_fishing(inp: FishingInputs, data: dict[str, Any] | None = None) -> FishingResult:
    data = data or load_fishing_data()
    stats, dock_ticks = compute_derived_stats(inp, data)
    docks_by_idx = {int(d["index"]): d for d in data["docks"]}

    # 1. Per-fish farming & card / sushi calculations (all 44 fish, assuming full Fisherman + all Drones at each dock)
    fish_rows: list[FishFarmRow] = []
    fish_hr_map: dict[int, float] = {}
    shiny_ev = (
        (1.0 - stats.shiny_chance)
        + stats.shiny_chance * (1.0 - stats.super_shiny_chance) * stats.shiny_mult
        + stats.shiny_chance * stats.super_shiny_chance * stats.shiny_mult * stats.super_shiny_mult
    )
    total_power_t1 = stats.rod_power + stats.drone_cap * stats.drone_base_power * stats.drone_power_mult
    total_power_t2 = total_power_t1 * stats.t2_dock_power

    for f in data["fishes"]:
        fid = int(f["id"])
        di = int(f["dock_index"])
        dock = docks_by_idx[di]
        tier = int(dock["tier"])
        dticks = dock_ticks[di]
        succ_hr = stats.total_ticks_hr / dticks
        succ_sushi = stats.sushi_eff_ticks / dticks

        eff_pwr = total_power_t2 if tier == 2 else total_power_t1
        catch_pct = min(9.99, eff_pwr / float(f["power_rating"]))
        clvl = inp.regular_cards[fid] if fid < len(inp.regular_cards) else 0
        card_mult = {0: 1.0, 1: 1.5, 2: 2.0, 3: stats.poly_card_multi, 4: stats.poly_card_multi}.get(clvl, 1.0)

        base_f = catch_pct * stats.fish_income_mult * card_mult
        f_per_succ = base_f * shiny_ev
        f_per_hr = f_per_succ * succ_hr
        f_per_sushi = f_per_succ * succ_sushi
        fish_hr_map[fid] = f_per_hr

        # Card drop probability per success
        if clvl == 0:
            c_status = "基础卡 (Base)"
            p_succ = min(1.0, f_per_succ / float(f["base_card_odds"]))
        elif clvl == 1:
            c_status = "待镀金 (Gild)"
            p_succ = 0.0
        elif clvl == 2:
            c_status = "多彩卡 (Poly)"
            p_succ = min(1.0, f_per_succ / float(f["poly_card_odds"]))
        elif clvl == 3:
            c_status = "地狱卡 (Inf)"
            p_succ = min(1.0, f_per_succ / float(f["infernal_card_odds"]))
        else:
            c_status = "已完成 (Done)"
            p_succ = 0.0

        if p_succ > 0 and succ_hr > 0:
            c_hr = 1.0 - ((1.0 - p_succ) ** succ_hr) if p_succ < 1.0 else 1.0
            avg_hrs = 1.0 / (p_succ * succ_hr)
            p_sushi = 1.0 - ((1.0 - p_succ) ** succ_sushi) if p_succ < 1.0 else 1.0
            sushi_card = (1.0 / p_sushi) if p_sushi > 0 else 0.0
        else:
            c_hr = 0.0
            avg_hrs = 0.0
            sushi_card = 0.0

        fish_rows.append(
            FishFarmRow(
                fish_id=fid,
                name=f["name"],
                dock_index=di,
                dock_name=dock["name"],
                tier=tier,
                power_rating=float(f["power_rating"]),
                card_level=clvl,
                catch_pct=catch_pct,
                fish_per_success=f_per_succ,
                fish_per_hour=f_per_hr,
                fish_per_sushi=f_per_sushi,
                card_status=c_status,
                card_chance_per_hour=c_hr,
                card_avg_hours=avg_hrs,
                card_avg_time_str=format_fishing_duration(avg_hrs) if avg_hrs > 0 else c_status,
                sushi_for_card=sushi_card,
            )
        )

    fish_name_map = {int(f["id"]): f["name"] for f in data["fishes"]}
    base_fpt = max(1e-12, stats.active_fish_per_time)
    t1_boat = inp.upgrades[2]
    t2_boat = inp.upgrades[12]

    def _is_unlocked(req_type: str, req_lvl: int) -> bool:
        if req_type == "t1_boat":
            return t1_boat >= req_lvl
        if req_type == "t2_boat":
            return t2_boat >= req_lvl
        return True

    # 2. Evaluate all 18 Fish Upgrades (exact Growth, Expected Hours, Rating & Rank)
    upgrade_rows: list[UpgradeEvalRow] = []
    for u_spec in data["upgrades"]:
        idx = int(u_spec["index"])
        cur = inp.upgrades[idx]
        max_l = int(u_spec["max_level"])
        unlocked = _is_unlocked(u_spec["unlock_type"], int(u_spec["unlock_level"]))
        is_max = cur >= max_l
        growth = 0.0
        cost_amt = 0.0
        cost_lbl = "-"
        cost_dock: int | None = None
        exp_hrs = 0.0
        rating = 0.0

        if unlocked and not is_max:
            lvl_entry = next((lv for lv in u_spec["levels"] if int(lv["level"]) == cur + 1), None)
            if lvl_entry:
                cost_amt = float(lvl_entry["cost"])
                fid = int(lvl_entry["fish_id"])
                cost_lbl = fish_name_map.get(fid, f"Fish #{fid}")
                cost_dock = (fid // 4) + 1
                f_hr = fish_hr_map.get(fid, 0.0)
                exp_hrs = (cost_amt / f_hr) if f_hr > 0 else 0.0

            # Simulate +1 level
            sim_upgs = list(inp.upgrades)
            sim_upgs[idx] = cur + 1
            sim_inp = replace(inp, upgrades=sim_upgs)
            sim_stats, _ = compute_derived_stats(sim_inp, data)
            if idx == 16:  # Poly Card Multi: affects if dock cards are poly
                growth = (sim_stats.poly_card_multi / max(1e-9, stats.poly_card_multi)) - 1.0
            else:
                growth = (sim_stats.active_fish_per_time / base_fpt) - 1.0

            if growth > 0 and exp_hrs > 0:
                g_per_hr = growth / exp_hrs
                ln_h = math.log(max(1.01, exp_hrs))
                rating = abs(((g_per_hr ** 1.5) / max(0.01, ln_h)) * 100000.0)

        upgrade_rows.append(
            UpgradeEvalRow(
                category="fish_upg",
                index=idx,
                name=u_spec["name"],
                current_level=cur,
                max_level=max_l,
                unlocked=unlocked,
                is_maxed=is_max,
                growth_pct=growth * 100.0,
                cost_amount=cost_amt,
                cost_label=cost_lbl,
                cost_dock=cost_dock,
                expected_hours=exp_hrs,
                expected_time_str=format_fishing_duration(exp_hrs) if exp_hrs > 0 else ("已满" if is_max else "-"),
                rating=rating,
                rank=None,
            )
        )

    # Assign ranks to fish upgrades with positive rating
    ranked_u = sorted([r for r in upgrade_rows if r.rating > 0], key=lambda x: -x.rating)
    for rk, r in enumerate(ranked_u, start=1):
        r.rank = rk

    # 3. Evaluate all 15 Gem Enhances + 6 Skill Tree nodes
    enhance_rows: list[UpgradeEvalRow] = []
    enh_spent = 0
    enh_total = 0
    for e_spec in data["enhances"]:
        idx = int(e_spec["index"])
        cur = inp.enhances[idx]
        max_l = int(e_spec["max_level"])
        enh_spent += enhance_total_gem_cost(e_spec, cur)
        enh_total += enhance_total_gem_cost(e_spec, max_l)

        unlocked = _is_unlocked(e_spec["unlock_type"], int(e_spec["unlock_level"]))
        is_max = cur >= max_l
        growth = 0.0
        cost_gems = 0.0
        rating = 0.0
        exp_hrs = 0.0
        if unlocked and not is_max:
            cost_gems = float(enhance_next_gem_cost(e_spec, cur))
            if inp.gems_per_hour > 0:
                exp_hrs = cost_gems / inp.gems_per_hour
            sim_enhs = list(inp.enhances)
            sim_enhs[idx] = cur + 1
            sim_inp = replace(inp, enhances=sim_enhs)
            sim_stats, _ = compute_derived_stats(sim_inp, data)
            if idx == 14:  # Poly Card Multi
                growth = (sim_stats.poly_card_multi / max(1e-9, stats.poly_card_multi)) - 1.0
            elif idx in (5, 7):  # Token Multi / Tiny Notice (utility)
                growth = 0.0
            else:
                growth = (sim_stats.active_fish_per_time / base_fpt) - 1.0
            if growth > 0 and cost_gems > 0:
                rating = (growth * stats.active_fish_per_time) / cost_gems

        enhance_rows.append(
            UpgradeEvalRow(
                category="gem_enh",
                index=idx,
                name=e_spec["name"],
                current_level=cur,
                max_level=max_l,
                unlocked=unlocked,
                is_maxed=is_max,
                growth_pct=growth * 100.0,
                cost_amount=cost_gems,
                cost_label="Gems",
                cost_dock=None,
                expected_hours=exp_hrs,
                expected_time_str=format_fishing_duration(exp_hrs) if exp_hrs > 0 else ("已满" if is_max else "-"),
                rating=rating,
                rank=None,
            )
        )

    skill_rows: list[UpgradeEvalRow] = []
    skill_spent = 0
    skill_total = 0
    skill_attr_map = {
        "fwf": ("st_fwf", True),
        "lpu": ("st_lpu", True),
        "fe": ("st_fe", inp.st_fwf >= 1),
        "wtf": ("st_wtf", inp.st_lpu >= 1),
        "ms": ("st_ms", inp.st_fe >= 1),
        "cg": ("st_cg", inp.st_wtf >= 1),
    }
    for s_idx, s_spec in enumerate(data["skill_nodes"]):
        skey = s_spec["key"]
        attr, unlocked = skill_attr_map[skey]
        cur = int(getattr(inp, attr))
        costs = [int(c) for c in s_spec["costs"]]
        max_l = len(costs)
        skill_spent += sum(costs[:cur])
        skill_total += sum(costs)
        is_max = cur >= max_l
        growth = 0.0
        cost_gems = 0.0
        rating = 0.0
        exp_hrs = 0.0
        if unlocked and not is_max:
            cost_gems = float(costs[cur])
            if inp.gems_per_hour > 0:
                exp_hrs = cost_gems / inp.gems_per_hour
            sim_inp = replace(inp, **{attr: cur + 1})
            sim_stats, _ = compute_derived_stats(sim_inp, data)
            growth = (sim_stats.active_fish_per_time / base_fpt) - 1.0
            if growth > 0 and cost_gems > 0:
                rating = (growth * stats.active_fish_per_time) / cost_gems
        skill_rows.append(
            UpgradeEvalRow(
                category="skill",
                index=s_idx,
                name=s_spec["name"],
                current_level=cur,
                max_level=max_l,
                unlocked=unlocked,
                is_maxed=is_max,
                growth_pct=growth * 100.0,
                cost_amount=cost_gems,
                cost_label="Gems",
                cost_dock=None,
                expected_hours=exp_hrs,
                expected_time_str=format_fishing_duration(exp_hrs) if exp_hrs > 0 else ("已满" if is_max else "-"),
                rating=rating,
                rank=None,
            )
        )

    # Combined ranking for Gem Enhances + Skill Tree (matches Obefish col N24:N45!)
    ranked_gem = sorted([r for r in (enhance_rows + skill_rows) if r.rating > 0], key=lambda x: -x.rating)
    for rk, r in enumerate(ranked_gem, start=1):
        r.rank = rk

    # 4. Legendary Fish & Gild/Tribute Gem Accounting
    legendary_rows: list[LegendaryRow] = []
    gt_spent_all = 0
    gt_total_all = 0
    for leg in data["legendaries"]:
        idx = int(leg["index"])
        dock = docks_by_idx[idx]
        gild_costs = dock["gild_gem_costs"]
        # Regular 4 fish cards gild spend (card_level >= 2 means Gilded+)
        reg_spent = sum(
            int(gild_costs[slot])
            for slot in range(4)
            if inp.regular_cards[idx * 4 + slot] >= 2
        )
        leg_c = inp.legendary_cards[idx]
        leg_t = inp.legendary_tributes[idx]
        c_spent = int(leg["card_gild_gems"]) if leg_c >= 2 else 0
        t1_spent = int(leg["tribute_1_gems"]) if leg_t >= 2 else 0
        t2_spent = int(leg["tribute_2_gems"]) if leg_t >= 3 else 0
        dock_spent = reg_spent + c_spent + t1_spent + t2_spent
        dock_total = sum(int(x) for x in gild_costs) + int(leg["card_gild_gems"]) + int(leg["tribute_1_gems"]) + int(leg["tribute_2_gems"])
        gt_spent_all += dock_spent
        gt_total_all += dock_total

        legendary_rows.append(
            LegendaryRow(
                index=idx,
                dock_name=leg["dock_name"],
                name=leg["name"],
                card_level=leg_c,
                tribute_level=leg_t,
                tribute_1_reward=leg["tribute_1_reward"],
                tribute_2_reward=leg["tribute_2_reward"],
                card_base=leg["card_base"],
                card_gild=leg["card_gild"],
                card_poly=leg["card_poly"],
                card_gild_gems=int(leg["card_gild_gems"]),
                tribute_1_gems=int(leg["tribute_1_gems"]),
                tribute_2_gems=int(leg["tribute_2_gems"]),
                dock_gems_spent=dock_spent,
                dock_gems_total=dock_total,
                tribute_1_costs=list(leg["tribute_1_costs"]),
                tribute_2_costs=list(leg["tribute_2_costs"]),
            )
        )

    # 5. Target Fish & Sushi Calculator (Zenith DLC)
    tf = fish_rows[inp.target_fish_id] if 0 <= inp.target_fish_id < len(fish_rows) else fish_rows[0]
    rem_fish = max(0.0, inp.target_fish_need - inp.target_fish_have)
    tf_hrs = (rem_fish / tf.fish_per_hour) if tf.fish_per_hour > 0 else 0.0
    tf_sushi = int(math.ceil(rem_fish / tf.fish_per_sushi)) if tf.fish_per_sushi > 0 and rem_fish > 0 else 0

    return FishingResult(
        inputs=inp,
        stats=stats,
        dock_ticks=dock_ticks,
        fish_rows=fish_rows,
        upgrade_rows=upgrade_rows,
        enhance_rows=enhance_rows,
        skill_rows=skill_rows,
        legendary_rows=legendary_rows,
        gild_tribute_gems_spent=gt_spent_all,
        gild_tribute_gems_total=gt_total_all,
        enhance_gems_spent=enh_spent,
        enhance_gems_total=enh_total,
        skill_gems_spent=skill_spent,
        skill_gems_total=skill_total,
        target_fish_name=tf.name,
        target_fish_per_hour=tf.fish_per_hour,
        target_fish_per_sushi=tf.fish_per_sushi,
        target_hours=tf_hrs,
        target_time_str=format_fishing_duration(tf_hrs),
        target_sushi_needed=tf_sushi,
    )
