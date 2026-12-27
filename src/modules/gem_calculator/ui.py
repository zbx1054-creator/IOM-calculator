"""Ultimate Gem Calculator 2.2 PySide6 UI: Overview, Interactive Bomb Rotation, Gift Averages & Divine Chest/DLC."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from src.core.assets import AssetManager
from src.core.formatting import format_delta, format_duration, format_number, format_percent
from src.core.i18n import I18nManager
from src.core.state import AppState
from src.modules.gem_calculator.engine import (
    GemCalcParams,
    apply_overrides,
    calculate_divine_chests,
    calculate_gem_summary,
    calculate_gift_averages,
    calculate_rodys_relic_dlc,
    extract_base_params,
    load_gem_calc_data,
)
from src.ui.widgets import KpiCard, OverrideBoolRow, OverrideNumberRow, SectionCard


class GemCalculatorView(QWidget):
    def __init__(self, state: AppState, i18n: I18nManager, assets: AssetManager, parent=None) -> None:
        super().__init__(parent)
        self.state = state
        self.i18n = i18n
        self.assets = assets
        self.data = load_gem_calc_data()
        self._updating = False

        self.num_controls: dict[str, OverrideNumberRow] = {}
        self.bool_controls: dict[str, OverrideBoolRow] = {}
        self.drone_combos: dict[str, QComboBox] = {}
        self.drone_labels: dict[str, QLabel] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 14, 18, 14)
        root.setSpacing(12)

        # Header
        hdr = QHBoxLayout()
        tcol = QVBoxLayout()
        tcol.setSpacing(2)
        h1 = QLabel("宝石综合计算器 2.2")
        h1.setProperty("role", "h1")
        sub = QLabel("来源：Ultimate Gem Calculator 2.2 · 整合每小时收益、可视化炸弹循环、礼物期望、神圣宝箱重随与 Rodys Relic DLC。")
        sub.setProperty("role", "muted")
        tcol.addWidget(h1)
        tcol.addWidget(sub)
        hdr.addLayout(tcol, 1)

        self.btn_reset_mod = QPushButton("还原宝石模拟参数")
        self.btn_reset_mod.setProperty("variant", "amber")
        self.btn_reset_mod.clicked.connect(lambda: self.state.clear_overrides_by_prefix("gem."))
        hdr.addWidget(self.btn_reset_mod)
        root.addLayout(hdr)

        # Main horizontal splitter: Left 4-tab workspace | Right Simulation Parameter Panel
        splitter = QSplitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_overview_tab(), self.assets.icon("items/gem.png", 18), "综合收益")
        self.tabs.addTab(self._build_bomber_tab(), self.assets.icon("items/bop_bomb.png", 18), "炸弹循环")
        self.tabs.addTab(self._build_gifts_tab(), self.assets.icon("items/t2_items.png", 18), "礼物期望")
        self.tabs.addTab(self._build_divine_tab(), self.assets.icon("items/chest.png", 18), "神圣宝箱 / DLC")
        splitter.addWidget(self.tabs)

        self.params_panel = self._build_params_panel()
        self.params_panel.setMinimumWidth(365)
        splitter.addWidget(self.params_panel)
        splitter.setStretchFactor(0, 6)
        splitter.setStretchFactor(1, 4)
        splitter.setSizes([700, 390])
        root.addWidget(splitter, 1)

        self.state.subscribe(lambda _e: self.refresh())
        self.i18n.subscribe(self._on_i18n_change)
        self.refresh()

    # =========================================================================
    # Tab 1: Overview & Founder Tier Simulator
    # =========================================================================
    def _build_overview_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(14, 14, 14, 14)
        lay.setSpacing(12)

        # 2x2 KPI Grid
        kpi = QGridLayout()
        kpi.setSpacing(10)
        self.kpi_gems_hr = KpiCard("每小时总宝石", "-", "#22D3EE", "items/gem.png", self.assets)
        self.kpi_relics_hr = KpiCard("每小时总遗物", "-", "#A78BFA", "items/relic.png", self.assets)
        self.kpi_bat_cap = KpiCard("每小时电池扩容", "-", "#34D399", "items/bop_bomb.png", self.assets)
        self.kpi_checkin = KpiCard("建议上线周期", "-", "#F59E0B", "items/obelisk.png", self.assets)
        kpi.addWidget(self.kpi_gems_hr, 0, 0)
        kpi.addWidget(self.kpi_relics_hr, 0, 1)
        kpi.addWidget(self.kpi_bat_cap, 1, 0)
        kpi.addWidget(self.kpi_checkin, 1, 1)
        lay.addLayout(kpi)

        # Founder Tier Simulation Bar
        f_card = SectionCard("创始人等级模拟 (Founder Tier)", "可模拟升级更高创始人等级后的宝石、免费礼包与速度收益变化。")
        f_row = QHBoxLayout()
        f_row.setSpacing(10)
        f_row.addWidget(QLabel("当前等级："))
        self.cb_cur_founder = QComboBox()
        for t in self.data["founder_tiers"]:
            self.cb_cur_founder.addItem(t["name"], t["name"])
        self.cb_cur_founder.currentIndexChanged.connect(
            lambda _i: self._on_override("founder_tier", self.cb_cur_founder.currentData())
        )
        f_row.addWidget(self.cb_cur_founder)

        self.chk_sim_founder = QCheckBox("模拟更高档位：")
        self.chk_sim_founder.stateChanged.connect(
            lambda st: self._on_override("sim_founder_enabled", st != 0)
        )
        f_row.addWidget(self.chk_sim_founder)

        self.cb_tgt_founder = QComboBox()
        for t in self.data["founder_tiers"]:
            self.cb_tgt_founder.addItem(t["name"], t["name"])
        self.cb_tgt_founder.currentIndexChanged.connect(
            lambda _i: self._on_override("target_founder_tier", self.cb_tgt_founder.currentData())
        )
        f_row.addWidget(self.cb_tgt_founder)
        f_row.addStretch(1)
        f_card.body_layout.addLayout(f_row)

        self.buff_status_lbl = QLabel("")
        self.buff_status_lbl.setStyleSheet("color: #94A3B8; font-size: 12px;")
        self.buff_status_lbl.setWordWrap(True)
        f_card.body_layout.addWidget(self.buff_status_lbl)
        lay.addWidget(f_card)

        # Source Breakdown Table
        self.source_table = QTableWidget(0, 4)
        self.source_table.setHorizontalHeaderLabels(["收益 / 支出项", "每小时宝石", "每日宝石", "占比"])
        self.source_table.setAlternatingRowColors(True)
        self.source_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.source_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.source_table.verticalHeader().setVisible(False)
        sh = self.source_table.horizontalHeader()
        sh.setSectionResizeMode(0, QHeaderView.Stretch)
        for c in range(1, 4):
            sh.setSectionResizeMode(c, QHeaderView.ResizeToContents)
        lay.addWidget(self.source_table, 1)
        return w

    # =========================================================================
    # Tab 2: Interactive Bomb Rotation Editor
    # =========================================================================
    def _build_bomber_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(14, 14, 14, 14)
        lay.setSpacing(12)

        # Preset row
        p_row = QHBoxLayout()
        p_row.setSpacing(8)
        p_row.addWidget(QLabel("预设循环："))
        self.preset_combo = QComboBox()
        for pid, info in self.data["rotation_presets"].items():
            self.preset_combo.addItem(info["label_zh"], pid)
        self.preset_combo.setCurrentIndex(2)  # default_d20
        p_row.addWidget(self.preset_combo, 1)

        btn_load = QPushButton("应用此预设")
        btn_load.setProperty("variant", "primary")
        btn_load.clicked.connect(self._apply_rotation_preset)
        p_row.addWidget(btn_load)
        lay.addLayout(p_row)

        # Bomb Palette
        pal_card = SectionCard("可视化炸弹循环编辑器", "点击下方按钮追加炸弹步骤；点击序列中的任意图标可将其删除（自动保存）。")
        pal_row = QHBoxLayout()
        pal_row.setSpacing(6)
        short_names = {"gem": "宝石", "cherry": "樱桃", "battery": "电池", "d20": "D20", "founders": "创始人"}
        for bkey, binfo in self.data["bomb_types"].items():
            btn = QPushButton(f"{binfo['emoji']} +{short_names.get(bkey, binfo['zh'])}")
            btn.setToolTip(f"追加 {binfo['zh']} ({binfo['en']} · 基础冷却 {int(binfo['base_cd'])}s)")
            btn.clicked.connect(lambda _=False, k=bkey: self._append_bomb_step(k))
            pal_row.addWidget(btn)
        btn_pop = QPushButton("⌫ 退格")
        btn_pop.setProperty("variant", "ghost")
        btn_pop.clicked.connect(self._pop_bomb_step)
        pal_row.addWidget(btn_pop)
        btn_clr = QPushButton("清空")
        btn_clr.setProperty("variant", "danger")
        btn_clr.clicked.connect(self._clear_bomb_steps)
        pal_row.addWidget(btn_clr)
        pal_card.body_layout.addLayout(pal_row)

        self.rot_count_lbl = QLabel("")
        self.rot_count_lbl.setProperty("role", "muted")
        pal_card.body_layout.addWidget(self.rot_count_lbl)

        # Grid of sequence chips inside scroll area
        self.rot_scroll = QScrollArea()
        self.rot_scroll.setWidgetResizable(True)
        self.rot_scroll.setFixedHeight(190)
        self.rot_container = QWidget()
        self.rot_grid = QGridLayout(self.rot_container)
        self.rot_grid.setSpacing(4)
        self.rot_scroll.setWidget(self.rot_container)
        pal_card.body_layout.addWidget(self.rot_scroll)
        lay.addWidget(pal_card)

        # Rotation KPI strip
        rkpi = QGridLayout()
        rkpi.setSpacing(10)
        self.kpi_rot_gems = KpiCard("循环宝石产出", "-", "#22D3EE", "items/gem.png", self.assets)
        self.kpi_rot_bat = KpiCard("循环电池扩容", "-", "#34D399", "items/bop_bomb.png", self.assets)
        self.kpi_rot_fill = KpiCard("主炸弹充满周期", "-", "#F59E0B", "items/transmuter_bomb.png", self.assets)
        self.kpi_rot_counts = KpiCard("每小时炸弹充能", "-", "#A78BFA", "items/star.png", self.assets)
        rkpi.addWidget(self.kpi_rot_gems, 0, 0)
        rkpi.addWidget(self.kpi_rot_bat, 0, 1)
        rkpi.addWidget(self.kpi_rot_fill, 1, 0)
        rkpi.addWidget(self.kpi_rot_counts, 1, 1)
        lay.addLayout(rkpi)
        lay.addStretch(1)
        return w

    # =========================================================================
    # Tab 3: Gift Averages
    # =========================================================================
    def _build_gifts_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(14, 14, 14, 14)
        lay.setSpacing(12)

        gkpi = QGridLayout()
        gkpi.setSpacing(10)
        self.kpi_gift_gems = KpiCard("每份礼物期望宝石", "-", "#22D3EE", "items/gem.png", self.assets)
        self.kpi_gift_relics = KpiCard("每份礼物期望遗物", "-", "#A78BFA", "items/relic.png", self.assets)
        self.kpi_gift_mult = KpiCard("全局暴击掉落倍率", "-", "#34D399", "items/t2_items.png", self.assets)
        self.kpi_gift_rate = KpiCard("每小时 Soprano 礼物", "-", "#F59E0B", "items/star.png", self.assets)
        gkpi.addWidget(self.kpi_gift_gems, 0, 0)
        gkpi.addWidget(self.kpi_gift_relics, 0, 1)
        gkpi.addWidget(self.kpi_gift_mult, 1, 0)
        gkpi.addWidget(self.kpi_gift_rate, 1, 1)
        lay.addLayout(gkpi)

        self.gift_table = QTableWidget(0, 4)
        self.gift_table.setHorizontalHeaderLabels(["礼物奖励", "每份礼物期望", "单位", "平均几份礼物出 1 个"])
        self.gift_table.setAlternatingRowColors(True)
        self.gift_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.gift_table.verticalHeader().setVisible(False)
        gh = self.gift_table.horizontalHeader()
        gh.setSectionResizeMode(0, QHeaderView.Stretch)
        for c in range(1, 4):
            gh.setSectionResizeMode(c, QHeaderView.ResizeToContents)
        lay.addWidget(self.gift_table, 1)
        return w

    # =========================================================================
    # Tab 4: Divine Chest Reroll & Rodys Relic DLC
    # =========================================================================
    def _build_divine_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(14, 14, 14, 14)
        lay.setSpacing(12)

        # Input card
        in_card = SectionCard("神圣宝箱重随 & Rodys Relic DLC 参数", "填写遗物宝箱汇总界面左上角总箱数、右上角当前神圣数以及准备花费的宝石预算。")
        grid = QGridLayout()
        grid.setSpacing(8)
        grid.addWidget(QLabel("总遗物箱数 (Total Chests)："), 0, 0)
        self.sp_total_chests = QSpinBox()
        self.sp_total_chests.setRange(100, 10_000_000)
        self.sp_total_chests.setSingleStep(10000)
        self.sp_total_chests.setKeyboardTracking(False)
        self.sp_total_chests.valueChanged.connect(lambda v: self._on_override("total_relic_chests", int(v)))
        grid.addWidget(self.sp_total_chests, 0, 1)

        grid.addWidget(QLabel("当前神圣数 (Current Divines)："), 0, 2)
        self.sp_cur_divines = QSpinBox()
        self.sp_cur_divines.setRange(0, 123)
        self.sp_cur_divines.setKeyboardTracking(False)
        self.sp_cur_divines.valueChanged.connect(lambda v: self._on_override("current_divines", int(v)))
        grid.addWidget(self.sp_cur_divines, 0, 3)

        grid.addWidget(QLabel("预算宝石 (Gems Budget)："), 1, 0)
        self.sp_gem_budget = QDoubleSpinBox()
        self.sp_gem_budget.setRange(0, 1e10)
        self.sp_gem_budget.setDecimals(0)
        self.sp_gem_budget.setSingleStep(10000)
        self.sp_gem_budget.setKeyboardTracking(False)
        self.sp_gem_budget.valueChanged.connect(lambda v: self._on_override("reroll_gems_budget", float(v)))
        grid.addWidget(self.sp_gem_budget, 1, 1)

        self.chk_large_packs = QCheckBox("用宝石购买大型资源包 (Large Resource Packs)")
        self.chk_large_packs.stateChanged.connect(lambda st: self._on_override("purchase_large_resource_packs", st != 0))
        grid.addWidget(self.chk_large_packs, 1, 2, 1, 2)
        in_card.body_layout.addLayout(grid)
        lay.addWidget(in_card)

        # Verdict Banner
        self.verdict_frame = QFrame()
        self.verdict_frame.setProperty("banner", "reminder")
        vl = QHBoxLayout(self.verdict_frame)
        vl.setContentsMargins(12, 8, 12, 8)
        self.verdict_lbl = QLabel("")
        self.verdict_lbl.setWordWrap(True)
        self.verdict_lbl.setStyleSheet("font-weight: 600;")
        vl.addWidget(self.verdict_lbl)
        lay.addWidget(self.verdict_frame)

        # Rodys DLC KPI row
        dkpi = QGridLayout()
        dkpi.setSpacing(10)
        self.kpi_dlc_relics_day = KpiCard("每日总遗物产出", "-", "#22D3EE", "items/relic.png", self.assets)
        self.kpi_dlc_days_max = KpiCard("距满 123 神圣预计", "-", "#34D399", "items/chest.png", self.assets)
        self.kpi_dlc_gem_chest = KpiCard("单箱磁铁期望宝石", "-", "#F59E0B", "items/gem.png", self.assets)
        self.kpi_dlc_rerolls = KpiCard("预算可重随次数", "-", "#A78BFA", "items/star.png", self.assets)
        dkpi.addWidget(self.kpi_dlc_relics_day, 0, 0)
        dkpi.addWidget(self.kpi_dlc_days_max, 0, 1)
        dkpi.addWidget(self.kpi_dlc_gem_chest, 1, 0)
        dkpi.addWidget(self.kpi_dlc_rerolls, 1, 1)
        lay.addLayout(dkpi)

        # Two side-by-side tables
        tbl_row = QHBoxLayout()
        tbl_row.setSpacing(10)

        self.divine_table = QTableWidget(0, 4)
        self.divine_table.setHorizontalHeaderLabels(["目标神圣数", "单次概率", "平均重随", "平均宝石"])
        self.divine_table.setAlternatingRowColors(True)
        self.divine_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.divine_table.verticalHeader().setVisible(False)
        dh = self.divine_table.horizontalHeader()
        for c in range(4):
            dh.setSectionResizeMode(c, QHeaderView.Stretch)
        tbl_row.addWidget(self.divine_table, 1)

        self.dlc_table = QTableWidget(0, 3)
        self.dlc_table.setHorizontalHeaderLabels(["Rodys 神圣数", "精确概率", "均摊重随宝石"])
        self.dlc_table.setAlternatingRowColors(True)
        self.dlc_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.dlc_table.verticalHeader().setVisible(False)
        rh = self.dlc_table.horizontalHeader()
        for c in range(3):
            rh.setSectionResizeMode(c, QHeaderView.Stretch)
        tbl_row.addWidget(self.dlc_table, 1)

        lay.addLayout(tbl_row, 1)
        return w

    # =========================================================================
    # Right Panel: Collapsible Simulation Controls
    # =========================================================================
    def _build_params_panel(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(6, 0, 6, 12)
        lay.setSpacing(12)

        def add_num(parent_lay, fn, en_key, json_key=None, suffix="", lo=0.0, hi=1e9, dec=2, step=1.0, scale=1.0):
            c = OverrideNumberRow(self.i18n, en_key, json_key, suffix, lo, hi, dec, step, scale)
            c.valueChanged.connect(lambda v, f=fn: self._on_override(f, v))
            c.resetRequested.connect(lambda f=fn: self.state.clear_override(f"gem.{f}"))
            parent_lay.addWidget(c)
            self.num_controls[fn] = c

        def add_bool(parent_lay, fn, en_key, json_key=None):
            c = OverrideBoolRow(self.i18n, en_key, json_key)
            c.valueChanged.connect(lambda v, f=fn: self._on_override(f, v))
            c.resetRequested.connect(lambda f=fn: self.state.clear_override(f"gem.{f}"))
            parent_lay.addWidget(c)
            self.bool_controls[fn] = c

        c_bomb = SectionCard("炸弹核心参数", "自动读取 JSON，可自由模拟升级。")
        add_num(c_bomb.body_layout, "game_speed_multi", "Game Speed Multi", "game_speed_multi", "x", 0.1, 1000, 3, 0.5)
        add_num(c_bomb.body_layout, "bomb_recharge_speed", "Bomb Recharge Speed", "bomb_recharge_speed", "x", 1, 1e6, 2, 1)
        add_num(c_bomb.body_layout, "free_bomb_chance", "Free Bomb Chance", "bomb_free_chance", "%", 0, 0.95, 2, 2, 100.0)
        add_num(c_bomb.body_layout, "bomb_capacity", "Bomb Capacity", "bomb_capacity", "", 1, 1e9, 0, 1000)
        add_num(c_bomb.body_layout, "cherry_3x_chance", "Cherry Charge 3x Chance", "bomb_cherry3x_chance", "%", 0, 1, 2, 2, 100.0)
        add_num(c_bomb.body_layout, "gem_bomb_chance", "Gem Bomb Chance", None, "%", 0, 1, 2, 0.5, 100.0)
        add_num(c_bomb.body_layout, "d20_refills", "D20 Bomb Charge Refills", None, "", 1, 500, 0, 2)
        add_bool(c_bomb.body_layout, "has_10x_bomb_buff_in_json", "10x Bomb Buff Active in JSON", None)
        lay.addWidget(c_bomb)

        c_free = SectionCard("免费礼包与暴涨 (Freebies & Stonks)")
        add_num(c_free.body_layout, "freebie_gems", "Freebie Pack Gems", "freebie_gems_bonus", "", 5, 10000, 0, 1)
        add_num(c_free.body_layout, "freebie_cooldown", "Freebie Cooldown", "freebie_cooldown_seconds", "s", 10, 3600, 0, 10)
        add_num(c_free.body_layout, "freebie_jackpot_chance", "Freebie Jackpot Chance", "freebie_5x_chance", "%", 0, 1, 2, 1, 100.0)
        add_num(c_free.body_layout, "freebie_refresh_chance", "Freebie Refresh Chance", "freebie_refresh_chance", "%", 0, 0.95, 2, 1, 100.0)
        add_num(c_free.body_layout, "soprano_level", "Statue of Soprano", "statue_8_set2", "", 0, 3, 0, 1)
        add_num(c_free.body_layout, "stonks_chance", "Stonks Chance", "stonks_chance", "%", 0, 1, 2, 0.5, 100.0)
        add_num(c_free.body_layout, "stonks_multi", "Stonks Multiplier", "stonks_multi", "x", 1, 1000, 2, 0.5)
        add_num(c_free.body_layout, "super_stonks_chance", "Super Stonks Chance", "super_stonks_chance", "%", 0, 1, 2, 1, 100.0)
        add_num(c_free.body_layout, "super_stonks_multi", "Super Stonks Multiplier", "super_stonks_multi", "x", 2, 1000, 2, 0.5)
        lay.addWidget(c_free)

        c_dr = SectionCard(
            "无人机搭配与供油 (Drone Loadout)",
            "可随时手动自由切换搭配（不受真实模式锁定限制）；初始值来自 JSON，点右上角可一键还原。",
        )
        btn_sync_dr = QPushButton("同步 JSON")
        btn_sync_dr.setProperty("variant", "ghost")
        btn_sync_dr.setToolTip("将 3 架无人机的装备与供油状态还原为导入 JSON 时的状态")
        btn_sync_dr.clicked.connect(self._reset_drones_to_json)
        c_dr.header_layout.addWidget(btn_sync_dr)

        for dkey, dtitle in (
            ("bear", "熊无人机 (Bear)"),
            ("frogger", "青蛙无人机 (Frogger)"),
            ("elixir", "药剂无人机 (Elixir)"),
        ):
            drow = QHBoxLayout()
            drow.setSpacing(6)
            dlbl = QLabel(dtitle)
            dlbl.setWordWrap(True)
            drow.addWidget(dlbl, 1)
            dcb = QComboBox()
            dcb.addItem("未装备", "off")
            dcb.addItem("已装备（不供油）", "equipped")
            dcb.addItem("已装备 + 供油", "fueled")
            dcb.setMinimumWidth(134)
            dcb.currentIndexChanged.connect(
                lambda _i, dk=dkey, box=dcb: self._on_drone_mode_changed(dk, str(box.currentData()))
            )
            drow.addWidget(dcb)
            c_dr.body_layout.addLayout(drow)
            self.drone_labels[dkey] = dlbl
            self.drone_combos[dkey] = dcb

        self.drone_analysis_lbl = QLabel("")
        self.drone_analysis_lbl.setWordWrap(True)
        self.drone_analysis_lbl.setStyleSheet(
            "color: #CBD5E1; font-size: 11px; background-color: #101521; "
            "border: 1px solid #243044; border-radius: 6px; padding: 7px 9px;"
        )
        c_dr.body_layout.addWidget(self.drone_analysis_lbl)
        lay.addWidget(c_dr)

        c_lb = SectionCard("战利品虫配置")
        add_num(c_lb.body_layout, "lootbug_spawn_rate", "Lootbug Spawn Rate", "lootbug_spawn_rate", "x", 1, 1000, 2, 0.5)
        add_num(c_lb.body_layout, "lootbug_loot_multi", "Lootbug Loot Multi", "lootbug_loot_multi", "x", 1, 1000, 2, 0.25)
        add_num(c_lb.body_layout, "lootbug_golden_chance", "Golden Lootbug Chance", "lootbug_golden_chance", "%", 0, 1, 2, 2, 100.0)
        add_num(c_lb.body_layout, "lootbug_cost_reduction", "Lootbug Gem Cost Reduction", "lootbug_gem_cost_reduction", "", 0, 15, 0, 1)
        add_bool(c_lb.body_layout, "buy_relic_chests", "Buy Paid Relic Chests", None)
        add_bool(c_lb.body_layout, "buy_10x_bomb", "Buy Paid 10x Bomb Recharge", None)
        add_bool(c_lb.body_layout, "buy_2x_speed", "Buy Paid 2x Game Speed", None)
        add_bool(c_lb.body_layout, "buy_arch_seconds", "Buy Paid Arch Seconds", None)
        add_bool(c_lb.body_layout, "buy_fish_ticks", "Buy Paid Fish Ticks", None)
        lay.addWidget(c_lb)

        c_st = SectionCard("礼物贴纸数量 (Gift Stickers)")
        add_num(c_st.body_layout, "sticker_gems", "Gems Sticker", "stickers_array[0]", "", 0, 200, 0, 1)
        add_num(c_st.body_layout, "sticker_relics", "Relics Sticker", "stickers_array[1]", "", 0, 200, 0, 1)
        add_num(c_st.body_layout, "sticker_fuel", "Fuel Sticker", "stickers_array[2]", "", 0, 200, 0, 1)
        add_num(c_st.body_layout, "sticker_skill_bits", "Skill Bits Sticker", "stickers_array[3]", "", 0, 200, 0, 1)
        add_num(c_st.body_layout, "sticker_cherry", "Cherry Charges Sticker", "stickers_array[4]", "", 0, 200, 0, 1)
        add_num(c_st.body_layout, "sticker_sushi", "Sushi Sticker", "stickers_array[5]", "", 0, 200, 0, 1)
        lay.addWidget(c_st)

        lay.addStretch(1)
        scroll.setWidget(inner)
        return scroll

    # =========================================================================
    # Rotation persistence helpers
    # =========================================================================
    def _get_rotation(self) -> list[str]:
        saved = self.state.get_manual("gem_rotation")
        if isinstance(saved, list):
            return list(saved)
        return list(self.data["rotation_presets"]["default_d20"]["sequence"])

    def _set_rotation(self, seq: list[str]) -> None:
        self.state.set_manual("gem_rotation", list(seq))

    def _apply_rotation_preset(self) -> None:
        pid = self.preset_combo.currentData()
        if pid in self.data["rotation_presets"]:
            self._set_rotation(self.data["rotation_presets"][pid]["sequence"])

    def _append_bomb_step(self, bkey: str) -> None:
        seq = self._get_rotation()
        if len(seq) < 80:
            seq.append(bkey)
            self._set_rotation(seq)

    def _pop_bomb_step(self) -> None:
        seq = self._get_rotation()
        if seq:
            seq.pop()
            self._set_rotation(seq)

    def _remove_bomb_at(self, idx: int) -> None:
        seq = self._get_rotation()
        if 0 <= idx < len(seq):
            seq.pop(idx)
            self._set_rotation(seq)

    def _clear_bomb_steps(self) -> None:
        self._set_rotation([])

    def _rebuild_rotation_chips(self, seq: list[str]) -> None:
        while self.rot_grid.count():
            it = self.rot_grid.takeAt(0)
            w = it.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        btypes = self.data["bomb_types"]
        cols = 14
        for idx, bk in enumerate(seq):
            info = btypes.get(bk, {"emoji": "?", "zh": bk, "en": bk})
            btn = QPushButton(f"{info['emoji']}")
            btn.setFixedSize(36, 30)
            btn.setToolTip(f"第 {idx+1} 步：{info['zh']} ({info['en']})\n点击移除此步")
            btn.clicked.connect(lambda _=False, i=idx: self._remove_bomb_at(i))
            self.rot_grid.addWidget(btn, idx // cols, idx % cols)
        if seq:
            self.rot_count_lbl.setText(f"当前循环共 {len(seq)} 步（最多 80 步，点击单个图标即可删除）")
        else:
            self.rot_count_lbl.setText("当前循环已清空（0 步）· 点击上方炸弹按钮自由编排，或选择预设后点击「应用此预设」")

    # =========================================================================
    # State sync & Refresh
    # =========================================================================
    def _on_drone_mode_changed(self, drone_key: str, mode: str) -> None:
        if self._updating:
            return
        base = extract_base_params(self.state, self.data)
        eq = mode in ("equipped", "fueled")
        fl = mode == "fueled"
        self._updating = True
        self.state.set_override(f"gem.{drone_key}_equipped", eq, base_value=getattr(base, f"{drone_key}_equipped"))
        self.state.set_override(f"gem.{drone_key}_fueled", fl, base_value=getattr(base, f"{drone_key}_fueled"))
        self._updating = False
        self.refresh()

    def _reset_drones_to_json(self) -> None:
        self._updating = True
        for dk in ("bear", "frogger", "elixir"):
            self.state.clear_override(f"gem.{dk}_equipped")
            self.state.clear_override(f"gem.{dk}_fueled")
        self._updating = False
        self.refresh()

    def _on_override(self, field_name: str, val) -> None:
        if self._updating:
            return
        if field_name == "founder_tier" and not self.state.is_simulation_mode:
            self.state.set_iap("founder_tier", str(val))
            return
        base = extract_base_params(self.state, self.data)
        bval = getattr(base, field_name)
        if isinstance(bval, int) and not isinstance(bval, bool):
            val = int(round(val))
        self.state.set_override(f"gem.{field_name}", val, base_value=bval)

    def _on_i18n_change(self) -> None:
        for c in self.num_controls.values():
            c.refresh_text()
        for c in self.bool_controls.values():
            c.refresh_text()
        self.refresh()

    def refresh(self) -> None:
        self._updating = True
        base = extract_base_params(self.state, self.data)
        eff = apply_overrides(base, self.state)
        ov_count = self.state.count_overrides("gem.")

        self.btn_reset_mod.setVisible(ov_count > 0)
        self.btn_reset_mod.setText(f"还原宝石模拟参数 ({ov_count})")

        # Sync right panel controls
        sim = self.state.is_simulation_mode
        for fn, ctrl in self.num_controls.items():
            _, is_ov = self.state.get_effective(f"gem.{fn}", getattr(base, fn))
            real_base = float(self.state.get_reality(f"gem.{fn}", getattr(base, fn)))
            ctrl.set_values(float(getattr(eff, fn)), real_base, is_ov)
            ctrl.set_mode_locked(sim)
        for fn, ctrl in self.bool_controls.items():
            _, is_ov = self.state.get_effective(f"gem.{fn}", getattr(base, fn))
            ctrl.set_values(bool(getattr(eff, fn)), is_ov)
            ctrl.set_mode_locked(sim)

        # Sync 3-state Drone Loadout selectors (always editable)
        drone_meta = [
            ("bear", "熊无人机", "Bear", eff.bear_equipped, eff.bear_fueled, eff.bear_suit_level, eff.bear_fuel_grade),
            ("frogger", "青蛙无人机", "Frogger", eff.frogger_equipped, eff.frogger_fueled, eff.frogger_suit_level, eff.frogger_fuel_grade),
            ("elixir", "药剂无人机", "Elixir", eff.elixir_equipped, eff.elixir_fueled, eff.elixir_suit_level, eff.elixir_fuel_grade),
        ]
        for dk, zh_n, en_n, eq, fl, slv, flv in drone_meta:
            name_txt = en_n if self.i18n.mode == I18nManager.MODE_EN else zh_n
            self.drone_labels[dk].setText(f"{name_txt}  <span style='color:#94A3B8;font-size:11px;'>(服{slv}·油{flv})</span>")
            self.drone_labels[dk].setToolTip(f"{zh_n} ({en_n})\n服装等级：Lv.{slv} ｜ 燃料等级：Lv.{flv}")
            mode_val = "fueled" if (eq and fl) else ("equipped" if eq else "off")
            cb = self.drone_combos[dk]
            idx = cb.findData(mode_val)
            if idx >= 0 and cb.currentIndex() != idx:
                cb.setCurrentIndex(idx)

        # Sync Founder & Divine inputs
        ci = self.cb_cur_founder.findData(eff.founder_tier)
        if ci >= 0 and self.cb_cur_founder.currentIndex() != ci:
            self.cb_cur_founder.setCurrentIndex(ci)
        if self.chk_sim_founder.isChecked() != eff.sim_founder_enabled:
            self.chk_sim_founder.setChecked(eff.sim_founder_enabled)
        ti = self.cb_tgt_founder.findData(eff.target_founder_tier)
        if ti >= 0 and self.cb_tgt_founder.currentIndex() != ti:
            self.cb_tgt_founder.setCurrentIndex(ti)
        self.cb_tgt_founder.setEnabled(eff.sim_founder_enabled)

        if self.sp_total_chests.value() != int(eff.total_relic_chests):
            self.sp_total_chests.setValue(int(eff.total_relic_chests))
        if self.sp_cur_divines.value() != int(eff.current_divines):
            self.sp_cur_divines.setValue(int(eff.current_divines))
        if abs(self.sp_gem_budget.value() - float(eff.reroll_gems_budget)) > 1e-6:
            self.sp_gem_budget.setValue(float(eff.reroll_gems_budget))
        if self.chk_large_packs.isChecked() != bool(eff.purchase_large_resource_packs):
            self.chk_large_packs.setChecked(bool(eff.purchase_large_resource_packs))
        self._updating = False

        seq = self._get_rotation()
        self._rebuild_rotation_chips(seq)

        res = calculate_gem_summary(eff, seq, self.data)
        base_res = calculate_gem_summary(base, seq, self.data) if ov_count > 0 else res
        n = self.state.notation

        # Per-drone marginal impact breakdown (compared against turning that single drone off)
        def _drone_delta_html(label: str, dkey: str, test_fueled: bool) -> str:
            p_off = GemCalcParams(**eff.__dict__)
            setattr(p_off, f"{dkey}_equipped", False)
            setattr(p_off, f"{dkey}_fueled", False)
            p_on = GemCalcParams(**eff.__dict__)
            setattr(p_on, f"{dkey}_equipped", True)
            setattr(p_on, f"{dkey}_fueled", test_fueled)
            r_off = calculate_gem_summary(p_off, seq, self.data)
            r_on = calculate_gem_summary(p_on, seq, self.data)
            dg = r_on.total_gems_per_hour - r_off.total_gems_per_hour
            dr = r_on.total_relics_per_hour - r_off.total_relics_per_hour
            df = r_on.drone_fuel_gem_cost - r_off.drone_fuel_gem_cost
            col = "#34D399" if dg >= 0 else "#FB7185"
            sign = "+" if dg >= 0 else ""
            extra = f" · 遗物 +{format_number(dr, n, 1)}/h" if dr > 0.05 else ""
            fuel_txt = f"（油 -{format_number(df, n, 1)}/h）" if df > 0.05 else "（0 耗油）"
            return f"<b>{label}</b>：<span style='color:{col};font-weight:700;'>{sign}{format_number(dg, n, 1)} 💎/h</span>{extra} {fuel_txt}"

        self.drone_analysis_lbl.setText(
            f"当前无人机总耗油：<b style='color:#FB7185;'>-{format_number(res.drone_fuel_gem_cost, n, 1)} 💎/h</b><br>"
            + _drone_delta_html("熊(供油)", "bear", True) + "<br>"
            + _drone_delta_html("青蛙(供油)", "frogger", True) + "<br>"
            + _drone_delta_html("药剂(不供油)", "elixir", False) + "<br>"
            + _drone_delta_html("药剂(供油)", "elixir", True)
            + "<br><span style='color:#94A3B8;'>注：若某机显示负宝石，是因为燃料耗钻（及熊机增加的付费虫开销）高于其带来的炸弹/虫收益，此时可改选不供油或未装备。</span>"
        )

        # --- Tab 1: Overview ---
        self.kpi_gems_hr.set_value(
            f"{format_number(res.total_gems_per_hour, n)} /h",
            f"每日 {format_number(res.total_gems_per_day, n)} 宝石",
            format_delta(res.total_gems_per_hour, base_res.total_gems_per_hour) if ov_count > 0 else "",
            res.total_gems_per_hour >= base_res.total_gems_per_hour,
        )
        self.kpi_relics_hr.set_value(
            f"{format_number(res.total_relics_per_hour, n)} /h",
            f"每日 {format_number(res.total_relics_per_day, n)} 遗物",
            format_delta(res.total_relics_per_hour, base_res.total_relics_per_hour) if ov_count > 0 else "",
            res.total_relics_per_hour >= base_res.total_relics_per_hour,
        )
        self.kpi_bat_cap.set_value(
            f"+{format_number(res.battery_cap_per_hour, n)} /h",
            f"每日 +{format_number(res.battery_cap_per_day, n)} · 道具箱 {format_number(res.item_chests_per_hour, n)}/h",
            format_delta(res.battery_cap_per_hour, base_res.battery_cap_per_hour) if ov_count > 0 else "",
            res.battery_cap_per_hour >= base_res.battery_cap_per_hour,
        )
        self.kpi_checkin.set_value(
            format_duration(res.timer_check_in_min * 60.0),
            f"虫 {format_duration(res.timer_lootbugs_min*60)} · 礼包 {format_duration(res.timer_freebies_min*60)} · 炸弹 {format_duration(res.timer_main_bombs_min*60)}",
        )
        gs_sustain = "已自维持 ✓" if res.buff_2x_speed_net_min_per_hr >= 0 else f"缺口 {res.buff_2x_speed_net_min_per_hr:.1f} 分钟/h"
        self.buff_status_lbl.setText(
            f"⚡ 2x 游戏速度：{gs_sustain}（净余量 {res.buff_2x_speed_net_min_per_hr:+.1f} min/h）   |   "
            f"💣 10x 炸弹充能覆盖：{res.buff_10x_bomb_min_per_hr:.1f} min/h   |   "
            f"🎁 Soprano 礼物：{res.gifts_per_hour:.2f} 个/h"
        )

        self.source_table.setRowCount(len(res.source_shares))
        for i, (label, val_hr, share) in enumerate(res.source_shares):
            self.source_table.setItem(i, 0, QTableWidgetItem(label))
            it_hr = QTableWidgetItem(f"{'+' if val_hr > 0 else ''}{format_number(val_hr, n)}")
            it_hr.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            it_hr.setForeground(QColor("#34D399") if val_hr >= 0 else QColor("#FB7185"))
            self.source_table.setItem(i, 1, it_hr)

            it_day = QTableWidgetItem(f"{'+' if val_hr > 0 else ''}{format_number(val_hr * 24.0, n)}")
            it_day.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.source_table.setItem(i, 2, it_day)

            it_sh = QTableWidgetItem(format_percent(share, 1) if val_hr >= 0 else "-")
            it_sh.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.source_table.setItem(i, 3, it_sh)

        # --- Tab 2: Bomb Rotation KPIs ---
        br = res.bomb_rotation
        self.kpi_rot_gems.set_value(f"{format_number(br.gems_per_hour, n)} /h", f"每日 {format_number(br.gems_per_hour*24, n)} 宝石")
        self.kpi_rot_bat.set_value(f"+{format_number(br.battery_cap_per_hour, n)} /h", f"每日 +{format_number(br.battery_cap_per_hour*24, n)} 容量")
        self.kpi_rot_fill.set_value(format_duration(br.main_fill_minutes * 60.0), f"容量上限 {format_number(eff.bomb_capacity, n, 0)}")
        self.kpi_rot_counts.set_value(
            f"{format_number(br.gem_bombs_per_hour, n, 0)} 💎/h",
            f"🍒{format_number(br.cherry_bombs_per_hour, n, 0)} · 🔋{format_number(br.battery_bombs_per_hour, n, 0)} · 🎲{format_number(br.d20_bombs_per_hour, n, 0)}",
        )

        # --- Tab 3: Gift Averages ---
        gifts = calculate_gift_averages(eff, self.data)
        g_gems = next((r.avg_per_gift for r in gifts.rows if r.reward_en == "Gems"), 0.0)
        g_relics = next((r.avg_per_gift for r in gifts.rows if r.reward_en == "Relic Chest"), 0.0)
        self.kpi_gift_gems.set_value(format_number(g_gems, n, 1), f"贴纸倍率 {1.0 + min(0.005*eff.sticker_gems, 0.75)*10:.2f}x")
        self.kpi_gift_relics.set_value(format_number(g_relics, n, 1), f"方尖碑 Lv.{eff.obelisk_level}")
        self.kpi_gift_mult.set_value(f"{gifts.drop_multiplier:.5f}x", f"基础单格 {format_percent(gifts.base_slot_chance, 2)}")
        self.kpi_gift_rate.set_value(f"{res.gifts_per_hour:.2f} /h", f"每日约 {res.gifts_per_hour*24:.1f} 份礼物")

        self.gift_table.setRowCount(len(gifts.rows))
        for i, gr in enumerate(gifts.rows):
            lbl = self.i18n.text(gr.reward_zh, gr.reward_en, category="item")
            if self.i18n.mode == I18nManager.MODE_ZH_EN and self.i18n.expanded_categories.get("item", True):
                lbl = f"{gr.reward_zh} ({gr.reward_en})"
            elif self.i18n.mode == I18nManager.MODE_EN:
                lbl = gr.reward_en
            it_n = QTableWidgetItem(lbl)
            it_n.setToolTip(f"游戏英文原名：{gr.reward_en}")
            self.gift_table.setItem(i, 0, it_n)

            it_a = QTableWidgetItem(format_number(gr.avg_per_gift, n, 3 if gr.avg_per_gift < 10 else 2))
            it_a.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            it_a.setForeground(QColor("#22D3EE"))
            self.gift_table.setItem(i, 1, it_a)

            it_u = QTableWidgetItem(gr.unit)
            it_u.setTextAlignment(Qt.AlignCenter)
            self.gift_table.setItem(i, 2, it_u)

            exp_txt = "-" if gr.expected_gifts_per_one <= 0 else ("< 1" if gr.expected_gifts_per_one < 0.1 else format_number(gr.expected_gifts_per_one, n, 2 if gr.expected_gifts_per_one < 10 else 1))
            it_e = QTableWidgetItem(exp_txt)
            it_e.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.gift_table.setItem(i, 3, it_e)

        # --- Tab 4: Divine Chest & Rodys Relic DLC ---
        div = calculate_divine_chests(eff.total_relic_chests, eff.current_divines, eff.reroll_gems_budget, self.data)
        dlc = calculate_rodys_relic_dlc(eff, res, self.data)

        banner_map = {"go": ("success", "#6EE7B7"), "borderline": ("reminder", "#FDE68A"), "skip": ("warning", "#FDA4AF")}
        btype, bcol = banner_map[div.verdict_code]
        self.verdict_frame.setProperty("banner", btype)
        self.verdict_frame.style().unpolish(self.verdict_frame)
        self.verdict_frame.style().polish(self.verdict_frame)
        self.verdict_lbl.setStyleSheet(f"font-weight: 600; color: {bcol};")
        self.verdict_lbl.setText(div.verdict_en if self.i18n.mode == I18nManager.MODE_EN else div.verdict_zh)

        self.kpi_dlc_relics_day.set_value(format_number(dlc.total_relics_per_day, n, 1), "含资源包转化" if eff.purchase_large_resource_packs else "不含资源包")
        days_txt = f"{dlc.days_until_max_divines:.0f} 天" if dlc.days_until_max_divines < 1e6 else "∞"
        self.kpi_dlc_days_max.set_value(days_txt, f"还差 {format_number(dlc.relics_until_max_divines, n, 1)} 遗物")
        self.kpi_dlc_gem_chest.set_value(f"{dlc.gem_per_chest:.3f}", f"每箱 {dlc.bombs_per_chest:.2f} 炸弹")
        self.kpi_dlc_rerolls.set_value(f"{div.rerolls_available:,} 次", f"冲 {div.next_target} 神圣概率 {format_percent(div.next_budget_prob, 1)}")

        # Show focused window around current_divines (current-4 .. current+10)
        start_k = max(1, eff.current_divines - 4)
        vis_div = [r for r in div.table if start_k <= r.target_divines <= eff.current_divines + 10]
        self.divine_table.setRowCount(len(vis_div))
        for i, row in enumerate(vis_div):
            is_next = row.target_divines == div.next_target
            t_it = QTableWidgetItem(f"{row.target_divines}" + (" ★" if is_next else ""))
            if is_next:
                t_it.setForeground(QColor("#F59E0B"))
                t_it.setToolTip("当前下一目标档位 (current + 1)")
            self.divine_table.setItem(i, 0, t_it)

            p_it = QTableWidgetItem(format_percent(row.one_roll_prob, 4))
            p_it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.divine_table.setItem(i, 1, p_it)

            r_it = QTableWidgetItem(f"{row.avg_rolls_needed:,}" if row.avg_rolls_needed else "-")
            r_it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.divine_table.setItem(i, 2, r_it)

            g_it = QTableWidgetItem(format_number(row.gems_needed, n, 1) if row.gems_needed else "-")
            g_it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.divine_table.setItem(i, 3, g_it)

        self.dlc_table.setRowCount(len(dlc.odds_table[:18]))
        for i, (dc, odd, avg_c) in enumerate(dlc.odds_table[:18]):
            self.dlc_table.setItem(i, 0, QTableWidgetItem(str(dc)))
            o_it = QTableWidgetItem(format_percent(odd, 3))
            o_it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.dlc_table.setItem(i, 1, o_it)
            c_it = QTableWidgetItem(format_number(avg_c, n, 1))
            c_it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.dlc_table.setItem(i, 2, c_it)
