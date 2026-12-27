"""Calculation engine for Contract / Damage Calc 2.0."""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from typing import Any

from src.core.paths import get_data_path
from src.core.state import AppState


def load_contract_data() -> dict[str, Any]:
    path = get_data_path("contract_damage_data.json")
    return json.loads(path.read_text(encoding="utf-8"))


def normal_cdf(z: float) -> float:
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def upgrade_level_cost(upgrade: dict[str, Any], level: int) -> int:
    """Cost for a single level (1-indexed) before cost multiplier."""
    if level <= 0:
        return 0
    fixed = upgrade.get("fixed_costs")
    if fixed:
        if level <= len(fixed):
            return int(round(float(fixed[level - 1])))
        # Extrapolate +3000 per level beyond level 14 (matches 14k->17k->...->32k progression)
        return int(round(float(fixed[-1]) + 3000.0 * (level - len(fixed))))
    base = float(upgrade["base_cost"])
    return int(math.ceil(base * (1.3 ** (level - 1))))


def upgrade_points_needed(
    upgrade: dict[str, Any],
    current_level: int,
    desired_level: int,
    cost_mult: float,
) -> int:
    """Matches Excel: ROUNDUP((SUM(1..desired) - SUM(1..current)) * cost_mult, 0)."""
    cur = max(0, int(current_level))
    des = max(0, int(desired_level))
    if des <= cur:
        return 0
    raw = sum(upgrade_level_cost(upgrade, lvl) for lvl in range(cur + 1, des + 1))
    return int(math.ceil(raw * max(0.0, float(cost_mult))))


@dataclass
class ContractDamageInputs:
    base_points: float = 19.0
    chance_2x: float = 68.0
    chance_3x: float = 76.0
    chance_5x: float = 12.0
    chance_10x: float = 13.26
    contracts_completed: int = 5003
    points_earned: float = 1390000.0
    contract_cap_upgrade: int = 11
    upgrade_cost_mult: float = 1.0
    w2_statue: bool = True
    w3_statue: bool = True
    w4_statue: bool = False
    current_pd: float = 3.26e29
    contracts_pd: int = 3199
    custom_extra_contracts: int = 2000
    current_levels: list[int] = field(default_factory=lambda: [0] * 33)
    desired_levels: list[int] = field(default_factory=lambda: [0] * 33)


@dataclass
class UpgradeRowResult:
    index: int
    world: int
    en: str
    unlocked: bool
    current_level: int
    desired_level: int
    max_level: int
    points_needed: int
    expected_contracts: float
    presets: list[str]


@dataclass
class DamageProjectionRow:
    extra_contracts: int
    total_contracts: int
    potential_pd: float
    mult_vs_current: float


@dataclass
class ContractDamageResult:
    inputs: ContractDamageInputs
    # Average points & prestige check
    expected_mult: float
    avg_points_per_contract: float
    std_points_per_contract: float
    expected_total_points: float
    points_diff: float
    z_score: float
    percentile: float
    should_prestige_again: bool
    # Upgrade planner
    upgrade_rows: list[UpgradeRowResult]
    total_points_needed: int
    total_expected_contracts: float
    # Pickaxe damage projection
    base_pd: float
    current_pd_per_c_lvl: int
    current_pd_lvl: int
    current_w3_pd_lvl: int
    max_pd_per_c_lvl: int
    max_pd_lvl: int
    max_w3_pd_lvl: int
    damage_projections: list[DamageProjectionRow]


