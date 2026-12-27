"""Number, percentage, delta, and duration formatting utilities for Idle Obelisk Miner."""
from __future__ import annotations

import math

STANDARD_SUFFIXES = [
    "", "k", "m", "b", "t", "q", "qi", "sx", "sp", "oc", "no",
    "dc", "udc", "ddc", "tdc", "qadc", "qidc", "sxdc", "spdc", "ocdc", "nodc", "vg",
]


def format_number(value: float | int | None, notation: str = "standard", decimals: int = 2) -> str:
    if value is None or (isinstance(value, float) and (math.isnan(value) or math.isinf(value))):
        return "-"
    num = float(value)
    if num == 0:
        return "0"
    sign = "-" if num < 0 else ""
    abs_val = abs(num)

    if abs_val < 0.01 and abs_val > 0:
        if notation == "scientific":
            return f"{sign}{abs_val:.{decimals}e}"
        return f"{sign}{abs_val:.4f}".rstrip("0").rstrip(".")

    if abs_val < 1000:
        if abs_val == int(abs_val) and abs_val >= 10:
            return f"{sign}{int(abs_val)}"
        s = f"{abs_val:.{decimals}f}".rstrip("0").rstrip(".")
        return f"{sign}{s}"

    if notation == "scientific":
        return f"{sign}{abs_val:.{decimals}e}"

    tier = int(math.floor(math.log10(abs_val) / 3))
    if tier < len(STANDARD_SUFFIXES):
        scaled = abs_val / (10 ** (tier * 3))
        s = f"{scaled:.{decimals}f}".rstrip("0").rstrip(".")
        return f"{sign}{s}{STANDARD_SUFFIXES[tier]}"
    return f"{sign}{abs_val:.{decimals}e}"


def format_percent(ratio: float | None, decimals: int = 2, already_pct: bool = False) -> str:
    if ratio is None or math.isnan(ratio):
        return "-"
    val = ratio if already_pct else ratio * 100.0
    s = f"{val:.{decimals}f}".rstrip("0").rstrip(".")
    return f"{s}%"


def format_delta(current: float, base: float, is_percent_change: bool = True, notation: str = "standard") -> str:
    diff = current - base
    if abs(diff) < 1e-12:
        return ""
    if is_percent_change and abs(base) > 1e-12:
        pct = (diff / abs(base)) * 100.0
        sign = "+" if pct > 0 else ""
        return f"{sign}{pct:.1f}%"
    sign = "+" if diff > 0 else ""
    return f"{sign}{format_number(diff, notation=notation)}"


def format_duration(seconds: float) -> str:
    s = max(0, int(round(seconds)))
    if s >= 86400:
        return f"{s // 86400}d {(s % 86400) // 3600}h"
    if s >= 3600:
        return f"{s // 3600}h {(s % 3600) // 60}m"
    return f"{s // 60}m {s % 60}s"
