"""Ultimate Gem Calculator 2.2 engine: Income Summary, Bomb Rotation, Gift Averages, Divine Chest & Rodys Relic DLC."""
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


def load_gem_calc_data() -> dict[str, Any]:
    with open(get_data_path("gem_calculator_data.json"), "r", encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# Numerically stable Binomial PMF / CDF / Survival (handles n = 1,000,000+)
# ---------------------------------------------------------------------------
def binom_pmf(k: int, n: int, p: float) -> float:
    if k < 0 or k > n:
        return 0.0
    if p <= 0.0:
        return 1.0 if k == 0 else 0.0
    if p >= 1.0:
        return 1.0 if k == n else 0.0
    log_p = (
        math.lgamma(n + 1)
        - math.lgamma(k + 1)
        - math.lgamma(n - k + 1)
        + k * math.log(p)
        + (n - k) * math.log1p(-p)
    )
    return 0.0 if log_p < -745.0 else math.exp(log_p)


def binom_at_least(k: int, n: int, p: float) -> float:
    """Return P(X >= k) for X ~ Binomial(n, p), matching Excel `1 - BINOM.DIST(k-1, n, p, TRUE)`."""
    if k <= 0:
        return 1.0
    if k > n or p <= 0.0:
        return 0.0
    if p >= 1.0:
        return 1.0
    # Sum the smaller tail accurately
    mean = n * p
    if k <= mean + 20:
        cdf = sum(binom_pmf(i, n, p) for i in range(0, k))
        return max(0.0, min(1.0, 1.0 - cdf))
    # Upper tail sum until negligible
    total = 0.0
    i = k
    while i <= n:
        term = binom_pmf(i, n, p)
        total += term
        if term < 1e-18 and i > mean:
            break
        i += 1
    return max(0.0, min(1.0, total))


# ---------------------------------------------------------------------------
# 1. Unified Gem Calculator Parameters (JSON-extracted + overridable)
# ---------------------------------------------------------------------------
@dataclass
class GemCalcParams:
    # Core & Founder
    founder_tier: str = "F2P"
    sim_founder_enabled: bool = False
    target_founder_tier: str = "Tier 1"
    obelisk_level: int = 1
    worlds_unlocked: int = 1
    black_hole_level: int = 0
    game_speed_multi: float = 1.0
    item_duration_multi: float = 1.0
    has_10x_bomb_buff_in_json: bool = False

    # Bombs
    bomb_recharge_speed: float = 1.0
    free_bomb_chance: float = 0.0         # 0..1
    bomb_capacity: float = 100.0
    bomb_cap_multiplier: float = 1.0
    cherry_3x_chance: float = 0.0         # 0..1
    gem_bomb_chance: float = 0.049        # Gems per gem bomb (e.g. 0.049)
    d20_refills: float = 58.0
    card_gem: float = 3.0                 # 0=none(1x), 1=normal(1.5x), 2=gilded(2x), 3=poly(3x)
    card_cherry: float = 3.0
    card_battery: float = 3.0
    card_d20: float = 3.0
    card_founders: float = 0.0
    founders_bomb_cap: float = 0.0
    has_veinmorpher: bool = True
    has_megabomb: bool = True
    has_transmuter: bool = True

    # Chests & Freebies
    chest_items_count: float = 1.0
    freebie_gems: float = 5.0
    freebie_jackpot_chance: float = 0.0   # 0..1
    freebie_refresh_chance: float = 0.0   # 0..1
    freebie_bank_cap: float = 2.0
    freebie_cooldown: float = 600.0
    soprano_level: int = 0                # 0..3
    stonks_chance: float = 0.0            # 0..1
    stonks_multi: float = 1.0
    super_stonks_chance: float = 0.0      # 0..1
    super_stonks_multi: float = 2.0
    ultra_stonks_chance: float = 0.0      # 0..1
    ultra_stonks_multi: float = 25.0
    relic_from_freebie_chance: float = 0.0
    extra_relic_chance: float = 0.0

    # Lootbugs & Playstyle
    lootbug_spawn_rate: float = 1.0       # w/o Bear buff
    lootbug_triple_chance: float = 0.0    # 0..1
    lootbug_golden_chance: float = 0.0    # 0..1
    lootbug_bank_cap: float = 10.0
    lootbug_cost_reduction: float = 0.0
    lootbug_loot_multi: float = 1.0
    buy_item_chests: bool = False
    buy_relic_chests: bool = True
    buy_2x_speed: bool = False
    buy_10x_bomb: bool = True
    buy_arch_seconds: bool = True
    buy_fish_ticks: bool = True
    arch_high_stage: int = 1
    golden_ore_chance: float = 0.0        # 0..1

    # Drones (Key gem-economy drones)
    fuel_duration_multi: float = 1.0
    fuel_save_chance: float = 0.0         # 0..1
    bear_equipped: bool = False
    bear_fueled: bool = False
    bear_suit_level: int = 0
    bear_fuel_grade: int = 0
    frogger_equipped: bool = False
    frogger_fueled: bool = False
    frogger_suit_level: int = 0
    frogger_fuel_grade: int = 0
    elixir_equipped: bool = False
    elixir_fueled: bool = False
    elixir_suit_level: int = 0
    elixir_fuel_grade: int = 0
    elixir_crit_chance: float = 0.0       # 0..1
    elixir_crit_multi: float = 3.0

    # Gift Averages / Stickers / Skins
    ascension_level: int = 1
    fishing_started: bool = True
    sticker_gems: int = 0
    sticker_relics: int = 0
    sticker_fuel: int = 0
    sticker_skill_bits: int = 0
    sticker_cherry: int = 0
    sticker_sushi: int = 0
    sticker_steak: int = 0
    sticker_candy: int = 0
    sticker_frogspawn: int = 0
    has_unowned_base_skin: bool = False
    has_unowned_gilded_skin: bool = True

    # Divine Chest & Rodys Relic DLC
    total_relic_chests: int = 110000
    current_divines: int = 13
    reroll_gems_budget: float = 305000.0
    purchase_large_resource_packs: bool = True
    magnet_chance: float = 0.0266

    is_json_loaded: bool = False


def _card_mult(level: float) -> float:
    lv = int(round(level))
    if lv <= 0:
        return 1.0
    if lv == 1:
        return 1.5
    if lv == 2:
        return 2.0
    return 3.0


def extract_base_params(state: AppState, data: dict[str, Any] | None = None) -> GemCalcParams:
    p = GemCalcParams()
    p.founder_tier = str(state.get_iap("founder_tier", "F2P"))
    if not state.has_json:
        return p
    p.is_json_loaded = True
    g = state.get_raw_stat
    ga = state.get_raw_array_item

    p.obelisk_level = int(round(_f(g("obelisk_level", 1), 1)))
    p.worlds_unlocked = max(1, min(4, int(round(_f(g("worlds_unlocked", 1), 1)))))
    p.black_hole_level = int(round(_f(g("black_hole_level", 0), 0)))
    raw_gs = max(_f(g("game_speed_multi", 1.0), 1.0), 0.1)
    p.game_speed_multi = raw_gs if raw_gs >= 2.0 else raw_gs * 2.0
    p.item_duration_multi = max(_f(g("item_duration_multi", 1.0), 1.0), 1.0)

    # Drones
    p.fuel_duration_multi = max(_f(g("coal_fuel_duration_multi", 1.0), 1.0), 0.1)
    p.fuel_save_chance = max(0.0, min(0.99, _f(g("coal_fuel_save_chance", 0.0)) / 100.0))
    p.bear_equipped = _b(g("is_drone_bear_equipped", False))
    p.bear_fueled = _b(g("is_drone_bear_equipped_and_fueled", False))
    p.bear_suit_level = int(round(_f(ga("drones_suit_level_array", 0, 0))))
    p.bear_fuel_grade = int(round(_f(g("bear_fuel_grade", 0))))

    p.frogger_equipped = _b(g("is_drone_frogger_equipped", False))
    p.frogger_fueled = _b(g("is_drone_frogger_equipped_and_fueled", False))
    p.frogger_suit_level = int(round(_f(ga("drones_suit_level_array", 3, 0))))
    p.frogger_fuel_grade = int(round(_f(g("frogger_fuel_grade", 0))))

    p.elixir_equipped = _b(g("is_drone_elixir_equipped", False))
    p.elixir_fueled = _b(g("is_drone_elixir_equipped_and_fueled", False))
    p.elixir_suit_level = int(round(_f(ga("drones_suit_level_array", 6, 0))))
    p.elixir_fuel_grade = int(round(_f(g("elixir_fuel_grade", 0))))
    p.elixir_crit_chance = max(0.0, min(1.0, _f(g("elixir_crit_chance", 0.0)) / 100.0))
    p.elixir_crit_multi = max(_f(g("elixir_crit_multi", 3.0), 3.0), 1.0)

    # Bombs
    raw_br = max(_f(g("bomb_recharge_speed", 1.0), 1.0), 1.0)
    if _b(g("is_drone_minotaur_equipped_and_fueled", False)):
        mg = _f(g("minotaur_fuel_grade", 0))
        raw_br = raw_br / (1.0 + (mg + 1.0) * 0.0025)
    p.bomb_recharge_speed = raw_br
    p.free_bomb_chance = max(0.0, min(0.95, _f(g("bomb_free_chance", 0.0)) / 100.0))
    p.bomb_capacity = max(_f(g("bomb_capacity", 100.0), 100.0), 1.0)
    p.bomb_cap_multiplier = max(_f(g("bomb_cap_multiplier", 1.0), 1.0), 1.0)
    p.cherry_3x_chance = max(0.0, min(1.0, _f(g("bomb_cherry3x_chance", 0.0)) / 100.0))

    # Freebies & Chests
    p.chest_items_count = max(round(_f(g("chest_items_bonus", 1.0), 1.0)), 1.0)
    p.freebie_gems = max(round(_f(g("freebie_gems_bonus", 5.0), 5.0)), 5.0)
    p.freebie_jackpot_chance = max(0.0, min(1.0, _f(g("freebie_5x_chance", 0.0)) / 100.0))
    p.freebie_refresh_chance = max(0.0, min(0.95, _f(g("freebie_refresh_chance", 0.0)) / 100.0))
    p.freebie_bank_cap = max(round(_f(g("freebie_bank_cap", 2.0), 2.0)), 2.0)
    p.freebie_cooldown = max(round(_f(g("freebie_cooldown_seconds", 600.0), 600.0)), 1.0)
    p.soprano_level = int(round(_f(g("statue_8_set2", 0), 0)))
    p.stonks_chance = max(0.0, min(1.0, _f(g("stonks_chance", 0.0)) / 100.0))
    p.stonks_multi = max(_f(g("stonks_multi", 1.0), 1.0), 1.0)
    p.super_stonks_chance = max(0.0, min(1.0, _f(g("super_stonks_chance", 0.0)) / 100.0))
    p.super_stonks_multi = max(_f(g("super_stonks_multi", 2.0), 2.0), 2.0)
    p.ultra_stonks_chance = max(0.0, min(1.0, _f(g("ultra_stonks_chance", 0.0)) / 100.0))
    p.ultra_stonks_multi = max(_f(g("ultra_stonks_multi", 25.0), 25.0), 25.0)
    p.golden_ore_chance = max(0.0, min(1.0, _f(g("golden_ore_chance", 0.0)) / 100.0))

    # Lootbugs (strip Bear drone buff from raw spawn rate, matching YourMiner!F4)
    raw_lb = max(_f(g("lootbug_spawn_rate", 1.0), 1.0), 1.0)
    if p.bear_fueled:
        raw_lb = raw_lb / (p.bear_fuel_grade * 0.03 + 1.3)
    p.lootbug_spawn_rate = max(raw_lb, 1.0)
    p.lootbug_triple_chance = max(0.0, min(1.0, _f(g("lootbug_triple_chance", 0.0)) / 100.0))
    p.lootbug_golden_chance = max(0.0, min(1.0, _f(g("lootbug_golden_chance", 0.0)) / 100.0))
    p.lootbug_bank_cap = max(_f(g("lootbug_bank_cap", 10.0), 10.0), 1.0)
    p.lootbug_cost_reduction = max(0.0, round(_f(g("lootbug_gem_cost_reduction", 0.0))))
    p.lootbug_loot_multi = max(_f(g("lootbug_loot_multi", 1.0), 1.0), 1.0)

    # Stickers (try stickers_array if available)
    stickers = g("stickers_array")
    if isinstance(stickers, list) and len(stickers) >= 9:
        p.sticker_gems = int(_f(stickers[0]))
        p.sticker_relics = int(_f(stickers[1]))
        p.sticker_fuel = int(_f(stickers[2]))
        p.sticker_skill_bits = int(_f(stickers[3]))
        p.sticker_cherry = int(_f(stickers[4]))
        p.sticker_sushi = int(_f(stickers[5]))
        p.sticker_steak = int(_f(stickers[6]))
        p.sticker_candy = int(_f(stickers[7]))
        p.sticker_frogspawn = int(_f(stickers[8]))

    p.fishing_started = p.obelisk_level >= 37
    return p


def apply_overrides(base: GemCalcParams, state: AppState) -> GemCalcParams:
    eff = GemCalcParams(**base.__dict__)
    for fn in base.__dataclass_fields__:
        bval = getattr(base, fn)
        val, _is_ov = state.get_effective(f"gem.{fn}", bval)
        if isinstance(bval, bool):
            setattr(eff, fn, bool(val))
        elif isinstance(bval, int):
            setattr(eff, fn, int(round(float(val))))
        elif isinstance(bval, float):
            setattr(eff, fn, float(val))
        else:
            setattr(eff, fn, val)
    return eff


def _tier_info(name: str, data: dict[str, Any]) -> dict[str, Any]:
    for t in data["founder_tiers"]:
        if t["name"] == name:
            return t
    return data["founder_tiers"][0]


# ---------------------------------------------------------------------------
# 2. Bomb Rotation & Hourly Income Engine (YourMiner + MyCalc + YourBomber)
# ---------------------------------------------------------------------------
@dataclass
class BombRotationResult:
    sequence: list[str]
    gems_per_hour: float
    battery_cap_per_hour: float
    founders_2x_gs_per_hour: float
    magnet_bombs_per_hour: float
    cherry_bombs_per_hour: float
    gem_bombs_per_hour: float
    battery_bombs_per_hour: float
    d20_bombs_per_hour: float
    main_fill_minutes: float
    founders_fill_minutes: float
    rescale_factor: float


@dataclass
class GemSummaryResult:
    # Top-level hourly outputs
    total_gems_per_hour: float
    total_gems_per_day: float
    total_relics_per_hour: float
    total_relics_per_day: float
    battery_cap_per_hour: float
    battery_cap_per_day: float
    item_chests_per_hour: float
    gifts_per_hour: float

    # Gem breakdown by source
    gems_from_bombs: float
    gems_from_freebies: float
    gems_from_stonks: float
    gems_from_lootbugs_net: float
    gems_from_item_chests: float
    gems_from_lootfrogs: float
    gems_from_supply: float
    drone_fuel_gem_cost: float

    # Relic breakdown
    relics_from_lootbugs: float
    relics_from_freebies_stonks: float
    relics_from_supply: float

    # Check-in timers (minutes)
    timer_lootbugs_min: float
    timer_freebies_min: float
    timer_main_bombs_min: float
    timer_check_in_min: float

    # Buffs & Drone stats
    buff_10x_bomb_min_per_hr: float
    buff_2x_speed_net_min_per_hr: float
    effective_2x_speed_factor: float
    bomb_rotation: BombRotationResult
    source_shares: list[tuple[str, float, float]] = field(default_factory=list)


def _drone_fuel_stats(base_sec: float, grade_sec: float, grade: int, fuel_dur: float, gs: float, fuel_save: float) -> tuple[float, float]:
    """Return (req_fuel_per_hour, gem_cost_per_hour)."""
    bd = (base_sec + grade_sec * grade) * fuel_dur
    rd = bd / max(gs, 0.1)
    req_fuel = (3600.0 / rd) * (1.0 - fuel_save) if rd > 0 else 0.0
    return req_fuel, 5.0 * req_fuel


def simulate_bomb_rotation(
    sequence: list[str],
    p: GemCalcParams,
    effective_gs: float,
    effective_recharge: float,
    effective_founder_tier: str,
    buff_10x_bug_min: float,
    buff_10x_bear_min: float,
    buff_10x_elixir_min: float,
    extra_cherry_charges: float,
    frogger_free_fires_per_hr: float,
) -> BombRotationResult:
    """Exact port of MyCalc!BW1:EE14 (56-step bomb rotation engine)."""
    is_f2p = effective_founder_tier == "F2P"
    has_10x_perm = p.has_10x_bomb_buff_in_json

    bomb_count_total = 11 + (1 if p.has_transmuter else 0) + (0 if is_f2p else 1)
    bomb_pool_frogger = 9 + (1 if p.has_transmuter else 0) + (0 if is_f2p else 1) + (1 if p.has_veinmorpher else 0) + (1 if p.has_megabomb else 0)

    free_eff = 1.0 / max(1.0 - p.free_bomb_chance, 0.05)
    triple_eff = (1.0 - p.cherry_3x_chance) + 3.0 * p.cherry_3x_chance
    bat_refill = 2.0 / max(bomb_count_total - 1.7, 1.0)
    d20_refill = p.d20_refills / max(bomb_count_total - 1.7, 1.0) * 0.05
    founders_2x_gs_per_bomb = 0.0 if is_f2p else ((1.0 / 3.0) / max(effective_gs, 0.1) * 0.1 * 0.3)

    def bomb_income(base_cd: float, card_lvl: float, refill_term: float) -> float:
        cd = base_cd / max(effective_gs * effective_recharge, 1e-6)
        cm = _card_mult(card_lvl)
        if has_10x_perm:
            passive = 60.0 * 60.0 / cd * 10.0 * cm
        else:
            b1 = 9.0 * buff_10x_bug_min * 60.0 / cd * cm
            b2 = 9.0 * buff_10x_bear_min * 60.0 / cd * cm
            b3 = 9.0 * buff_10x_elixir_min * 60.0 / cd * cm
            base = 60.0 * 60.0 / cd * cm
            passive = b1 + b2 + b3 + base
        frogger = (frogger_free_fires_per_hr / max(bomb_pool_frogger, 1)) * refill_term
        return passive + frogger

    cherry_in = bomb_income(330.0, p.card_cherry, bat_refill + d20_refill)
    gem_in = bomb_income(315.0, p.card_gem, bat_refill + d20_refill)
    bat_in = bomb_income(345.0, p.card_battery, d20_refill)
    d20_in = bomb_income(400.0, p.card_d20, bat_refill)
    founders_in = 0.0 if is_f2p else bomb_income(540.0, p.card_founders, bat_refill + d20_refill)
    magnet_in = bomb_income(120.0, 0.0, bat_refill + d20_refill)

    cherry_ch_in = extra_cherry_charges + (frogger_free_fires_per_hr / max(bomb_pool_frogger, 1)) * triple_eff
    gems_init = (frogger_free_fires_per_hr / max(bomb_pool_frogger, 1)) * p.gem_bomb_chance
    bat_cap_init = (frogger_free_fires_per_hr / max(bomb_pool_frogger, 1)) * 0.001
    f_gs_init = (frogger_free_fires_per_hr / max(bomb_pool_frogger, 1)) * founders_2x_gs_per_bomb

    # Capacity rescaling factor (BW3)
    cap_main = max(p.bomb_capacity, 1.0)
    cap_f = max(p.founders_bomb_cap, 1.0) if not is_f2p else 1e18
    max_initial_main = max(cherry_ch_in, cherry_in, gem_in, bat_in, d20_in)
    ratio_f = (founders_in / cap_f) if (not is_f2p and p.founders_bomb_cap > 0) else 1.0
    rescale = 1.0 / max(1.0, ratio_f, max_initial_main / cap_main)

    # Initial state at step 0 (BX4..BX13)
    s_cch = cherry_ch_in * rescale
    s_cherry = cherry_in * rescale
    s_gem = gem_in * rescale
    s_bat = bat_in * rescale
    s_d20 = d20_in * rescale
    s_fnd = 0.0 if is_f2p else min(founders_in * rescale, p.founders_bomb_cap if p.founders_bomb_cap > 0 else 1e18)
    s_mag = magnet_in * rescale
    s_gems = gems_init * rescale
    s_batcap = bat_cap_init * rescale
    s_fgs = f_gs_init * rescale

    max_main_seen = max(s_cherry, s_gem, s_bat, s_d20)
    max_fnd_seen = s_fnd

    # Step through user's bomb rotation sequence!
    for step in sequence:
        if step == "cherry":
            s_cch = s_cch + s_cherry * free_eff * triple_eff
            s_cherry = 0.0
        elif step == "gem":
            s_gems = s_gems + (s_gem * free_eff + s_cch) * p.gem_bomb_chance
            s_cch = 0.0
            s_gem = 0.0
        elif step == "battery":
            add_r = (s_bat * free_eff + s_cch) * bat_refill
            s_batcap = s_batcap + (s_bat * free_eff + s_cch) * 0.001
            s_cherry += add_r
            s_gem += add_r
            s_d20 += add_r
            if not is_f2p:
                s_fnd = min(s_fnd + add_r, p.founders_bomb_cap if p.founders_bomb_cap > 0 else 1e18)
            s_mag += add_r
            s_cch = 0.0
            s_bat = 0.0
        elif step == "d20":
            add_r = (s_d20 * free_eff + s_cch) * d20_refill
            s_cherry += add_r
            s_gem += add_r
            s_bat += add_r
            if not is_f2p:
                s_fnd = min(s_fnd + add_r, p.founders_bomb_cap if p.founders_bomb_cap > 0 else 1e18)
            s_mag += add_r
            s_cch = 0.0
            s_d20 = 0.0
        elif step == "founders":
            if not is_f2p:
                s_fgs = s_fgs + (s_fnd * free_eff + s_cch) * founders_2x_gs_per_bomb
                s_fnd = 0.0
            s_cch = 0.0

        max_main_seen = max(max_main_seen, s_cherry, s_gem, s_bat, s_d20)
        max_fnd_seen = max(max_fnd_seen, s_fnd)

    inv = 1.0 / rescale
    cycle_min = 60.0 * rescale
    main_fill_min = (cycle_min * cap_main / max_main_seen) if max_main_seen > 0 else 0.0
    fnd_fill_min = (cycle_min * cap_f / max_fnd_seen) if (not is_f2p and max_fnd_seen > 0 and p.founders_bomb_cap > 0) else 0.0

    return BombRotationResult(
        sequence=list(sequence),
        gems_per_hour=s_gems * inv,
        battery_cap_per_hour=s_batcap * inv,
        founders_2x_gs_per_hour=s_fgs * inv,
        magnet_bombs_per_hour=s_mag * inv,
        cherry_bombs_per_hour=cherry_in,
        gem_bombs_per_hour=gem_in,
        battery_bombs_per_hour=bat_in,
        d20_bombs_per_hour=d20_in,
        main_fill_minutes=main_fill_min,
        founders_fill_minutes=fnd_fill_min,
        rescale_factor=rescale,
    )


def calculate_gem_summary(
    p: GemCalcParams,
    rotation_seq: list[str],
    data: dict[str, Any] | None = None,
) -> GemSummaryResult:
    """Comprehensive hourly gem / relic / bomb cap / buff calculation (MyCalc + YourMiner)."""
    data = data or load_gem_calc_data()

    base_tier = _tier_info(p.founder_tier, data)
    eff_tier_name = p.target_founder_tier if p.sim_founder_enabled else p.founder_tier
    eff_tier = _tier_info(eff_tier_name, data)

    # Founder simulation deltas (YourMiner!F6, F10, C15, C36, C39, C40, C42)
    eff_gs = p.game_speed_multi
    eff_gold_bug_ch = p.lootbug_golden_chance
    eff_freebie_gems = p.freebie_gems
    eff_freebie_cap = p.freebie_bank_cap
    eff_freebie_cd = p.freebie_cooldown
    eff_stonks_ch = p.stonks_chance
    eff_recharge = p.bomb_recharge_speed / (10.0 if p.has_10x_bomb_buff_in_json else 1.0)

    if p.sim_founder_enabled:
        eff_gs = eff_gs * (eff_tier["speed_mult"] / max(base_tier["speed_mult"], 1e-6))
        eff_gold_bug_ch = max(0.0, min(1.0, eff_gold_bug_ch + (eff_tier["gold_bug_bonus"] - base_tier["gold_bug_bonus"]) / 100.0))
        eff_freebie_gems += (eff_tier["freebie_gems_bonus"] - base_tier["freebie_gems_bonus"])
        eff_freebie_cap += (eff_tier["freebie_cap_bonus"] - base_tier["freebie_cap_bonus"])
        eff_stonks_ch = max(0.0, min(1.0, eff_stonks_ch + (eff_tier["stonks_bonus"] - base_tier["stonks_bonus"])))
        if p.founder_tier == "F2P" and eff_tier_name != "F2P":
            eff_recharge *= 1.1
            eff_freebie_cd = max(eff_freebie_cd - 60.0, 1.0)

    # --- Freebies (MyCalc!AE1:AI18) ---
    freebie_packs_hr = 3600.0 / (eff_freebie_cd / eff_gs)
    freebie_no_crit_eff = 1.0 / max(1.0 - p.freebie_refresh_chance, 0.05)
    freebie_eff = freebie_no_crit_eff + 4.0 * p.freebie_jackpot_chance

    gems_freebie = freebie_packs_hr * eff_freebie_gems * freebie_eff
    item_chests_freebie = freebie_packs_hr * 1.0 * freebie_eff
    relics_freebie = freebie_packs_hr * (p.relic_from_freebie_chance + p.extra_relic_chance) * freebie_eff

    # Stonks / Super Stonks / Ultra Stonks (MyCalc!AE8:AI18)
    p_stonks = eff_stonks_ch * (1.0 - p.super_stonks_chance)
    p_sstonks = eff_stonks_ch * p.super_stonks_chance * (1.0 - p.ultra_stonks_chance)
    p_ustonks = eff_stonks_ch * p.super_stonks_chance * p.ultra_stonks_chance

    gems_stonks = freebie_packs_hr * freebie_no_crit_eff * (
        p_stonks * 200.0 * p.stonks_multi
        + p_sstonks * 200.0 * p.stonks_multi * p.super_stonks_multi
        + p_ustonks * 200.0 * p.stonks_multi * p.super_stonks_multi * p.ultra_stonks_multi
    )
    item_chests_stonks = freebie_packs_hr * freebie_no_crit_eff * (
        p_stonks * 20.0 * p.stonks_multi
        + p_sstonks * 20.0 * p.stonks_multi * p.super_stonks_multi
        + p_ustonks * 20.0 * p.stonks_multi * p.super_stonks_multi * p.ultra_stonks_multi
    )
    relics_stonks = freebie_packs_hr * freebie_no_crit_eff * (
        p_stonks * 10.0 * p.stonks_multi
        + p_sstonks * 10.0 * p.stonks_multi * p.super_stonks_multi
        + p_ustonks * 10.0 * p.stonks_multi * p.super_stonks_multi * p.ultra_stonks_multi
    )

    # Soprano Gifts (MyCalc!AG11:AI12)
    soprano_1 = {0: 0.0, 1: 0.005, 2: 0.0075, 3: 0.01}.get(p.soprano_level, 0.0)
    soprano_100 = {0: 0.0, 1: 1 / 50000, 2: 1 / 35000, 3: 1 / 25000}.get(p.soprano_level, 0.0)
    gifts_hr = freebie_packs_hr * freebie_no_crit_eff * (soprano_1 * 1.0 + soprano_100 * 100.0)

    # --- Supply Drops (Founders Tier 1..13, MyCalc!U1:Z30) ---
    gems_supply = 0.0
    relics_supply = 0.0
    chests_supply = 0.0
    if eff_tier["supply_interval"] > 0:
        drops_hr = 60.0 / eff_tier["supply_interval"]
        s_mult = ((1.0 - eff_tier["supply_2x"]) + 2.0 * eff_tier["supply_2x"]) * ((1.0 - eff_tier["supply_3x"]) + 3.0 * eff_tier["supply_3x"])
        s_eff = s_mult * ((1.0 - eff_tier["supply_crit"]) + 5.0 * eff_tier["supply_crit"])
        w_scale = {1: 1, 2: 2, 3: 4, 4: 25}.get(p.worlds_unlocked, 1)
        gems_supply = drops_hr * (10.0 * s_eff + 0.01 * w_scale * (p.obelisk_level * 10 + 50) * (3 if p.obelisk_level >= 70 else 1) * s_mult)
        chests_supply = drops_hr * 2.0 * s_eff
        relics_supply = drops_hr * (1.0 * s_eff + 0.002 * w_scale * (p.obelisk_level * 3 + 10) * s_mult)

    # --- Lootbugs (Free + Bear Drone + Golden + Paid, MyCalc!C1:R56) ---
    lb_triple_eff = (1.0 - p.lootbug_triple_chance) + 3.0 * p.lootbug_triple_chance
    base_bug_spawns = 3.0 * eff_gs * p.lootbug_spawn_rate
    bear_bonus_mult = (0.3 + 0.03 * p.bear_fuel_grade) if (p.bear_equipped and p.bear_fueled) else 0.0
    bear_bug_spawns = base_bug_spawns * bear_bonus_mult

    # Free lootbug weights (E3:E11)
    has_vein = p.obelisk_level >= 19
    has_star = p.obelisk_level >= 23
    w_free = {
        "gems": 30.0,
        "item_chests": 35.0,
        "relics": 5.0,
        "cherry_charges": 20.0,
        "2x_speed": 15.0,
        "2x_ore": 15.0,
        "3x_vein": 20.0 if has_vein else 0.0,
        "2x_star": 26.0 if has_star else 16.0,
        "auto_catch": 0.0,
    }
    sum_w_free = sum(w_free.values())

    # Paid / Golden lootbug weights (E15:E25)
    has_arch = p.obelisk_level >= 30
    has_fish = p.obelisk_level >= 37
    w_paid = {
        "item_chests": 14.0 if has_arch else 18.0,
        "relics": 10.0,
        "2x_speed": 24.0,
        "10x_bomb": 3.0,
        "2x_ore": 24.0,
        "3x_vein": 20.0,
        "2x_star": 26.0 if has_star else 0.0,
        "auto_catch": 0.0,
        "arch": 8.0 if has_arch else 0.0,
        "cherry_paid": 0.0 if has_fish else 20.0,
        "fish": 11.0 if has_fish else 0.0,
    }
    sum_w_paid = sum(w_paid.values())

    def eval_lootbug_stream(spawns_hr: float) -> dict[str, float]:
        free_bugs = spawns_hr * lb_triple_eff
        gold_bugs = spawns_hr * eff_gold_bug_ch * lb_triple_eff
        paid_bugs = spawns_hr * (1.0 - eff_gold_bug_ch) * lb_triple_eff
        lm = p.lootbug_loot_multi

        gems_in = free_bugs * (w_free["gems"] / sum_w_free) * (2.0 * lm)
        chests_in = (
            free_bugs * (w_free["item_chests"] / sum_w_free) * (1.0 * lm)
            + gold_bugs * (w_paid["item_chests"] / sum_w_paid) * (3.0 * lm)
            + (paid_bugs * (w_paid["item_chests"] / sum_w_paid) * (3.0 * lm) if p.buy_item_chests else 0.0)
        )
        relics_in = (
            free_bugs * (w_free["relics"] / sum_w_free) * (1.0 * lm)
            + gold_bugs * (w_paid["relics"] / sum_w_paid) * (1.0 * lm)
            + (paid_bugs * (w_paid["relics"] / sum_w_paid) * (1.0 * lm) if p.buy_relic_chests else 0.0)
        )
        cherry_ch = free_bugs * (w_free["cherry_charges"] / sum_w_free) * (10.0 * lm)
        speed_min = (
            free_bugs * (w_free["2x_speed"] / sum_w_free) * (4.0 * lm)
            + gold_bugs * (w_paid["2x_speed"] / sum_w_paid) * (20.0 * lm)
            + (paid_bugs * (w_paid["2x_speed"] / sum_w_paid) * (20.0 * lm) if p.buy_2x_speed else 0.0)
        ) / eff_gs
        bomb10x_min = (
            gold_bugs * (w_paid["10x_bomb"] / sum_w_paid) * (2.0 * lm)
            + (paid_bugs * (w_paid["10x_bomb"] / sum_w_paid) * (2.0 * lm) if p.buy_10x_bomb else 0.0)
        ) / eff_gs

        c15 = max(0.0, 15.0 - p.lootbug_cost_reduction)
        c25 = max(0.0, 25.0 - p.lootbug_cost_reduction)
        c35 = max(0.0, 35.0 - p.lootbug_cost_reduction)
        gem_cost = 0.0
        if p.buy_item_chests:
            gem_cost += paid_bugs * (w_paid["item_chests"] / sum_w_paid) * c15
        if p.buy_relic_chests:
            gem_cost += paid_bugs * (w_paid["relics"] / sum_w_paid) * c15
        if p.buy_2x_speed:
            gem_cost += paid_bugs * (w_paid["2x_speed"] / sum_w_paid) * c15
        if p.buy_10x_bomb:
            gem_cost += paid_bugs * (w_paid["10x_bomb"] / sum_w_paid) * c15
        if p.buy_arch_seconds and has_arch:
            gem_cost += paid_bugs * (w_paid["arch"] / sum_w_paid) * c25
        if p.buy_fish_ticks and has_fish:
            gem_cost += paid_bugs * (w_paid["fish"] / sum_w_paid) * c35

        return {
            "gems_net": gems_in - gem_cost,
            "chests": chests_in,
            "relics": relics_in,
            "cherry_ch": cherry_ch,
            "speed_min": speed_min,
            "bomb10x_min": bomb10x_min,
        }

    lb_base = eval_lootbug_stream(base_bug_spawns)
    lb_bear = eval_lootbug_stream(bear_bug_spawns)

    # --- Elixir Drone (MyCalc!AT1:AX26 & AO36:AP38) ---
    eli_10x_min = 0.0
    eli_2x_min = 0.0
    if p.elixir_equipped:
        eli_int = (360.0 - 15.0 * p.elixir_suit_level) / eff_gs
        eli_crit_eff = (1.0 - p.elixir_crit_chance) + p.elixir_crit_multi * p.elixir_crit_chance
        eli_buffs_hr = (3600.0 / max(eli_int, 1.0)) * eli_crit_eff
        # 10% chance each buff type (10 slots)
        eli_2x_base = (eli_buffs_hr * 0.1) * 4.0 / eff_gs
        eli_10x_base = (eli_buffs_hr * 0.1) * 1.0 / eff_gs
        if p.elixir_fueled:
            extra_m = 0.6 + 0.06 * p.elixir_fuel_grade
            eli_2x_min = eli_2x_base * (1.0 + extra_m)
            eli_10x_min = eli_10x_base * (1.0 + extra_m)
        else:
            eli_2x_min = eli_2x_base
            eli_10x_min = eli_10x_base

    # --- Frogger Drone Passive Fires (MyCalc!AF48:AI50) ---
    frogger_fires_hr = 0.0
    if p.frogger_equipped and p.frogger_fueled:
        fg_int = (30.0 - 1.5 * p.frogger_suit_level) / eff_gs
        fg_max = 5.0 + p.frogger_fuel_grade
        fg_min = min(10.0, fg_max)
        frogger_fires_hr = (3600.0 / max(fg_int, 0.5)) * ((fg_min + fg_max) / 2.0)

    # --- Drone Fuel Gem Costs (MyCalc!AH34:AI44) ---
    fuel_gem_cost = 0.0
    if p.bear_equipped and p.bear_fueled:
        _, c = _drone_fuel_stats(240.0, 12.0, p.bear_fuel_grade, p.fuel_duration_multi, eff_gs, p.fuel_save_chance)
        fuel_gem_cost += c
    if p.frogger_equipped and p.frogger_fueled:
        _, c = _drone_fuel_stats(180.0, 9.0, p.frogger_fuel_grade, p.fuel_duration_multi, eff_gs, p.fuel_save_chance)
        fuel_gem_cost += c
    if p.elixir_equipped and p.elixir_fueled:
        _, c = _drone_fuel_stats(210.0, 10.5, p.elixir_fuel_grade, p.fuel_duration_multi, eff_gs, p.fuel_save_chance)
        fuel_gem_cost += c

    # --- Bomb Rotation Simulation ---
    bomb_res = simulate_bomb_rotation(
        sequence=rotation_seq,
        p=p,
        effective_gs=eff_gs,
        effective_recharge=eff_recharge,
        effective_founder_tier=eff_tier_name,
        buff_10x_bug_min=lb_base["bomb10x_min"],
        buff_10x_bear_min=lb_bear["bomb10x_min"],
        buff_10x_elixir_min=eli_10x_min,
        extra_cherry_charges=lb_base["cherry_ch"] + lb_bear["cherry_ch"],
        frogger_free_fires_per_hr=frogger_fires_hr,
    )

    # --- Buff Sustenance & Totals ---
    buff_2x_total_min = lb_base["speed_min"] + lb_bear["speed_min"] + eli_2x_min + bomb_res.founders_2x_gs_per_hour
    buff_2x_net_min = buff_2x_total_min - 60.0
    buff_10x_total_min = lb_base["bomb10x_min"] + lb_bear["bomb10x_min"] + eli_10x_min

    # Effective 2x speed factor (MyCalc!B59)
    gs_factor = 1.0 if buff_2x_total_min >= 60.0 else min(1.0, ((1.0 - buff_2x_total_min / 60.0) + 2.0 * (buff_2x_total_min / 60.0)) / 2.0)

    gems_lootbugs_net = lb_base["gems_net"] + lb_bear["gems_net"]
    total_chests_hr_raw = lb_base["chests"] + lb_bear["chests"] + item_chests_freebie + item_chests_stonks + chests_supply

    # Item Chest Charge Magnet -> Extra Bombs -> Gems & Battery Cap (MyCalc!BR96:BR98 / Rodys Relic DLC)
    free_eff = 1.0 / max(1.0 - p.free_bomb_chance, 0.05)
    g_per_b = free_eff * p.gem_bomb_chance
    ch_per_b = (1.0 + 2.0 * p.cherry_3x_chance) * free_eff
    bat_ref = (2.0 / 12.0) * free_eff
    d20_ref = p.d20_refills * free_eff / (20.0 * 12.0)
    denom_m = max(1.0 - bat_ref * d20_ref, 1e-9)
    bat_g_b = (bat_ref * g_per_b + bat_ref * d20_ref * g_per_b + bat_ref * ch_per_b * p.gem_bomb_chance + bat_ref * d20_ref * ch_per_b * p.gem_bomb_chance) / denom_m
    d20_g_b = (d20_ref * g_per_b + bat_ref * d20_ref * g_per_b + d20_ref * ch_per_b * p.gem_bomb_chance + bat_ref * d20_ref * ch_per_b * p.gem_bomb_chance) / denom_m
    magnets_hr = total_chests_hr_raw * 0.026 * p.chest_items_count
    gems_item_chests = magnets_hr * 20.0 * (g_per_b + ch_per_b * p.gem_bomb_chance + bat_g_b + d20_g_b)
    batcap_item_chests = magnets_hr * 20.0 * free_eff * 0.001 * (1.0 + d20_ref / denom_m)

    # Passive Lootfrog hourly contribution when Black Hole >= 1 (1 spawn per 30 min base * game speed)
    gems_lootfrogs = 0.0
    relics_lootfrogs = 0.0
    if p.black_hole_level >= 1:
        # Approximate hourly lootfrog spawns (matches MyCalc!Q60 & Q79 scale)
        frog_spawns_hr = (2.0 if p.black_hole_level >= 1 else 0.0)
        gems_lootfrogs = frog_spawns_hr * 60.0
        relics_lootfrogs = frog_spawns_hr * 6.0

    total_gems_hr = (
        bomb_res.gems_per_hour
        + gems_freebie
        + gems_stonks
        + gems_supply
        + gems_lootbugs_net
        + gems_item_chests
        + gems_lootfrogs
        - fuel_gem_cost
    ) * gs_factor

    relics_lootbugs = lb_base["relics"] + lb_bear["relics"]
    relics_freebie_stonks = relics_freebie + relics_stonks
    total_relics_hr = (relics_lootbugs + relics_freebie_stonks + relics_supply + relics_lootfrogs) * gs_factor
    total_chests_hr = total_chests_hr_raw * gs_factor
    bat_cap_hr = (bomb_res.battery_cap_per_hour + batcap_item_chests) * gs_factor

    # Check-in timers (minutes)
    total_bug_spawns = base_bug_spawns + bear_bug_spawns
    timer_bugs = (60.0 * p.lootbug_bank_cap / total_bug_spawns / gs_factor) if total_bug_spawns > 0 else 0.0
    timer_freebies = (60.0 * eff_freebie_cap / freebie_packs_hr / gs_factor) if freebie_packs_hr > 0 else 0.0
    timer_bombs = bomb_res.main_fill_minutes / gs_factor
    active_timers = [t for t in (timer_bugs, timer_freebies, timer_bombs) if t > 0]
    timer_check_in = min(active_timers) if active_timers else 0.0

    # Source breakdown for UI bar/table
    raw_sources = [
        ("炸弹循环 (Bombs)", bomb_res.gems_per_hour * gs_factor),
        ("免费礼包 (Freebies)", gems_freebie * gs_factor),
        ("道具箱磁铁炸弹 (Item Chests)", gems_item_chests * gs_factor),
        ("暴涨暴击 (Stonks)", gems_stonks * gs_factor),
        ("战利品蛙 (Lootfrogs)", gems_lootfrogs * gs_factor),
        ("创始人补给 (Supply Drops)", gems_supply * gs_factor),
        ("战利品虫净收益 (Lootbugs Net)", gems_lootbugs_net * gs_factor),
        ("无人机燃料支出 (Drone Fuel)", -fuel_gem_cost * gs_factor),
    ]
    denom = sum(max(v, 0.0) for _, v in raw_sources)
    shares = [(name, val, (val / denom if denom > 0 else 0.0)) for name, val in raw_sources if abs(val) > 1e-6]

    return GemSummaryResult(
        total_gems_per_hour=total_gems_hr,
        total_gems_per_day=total_gems_hr * 24.0,
        total_relics_per_hour=total_relics_hr,
        total_relics_per_day=total_relics_hr * 24.0,
        battery_cap_per_hour=bat_cap_hr,
        battery_cap_per_day=bat_cap_hr * 24.0,
        item_chests_per_hour=total_chests_hr,
        gifts_per_hour=gifts_hr * gs_factor,
        gems_from_bombs=bomb_res.gems_per_hour * gs_factor,
        gems_from_freebies=gems_freebie * gs_factor,
        gems_from_stonks=gems_stonks * gs_factor,
        gems_from_lootbugs_net=gems_lootbugs_net * gs_factor,
        gems_from_item_chests=gems_item_chests * gs_factor,
        gems_from_lootfrogs=gems_lootfrogs * gs_factor,
        gems_from_supply=gems_supply * gs_factor,
        drone_fuel_gem_cost=fuel_gem_cost * gs_factor,
        relics_from_lootbugs=relics_lootbugs * gs_factor,
        relics_from_freebies_stonks=relics_freebie_stonks * gs_factor,
        relics_from_supply=relics_supply * gs_factor,
        timer_lootbugs_min=timer_bugs,
        timer_freebies_min=timer_freebies,
        timer_main_bombs_min=timer_bombs,
        timer_check_in_min=timer_check_in,
        buff_10x_bomb_min_per_hr=buff_10x_total_min,
        buff_2x_speed_net_min_per_hr=buff_2x_net_min,
        effective_2x_speed_factor=gs_factor,
        bomb_rotation=bomb_res,
        source_shares=shares,
    )


# ---------------------------------------------------------------------------
# 3. Gift Averages Engine (Gift Averages sheet)
# ---------------------------------------------------------------------------
@dataclass
class GiftRewardRow:
    reward_en: str
    reward_zh: str
    unit: str
    avg_per_gift: float
    expected_gifts_per_one: float


@dataclass
class GiftAveragesResult:
    drop_multiplier: float
    total_override_chance: float
    base_slot_chance: float
    rows: list[GiftRewardRow]


def _sticker_mult(owned: int) -> float:
    return 1.0 + min(0.005 * max(0, owned), 0.75) * 10.0


def calculate_gift_averages(p: GemCalcParams, data: dict[str, Any] | None = None) -> GiftAveragesResult:
    """Exact port of `Gift Averages` sheet (Base Roll + Priority Overrides + Stickers + 3x/50x Multipliers)."""
    data = data or load_gem_calc_data()
    ob = p.obelisk_level
    world = p.worlds_unlocked
    bh = p.black_hole_level

    # Global drop multiplier (O47 = 1.12156)
    drop_mult = 1.0
    for dm in data["gift_drop_multipliers"]:
        drop_mult *= (1.0 - dm["odds"]) + dm["mult"] * dm["odds"]

    # Scaling factors (Gift Averages!B11:B17)
    s_relic = (1.0 + ob * 0.08) * (3.0 if ob >= 64 else 1.0)
    s_gem = (1.0 + ob * 0.08) * (5.0 if ob >= 64 else 1.0)
    s_tier2 = 3.0 if ob >= 64 else 1.0
    s_biggem = 2.0 if ob >= 70 else 1.0
    s_shard = (1.0 + ob * 0.08) * (2.0 if ob >= 60 else 1.0) * (2.0 if ob >= 64 else 1.0) * (3.0 if ob >= 70 else 1.0)
    s_cherry = max(0.0, (ob - 36.0) / 6.0)
    s_asc = p.ascension_level + 1.0

    # Sticker multipliers
    st = {
        "Gems": _sticker_mult(p.sticker_gems),
        "Relics": _sticker_mult(p.sticker_relics),
        "Fuel": _sticker_mult(p.sticker_fuel),
        "Skill Bit": _sticker_mult(p.sticker_skill_bits),
        "Cherry Charges": _sticker_mult(p.sticker_cherry),
        "Sushi": _sticker_mult(p.sticker_sushi),
        "Gold Flake Steak": _sticker_mult(p.sticker_steak),
        "Cosmic Candy": _sticker_mult(p.sticker_candy),
        "Frogspawn": _sticker_mult(p.sticker_frogspawn),
    }

    # Priority Overrides (Rows 20..42)
    fuel_base = 41.0 + round((ob - 18) * 2.0)
    overrides = [
        ("Star Spawn Rate Buff", "星辰生成增益", "分钟", (1 / 35) if (30 <= ob <= 59) else 0.0, 120.0, 180.0, 1.0, drop_mult),
        ("Gifts", "礼物", "个", 1 / 40, 3.0, 3.0, 1.0, drop_mult),
        ("Gems", "宝石", "个", 1 / 45, 80.0, 130.0, s_gem, st["Gems"] * drop_mult),
        ("Tier 2 Items", "T2 消耗品", "个", (1 / 37) if ob >= 37 else 0.0, 6.0, 12.0, s_tier2, drop_mult),
        ("Fuel", "无人机燃料", "个", 1 / 30, max(fuel_base, fuel_base - 10.0), max(fuel_base, fuel_base + 10.0), 1.0, st["Fuel"] * drop_mult),
        ("Idol Tokens", "神像代币", "个", (1 / 33) if ob >= 30 else 0.0, s_asc, 3.0 * s_asc, 1.0, drop_mult),
        ("Sushi", "寿司", "个", (1 / 45) if ob >= 37 else 0.0, 15.0, 24.0, 1.0, st["Sushi"] * drop_mult),
        ("Mythic Chest", "神话宝箱", "个", 1 / 100, 1.0, 1.0, 1.0, drop_mult),
        ("Gems", "宝石", "个", (1 / 25) if ob >= 60 else 0.0, 15000.0, 25000.0, s_biggem, st["Gems"] * drop_mult),
        ("Relic Chest", "遗物宝箱", "个", (1 / 125) if ob >= 60 else 0.0, 1000.0, 2000.0, 1.0, drop_mult),
        ("Frogspawn", "蛙卵", "个", (1 / 25) if bh >= 1 else 0.0, 1.0, 2.0, 1.0, st["Frogspawn"] * drop_mult),
        ("Cosmic Candy", "宇宙糖果", "个", (1 / 30) if ob >= 60 else 0.0, 1.0, 2.0, 1.0, st["Cosmic Candy"] * drop_mult),
        ("Sticker", "贴纸", "张", (1 / 85) if ob >= 3 else 0.0, 1.0, 2.0, 1.0, drop_mult),
        ("Lobster", "龙虾", "只", 1 / 250, 1.0, 2.0, 1.0, drop_mult),
        ("Sushi", "寿司", "个", (1 / 175) if ob >= 37 else 0.0, 50.0, 60.0, 1.0, st["Sushi"] * drop_mult),
        ("Gems", "宝石", "个", (1 / 250) if ob >= 70 else 0.0, 200000.0, 300000.0, 1.0, st["Gems"] * drop_mult),
        ("Forbidden Sushi", "禁忌寿司", "个", (10 / 10000) if ob >= 60 else 0.0, 1.0, 1.0, 1.0, st["Sushi"] * drop_mult),
        ("Skin", "基础皮肤", "个", (10 / 2000) if p.has_unowned_base_skin else 0.0, 1.0, 1.0, 1.0, 1.0),
        ("Gems", "宝石", "个", 0.0 if p.has_unowned_base_skin else (10 / 2000), 80.0, 130.0, s_gem, st["Gems"] * drop_mult),
        ("Gilded Skin", "镀金皮肤", "个", (10 / 20000) if p.has_unowned_gilded_skin else 0.0, 1.0, 1.0, 1.0, 1.0),
        ("Gifts", "礼物", "个", 0.0 if p.has_unowned_gilded_skin else (10 / 20000), 25.0, 25.0, 1.0, drop_mult),
        ("Divine Chest", "神圣宝箱", "个", 1 / 2500, 1.0, 1.0, 1.0, drop_mult),
    ]

    # Priority formula (S20): x_i * prod_{all}(1-x) / prod_{j<=i}(1-x_j) = x_i * prod_{j>i}(1-x_j)
    odds_list = [o[3] for o in overrides]
    suffix_prod = [1.0] * len(odds_list)
    acc = 1.0
    for i in range(len(odds_list) - 1, -1, -1):
        suffix_prod[i] = acc
        acc *= (1.0 - odds_list[i])

    override_chances = [odds_list[i] * suffix_prod[i] for i in range(len(odds_list))]
    total_ov_ch = sum(override_chances)
    base_slots_count = 12  # Rows 6..17 in Gift Averages
    base_ch = max(0.0, 1.0 - total_ov_ch) / base_slots_count

    # Base Roll 12 slots (Rows 6..17)
    base_slots = [
        ("Relic Chest", "遗物宝箱", "个", 3.0, 5.0, s_relic, drop_mult),
        ("Gems", "宝石", "个", 20.0, 40.0, s_gem, st["Gems"] * drop_mult),
        ("Tier 2 Items" if p.fishing_started else "Blue Cow", "T2 消耗品" if p.fishing_started else "蓝牛饮料", "个", 3.0 if p.fishing_started else 2.0, 5.0 if p.fishing_started else 4.0, s_tier2 if p.fishing_started else 1.0, drop_mult),
        ("Sushi" if ob >= 37 else "Primal Meat", "寿司" if ob >= 37 else "原始肉", "个", 4.0 if ob >= 37 else 6.0, 6.0 if ob >= 37 else 12.0, 1.0, (st["Sushi"] if ob >= 37 else 1.0) * drop_mult),
        ("Gems", "宝石", "个", 35.0, 60.0, s_gem, st["Gems"] * drop_mult),
        ("Relic Chest", "遗物宝箱", "个", 5.0, 10.0, s_relic, drop_mult),
        ("Skill Bit", "技能碎片", "个", 2.0, 5.0, s_shard, st["Skill Bit"] * drop_mult),
        (
            "Cherry Charges" if world >= 3 else "2x Game Speed",
            "樱桃充能" if world >= 3 else "2倍游戏速度",
            "次" if world >= 3 else "分钟",
            (1500.0 * s_cherry + round(p.bomb_capacity / 100.0)) if world >= 3 else 20.0,
            (2750.0 * s_cherry + round(p.bomb_capacity / 100.0)) if world >= 3 else 45.0,
            1.0,
            (st["Cherry Charges"] if world >= 3 else 1.0) * drop_mult,
        ),
        ("5x Fragment Gain" if ob >= 30 else "Chaos Totem", "5倍碎片增益" if ob >= 30 else "混沌图腾", "分钟" if ob >= 30 else "个", 10.0, 15.0, 1.0, drop_mult),
        ("Gems" if ob >= 60 else "2x Ore Gain", "宝石" if ob >= 60 else "2倍矿石收益", "个" if ob >= 60 else "分钟", 90.0 if ob >= 60 else 60.0, 150.0 if ob >= 60 else 120.0, s_gem if ob >= 60 else 1.0, (st["Gems"] if ob >= 60 else 1.0) * drop_mult),
        ("Gold Flake Steak" if p.golden_ore_chance >= 0.03 else "Item Chests", "金箔牛排" if p.golden_ore_chance >= 0.03 else "道具宝箱", "个", 1.0 if p.golden_ore_chance >= 0.03 else 25.0, 2.0 if p.golden_ore_chance >= 0.03 else 40.0, 1.0, (st["Gold Flake Steak"] if p.golden_ore_chance >= 0.03 else 1.0) * drop_mult),
        ("5x Tick Chance + 25%" if ob >= 37 else "Charge Magnet", "钓鱼5倍跳动+25%" if ob >= 37 else "充能磁铁", "分钟" if ob >= 37 else "个", 10.0 if ob >= 37 else 12.0, 15.0 if ob >= 37 else 20.0, 1.0, drop_mult),
    ]

    totals: dict[str, dict[str, Any]] = {}

    def add_drop(en: str, zh: str, unit: str, avg: float) -> None:
        if avg <= 0:
            return
        if en not in totals:
            totals[en] = {"en": en, "zh": zh, "unit": unit, "avg": 0.0}
        totals[en]["avg"] += avg

    for en, zh, unit, mn, mx, scale, mult in base_slots:
        add_drop(en, zh, unit, base_ch * ((mn + mx) / 2.0) * scale * mult)

    for idx, (en, zh, unit, _odds, mn, mx, scale, mult) in enumerate(overrides):
        ch = override_chances[idx]
        if ch > 0:
            add_drop(en, zh, unit, ch * ((mn + mx) / 2.0) * scale * mult)

    rows = [
        GiftRewardRow(
            reward_en=v["en"],
            reward_zh=v["zh"],
            unit=v["unit"],
            avg_per_gift=v["avg"],
            expected_gifts_per_one=(1.0 / v["avg"]) if v["avg"] > 0 else 0.0,
        )
        for v in sorted(totals.values(), key=lambda x: -x["avg"])
    ]
    return GiftAveragesResult(
        drop_multiplier=drop_mult,
        total_override_chance=total_ov_ch,
        base_slot_chance=base_ch,
        rows=rows,
    )


# ---------------------------------------------------------------------------
# 4. Divine Chest Reroll & Rodys Relic DLC Engines
# ---------------------------------------------------------------------------
@dataclass
class DivineRollRow:
    target_divines: int
    one_roll_prob: float
    avg_rolls_needed: int
    gems_needed: float


@dataclass
class DivineChestResult:
    rerolls_available: int
    next_target: int
    next_one_roll_prob: float
    next_budget_prob: float
    recommended_avg_gems: float
    verdict_code: str        # "go" | "borderline" | "skip"
    verdict_zh: str
    verdict_en: str
    likely_divines: int
    likely_prob: float
    stretch_divines: int
    stretch_prob: float
    table: list[DivineRollRow]


def calculate_divine_chests(
    total_chests: int,
    current_divines: int,
    gems_budget: float,
    data: dict[str, Any] | None = None,
) -> DivineChestResult:
    """Exact port of `DivineChest Calc` sheet."""
    data = data or load_gem_calc_data()
    cfg = data["divine_chest_constants"]
    p_div = float(cfg["divine_odds_per_chest"])
    cost = float(cfg["reroll_gem_cost"])
    upper_prob = float(cfg["upper_recommend_prob"])
    middle_prob = float(cfg["borderline_prob"])
    stretch_p = float(cfg["stretch_prob"])

    rerolls = max(0, int(gems_budget // cost))
    next_target = current_divines + 1
    max_k = max(current_divines + 15, int(total_chests * p_div) + 25, 25)
    max_k = min(max_k, 177)

    table: list[DivineRollRow] = []
    prob_map: dict[int, float] = {}
    for k in range(1, max_k + 1):
        pk = binom_at_least(k, total_chests, p_div)
        prob_map[k] = pk
        if pk > 1e-12:
            avg_r = int(math.ceil(1.0 / pk))
            table.append(DivineRollRow(k, pk, avg_r, avg_r * cost))
        elif k <= current_divines + 5:
            table.append(DivineRollRow(k, 0.0, 0, 0.0))

    next_one = prob_map.get(next_target, binom_at_least(next_target, total_chests, p_div))
    next_prob = (1.0 - (1.0 - next_one) ** rerolls) if (rerolls > 0 and next_one > 0) else 0.0
    rec_rolls = int(math.ceil(1.0 / next_one)) if next_one > 0 else 0
    rec_gems = rec_rolls * cost

    likely_div, likely_prob = 0, 0.0
    stretch_div, stretch_prob = 0, 0.0
    if rerolls > 0:
        likely_thresh = 1.0 - (1.0 - middle_prob) ** (1.0 / rerolls)
        stretch_thresh = 1.0 - (1.0 - stretch_p) ** (1.0 / rerolls)
        for k, pk in prob_map.items():
            if pk >= likely_thresh:
                likely_div = max(likely_div, k)
            if pk >= stretch_thresh:
                stretch_div = max(stretch_div, k)
        if likely_div > 0:
            likely_prob = 1.0 - (1.0 - prob_map[likely_div]) ** rerolls
        if stretch_div > 0:
            stretch_prob = 1.0 - (1.0 - prob_map[stretch_div]) ** rerolls

    if next_prob >= upper_prob:
        code = "go"
        v_zh = (
            f"值得重随！用 {gems_budget:,.0f} 宝石可重随 {rerolls:,} 次，达到至少 {next_target} 个神圣宝箱的概率高达 {next_prob*100:.1f}%。"
            f"较可能冲到 {likely_div} 个（{likely_prob*100:.1f}%），极限冲击 {stretch_div} 个（{stretch_prob*100:.1f}%）。"
        )
        v_en = (
            f"Go for it. With {rerolls:,} rerolls from {gems_budget:,.0f} gems, you have a {next_prob*100:.1f}% chance of reaching at least {next_target} divine chests. "
            f"Likely high point: {likely_div} ({likely_prob*100:.1f}%), stretch: {stretch_div} ({stretch_prob*100:.1f}%)."
        )
    elif next_prob >= middle_prob:
        code = "borderline"
        v_zh = (
            f"可搏一搏（边缘区间）。{rerolls:,} 次重随达到至少 {next_target} 个神圣宝箱的概率约为 {next_prob*100:.1f}%，有一定性价比但并非稳妥。"
        )
        v_en = (
            f"Borderline. With {rerolls:,} rerolls from {gems_budget:,.0f} gems, you have a {next_prob*100:.1f}% chance of reaching at least {next_target} divine chests."
        )
    else:
        code = "skip"
        v_zh = (
            f"暂不建议重随。用 {gems_budget:,.0f} 宝石重随 {rerolls:,} 次，达到至少 {next_target} 个神圣宝箱的概率仅 {next_prob*100:.1f}%。"
            f"平均需要约 {rec_gems:,.0f} 宝石才建议冲下一档。"
        )
        v_en = (
            f"Probably not worth it. With {rerolls:,} rerolls from {gems_budget:,.0f} gems, you have a {next_prob*100:.1f}% chance of reaching at least {next_target} divine chests. "
            f"You'd want about {rec_gems:,.0f} gems on average."
        )

    return DivineChestResult(
        rerolls_available=rerolls,
        next_target=next_target,
        next_one_roll_prob=next_one,
        next_budget_prob=next_prob,
        recommended_avg_gems=rec_gems,
        verdict_code=code,
        verdict_zh=v_zh,
        verdict_en=v_en,
        likely_divines=likely_div,
        likely_prob=likely_prob,
        stretch_divines=stretch_div,
        stretch_prob=stretch_prob,
        table=table,
    )


@dataclass
class RodysDlcResult:
    free_bomb_mult: float
    gem_per_bomb: float
    cherry_gems_per_bomb: float
    battery_gems_per_bomb: float
    d20_gems_per_bomb: float
    magnet_per_chest: float
    bombs_per_chest: float
    gem_per_chest: float
    total_relics_per_day: float
    relics_until_max_divines: float
    days_until_max_divines: float
    odds_table: list[tuple[int, float, float]]  # (divine_count, exact_odds, avg_reroll_cost)


def calculate_rodys_relic_dlc(
    p: GemCalcParams,
    summary: GemSummaryResult,
    data: dict[str, Any] | None = None,
) -> RodysDlcResult:
    """Exact port of `Rodys Relic DLC` sheet."""
    data = data or load_gem_calc_data()
    cfg = data["divine_chest_constants"]
    p_div = float(cfg["divine_odds_per_chest"])
    max_div = int(cfg["max_divines_total"])

    i2 = 1.0 / max(1.0 - p.free_bomb_chance, 0.05)
    i3 = i2 * p.gem_bomb_chance
    i4 = (1.0 + 2.0 * p.cherry_3x_chance) * i2
    j4 = i4 * p.gem_bomb_chance
    i5 = (2.0 / 12.0) * i2
    i6 = p.d20_refills * i2 / (20.0 * 12.0)

    denom = max(1.0 - i5 * i6, 1e-9)
    j5 = (i5 * i3 + i5 * i6 * i3 + i5 * i4 * p.gem_bomb_chance + i5 * i6 * i4 * p.gem_bomb_chance) / denom
    j6 = (i6 * i3 + i5 * i6 * i3 + i6 * i4 * p.gem_bomb_chance + i5 * i6 * i4 * p.gem_bomb_chance) / denom

    magnet_per_chest = p.magnet_chance * p.chest_items_count
    bombs_per_chest = magnet_per_chest * 20.0
    gem_per_chest = bombs_per_chest * (i3 + j4 + j5 + j6)

    pack_net_cost = max((375.0 - 40.0 * gem_per_chest) / 10.0, 1.0)
    extra_relics_hr = (summary.total_gems_per_hour / pack_net_cost) if (p.purchase_large_resource_packs and summary.total_gems_per_hour > 0) else 0.0
    total_relics_day = (summary.total_relics_per_hour + extra_relics_hr) * 24.0

    relics_until_max = max(0.0, (max_div - p.current_divines) * 25000.0 - p.total_relic_chests)
    days_until_max = (relics_until_max / total_relics_day) if total_relics_day > 0 else float("inf")

    start_div = int(p.total_relic_chests // 25000) + p.current_divines
    odds_table: list[tuple[int, float, float]] = []
    for dc in range(start_div, start_div + 25):
        k = dc - p.current_divines
        odd = binom_pmf(k, p.total_relic_chests, p_div)
        if odd > 1e-10:
            avg_cost = round(1.0 / odd) * 200.0
            odds_table.append((dc, odd, avg_cost))

    return RodysDlcResult(
        free_bomb_mult=i2,
        gem_per_bomb=i3,
        cherry_gems_per_bomb=j4,
        battery_gems_per_bomb=j5,
        d20_gems_per_bomb=j6,
        magnet_per_chest=magnet_per_chest,
        bombs_per_chest=bombs_per_chest,
        gem_per_chest=gem_per_chest,
        total_relics_per_day=total_relics_day,
        relics_until_max_divines=relics_until_max,
        days_until_max_divines=days_until_max,
        odds_table=odds_table,
    )