def extract_base_inputs(state: AppState, data: dict[str, Any] | None = None) -> ContractDamageInputs:
    """Build baseline inputs from imported game JSON (or spreadsheet defaults when no JSON)."""
    data = data or load_contract_data()
    upgrades = data["upgrades"]
    n = len(upgrades)
    if not state.has_json:
        # Sheet example defaults
        levels = [0] * n
        levels[0] = 3   # PD Per Contract
        levels[6] = 5   # Pickaxe Damage
        levels[23] = 15 # W3 Pickaxe & Bomb Damage
        return ContractDamageInputs(
            current_levels=levels,
            desired_levels=list(levels),
        )

    def _f(key: str, default: float) -> float:
        v = state.get_raw_stat(key)
        return float(v) if isinstance(v, (int, float)) else default

    worlds = int(_f("worlds_unlocked", 1.0))
    arr = state.get_raw_stat("contracts_array")
    levels = []
    for idx in range(n):
        if isinstance(arr, list) and idx < len(arr) and isinstance(arr[idx], (int, float)):
            levels.append(int(arr[idx]))
        else:
            levels.append(0)

    cap_inc = int(_f("contract_cap_increase", 0.0))
    cost_mult = _f("contract_upgrade_cost_reduction", 1.0)
    if cost_mult <= 0:
        cost_mult = 1.0

    # Respect manual desired levels if persisted; otherwise default to current levels
    saved_manual = state.get_manual("contract_damage_manual", {}) or {}
    saved_desired = saved_manual.get("desired_levels")
    if isinstance(saved_desired, list) and len(saved_desired) == n:
        desired = [int(x) for x in saved_desired]
    else:
        desired = list(levels)

    contracts_done = int(saved_manual.get("contracts_completed", 3000))
    points_earned = float(saved_manual.get("points_earned", 0.0))
    contracts_pd = int(saved_manual.get("contracts_pd", contracts_done))

    return ContractDamageInputs(
        base_points=_f("contract_points_rewarded", 1.0),
        chance_2x=_f("contract_double_points_chance", 0.0),
        chance_3x=_f("contract_triple_points_chance", 0.0),
        chance_5x=_f("contract_5x_points_chance", 0.0),
        chance_10x=_f("contract_10x_points_chance", 0.0),
        contracts_completed=contracts_done,
        points_earned=points_earned,
        contract_cap_upgrade=cap_inc,
        upgrade_cost_mult=cost_mult,
        w2_statue=worlds >= 2,
        w3_statue=worlds >= 3,
        w4_statue=worlds >= 4,
        current_pd=_f("pickaxe_damage", 1e12),
        contracts_pd=contracts_pd,
        custom_extra_contracts=int(saved_manual.get("custom_extra_contracts", 2000)),
        current_levels=levels,
        desired_levels=desired,
    )


def build_effective_inputs(state: AppState, data: dict[str, Any] | None = None) -> tuple[ContractDamageInputs, ContractDamageInputs]:
    """Return (effective_inputs, base_inputs) applying `cd.*` overrides."""
    data = data or load_contract_data()
    base = extract_base_inputs(state, data)

    def _eff(k: str, val: Any) -> Any:
        v, _ = state.get_effective(f"cd.{k}", val)
        return v

    n = len(data["upgrades"])
    cur_levels = [int(_eff(f"cur_{i}", base.current_levels[i])) for i in range(n)]
    des_levels = [int(_eff(f"des_{i}", base.desired_levels[i])) for i in range(n)]

    eff = ContractDamageInputs(
        base_points=float(_eff("base_points", base.base_points)),
        chance_2x=float(_eff("chance_2x", base.chance_2x)),
        chance_3x=float(_eff("chance_3x", base.chance_3x)),
        chance_5x=float(_eff("chance_5x", base.chance_5x)),
        chance_10x=float(_eff("chance_10x", base.chance_10x)),
        contracts_completed=int(_eff("contracts_completed", base.contracts_completed)),
        points_earned=float(_eff("points_earned", base.points_earned)),
        contract_cap_upgrade=int(_eff("contract_cap_upgrade", base.contract_cap_upgrade)),
        upgrade_cost_mult=float(_eff("upgrade_cost_mult", base.upgrade_cost_mult)),
        w2_statue=bool(_eff("w2_statue", base.w2_statue)),
        w3_statue=bool(_eff("w3_statue", base.w3_statue)),
        w4_statue=bool(_eff("w4_statue", base.w4_statue)),
        current_pd=float(_eff("current_pd", base.current_pd)),
        contracts_pd=int(_eff("contracts_pd", base.contracts_pd)),
        custom_extra_contracts=int(_eff("custom_extra_contracts", base.custom_extra_contracts)),
        current_levels=cur_levels,
        desired_levels=des_levels,
    )
    return eff, base


