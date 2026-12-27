"""PySide6 UI view for Contract / Damage Calc 2.0."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from src.core.assets import AssetManager
from src.core.formatting import format_number
from src.core.i18n import I18nManager
from src.core.state import AppState
from src.modules.contract_damage.engine import (
    build_effective_inputs,
    compute_contract_damage,
    load_contract_data,
)
from src.ui.widgets import KpiCard, OverrideBoolRow, OverrideNumberRow, SectionCard


def _parse_human_number(text: str, fallback: float) -> float:
    raw = (text or "").strip().replace(",", "").replace(" ", "")
    if not raw:
        return fallback
    suffixes = {
        "k": 1e3, "m": 1e6, "b": 1e9, "t": 1e12,
        "qa": 1e15, "qi": 1e18, "sx": 1e21, "sp": 1e24, "oc": 1e27, "no": 1e30, "dc": 1e33,
    }
    low = raw.lower()
    for suf, mult in sorted(suffixes.items(), key=lambda kv: -len(kv[0])):
        if low.endswith(suf) and len(low) > len(suf):
            try:
                return float(low[:-len(suf)]) * mult
            except ValueError:
                return fallback
    try:
        return float(raw)
    except ValueError:
        return fallback


class ContractDamageView(QWidget):
    def __init__(
        self,
        state: AppState,
        i18n: I18nManager,
        assets: AssetManager,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.state = state
        self.i18n = i18n
        self.assets = assets
        self.data = load_contract_data()
        self._updating = False

        self.num_controls: dict[str, OverrideNumberRow] = {}
        self.bool_controls: dict[str, OverrideBoolRow] = {}
        self.preset_checks: dict[str, QCheckBox] = {}
        self._cur_spins: list[QSpinBox] = []
        self._des_spins: list[QSpinBox] = []

        self._build_ui()
        self.state.subscribe(self._on_state_event)
        self.i18n.subscribe(self._on_i18n_changed)
        self.refresh()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        # Header
        hdr = QHBoxLayout()
        col = QVBoxLayout()
        col.setSpacing(2)
        self.title_lbl = QLabel("契约与伤害计算器")
        self.title_lbl.setProperty("role", "h1")
        self.sub_lbl = QLabel("自动读取存档契约属性与 33 项契约等级；支持期望点数/重生百分位判定、预设规划与镐子潜力伤害模拟。")
        self.sub_lbl.setProperty("role", "muted")
        col.addWidget(self.title_lbl)
        col.addWidget(self.sub_lbl)
        hdr.addLayout(col, 1)

        self.override_badge = QLabel("")
        self.override_badge.setProperty("role", "badge_override")
        self.override_badge.setVisible(False)
        hdr.addWidget(self.override_badge)

        self.reset_btn = QPushButton("重置本模块模拟")
        self.reset_btn.setProperty("variant", "ghost")
        self.reset_btn.clicked.connect(lambda: self.state.clear_overrides_by_prefix("cd."))
        hdr.addWidget(self.reset_btn)
        root.addLayout(hdr)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)

        # Left tabs
        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_points_tab(), "期望点数与重生判断")
        self.tabs.addTab(self._build_upgrades_tab(), "33 项契约升级与预设")
        self.tabs.addTab(self._build_damage_tab(), "镐子潜力伤害模拟")
        splitter.addWidget(self.tabs)

        # Right simulation panel
        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_scroll.setMinimumWidth(365)
        right_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        right_panel = QWidget()
        rlay = QVBoxLayout(right_panel)
        rlay.setContentsMargins(6, 0, 8, 12)
        rlay.setSpacing(12)

        # Group 1: Points & Multipliers
        g1 = SectionCard("契约点数与暴击概率", "自动同步 JSON 导出值，改动后高亮琥珀色模拟。")
        self._add_num(g1, "base_points", "Contract Base Points", "contract_points_rewarded", minimum=1, maximum=1e6, decimals=2, step=1)
        self._add_num(g1, "chance_2x", "Contract 2x Points Chance", "contract_double_points_chance", suffix="%", minimum=0, maximum=100, decimals=2, step=1)
        self._add_num(g1, "chance_3x", "Contract 3x Points Chance", "contract_triple_points_chance", suffix="%", minimum=0, maximum=100, decimals=2, step=1)
        self._add_num(g1, "chance_5x", "Contract 5x Points Chance", "contract_5x_points_chance", suffix="%", minimum=0, maximum=100, decimals=2, step=1)
        self._add_num(g1, "chance_10x", "Contract 10x Points Chance", "contract_10x_points_chance", suffix="%", minimum=0, maximum=100, decimals=2, step=0.5)
        rlay.addWidget(g1)

        # Group 2: Prestige & Cap Settings
        g2 = SectionCard("本轮重生记录与升级上限", "用于计算运气百分位与 33 项契约升级点数。")
        self._add_num(g2, "contracts_completed", "Contracts Completed", None, minimum=0, maximum=1e7, decimals=0, step=100)
        self._add_num(g2, "points_earned", "Contract Points Earned", None, minimum=0, maximum=1e12, decimals=0, step=10000)
        self._add_num(g2, "contract_cap_upgrade", "Contract Cap Increase", "contract_cap_increase", minimum=0, maximum=100, decimals=0, step=1)
        self._add_num(g2, "upgrade_cost_mult", "Contract Cost Multiplier", "contract_upgrade_cost_reduction", minimum=0.001, maximum=10.0, decimals=4, step=0.01)
        self._add_bool(g2, "w2_statue", "World 2 Statue Unlocked", "worlds_unlocked")
        self._add_bool(g2, "w3_statue", "World 3 Statue Unlocked", "worlds_unlocked")
        self._add_bool(g2, "w4_statue", "World 4 Statue Unlocked", "worlds_unlocked")
        rlay.addWidget(g2)

        # Group 3: Pickaxe Damage Simulation
        g3 = SectionCard("镐子伤害模拟参数", "支持科学计数法或单位后缀（如 3.26e29 或 136.6oc）。")
        pd_row = QHBoxLayout()
        self.pd_lbl = QLabel("当前镐子伤害")
        self.pd_lbl.setMinimumWidth(110)
        self.pd_edit = QLineEdit()
        self.pd_edit.setPlaceholderText("例如 3.26e29")
        self.pd_edit.setFixedWidth(130)
        self.pd_edit.editingFinished.connect(self._on_pd_text_edited)
        self.pd_reset = QPushButton("↺")
        self.pd_reset.setProperty("variant", "ghost")
        self.pd_reset.setFixedSize(24, 24)
        self.pd_reset.setVisible(False)
        self.pd_reset.clicked.connect(lambda: self.state.clear_override("cd.current_pd"))
        pd_row.addWidget(self.pd_lbl, 1)
        pd_row.addWidget(self.pd_edit)
        pd_row.addWidget(self.pd_reset)
        g3.body_layout.addLayout(pd_row)

        self._add_num(g3, "contracts_pd", "Contracts Completed (PD)", None, minimum=0, maximum=1e7, decimals=0, step=100)
        self._add_num(g3, "custom_extra_contracts", "Custom Extra Contracts", None, minimum=0, maximum=1e6, decimals=0, step=500)
        rlay.addWidget(g3)

        rlay.addStretch(1)
        right_scroll.setWidget(right_panel)
        splitter.addWidget(right_scroll)
        splitter.setSizes([720, 390])
        root.addWidget(splitter, 1)

    def _build_points_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(10, 12, 10, 10)
        lay.setSpacing(12)

        kpi_grid = QGridLayout()
        kpi_grid.setSpacing(10)
        self.kpi_avg = KpiCard("平均单次契约点数", "-", "#22D3EE", "items/contract.png", self.assets)
        self.kpi_exp = KpiCard("期望总契约点数", "-", "#38BDF8", "items/contract.png", self.assets)
        self.kpi_pct = KpiCard("本轮运气百分位", "-", "#A855F7")
        self.kpi_verdict = KpiCard("是否建议再次重生", "-", "#10B981")
        kpi_grid.addWidget(self.kpi_avg, 0, 0)
        kpi_grid.addWidget(self.kpi_exp, 0, 1)
        kpi_grid.addWidget(self.kpi_pct, 1, 0)
        kpi_grid.addWidget(self.kpi_verdict, 1, 1)
        lay.addLayout(kpi_grid)

        detail = SectionCard("统计分布与重生建议说明", "基于独立乘区期望与正态中心极限定理（与原表 Contract / Damage Calc 2.0 完全一致）。")
        self.stats_table = QTableWidget(5, 3)
        self.stats_table.setHorizontalHeaderLabels(["统计指标", "计算数值", "说明"])
        self.stats_table.verticalHeader().setVisible(False)
        self.stats_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.stats_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.stats_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.stats_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.stats_table.setFixedHeight(205)
        detail.body_layout.addWidget(self.stats_table)

        self.verdict_note = QLabel("")
        self.verdict_note.setWordWrap(True)
        self.verdict_note.setStyleSheet("color: #CBD5E1; padding: 6px 8px; background: #131824; border-radius: 6px;")
        detail.body_layout.addWidget(self.verdict_note)
        lay.addWidget(detail)
        lay.addStretch(1)
        return w

    def _build_upgrades_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(10, 12, 10, 10)
        lay.setSpacing(10)

        # KPI + Preset bar
        kpi_grid = QGridLayout()
        kpi_grid.setSpacing(10)
        self.kpi_upg_pts = KpiCard("目标升级共需契约点数", "-", "#F59E0B", "items/contract.png", self.assets)
        self.kpi_upg_cnt = KpiCard("预计需完成契约数", "-", "#22D3EE")
        kpi_grid.addWidget(self.kpi_upg_pts, 0, 0)
        kpi_grid.addWidget(self.kpi_upg_cnt, 0, 1)
        lay.addLayout(kpi_grid)

        preset_card = SectionCard("快速预设组合", "勾选需要的流派后点击“应用预设”，会自动把对应已解锁升级的目标等级拉满。")
        prow = QHBoxLayout()
        prow.setSpacing(10)
        preset_short = {"D": "伤害 (D)", "O": "矿石/锭 (O)", "V": "矿脉 (V)", "S": "星辰 (S)", "F": "刷图综合 (F)"}
        for p in self.data["presets"]:
            chk = QCheckBox(preset_short.get(p["id"], p["zh"]))
            chk.setToolTip(f"{p['zh']} — {p['en']}")
            chk.setChecked(p["id"] == "D")
            self.preset_checks[p["id"]] = chk
            prow.addWidget(chk)
        prow.addStretch(1)
        preset_card.body_layout.addLayout(prow)

        brow = QHBoxLayout()
        brow.setSpacing(8)
        btn_apply = QPushButton("应用选中预设")
        btn_apply.clicked.connect(self._apply_presets)
        btn_max = QPushButton("全部已解锁拉满")
        btn_max.setProperty("variant", "ghost")
        btn_max.clicked.connect(self._max_all_desired)
        btn_sync = QPushButton("目标重置为当前")
        btn_sync.setProperty("variant", "ghost")
        btn_sync.clicked.connect(self._sync_desired_to_current)
        brow.addWidget(btn_apply)
        brow.addWidget(btn_max)
        brow.addWidget(btn_sync)
        brow.addStretch(1)
        preset_card.body_layout.addLayout(brow)
        lay.addWidget(preset_card)

        # 33-upgrade table
        n = len(self.data["upgrades"])
        self.upg_table = QTableWidget(n, 7)
        self.upg_table.setHorizontalHeaderLabels(["世界", "契约升级项", "预设", "当前等级", "目标等级", "等级/上限", "所需点数 / 契约"])
        self.upg_table.verticalHeader().setVisible(False)
        self.upg_table.setAlternatingRowColors(True)
        self.upg_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.upg_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.upg_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.upg_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Fixed)
        self.upg_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Fixed)
        self.upg_table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeToContents)
        self.upg_table.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeToContents)
        self.upg_table.setColumnWidth(3, 88)
        self.upg_table.setColumnWidth(4, 88)

        for idx in range(n):
            self.upg_table.setRowHeight(idx, 36)
            sc = QSpinBox()
            sc.setRange(0, 120)
            sc.setFixedHeight(28)
            sc.setAlignment(Qt.AlignRight)
            sc.setKeyboardTracking(False)
            sc.valueChanged.connect(lambda v, i=idx: self._on_cur_lvl_changed(i, v))
            self._cur_spins.append(sc)
            self.upg_table.setCellWidget(idx, 3, sc)

            sd = QSpinBox()
            sd.setRange(0, 120)
            sd.setFixedHeight(28)
            sd.setAlignment(Qt.AlignRight)
            sd.setKeyboardTracking(False)
            sd.valueChanged.connect(lambda v, i=idx: self._on_des_lvl_changed(i, v))
            self._des_spins.append(sd)
            self.upg_table.setCellWidget(idx, 4, sd)

        lay.addWidget(self.upg_table, 1)
        return w

    def _build_damage_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(10, 12, 10, 10)
        lay.setSpacing(12)

        kpi_grid = QGridLayout()
        kpi_grid.setSpacing(10)
        self.kpi_base_pd = KpiCard("反推基础镐子伤害", "-", "#94A3B8", "items/pickaxe.png", self.assets)
        self.kpi_pot_pd = KpiCard("当前契约满级潜伤 (+0)", "-", "#22D3EE", "items/pickaxe.png", self.assets)
        self.kpi_pd_mult = KpiCard("满级相对当前倍率", "-", "#10B981")
        self.kpi_pd_lvls = KpiCard("伤害契约当前 / 满级", "-", "#F59E0B")
        kpi_grid.addWidget(self.kpi_base_pd, 0, 0)
        kpi_grid.addWidget(self.kpi_pot_pd, 0, 1)
        kpi_grid.addWidget(self.kpi_pd_mult, 1, 0)
        kpi_grid.addWidget(self.kpi_pd_lvls, 1, 1)
        lay.addLayout(kpi_grid)

        card = SectionCard("额外契约数 -> 满级潜力镐子伤害推演", "假设将每契约镐伤 (W1)、镐子伤害 (W1) 与镐子/炸弹伤害 (W3) 均升至上限。")
        self.pd_table = QTableWidget(0, 4)
        self.pd_table.setHorizontalHeaderLabels(["额外完成契约", "累计契约总数", "满级潜力镐子伤害", "相对当前提升"])
        self.pd_table.verticalHeader().setVisible(False)
        self.pd_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.pd_table.setAlternatingRowColors(True)
        for c in range(4):
            self.pd_table.horizontalHeader().setSectionResizeMode(c, QHeaderView.Stretch)
        card.body_layout.addWidget(self.pd_table, 1)
        lay.addWidget(card, 1)
        return w

    def _add_num(self, card: SectionCard, key: str, en_key: str, json_key: str | None, **kwargs) -> None:
        row = OverrideNumberRow(self.i18n, en_key, json_key=json_key, **kwargs)
        row.valueChanged.connect(lambda val, k=key: self._on_num_changed(k, val))
        row.resetRequested.connect(lambda k=key: self.state.clear_override(f"cd.{k}"))
        self.num_controls[key] = row
        card.body_layout.addWidget(row)

    def _add_bool(self, card: SectionCard, key: str, en_key: str, json_key: str | None) -> None:
        row = OverrideBoolRow(self.i18n, en_key, json_key=json_key)
        row.valueChanged.connect(lambda val, k=key: self._on_bool_changed(k, val))
        row.resetRequested.connect(lambda k=key: self.state.clear_override(f"cd.{k}"))
        self.bool_controls[key] = row
        card.body_layout.addWidget(row)

    def _on_num_changed(self, key: str, val: float) -> None:
        if self._updating:
            return
        _, base = build_effective_inputs(self.state, self.data)
        bval = getattr(base, key)
        typed_val = int(round(val)) if isinstance(bval, int) else float(val)
        self.state.set_override(f"cd.{key}", typed_val, bval)

    def _on_bool_changed(self, key: str, val: bool) -> None:
        if self._updating:
            return
        _, base = build_effective_inputs(self.state, self.data)
        self.state.set_override(f"cd.{key}", bool(val), getattr(base, key))

    def _on_pd_text_edited(self) -> None:
        if self._updating:
            return
        _, base = build_effective_inputs(self.state, self.data)
        parsed = _parse_human_number(self.pd_edit.text(), base.current_pd)
        self.state.set_override("cd.current_pd", parsed, base.current_pd)

    def _on_cur_lvl_changed(self, idx: int, val: int) -> None:
        if self._updating:
            return
        _, base = build_effective_inputs(self.state, self.data)
        self.state.set_override(f"cd.cur_{idx}", int(val), base.current_levels[idx])

    def _on_des_lvl_changed(self, idx: int, val: int) -> None:
        if self._updating:
            return
        _, base = build_effective_inputs(self.state, self.data)
        self.state.set_override(f"cd.des_{idx}", int(val), base.desired_levels[idx])

    def _apply_presets(self) -> None:
        selected = {pid for pid, chk in self.preset_checks.items() if chk.isChecked()}
        eff, base = build_effective_inputs(self.state, self.data)
        res = compute_contract_damage(eff, self.data)
        for row in res.upgrade_rows:
            if row.unlocked and any(p in selected for p in row.presets):
                target = row.max_level
            else:
                target = row.current_level
            self.state.set_override(f"cd.des_{row.index}", target, base.desired_levels[row.index])

    def _max_all_desired(self) -> None:
        eff, base = build_effective_inputs(self.state, self.data)
        res = compute_contract_damage(eff, self.data)
        for row in res.upgrade_rows:
            target = row.max_level if row.unlocked else 0
            self.state.set_override(f"cd.des_{row.index}", target, base.desired_levels[row.index])

    def _sync_desired_to_current(self) -> None:
        eff, base = build_effective_inputs(self.state, self.data)
        for i in range(len(eff.current_levels)):
            self.state.set_override(f"cd.des_{i}", eff.current_levels[i], base.desired_levels[i])

    def _on_state_event(self, _event: str) -> None:
        self.refresh()

    def _on_i18n_changed(self) -> None:
        for row in self.num_controls.values():
            row.refresh_text()
        for row in self.bool_controls.values():
            row.refresh_text()
        self.refresh()

    def refresh(self) -> None:
        self._updating = True
        eff, base = build_effective_inputs(self.state, self.data)
        res = compute_contract_damage(eff, self.data)
        notation = self.state.notation

        ov_count = self.state.count_overrides("cd.")
        self.override_badge.setText(f"已模拟修改 {ov_count} 项")
        self.override_badge.setVisible(ov_count > 0)

        # Sync right controls
        sim = self.state.is_simulation_mode
        for k, ctrl in self.num_controls.items():
            _, is_ov = self.state.get_effective(f"cd.{k}", getattr(base, k))
            ctrl.set_values(float(getattr(eff, k)), float(getattr(base, k)), is_ov)
            ctrl.set_mode_locked(sim)
        for k, ctrl in self.bool_controls.items():
            _, is_ov = self.state.get_effective(f"cd.{k}", getattr(base, k))
            ctrl.set_values(bool(getattr(eff, k)), is_ov)
            ctrl.set_mode_locked(sim)

        _, pd_ov = self.state.get_effective("cd.current_pd", base.current_pd)
        self.pd_edit.setText(format_number(eff.current_pd, notation=notation, decimals=3))
        self.pd_edit.setEnabled(sim)
        self.pd_edit.setProperty("overridden", "true" if pd_ov else "false")
        self.pd_edit.style().unpolish(self.pd_edit)
        self.pd_edit.style().polish(self.pd_edit)
        self.pd_reset.setVisible(pd_ov)
        self.pd_lbl.setText(self.i18n.term("Pickaxe Damage"))
        self.pd_lbl.setToolTip(self.i18n.tooltip("Pickaxe Damage", json_key="pickaxe_damage"))

        # Tab 1: Points & Prestige
        self.kpi_avg.set_value(
            format_number(res.avg_points_per_contract, notation=notation, decimals=2),
            f"期望倍率 ×{res.expected_mult:.2f}",
        )
        self.kpi_exp.set_value(
            format_number(res.expected_total_points, notation=notation, decimals=2),
            f"基于 {eff.contracts_completed:,} 个契约",
        )
        pct_str = f"{res.percentile * 100:.2f}%"
        self.kpi_pct.set_value(pct_str, f"Z = {res.z_score:+.2f}")
        if res.should_prestige_again:
            self.kpi_verdict.set_value("建议重刷 (Yes)", "本轮实得低于理论期望，可考虑重生重刷", delta_text="低于均值", delta_positive=False)
        else:
            self.kpi_verdict.set_value("不建议重刷 (No)", "本轮运气超过中位数，建议保留当前点数", delta_text="高于均值", delta_positive=True)

        stat_rows = [
            ("综合期望倍率 (Expected Multiplier)", f"×{res.expected_mult:.4f}", "2x / 3x / 5x / 10x 独立概率连乘期望"),
            ("单次契约点数标准差 (Std Dev)", format_number(res.std_points_per_contract, notation=notation, decimals=2), "衡量单次完成契约的波动幅度"),
            ("本轮实际获得点数", format_number(eff.points_earned, notation=notation, decimals=2), "右侧填入你本轮重生实际获得的契约点数"),
            ("实际与理论期望差值", f"{'+' if res.points_diff >= 0 else ''}{format_number(res.points_diff, notation=notation, decimals=2)}", "正数代表高于理论期望，负数代表偏黑"),
            ("正态分布百分位 (Percentile)", pct_str, f"超过约 {pct_str} 的同契约数玩家"),
        ]
        for r_i, (k_txt, v_txt, desc_txt) in enumerate(stat_rows):
            self.stats_table.setItem(r_i, 0, QTableWidgetItem(k_txt))
            vi = QTableWidgetItem(v_txt)
            vi.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.stats_table.setItem(r_i, 1, vi)
            self.stats_table.setItem(r_i, 2, QTableWidgetItem(desc_txt))

        self.verdict_note.setText(
            f"当前配置下每完成 1 个契约平均获得 {res.avg_points_per_contract:.2f} 点；"
            f"完成 {eff.contracts_completed:,} 个契约的理论期望为 {format_number(res.expected_total_points, notation=notation, decimals=2)} 点。"
        )

        # Tab 2: Upgrades table
        self.kpi_upg_pts.set_value(
            format_number(res.total_points_needed, notation=notation, decimals=2),
            f"费用倍率 ×{eff.upgrade_cost_mult:.4f}",
        )
        self.kpi_upg_cnt.set_value(
            f"{res.total_expected_contracts:,.1f}",
            "按当前平均单次点数折算",
        )

        for row in res.upgrade_rows:
            i = row.index
            w_item = QTableWidgetItem(f"W{row.world}")
            w_item.setTextAlignment(Qt.AlignCenter)
            if not row.unlocked:
                w_item.setForeground(QColor("#64748B"))
            self.upg_table.setItem(i, 0, w_item)

            name_txt = self.i18n.term(row.en)
            n_item = QTableWidgetItem(name_txt)
            n_item.setToolTip(self.i18n.tooltip(row.en, json_key=f"contracts_array[{i}]"))
            if not row.unlocked:
                n_item.setForeground(QColor("#64748B"))
            self.upg_table.setItem(i, 1, n_item)

            p_item = QTableWidgetItem("/".join(row.presets) if row.presets else "-")
            p_item.setTextAlignment(Qt.AlignCenter)
            self.upg_table.setItem(i, 2, p_item)

            self._cur_spins[i].setMaximum(max(row.max_level, row.current_level, 60))
            self._cur_spins[i].setValue(row.current_level)
            self._cur_spins[i].setEnabled(row.unlocked and sim)

            self._des_spins[i].setMaximum(max(row.max_level, row.desired_level, 60))
            self._des_spins[i].setValue(row.desired_level)
            self._des_spins[i].setEnabled(row.unlocked)

            if not row.unlocked:
                m_item = QTableWidgetItem(f"未解锁 (0/{row.max_level})")
                m_item.setForeground(QColor("#64748B"))
            elif row.current_level >= row.max_level:
                m_item = QTableWidgetItem(f"✓ {row.current_level}/{row.max_level}")
                m_item.setForeground(QColor("#34D399"))
            else:
                m_item = QTableWidgetItem(f"{row.current_level}/{row.max_level}")
                m_item.setForeground(QColor("#FBBF24"))
            m_item.setTextAlignment(Qt.AlignCenter)
            self.upg_table.setItem(i, 5, m_item)

            cost_str = (
                f"{format_number(row.points_needed, notation=notation, decimals=1)} ({row.expected_contracts:.1f} 契约)"
                if row.points_needed > 0
                else "-"
            )
            c_item = QTableWidgetItem(cost_str)
            c_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            if row.points_needed > 0:
                c_item.setForeground(QColor("#FBBF24"))
            self.upg_table.setItem(i, 6, c_item)

        # Tab 3: Pickaxe Damage Projection
        self.kpi_base_pd.set_value(format_number(res.base_pd, notation=notation, decimals=3), "扣除三项伤害契约后的裸伤")
        proj0 = res.damage_projections[0] if res.damage_projections else None
        if proj0:
            self.kpi_pot_pd.set_value(format_number(proj0.potential_pd, notation=notation, decimals=3), f"基于 {eff.contracts_pd:,} 契约")
            self.kpi_pd_mult.set_value(f"×{proj0.mult_vs_current:.2f}", "仅靠升满三项伤害契约")
        self.kpi_pd_lvls.set_value(
            f"{res.current_pd_per_c_lvl}/{res.current_pd_lvl}/{res.current_w3_pd_lvl} → {res.max_pd_per_c_lvl}/{res.max_pd_lvl}/{res.max_w3_pd_lvl}",
            "W1每契约 · W1镐伤 · W3镐炸伤",
        )

        self.pd_table.setRowCount(len(res.damage_projections))
        for r_i, p in enumerate(res.damage_projections):
            i0 = QTableWidgetItem(f"+{p.extra_contracts:,}")
            i0.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            i1 = QTableWidgetItem(f"{p.total_contracts:,}")
            i1.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            i2 = QTableWidgetItem(format_number(p.potential_pd, notation=notation, decimals=3))
            i2.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            i2.setForeground(QColor("#22D3EE"))
            i3 = QTableWidgetItem(f"×{p.mult_vs_current:.2f}")
            i3.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            i3.setForeground(QColor("#34D399") if p.mult_vs_current >= 1.0 else QColor("#F87171"))
            self.pd_table.setItem(r_i, 0, i0)
            self.pd_table.setItem(r_i, 1, i1)
            self.pd_table.setItem(r_i, 2, i2)
            self.pd_table.setItem(r_i, 3, i3)

        self._updating = False
