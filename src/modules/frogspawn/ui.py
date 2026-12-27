"""Frogspawn Calculator PySide6 UI."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from src.core.assets import AssetManager
from src.core.formatting import format_delta, format_number, format_percent
from src.core.i18n import I18nManager
from src.core.state import AppState
from src.modules.frogspawn.engine import (
    apply_overrides,
    calculate_frogspawn,
    extract_base_params,
    load_frogspawn_data,
)
from src.ui.widgets import KpiCard, OverrideNumberRow, SectionCard


class FrogspawnView(QWidget):
    def __init__(self, state: AppState, i18n: I18nManager, assets: AssetManager, parent=None) -> None:
        super().__init__(parent)
        self.state = state
        self.i18n = i18n
        self.assets = assets
        self.data = load_frogspawn_data()
        self.controls: dict[str, OverrideNumberRow] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 14, 18, 14)
        root.setSpacing(12)

        hdr = QHBoxLayout()
        tcol = QVBoxLayout()
        tcol.setSpacing(2)
        h1 = QLabel("青蛙与蛙卵掉落计算器")
        h1.setProperty("role", "h1")
        sub = QLabel("来源：Public Frogspawn Calculator · 完整还原稀有度上限截断（灯笼/蛙卵/蛙酸奶），支持自由调参并与 JSON 基准实时对比差值。")
        sub.setProperty("role", "muted")
        tcol.addWidget(h1)
        tcol.addWidget(sub)
        hdr.addLayout(tcol, 1)

        self.btn_reset = QPushButton("还原青蛙模拟参数")
        self.btn_reset.setProperty("variant", "amber")
        self.btn_reset.clicked.connect(lambda: self.state.clear_overrides_by_prefix("frog."))
        hdr.addWidget(self.btn_reset)
        root.addLayout(hdr)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)

        # Left: Controls
        left_scroll = QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        left_scroll.setMinimumWidth(385)
        left_inner = QWidget()
        l_lay = QVBoxLayout(left_inner)
        l_lay.setContentsMargins(2, 0, 6, 10)
        l_lay.setSpacing(12)

        def add_ctrl(parent_lay, field_name, en_key, json_key, suffix="", lo=0.0, hi=1e6, dec=2, step=1.0):
            ctrl = OverrideNumberRow(self.i18n, en_key, json_key, suffix, lo, hi, dec, step, 1.0)
            ctrl.valueChanged.connect(lambda v, fn=field_name: self._on_override(fn, v))
            ctrl.resetRequested.connect(lambda fn=field_name: self.state.clear_override(f"frog.{fn}"))
            parent_lay.addWidget(ctrl)
            self.controls[field_name] = ctrl

        c_core = SectionCard("核心倍率与容量", "Lootfrog Gem Multi 未包含在 JSON 中，请按游戏内属性手动填写。")
        add_ctrl(c_core.body_layout, "lootfrog_loot_multi", "Lootfrog Loot Multi", "lootfrog_loot_multi", "x", 0.1, 1e6, 2, 0.5)
        add_ctrl(c_core.body_layout, "lootfrog_gem_multi", "Lootfrog Gem Multi", None, "x", 0.1, 1e6, 2, 0.5)
        add_ctrl(c_core.body_layout, "lootfrog_capacity", "Lootfrog Capacity", "lootfrog_capacity", "", 1, 500, 0, 1)
        l_lay.addWidget(c_core)

        c_var = SectionCard("青蛙品质与体型概率/倍率")
        add_ctrl(c_var.body_layout, "lootfrog_golden_chance", "Lootfrog Golden Chance", "lootfrog_golden_chance", "%", 0, 100, 2, 5)
        add_ctrl(c_var.body_layout, "lootfrog_golden_multi", "Lootfrog Golden Multi", "lootfrog_golden_multi", "x", 1, 1e5, 2, 0.5)
        add_ctrl(c_var.body_layout, "lootfrog_big_chance", "Lootfrog Big Chance", "lootfrog_big_chance", "%", 0, 100, 2, 5)
        add_ctrl(c_var.body_layout, "lootfrog_big_multi", "Lootfrog Big Multi", "lootfrog_big_multi", "x", 1, 1e5, 2, 0.5)
        add_ctrl(c_var.body_layout, "lootfrog_massive_chance", "Lootfrog Massive Chance", "lootfrog_massive_chance", "%", 0, 100, 2, 5)
        add_ctrl(c_var.body_layout, "lootfrog_massive_multi", "Lootfrog Massive Multi", "lootfrog_massive_multi", "x", 1, 1e5, 2, 0.5)
        l_lay.addWidget(c_var)

        c_spawn = SectionCard("多倍刷新概率")
        add_ctrl(c_spawn.body_layout, "lootfrog_triple_spawn_chance", "Lootfrog Triple Spawn Chance", "lootfrog_triple_spawn_chance", "%", 0, 100, 2, 5)
        add_ctrl(c_spawn.body_layout, "lootfrog_10x_spawn_chance", "Lootfrog 10x Spawn Chance", "lootfrog_10x_spawn_chance", "%", 0, 100, 2, 5)
        l_lay.addWidget(c_spawn)

        l_lay.addStretch(1)
        left_scroll.setWidget(left_inner)
        splitter.addWidget(left_scroll)

        # Right: KPIs + Variant Chances + Reward Table
        right = QWidget()
        r_lay = QVBoxLayout(right)
        r_lay.setContentsMargins(8, 0, 0, 0)
        r_lay.setSpacing(12)

        kpi_grid = QGridLayout()
        kpi_grid.setSpacing(10)
        self.kpi_spawn = KpiCard("单次刷蛙期望数量", "-", "#22D3EE", "items/lootfrog.png", assets)
        self.kpi_fspawn_cnt = KpiCard("单颗蛙卵总青蛙数", "-", "#34D399", "items/frogspawn.png", assets)
        self.kpi_fspawn_gems = KpiCard("单颗蛙卵期望宝石", "-", "#F59E0B", "items/gem.png", assets)
        kpi_grid.addWidget(self.kpi_spawn, 0, 0)
        kpi_grid.addWidget(self.kpi_fspawn_cnt, 0, 1)
        kpi_grid.addWidget(self.kpi_fspawn_gems, 0, 2)
        r_lay.addLayout(kpi_grid)

        var_card = SectionCard("青蛙变体出现概率分布", "Basic / 黄金基础 / 大青蛙 / 黄金大 / 巨型蛙 / 黄金巨型")
        self.var_lbl = QLabel("")
        self.var_lbl.setWordWrap(True)
        self.var_lbl.setStyleSheet("color: #CBD5E1; font-family: Consolas, 'Microsoft YaHei UI'; font-size: 12px;")
        var_card.body_layout.addWidget(self.var_lbl)
        r_lay.addWidget(var_card)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels([
            "掉落奖励", "单只期望", "单次生成期望", "单颗蛙卵期望", "较 JSON 变化"
        ])
        for ci, tip in enumerate([
            "Reward Item",
            "Avg / Frog (单只青蛙期望掉落)",
            "Avg / Spawn (单次刷蛙期望掉落，含 3x / 10x 多倍刷新)",
            "Avg / Frogspawn (单颗蛙卵期望掉落，按容量上限计算)",
            "相对当前 JSON 真实存档的变化百分比",
        ]):
            self.table.horizontalHeaderItem(ci).setToolTip(tip)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.verticalHeader().setVisible(False)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        for c in range(1, 5):
            hh.setSectionResizeMode(c, QHeaderView.Stretch)
        r_lay.addWidget(self.table, 1)

        splitter.addWidget(right)
        splitter.setSizes([405, 680])
        root.addWidget(splitter, 1)

        self.state.subscribe(lambda _e: self.refresh())
        self.i18n.subscribe(self._on_i18n_change)
        self.refresh()

    def _on_i18n_change(self) -> None:
        for ctrl in self.controls.values():
            ctrl.refresh_text()
        self.refresh()

    def _on_override(self, field_name: str, val: float) -> None:
        base = extract_base_params(self.state)
        self.state.set_override(f"frog.{field_name}", val, base_value=getattr(base, field_name))

    def refresh(self) -> None:
        base = extract_base_params(self.state)
        eff = apply_overrides(base, self.state)

        ov_count = self.state.count_overrides("frog.")
        self.btn_reset.setVisible(ov_count > 0)
        self.btn_reset.setText(f"还原青蛙模拟参数 ({ov_count})")

        sim = self.state.is_simulation_mode
        for fn, ctrl in self.controls.items():
            _, is_ov = self.state.get_effective(f"frog.{fn}", getattr(base, fn))
            ctrl.set_values(float(getattr(eff, fn)), float(getattr(base, fn)), is_ov)
            ctrl.set_mode_locked(sim)

        res = calculate_frogspawn(eff, self.data)
        base_res = calculate_frogspawn(base, self.data) if ov_count > 0 else res
        base_by_id = {r.reward_id: r for r in base_res.rows}
        n = self.state.notation

        self.kpi_spawn.set_value(
            f"{format_number(res.spawn_multiplier, n, 3)} 只",
            "含 3x 与 10x 多倍刷新",
            format_delta(res.spawn_multiplier, base_res.spawn_multiplier) if ov_count > 0 else "",
            res.spawn_multiplier >= base_res.spawn_multiplier,
        )
        self.kpi_fspawn_cnt.set_value(
            f"{format_number(res.frogs_per_frogspawn, n, 2)} 只",
            f"容量上限 {int(eff.lootfrog_capacity)}",
            format_delta(res.frogs_per_frogspawn, base_res.frogs_per_frogspawn) if ov_count > 0 else "",
            res.frogs_per_frogspawn >= base_res.frogs_per_frogspawn,
        )
        gems_row = next(r for r in res.rows if r.reward_id == "gems")
        base_gems = base_by_id["gems"]
        self.kpi_fspawn_gems.set_value(
            format_number(gems_row.avg_per_frogspawn, n, 2),
            f"单只 {format_number(gems_row.avg_per_frog, n, 2)} 宝石",
            format_delta(gems_row.avg_per_frogspawn, base_gems.avg_per_frogspawn) if ov_count > 0 else "",
            gems_row.avg_per_frogspawn >= base_gems.avg_per_frogspawn,
        )

        vc = res.variant_chances
        self.var_lbl.setText(
            f"普通: {format_percent(vc['basic'])}   |   黄金普通: {format_percent(vc['g_basic'])}   |   "
            f"大蛙: {format_percent(vc['big'])}   |   黄金大蛙: {format_percent(vc['g_big'])}   |   "
            f"巨型蛙: {format_percent(vc['huge'])}   |   黄金巨型: {format_percent(vc['g_huge'])}"
        )

        self.table.setRowCount(len(res.rows))
        for i, row in enumerate(res.rows):
            name_it = QTableWidgetItem(self.assets.icon(row.icon, 20), self.i18n.term(row.en_name))
            name_it.setToolTip(self.i18n.tooltip(row.en_name))
            self.table.setItem(i, 0, name_it)

            for col_i, val in enumerate([row.avg_per_frog, row.avg_per_spawn, row.avg_per_frogspawn], start=1):
                it = QTableWidgetItem(format_number(val, n, 3 if val < 10 else 2))
                it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if col_i == 3:
                    it.setForeground(QColor("#22D3EE"))
                self.table.setItem(i, col_i, it)

            b_row = base_by_id[row.reward_id]
            d_txt = format_delta(row.avg_per_frogspawn, b_row.avg_per_frogspawn) if ov_count > 0 else ""
            d_it = QTableWidgetItem(d_txt if d_txt else "-")
            d_it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            if d_txt.startswith("+"):
                d_it.setForeground(QColor("#34D399"))
            elif d_txt.startswith("-"):
                d_it.setForeground(QColor("#FB7185"))
            self.table.setItem(i, 4, d_it)