def compute_contract_damage(
    inp: ContractDamageInputs,
    data: dict[str, Any] | None = None,
) -> ContractDamageResult:
    data = data or load_contract_data()
    upgrades = data["upgrades"]

    # 1. Average Points & Variance (exact match to sheet)
    p2 = min(100.0, max(0.0, inp.chance_2x)) / 100.0
    p3 = min(100.0, max(0.0, inp.chance_3x)) / 100.0
    p5 = min(100.0, max(0.0, inp.chance_5x)) / 100.0
    p10 = min(100.0, max(0.0, inp.chance_10x)) / 100.0

    expected_mult = (1.0 + p2) * (1.0 + 2.0 * p3) * (1.0 + 4.0 * p5) * (1.0 + 9.0 * p10)
    avg_pts = inp.base_points * expected_mult

    # E[M^2] for independent multipliers in {1, k}
    e_m2 = (
        (1.0 + 3.0 * p2)
        * (1.0 + 8.0 * p3)
        * (1.0 + 24.0 * p5)
        * (1.0 + 99.0 * p10)
    )
    var_pts = max(0.0, (inp.base_points ** 2) * e_m2 - (avg_pts ** 2))
    std_pts = math.sqrt(var_pts)

    n_c = max(0, inp.contracts_completed)
    expected_total = avg_pts * n_c
    points_diff = inp.points_earned - expected_total
    denom = math.sqrt(n_c) * std_pts
    if denom > 0 and n_c > 0:
        z_score = points_diff / denom
        percentile = normal_cdf(z_score)
    else:
        z_score = 0.0
        percentile = 0.5
    should_prestige = percentile <= 0.5

    # 2. Upgrades table
    world_unlocked = {
        1: True,
        2: inp.w2_statue,
        3: inp.w3_statue,
        4: inp.w4_statue,
    }
    rows: list[UpgradeRowResult] = []
    total_pts = 0
    for idx, u in enumerate(upgrades):
        w = int(u["world"])
        unlocked = world_unlocked.get(w, False)
        max_lvl = int(u["base_cap"]) + max(0, inp.contract_cap_upgrade)
        cur = max(0, inp.current_levels[idx]) if idx < len(inp.current_levels) else 0
        des = max(0, inp.desired_levels[idx]) if idx < len(inp.desired_levels) else 0
        if unlocked:
            pts = upgrade_points_needed(u, cur, min(des, max_lvl), inp.upgrade_cost_mult)
        else:
            pts = 0
        exp_c = (pts / avg_pts) if avg_pts > 0 else 0.0
        total_pts += pts
        rows.append(
            UpgradeRowResult(
                index=idx,
                world=w,
                en=u["en"],
                unlocked=unlocked,
                current_level=cur,
                desired_level=min(des, max_lvl) if unlocked else des,
                max_level=max_lvl,
                points_needed=pts,
                expected_contracts=exp_c,
                presets=list(u.get("presets", [])),
            )
        )
    total_exp_contracts = (total_pts / avg_pts) if avg_pts > 0 else 0.0

    # 3. Pickaxe Damage Projection (exact match to sheet)
    cur_pd_per_c = inp.current_levels[0] if len(inp.current_levels) > 0 else 0
    cur_pd_lvl = inp.current_levels[6] if len(inp.current_levels) > 6 else 0
    cur_w3_pd = inp.current_levels[23] if len(inp.current_levels) > 23 else 0

    max_pd_per_c = 1 + max(0, inp.contract_cap_upgrade)
    max_pd_lvl = 3 + max(0, inp.contract_cap_upgrade)
    max_w3_pd = (5 + max(0, inp.contract_cap_upgrade)) if inp.w3_statue else 0

    c_pd = max(0, inp.contracts_pd)
    cur_factor_1 = 1.0 + cur_pd_per_c * c_pd * 0.01 + cur_pd_lvl * 0.15
    cur_factor_2 = 1.0 + (cur_w3_pd * 0.08 if inp.w3_statue else 0.0)
    base_pd = inp.current_pd / max(1e-12, cur_factor_1 * cur_factor_2)

    steps = list(data.get("damage_projection_steps", [0, 10, 100, 250, 500, 1000, 5000, 12000]))
    if inp.custom_extra_contracts > 0 and inp.custom_extra_contracts not in steps:
        steps.append(inp.custom_extra_contracts)
        steps.sort()

    projections: list[DamageProjectionRow] = []
    for extra in steps:
        tot_c = c_pd + extra
        pot = (
            base_pd
            * (1.0 + max_pd_per_c * tot_c * 0.01 + max_pd_lvl * 0.15)
            * (1.0 + max_w3_pd * 0.08)
        )
        mult = (pot / inp.current_pd) if inp.current_pd > 0 else 1.0
        projections.append(
            DamageProjectionRow(
                extra_contracts=extra,
                total_contracts=tot_c,
                potential_pd=pot,
                mult_vs_current=mult,
            )
        )

    return ContractDamageResult(
        inputs=inp,
        expected_mult=expected_mult,
        avg_points_per_contract=avg_pts,
        std_points_per_contract=std_pts,
        expected_total_points=expected_total,
        points_diff=points_diff,
        z_score=z_score,
        percentile=percentile,
        should_prestige_again=should_prestige,
        upgrade_rows=rows,
        total_points_needed=total_pts,
        total_expected_contracts=total_exp_contracts,
        base_pd=base_pd,
        current_pd_per_c_lvl=cur_pd_per_c,
        current_pd_lvl=cur_pd_lvl,
        current_w3_pd_lvl=cur_w3_pd,
        max_pd_per_c_lvl=max_pd_per_c,
        max_pd_lvl=max_pd_lvl,
        max_w3_pd_lvl=max_w3_pd,
        damage_projections=projections,
    )
