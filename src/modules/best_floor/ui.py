"""Best Floor To Farm (Best Ore & Best Veins) PySide6 UI."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from src.core.assets import AssetManager
from src.core.formatting import format_delta, format_number, format_percent
from src.core.i18n import I18nManager
from src.core.state import AppState
from src.modules.best_floor.engine import (
    BestFloorParams,
    apply_overrides,
    calculate_best_ore,
    calculate_best_vein,
    extract_base_params,
    load_best_floor_data,
)
from src.ui.widgets import KpiCard, OverrideBoolRow, OverrideNumberRow, SectionCard

MEDALS = {1: "🥇 1", 2: "🥈 2", 3: "🥉 3"}


class BestFloorView(QWidget):
    def __init__(self, state: AppState, i18n: I18nManager, assets: AssetManager, parent=None) -> None:
        super().__init__(parent)
        self.state = state
        self.i18n = i18n
        self.assets = assets
        self.data = load_best_floor_data()
        self._updating_combos = False

        self.num_controls: dict[str, OverrideNumberRow] = {}
        self.bool_controls: dict[str, OverrideBoolRow] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 14, 18, 14)
        root.setSpacing(12)

        # Header row
        hdr = QHBoxLayout()
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        self.h1 = QLabel("最优刷层计算器")
        self.h1.setProperty("role", "h1")
        self.sub = QLabel("来源：Best Floor To Farm V3.4.6 · 支持全部 86 种矿石与 21 种矿脉，右侧参数可随时手动调整模拟。")
        self.sub.setProperty("role", "muted")
        title_col.addWidget(self.h1)
        title_col.addWidget(self.sub)
        hdr.addLayout(title_col, 1)

        self.btn_reset_mod = QPushButton("还原刷层模拟参数")
        self.btn_reset_mod.setProperty("variant", "amber")
        self.btn_reset_mod.clicked.connect(lambda: self.state.clear_overrides_by_prefix("bf."))
        hdr.addWidget(self.btn_reset_mod)
        root.addLayout(hdr)

        # Main splitter: Left results (Tabs: Best Ore / Best Veins), Right collapsible Simulation Parameters
        splitter = QSplitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)

        self.tabs = QTabWidget()
        self.ore_tab = self._build_ore_tab()
        self.vein_tab = self._build_vein_tab()
        self.tabs.addTab(self.ore_tab, self.assets.icon("items/pickaxe.png", 18), "最优矿石 (Best Ore)")
        self.tabs.addTab(self.vein_tab, self.assets.icon("veins/stone_vein.png", 18), "最优矿脉 (Best Veins)")
        splitter.addWidget(self.tabs)

        self.params_panel = self._build_params_panel()
        self.params_panel.setMinimumWidth(365)
        splitter.addWidget(self.params_panel)
        splitter.setStretchFactor(0, 6)
        splitter.setStretchFactor(1, 4)
        splitter.setSizes([690, 390])
        root.addWidget(splitter, 1)

        self.state.subscribe(self._on_external_change)
        self.i18n.subscribe(self._on_i18n_change)
        self._populate_combos()
        self.refresh()

    # --- Ore Tab ---
    def _build_ore_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(14, 14, 14, 14)
        lay.setSpacing(12)

        # Selector bar
        sel_row = QHBoxLayout()
        sel_row.setSpacing(10)
        self.ore_icon_lbl = QLabel()
        self.ore_icon_lbl.setFixedSize(32, 32)
        self.ore_icon_lbl.setAlignment(Qt.AlignCenter)
        sel_row.addWidget(self.ore_icon_lbl)

        sel_row.addWidget(QLabel("目标矿石："))
        self.ore_combo = QComboBox()
        self.ore_combo.setMinimumWidth(240)
        self.ore_combo.setMaxVisibleItems(20)
        self.ore_combo.currentIndexChanged.connect(self._on_ore_selected)
        sel_row.addWidget(self.ore_combo)

        self.chk_ore_w4 = QCheckBox("对 W1-W3 矿石显示世界 4 楼层")
        self.chk_ore_w4.stateChanged.connect(self._on_ui_pref_changed)
        sel_row.addWidget(self.chk_ore_w4)
        sel_row.addStretch(1)
        lay.addLayout(sel_row)

        # KPI cards
        kpi_row = QGridLayout()
        kpi_row.setSpacing(10)
        self.kpi_ore_top = KpiCard("首选楼层", "-", "#22D3EE", "items/pickaxe.png", self.assets)
        self.kpi_ore_void = KpiCard("虚空无人机建议", "-", "#34D399", "items/void_drone.png", self.assets)
        self.kpi_ore_bomb = KpiCard("推荐自动炸弹", "-", "#F59E0B", "items/bop_bomb.png", self.assets)
        self.kpi_ore_oneshot = KpiCard("炸弹秒杀检测", "-", "#A78BFA", "items/transmuter_bomb.png", self.assets)
        kpi_row.addWidget(self.kpi_ore_top, 0, 0)
        kpi_row.addWidget(self.kpi_ore_void, 0, 1)
        kpi_row.addWidget(self.kpi_ore_bomb, 1, 0)
        kpi_row.addWidget(self.kpi_ore_oneshot, 1, 1)
        lay.addLayout(kpi_row)

        # Alerts box
        self.ore_alerts_layout = QVBoxLayout()
        self.ore_alerts_layout.setSpacing(6)
        lay.addLayout(self.ore_alerts_layout)

        # Rankings table
        self.ore_table = QTableWidget(0, 7)
        self.ore_table.setHorizontalHeaderLabels([
            "排名", "楼层", "世界", "楼层矿石组成", "相对完美层效率", "较下一名提升", "秒杀 / 词条备注"
        ])
        self.ore_table.setAlternatingRowColors(True)
        self.ore_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.ore_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.ore_table.verticalHeader().setVisible(False)
        hh = self.ore_table.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(3, QHeaderView.Stretch)
        hh.setSectionResizeMode(6, QHeaderView.Stretch)
        lay.addWidget(self.ore_table, 1)
        return w

    # --- Vein Tab ---
    def _build_vein_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(14, 14, 14, 14)
        lay.setSpacing(12)

        sel_row = QHBoxLayout()
        sel_row.setSpacing(10)
        self.vein_icon_lbl = QLabel()
        self.vein_icon_lbl.setFixedSize(32, 32)
        self.vein_icon_lbl.setAlignment(Qt.AlignCenter)
        sel_row.addWidget(self.vein_icon_lbl)

        sel_row.addWidget(QLabel("目标矿脉："))
        self.vein_combo = QComboBox()
        self.vein_combo.setMinimumWidth(240)
        self.vein_combo.setMaxVisibleItems(22)
        self.vein_combo.currentIndexChanged.connect(self._on_vein_selected)
        sel_row.addWidget(self.vein_combo)

        self.chk_vein_w4 = QCheckBox("对 W1-W3 矿脉显示世界 4 楼层")
        self.chk_vein_w4.stateChanged.connect(self._on_ui_pref_changed)
        sel_row.addWidget(self.chk_vein_w4)
        sel_row.addStretch(1)
        lay.addLayout(sel_row)

        kpi_row = QGridLayout()
        kpi_row.setSpacing(10)
        self.kpi_vein_top = KpiCard("最优楼层段", "-", "#34D399", "veins/stone_vein.png", self.assets)
        self.kpi_vein_rate = KpiCard("第 1 名预估矿脉/小时", "-", "#22D3EE", "items/vein.png", self.assets)
        self.kpi_vein_void = KpiCard("虚空无人机建议", "-", "#F59E0B", "items/void_drone.png", self.assets)
        self.kpi_vein_var = KpiCard("矿脉变体期望倍率", "-", "#A78BFA", "items/gem.png", self.assets)
        kpi_row.addWidget(self.kpi_vein_top, 0, 0)
        kpi_row.addWidget(self.kpi_vein_rate, 0, 1)
        kpi_row.addWidget(self.kpi_vein_void, 1, 0)
        kpi_row.addWidget(self.kpi_vein_var, 1, 1)
        lay.addLayout(kpi_row)

        self.vein_alerts_layout = QVBoxLayout()
        self.vein_alerts_layout.setSpacing(6)
        lay.addLayout(self.vein_alerts_layout)

        self.vein_table = QTableWidget(0, 5)
        self.vein_table.setHorizontalHeaderLabels([
            "排名", "推荐楼层区间", "相对完美层效率", "预估矿脉 / 小时", "较下一名提升"
        ])
        self.vein_table.setAlternatingRowColors(True)
        self.vein_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.vein_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.vein_table.verticalHeader().setVisible(False)
        vh = self.vein_table.horizontalHeader()
        vh.setSectionResizeMode(QHeaderView.ResizeToContents)
        vh.setSectionResizeMode(1, QHeaderView.Stretch)
        vh.setSectionResizeMode(3, QHeaderView.Stretch)
        lay.addWidget(self.vein_table, 1)
        return w

    # --- Simulation Parameters Panel ---
    def _build_params_panel(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(6, 0, 6, 12)
        lay.setSpacing(12)

        def add_num(parent_lay, field_name, en_key, json_key=None, suffix="", lo=0.0, hi=1e12, dec=2, step=1.0, scale=1.0):
            ctrl = OverrideNumberRow(self.i18n, en_key, json_key, suffix, lo, hi, dec, step, scale)
            ctrl.valueChanged.connect(lambda v, fn=field_name: self._on_override_changed(fn, v))
            ctrl.resetRequested.connect(lambda fn=field_name: self.state.clear_override(f"bf.{fn}"))
            parent_lay.addWidget(ctrl)
            self.num_controls[field_name] = ctrl

        def add_bool(parent_lay, field_name, en_key, json_key=None):
            ctrl = OverrideBoolRow(self.i18n, en_key, json_key)
            ctrl.valueChanged.connect(lambda v, fn=field_name: self._on_override_changed(fn, v))
            ctrl.resetRequested.connect(lambda fn=field_name: self.state.clear_override(f"bf.{fn}"))
            parent_lay.addWidget(ctrl)
            self.bool_controls[field_name] = ctrl

        c_base = SectionCard("基础与速度参数", "悬停属性名可查看英文原名与 JSON 字段。")
        add_num(c_base.body_layout, "worlds_unlocked", "Worlds Unlocked", "worlds_unlocked", "", 1, 4, 0, 1)
        add_num(c_base.body_layout, "game_speed_multi", "Game Speed Multi", "game_speed_multi", "x", 0.1, 1000, 3, 0.5)
        add_num(c_base.body_layout, "ores_per_screen", "Ores Per Screen", "ores_per_screen", "", 1, 100, 0, 1)
        add_num(c_base.body_layout, "ore_income_multi", "Ore Income Multi", "ore_income_multi", "x", 0.1, 1e12, 2, 1.0)
        add_bool(c_base.body_layout, "w3_speed_notice", "Fishing Notices W3 Speed", "fishing_notices_array[14]")
        add_num(c_base.body_layout, "w4_speed_modifier", "W4 Speed Penalty", "world_4_quest_progress", "%", 0.0, 0.8, 0, 10, 100.0)
        lay.addWidget(c_base)

        c_void = SectionCard("虚空传送门参数", "调整传送门概率与倍率，实时观察是否值得开启虚空无人机。")
        add_num(c_void.body_layout, "void_portal_chance", "Normal Void Portal Chance", "void_portal_chance", "%", 0, 1, 2, 5, 100.0)
        add_num(c_void.body_layout, "void_portal_base_multi", "Void Portal Base Multi", "void_portal_base_multi", "x", 0, 1e9, 2, 1)
        add_num(c_void.body_layout, "void_portal_multi", "Normal Void Portal Multi", "void_portal_multi", "x", 0, 1e9, 2, 1)
        add_num(c_void.body_layout, "golden_void_portal_chance", "Golden Void Portal Chance", "golden_void_portal_chance", "%", 0, 1, 2, 5, 100.0)
        add_num(c_void.body_layout, "golden_void_portal_multi", "Golden Void Portal Multi", "golden_void_portal_multi", "x", 1, 1e9, 2, 1)
        add_num(c_void.body_layout, "rainbow_void_portal_chance", "Rainbow Void Portal Chance", "rainbow_void_portal_chance", "%", 0, 1, 2, 5, 100.0)
        add_num(c_void.body_layout, "rainbow_void_portal_multi", "Rainbow Void Portal Multi", "rainbow_void_portal_multi", "x", 1, 1e9, 2, 1)
        add_num(c_void.body_layout, "galactic_void_portal_chance", "Galactic Void Portal Chance", "galactic_void_portal_chance", "%", 0, 1, 2, 5, 100.0)
        add_num(c_void.body_layout, "galactic_void_portal_multi", "Galactic Void Portal Multi", "galactic_void_portal_multi", "x", 1, 1e9, 2, 1)
        lay.addWidget(c_void)

        c_floor = SectionCard("楼层与矿石变体倍率")
        add_num(c_floor.body_layout, "golden_floor_chance", "Golden Floor Chance", "golden_floor_chance", "%", 0, 1, 2, 5, 100.0)
        add_num(c_floor.body_layout, "golden_floor_multi", "Golden Floor Multi", "golden_floor_multi", "x", 1, 1e9, 2, 1)
        add_num(c_floor.body_layout, "rainbow_floor_chance", "Rainbow Floor Chance", "rainbow_floor_chance", "%", 0, 1, 2, 5, 100.0)
        add_num(c_floor.body_layout, "rainbow_floor_multi", "Rainbow Floor Multi", "rainbow_floor_multi", "x", 1, 1e9, 2, 1)
        add_num(c_floor.body_layout, "galactic_floor_chance", "Galactic Floor Chance", "galactic_floor_chance", "%", 0, 1, 2, 5, 100.0)
        add_num(c_floor.body_layout, "galactic_floor_multi", "Galactic Floor Multi", "galactic_floor_multi", "x", 1, 1e9, 2, 1)
        add_num(c_floor.body_layout, "prismatic_floor_chance", "Prismatic Floor Chance", "prismatic_floor_chance", "%", 0, 1, 2, 5, 100.0)
        add_num(c_floor.body_layout, "prismatic_floor_multi", "Prismatic Floor Multi", "prismatic_floor_multi", "x", 1, 1e9, 2, 1)
        add_num(c_floor.body_layout, "golden_ore_chance", "Golden Ore Chance", "golden_ore_chance", "%", 0, 1, 2, 5, 100.0)
        add_num(c_floor.body_layout, "golden_ore_multi", "Golden Ore Multi", "golden_ore_multi", "x", 1, 1e9, 2, 1)
        add_num(c_floor.body_layout, "rainbow_ore_chance", "Rainbow Ore Chance", "rainbow_ore_chance", "%", 0, 1, 2, 5, 100.0)
        add_num(c_floor.body_layout, "rainbow_ore_multi", "Rainbow Ore Multi", "rainbow_ore_multi", "x", 1, 1e9, 2, 1)
        lay.addWidget(c_floor)

        c_vein = SectionCard("矿脉与矿脉转化炸弹参数")
        add_num(c_vein.body_layout, "vein_spawn_rate_multi", "Vein Spawn Rate Multi", "vein_spawn_rate_multi", "x", 0.1, 1e9, 2, 1)
        add_num(c_vein.body_layout, "vein_income_multi", "Vein Income Multi", "vein_income_multi", "x", 0.1, 1e9, 2, 1)
        add_num(c_vein.body_layout, "golden_vein_chance", "Golden Vein Chance", "golden_vein_chance", "%", 0, 1, 2, 5, 100.0)
        add_num(c_vein.body_layout, "golden_vein_multi", "Golden Vein Multi", "golden_vein_multi", "x", 1, 1e9, 2, 1)
        add_num(c_vein.body_layout, "rainbow_vein_chance", "Rainbow Vein Chance", "rainbow_vein_chance", "%", 0, 1, 2, 5, 100.0)
        add_num(c_vein.body_layout, "rainbow_vein_multi", "Rainbow Vein Multi", "rainbow_vein_multi", "x", 1, 1e9, 2, 1)
        add_num(c_vein.body_layout, "gleaming_vein_chance", "Gleaming Vein Chance", "gleaming_vein_chance", "%", 0, 1, 2, 5, 100.0)
        add_num(c_vein.body_layout, "gleaming_vein_multi", "Gleaming Vein Multi", "gleaming_vein_multi", "x", 1, 1e9, 2, 1)
        add_num(c_vein.body_layout, "veinmorpher_morph_chance", "Veinmorpher Morph Chance", None, "%", 0, 1, 2, 5, 100.0)
        add_num(c_vein.body_layout, "veinmorpher_golden_chance", "Veinmorpher Golden Chance", None, "%", 0, 1, 2, 5, 100.0)
        lay.addWidget(c_vein)

        lay.addStretch(1)
        scroll.setWidget(inner)
        return scroll

    def _populate_combos(self) -> None:
        self._updating_combos = True
        prefs = self.state.get_manual("best_floor_ui", {})
        sel_ore = prefs.get("selected_ore", "Tin")
        sel_vein = prefs.get("selected_vein", "Stone Vein")
        show_w4 = bool(prefs.get("show_w4", False))

        self.ore_combo.clear()
        ore_idx = 0
        for i, o in enumerate(self.data["ores"]):
            label = f"[W{o['world']}] {self.i18n.term(o['name'])}"
            self.ore_combo.addItem(self.assets.icon(o["icon"], 18), label, o["name"])
            if o["name"] == sel_ore:
                ore_idx = i
        self.ore_combo.setCurrentIndex(ore_idx)

        self.vein_combo.clear()
        vein_idx = 0
        for i, v in enumerate(self.data["veins"]):
            label = f"[W{v['world']}] {self.i18n.term(v['name'])}"
            self.vein_combo.addItem(self.assets.icon(v["icon"], 18), label, v["name"])
            if v["name"] == sel_vein:
                vein_idx = i
        self.vein_combo.setCurrentIndex(vein_idx)

        self.chk_ore_w4.setChecked(show_w4)
        self.chk_vein_w4.setChecked(show_w4)
        self._updating_combos = False

    def _on_i18n_change(self) -> None:
        for ctrl in self.num_controls.values():
            ctrl.refresh_text()
        for ctrl in self.bool_controls.values():
            ctrl.refresh_text()
        self._populate_combos()
        self.refresh()

    def _on_external_change(self, _event: str) -> None:
        self.refresh()

    def _on_ore_selected(self, _idx: int) -> None:
        if self._updating_combos:
            return
        self._save_ui_prefs()
        self.refresh()

    def _on_vein_selected(self, _idx: int) -> None:
        if self._updating_combos:
            return
        self._save_ui_prefs()
        self.refresh()

    def _on_ui_pref_changed(self) -> None:
        if self._updating_combos:
            return
        sender = self.sender()
        val = sender.isChecked()
        self._updating_combos = True
        self.chk_ore_w4.setChecked(val)
        self.chk_vein_w4.setChecked(val)
        self._updating_combos = False
        self._save_ui_prefs()
        self.refresh()

    def _save_ui_prefs(self) -> None:
        prefs = dict(self.state.get_manual("best_floor_ui", {}))
        if self.ore_combo.currentData():
            prefs["selected_ore"] = self.ore_combo.currentData()
        if self.vein_combo.currentData():
            prefs["selected_vein"] = self.vein_combo.currentData()
        prefs["show_w4"] = self.chk_ore_w4.isChecked()
        self.state.set_manual("best_floor_ui", prefs, emit_event="best_floor_ui")

    def _on_override_changed(self, field_name: str, value) -> None:
        base = extract_base_params(self.state, self.data)
        base_val = getattr(base, field_name)
        if field_name == "worlds_unlocked":
            value = int(round(value))
        self.state.set_override(f"bf.{field_name}", value, base_value=base_val)

    def _set_banners(self, layout: QVBoxLayout, warnings: list[str], reminders: list[str]) -> None:
        while layout.count():
            it = layout.takeAt(0)
            w = it.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        for msg in warnings:
            b = QFrame()
            b.setProperty("banner", "warning")
            bl = QHBoxLayout(b)
            bl.setContentsMargins(10, 6, 10, 6)
            lbl = QLabel(f"⚠ {msg}")
            lbl.setWordWrap(True)
            lbl.setStyleSheet("color: #FDA4AF;")
            bl.addWidget(lbl)
            layout.addWidget(b)
        for msg in reminders:
            b = QFrame()
            b.setProperty("banner", "reminder")
            bl = QHBoxLayout(b)
            bl.setContentsMargins(10, 6, 10, 6)
            lbl = QLabel(f"💡 {msg}")
            lbl.setWordWrap(True)
            lbl.setStyleSheet("color: #FDE68A;")
            bl.addWidget(lbl)
            layout.addWidget(b)

    def refresh(self) -> None:
        base = extract_base_params(self.state, self.data)
        eff = apply_overrides(base, self.state)

        ov_count = self.state.count_overrides("bf.")
        self.btn_reset_mod.setVisible(ov_count > 0)
        self.btn_reset_mod.setText(f"还原刷层模拟参数 ({ov_count})")

        # Sync simulation controls
        sim = self.state.is_simulation_mode
        for fn, ctrl in self.num_controls.items():
            _, is_ov = self.state.get_effective(f"bf.{fn}", getattr(base, fn))
            ctrl.set_values(float(getattr(eff, fn)), float(getattr(base, fn)), is_ov)
            ctrl.set_mode_locked(sim)
        for fn, ctrl in self.bool_controls.items():
            _, is_ov = self.state.get_effective(f"bf.{fn}", getattr(base, fn))
            ctrl.set_values(bool(getattr(eff, fn)), is_ov)
            ctrl.set_mode_locked(sim)

        show_w4 = self.chk_ore_w4.isChecked()
        n = self.state.notation

        # --- Update Best Ore ---
        ore_name = self.ore_combo.currentData() or "Tin"
        ore_res = calculate_best_ore(ore_name, eff, show_w4_for_lower=show_w4, data=self.data)
        base_ore_res = calculate_best_ore(ore_name, base, show_w4_for_lower=show_w4, data=self.data) if ov_count > 0 else ore_res

        pm_ore = self.assets.pixmap(ore_res.selected_ore["icon"], 30)
        self.ore_icon_lbl.setPixmap(pm_ore)
        self.ore_icon_lbl.setToolTip(self.i18n.tooltip(ore_name, extra_zh=f"基础血量：{ore_res.selected_ore['health_display']}"))

        if ore_res.rankings:
            top = ore_res.rankings[0]
            delta_txt = ""
            delta_pos = True
            if ov_count > 0 and base_ore_res.rankings:
                d = format_delta(top.raw_value, base_ore_res.rankings[0].raw_value)
                delta_txt = d
                delta_pos = top.raw_value >= base_ore_res.rankings[0].raw_value
            self.kpi_ore_top.set_value(
                f"第 {top.floor} 层 (W{top.world})",
                f"效率 {format_percent(top.value_pct, 1)} · 预估 {format_number(top.raw_value, n)}/h",
                delta_txt,
                delta_pos,
            )
        else:
            self.kpi_ore_top.set_value("未解锁", "请提高已解锁世界数")

        self.kpi_ore_void.set_value(
            "建议开启 (Yes)" if ore_res.use_void_drone else "无需开启 (No)",
            f"虚空平均倍率 {format_number(ore_res.avg_void_mult, n)}x",
        )
        if ore_res.recommended_bomb:
            b_label = self.i18n.term(ore_res.recommended_bomb)
            self.kpi_ore_bomb.set_value(
                b_label,
                f"丰饶 {format_number(ore_res.bop_score, n)} vs 嬗变 {format_number(ore_res.transmuter_score, n)}",
            )
            self.kpi_ore_bomb.setToolTip(self.i18n.tooltip(ore_res.recommended_bomb))
        else:
            self.kpi_ore_bomb.set_value("需导入 JSON", "导入后自动对比丰饶/嬗变")

        if eff.is_json_loaded:
            ok_txt = "全部可秒杀 ✓" if (ore_res.can_oneshot_selected and ore_res.can_oneshot_top5) else "存在无法秒杀 ⚠"
            self.kpi_ore_oneshot.set_value(
                ok_txt,
                f"目标矿血量 {ore_res.selected_ore['health_display']}" + (f" · 需{ore_res.selected_ore['crit_tier_needed']}暴击" if ore_res.selected_ore["crit_tier_needed"] else ""),
            )
        else:
            self.kpi_ore_oneshot.set_value("未检测", "导入 JSON 后自动检测")

        self._set_banners(self.ore_alerts_layout, ore_res.warnings, ore_res.reminders)

        self.ore_table.setRowCount(len(ore_res.rankings))
        for r_i, row in enumerate(ore_res.rankings):
            self.ore_table.setItem(r_i, 0, QTableWidgetItem(MEDALS.get(row.rank, str(row.rank))))
            fl_it = QTableWidgetItem(f"F{row.floor}")
            fl_it.setTextAlignment(Qt.AlignCenter)
            self.ore_table.setItem(r_i, 1, fl_it)
            w_it = QTableWidgetItem(f"W{row.world}")
            w_it.setTextAlignment(Qt.AlignCenter)
            self.ore_table.setItem(r_i, 2, w_it)

            comp_txt = f"{self.i18n.term(row.ore_a_name)} / {self.i18n.term(row.ore_b_name)}"
            comp_it = QTableWidgetItem(comp_txt)
            comp_it.setToolTip(f"{row.ore_a_name} / {row.ore_b_name}")
            self.ore_table.setItem(r_i, 3, comp_it)

            val_it = QTableWidgetItem(format_percent(row.value_pct, 2))
            val_it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            if r_i == 0:
                val_it.setForeground(QColor("#22D3EE"))
            self.ore_table.setItem(r_i, 4, val_it)

            inc_it = QTableWidgetItem(f"+{format_percent(row.increase_vs_below, 2)}" if row.increase_vs_below is not None else "-")
            inc_it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            if row.increase_vs_below and row.increase_vs_below > 0:
                inc_it.setForeground(QColor("#34D399"))
            self.ore_table.setItem(r_i, 5, inc_it)

            note_parts = []
            if eff.is_json_loaded:
                note_parts.append("秒杀✓" if row.can_oneshot else "无法秒杀⚠")
            if row.modifier_notes:
                note_parts.append("; ".join(row.modifier_notes))
            note_it = QTableWidgetItem(" · ".join(note_parts) if note_parts else "无负面词条")
            if not row.can_oneshot:
                note_it.setForeground(QColor("#FB7185"))
            elif row.is_negative_floor:
                note_it.setForeground(QColor("#FBBF24"))
            self.ore_table.setItem(r_i, 6, note_it)

        # --- Update Best Veins ---
        vein_name = self.vein_combo.currentData() or "Stone Vein"
        vein_res = calculate_best_vein(vein_name, eff, show_w4_for_lower=show_w4, data=self.data)
        base_vein_res = calculate_best_vein(vein_name, base, show_w4_for_lower=show_w4, data=self.data) if ov_count > 0 else vein_res

        pm_vein = self.assets.pixmap(vein_res.selected_vein["icon"], 30)
        self.vein_icon_lbl.setPixmap(pm_vein)
        self.vein_icon_lbl.setToolTip(
            self.i18n.tooltip(
                vein_name,
                extra_zh=f"原生楼层：F{vein_res.selected_vein['first_floor']}-F{vein_res.selected_vein['last_floor']} · 稀有度 {int(vein_res.selected_vein['rarity'])}",
            )
        )

        if vein_res.rankings:
            vt = vein_res.rankings[0]
            self.kpi_vein_top.set_value(f"F{vt.floors_label}", f"效率 {format_percent(vt.value_pct, 1)}")
            d_txt = ""
            d_pos = True
            if ov_count > 0:
                d_txt = format_delta(vein_res.rank1_veins_per_hour, base_vein_res.rank1_veins_per_hour)
                d_pos = vein_res.rank1_veins_per_hour >= base_vein_res.rank1_veins_per_hour
            self.kpi_vein_rate.set_value(
                f"{format_number(vein_res.rank1_veins_per_hour, n)} /h",
                f"每屏 {format_number(vein_res.veins_per_screen, n, 3)} 条矿脉",
                d_txt,
                d_pos,
            )
        else:
            self.kpi_vein_top.set_value("未解锁", "需先解锁对应世界或研究")
            self.kpi_vein_rate.set_value("0 /h", "")

        self.kpi_vein_void.set_value(
            "建议开启 (Yes)" if vein_res.use_void_drone else "无需开启 (No)",
            f"原生区 F{vein_res.selected_vein['first_floor']}-F{vein_res.selected_vein['last_floor']}",
        )
        self.kpi_vein_var.set_value(f"{format_number(vein_res.expected_variant_multi, n)}x", "黄金/彩虹/闪耀综合期望")
        self._set_banners(self.vein_alerts_layout, vein_res.warnings, vein_res.reminders)

        self.vein_table.setRowCount(len(vein_res.rankings))
        for r_i, row in enumerate(vein_res.rankings):
            self.vein_table.setItem(r_i, 0, QTableWidgetItem(MEDALS.get(row.rank, str(row.rank))))
            fl_it = QTableWidgetItem(f"楼层 {row.floors_label}")
            self.vein_table.setItem(r_i, 1, fl_it)

            pct_it = QTableWidgetItem(format_percent(row.value_pct, 2))
            pct_it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            if r_i == 0:
                pct_it.setForeground(QColor("#34D399"))
            self.vein_table.setItem(r_i, 2, pct_it)

            vph_it = QTableWidgetItem(format_number(row.veins_per_hour, n))
            vph_it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.vein_table.setItem(r_i, 3, vph_it)

            inc_it = QTableWidgetItem(f"+{format_percent(row.increase_vs_below, 2)}" if row.increase_vs_below is not None else "-")
            inc_it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            if row.increase_vs_below and row.increase_vs_below > 0:
                inc_it.setForeground(QColor("#34D399"))
            self.vein_table.setItem(r_i, 4, inc_it)
