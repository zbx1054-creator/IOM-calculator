"""PySide6 UI view for Let's Go Fishing V3.3.3."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox,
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
from src.modules.fishing.engine import (
    build_effective_inputs,
    compute_fishing,
    load_fishing_data,
)
from src.ui.widgets import KpiCard, OverrideBoolRow, OverrideNumberRow, SectionCard


CARD_TIER_NAMES = {0: "无卡", 1: "基础", 2: "镀金", 3: "多彩", 4: "地狱"}
TRIBUTE_NAMES = {0: "未捕获", 1: "已捕获", 2: "献祭 1 完成", 3: "献祭 2 全满"}


def _parse_num(text: str, fallback: float) -> float:
    raw = (text or "").strip().replace(",", "").replace(" ", "")
    if not raw:
        return fallback
    sufs = {"k": 1e3, "m": 1e6, "b": 1e9, "t": 1e12, "qa": 1e15, "qi": 1e18}
    low = raw.lower()
    for suf, mul in sorted(sufs.items(), key=lambda kv: -len(kv[0])):
        if low.endswith(suf) and len(low) > len(suf):
            try:
                return float(low[:-len(suf)]) * mul
            except ValueError:
                return fallback
    try:
        return float(raw)
    except ValueError:
        return fallback


class FishingView(QWidget):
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
        self.data = load_fishing_data()
        self._updating = False

        self.num_controls: dict[str, OverrideNumberRow] = {}
        self.bool_controls: dict[str, OverrideBoolRow] = {}
        self._upg_spins: list[QSpinBox] = []
        self._enh_spins: list[QSpinBox] = []
        self._skill_spins: list[QSpinBox] = []

        self._build_ui()
        self.state.subscribe(self._on_state_event)
        self.i18n.subscribe(self._on_i18n_changed)
        self.refresh()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        hdr = QHBoxLayout()
        col = QVBoxLayout()
        col.setSpacing(2)
        title = QLabel("钓鱼模拟与规划 (Let's Go Fishing)")
        title.setProperty("role", "h1")
        sub = QLabel("自动解析钓鱼升级、宝石强化、技能树与 55 张鱼类卡牌；实时排行性价比、估算刷鱼/卡牌/寿司耗时与传说鱼献祭总账。")
        sub.setProperty("role", "muted")
        col.addWidget(title)
        col.addWidget(sub)
        hdr.addLayout(col, 1)

        self.override_badge = QLabel("")
        self.override_badge.setProperty("role", "badge_override")
        self.override_badge.setVisible(False)
        hdr.addWidget(self.override_badge)

        reset_btn = QPushButton("重置本模块模拟")
        reset_btn.setProperty("variant", "ghost")
        reset_btn.clicked.connect(lambda: self.state.clear_overrides_by_prefix("fish."))
        hdr.addWidget(reset_btn)
        root.addLayout(hdr)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_upgrades_tab(), "Obefish 升级排行")
        self.tabs.addTab(self._build_enhances_tab(), "宝石强化与技能树")
        self.tabs.addTab(self._build_farming_tab(), "刷鱼、卡牌与寿司")
        self.tabs.addTab(self._build_legendary_tab(), "传说鱼与宝石总账")
        splitter.addWidget(self.tabs)

        # Right panel
        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_scroll.setMinimumWidth(385)
        right_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        rpanel = QWidget()
        rlay = QVBoxLayout(rpanel)
        rlay.setContentsMargins(6, 0, 8, 12)
        rlay.setSpacing(12)

        g1 = SectionCard("船坞与活跃配置", "所选船坞决定升级增幅评估及 T2 船坞加成是否生效。")
        self.dock_combo = QComboBox()
        self._populate_dock_combo(self.dock_combo)
        self.dock_combo.currentIndexChanged.connect(self._on_dock_changed)
        self._add_combo_row(g1, "当前活跃船坞", self.dock_combo)
        self._add_num(g1, "gems_per_hour", "Gems Per Hour (Fishing)", None, minimum=0, maximum=1e7, decimals=0, step=500)
        self._add_num(g1, "active_playtime_hrs", "Active Playtime (h/day)", None, minimum=0, maximum=24, decimals=1, step=1)
        self._add_bool(g1, "elixir_3x_tick", "Elixir 3x Fishing Tick", "lootbug_and_elixir_uptime_array", allow_reality_edit=True)
        self._add_bool(g1, "angler_equipped", "Angler Drone Fueled", "is_drone_angler_equipped_and_fueled", allow_reality_edit=True)
        self._add_bool(g1, "pike_active", "Pike Item Active", "item_uptime_array", allow_reality_edit=True)
        self._add_num(g1, "forbidden_sushi_bonus", "Forbidden Sushi Ticks", None, minimum=0, maximum=10, decimals=0, step=1, cap=10)
        rlay.addWidget(g1)

        g2 = SectionCard("关键外部加成与内购包", "紫色【手动】项由账号永久保存；其余全部自动读取 JSON，满/未满自动标色。")
        self._add_bool(g2, "iap_fish_bundle", "Fish Bundle (+10% 3x Tick)", None)
        self._add_bool(g2, "iap_poly_vp", "[IAP] Poly Potency VP", None)
        self._add_bool(g2, "iap_leg_hauler", "Legendary Hauler Bundle", None)
        self._add_bool(g2, "iap_halfway", "Halfway Package (+10% Rod)", None)
        self._add_bool(g2, "gild_craft", "Gilded Statue of Craftmanship", "statue_0_set2")
        self._add_bool(g2, "plat_craft", "Platinum Statue of Craftmanship", "statue_0_set2")
        self._add_bool(g2, "bh10_unlocked", "Black Hole 10 (T2 Power)", "black_hole_level")
        self._add_bool(g2, "abyss_t1_done", "Abyss Tribute 1 (-10% Ticks)", "fishing_legendary_tribute_levels_array")
        self._add_bool(g2, "challenge_shiny_10", "Challenge Shiny Multi +10%", "challenge_upgrades_array")
        self._add_bool(g2, "dr_cool_skin", "Mr Nibbles Dr Cool Skin", "pet_skin_set_a_array")
        self._add_num(g2, "mr_nibbles_lvl", "Mr Nibbles Level", "pet_array", minimum=0, maximum=30, decimals=0, step=1, cap=25)
        self._add_num(g2, "mr_nibbles_quest", "Mr Nibbles Quest", "pet_quest_array", minimum=0, maximum=20, decimals=0, step=1, cap=11)
        self._add_num(g2, "cetus_lvl", "Cetus Star Level", "stars_star_level_array", minimum=0, maximum=60, decimals=0, step=1, cap=32)
        self._add_num(g2, "ss_fish_mult", "Super Star Fish Multi Lvl", "stars_super_star_upgrades_array", minimum=0, maximum=30, decimals=0, step=1, cap=15)
        self._add_num(g2, "ws_drone_power", "Workshop Fishing Drone Power", "workshop_array", minimum=0, maximum=60, decimals=0, step=1, cap=52)
        self._add_num(g2, "ws_sushi_ticks", "Workshop Sushi Ticks", "workshop_array", minimum=0, maximum=60, decimals=0, step=1, cap=42)
        self._add_num(g2, "relic_5x_tick", "Fishing Ticks 5x Relic", "relics_array", minimum=0, maximum=30, decimals=0, step=1, cap=21)
        self._add_num(g2, "game_speed", "Game Speed Multi", "game_speed_multi", minimum=0.1, maximum=500, decimals=2, step=0.2)
        rlay.addWidget(g2)

        rlay.addStretch(1)
        right_scroll.setWidget(rpanel)
        splitter.addWidget(right_scroll)
        splitter.setSizes([700, 410])
        root.addWidget(splitter, 1)

    def _build_upgrades_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(10, 12, 10, 10)
        lay.setSpacing(10)

        kgrid = QGridLayout()
        kgrid.setSpacing(10)
        self.kpi_rod = KpiCard("钓竿战力 (Rod Power)", "-", "#22D3EE", "items/fish.png", self.assets)
        self.kpi_drones = KpiCard("钓鱼无人机 / 总战力", "-", "#38BDF8")
        self.kpi_ticks = KpiCard("每小时有效跳动 (Ticks/h)", "-", "#A855F7", "items/sushi.png", self.assets)
        self.kpi_income = KpiCard("鱼类收益 / 闪光倍率", "-", "#10B981")
        kgrid.addWidget(self.kpi_rod, 0, 0)
        kgrid.addWidget(self.kpi_drones, 0, 1)
        kgrid.addWidget(self.kpi_ticks, 1, 0)
        kgrid.addWidget(self.kpi_income, 1, 1)
        lay.addLayout(kgrid)

        n = len(self.data["upgrades"])
        self.upg_table = QTableWidget(n, 7)
        self.upg_table.setHorizontalHeaderLabels(["🏆", "钓鱼升级项", "当前等级", "等级/上限", "下级增幅", "下级消耗 (鱼类)", "预计耗时"])
        self.upg_table.verticalHeader().setVisible(False)
        self.upg_table.setAlternatingRowColors(True)
        self.upg_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.upg_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.upg_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Fixed)
        self.upg_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.upg_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.upg_table.horizontalHeader().setSectionResizeMode(5, QHeaderView.Stretch)
        self.upg_table.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeToContents)
        self.upg_table.setColumnWidth(2, 82)

        for i, u in enumerate(self.data["upgrades"]):
            self.upg_table.setRowHeight(i, 36)
            sp = QSpinBox()
            sp.setRange(0, int(u["max_level"]))
            sp.setFixedHeight(28)
            sp.setAlignment(Qt.AlignRight)
            sp.setKeyboardTracking(False)
            sp.valueChanged.connect(lambda v, idx=i: self._on_upg_changed(idx, v))
            self._upg_spins.append(sp)
            self.upg_table.setCellWidget(i, 2, sp)

        lay.addWidget(self.upg_table, 1)
        return w

    def _build_enhances_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(10, 12, 10, 10)
        lay.setSpacing(10)

        kgrid = QGridLayout()
        kgrid.setSpacing(10)
        self.kpi_gem_enh = KpiCard("宝石强化已花 / 总需", "-", "#F59E0B", "items/gem.png", self.assets)
        self.kpi_gem_gt = KpiCard("镀金与传说献祭宝石", "-", "#22D3EE", "items/gem.png", self.assets)
        self.kpi_gem_st = KpiCard("钓鱼技能树宝石", "-", "#A855F7")
        self.kpi_gem_all = KpiCard("钓鱼全满总宝石进度", "-", "#10B981")
        kgrid.addWidget(self.kpi_gem_enh, 0, 0)
        kgrid.addWidget(self.kpi_gem_gt, 0, 1)
        kgrid.addWidget(self.kpi_gem_st, 1, 0)
        kgrid.addWidget(self.kpi_gem_all, 1, 1)
        lay.addLayout(kgrid)

        n_enh = len(self.data["enhances"])
        n_sk = len(self.data["skill_nodes"])
        self.enh_table = QTableWidget(n_enh + n_sk, 7)
        self.enh_table.setHorizontalHeaderLabels(["🏆", "类型", "宝石强化 / 技能节点", "当前等级", "等级/上限", "下级增幅", "下级宝石 / 耗时"])
        self.enh_table.verticalHeader().setVisible(False)
        self.enh_table.setAlternatingRowColors(True)
        self.enh_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.enh_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.enh_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.enh_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Fixed)
        self.enh_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.enh_table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeToContents)
        self.enh_table.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeToContents)
        self.enh_table.setColumnWidth(3, 86)

        for i, e in enumerate(self.data["enhances"]):
            self.enh_table.setRowHeight(i, 36)
            sp = QSpinBox()
            sp.setRange(0, int(e["max_level"]))
            sp.setFixedHeight(28)
            sp.setAlignment(Qt.AlignRight)
            sp.setKeyboardTracking(False)
            sp.valueChanged.connect(lambda v, idx=i: self._on_enh_changed(idx, v))
            self._enh_spins.append(sp)
            self.enh_table.setCellWidget(i, 3, sp)

        for j, sk in enumerate(self.data["skill_nodes"]):
            r = n_enh + j
            self.enh_table.setRowHeight(r, 36)
            sp = QSpinBox()
            sp.setRange(0, int(sk["max_level"]))
            sp.setFixedHeight(28)
            sp.setAlignment(Qt.AlignRight)
            sp.setKeyboardTracking(False)
            sp.valueChanged.connect(lambda v, k=sk["key"]: self._on_skill_changed(k, v))
            self._skill_spins.append(sp)
            self.enh_table.setCellWidget(r, 3, sp)

        lay.addWidget(self.enh_table, 1)
        return w

    def _build_farming_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(10, 12, 10, 10)
        lay.setSpacing(10)

        # Zenith Fish & Sushi Target Calculator
        zcard = SectionCard("目标鱼类与寿司消耗计算器", "输入目标鱼种、当前拥有量与目标需求量（支持 k/m/b），自动计算所需时间与寿司份数。")
        zrow = QHBoxLayout()
        zrow.setSpacing(8)
        self.tf_combo = QComboBox()
        for f in self.data["fishes"]:
            dname = self.data["docks"][f["dock_index"]]["name"]
            self.tf_combo.addItem(f"{f['name']} (D{f['dock_index']+1} {dname})", int(f["id"]))
        self.tf_combo.currentIndexChanged.connect(self._on_target_fish_changed)
        self.tf_have = QLineEdit("0")
        self.tf_have.setFixedWidth(85)
        self.tf_have.editingFinished.connect(lambda: self._on_tf_amt("target_fish_have", self.tf_have.text()))
        self.tf_need = QLineEdit("10")
        self.tf_need.setFixedWidth(85)
        self.tf_need.editingFinished.connect(lambda: self._on_tf_amt("target_fish_need", self.tf_need.text()))
        zrow.addWidget(QLabel("目标鱼："))
        zrow.addWidget(self.tf_combo, 1)
        zrow.addWidget(QLabel("已有："))
        zrow.addWidget(self.tf_have)
        zrow.addWidget(QLabel("需达："))
        zrow.addWidget(self.tf_need)
        zcard.body_layout.addLayout(zrow)

        self.tf_summary = QLabel("-")
        self.tf_summary.setStyleSheet("color: #22D3EE; font-weight: 700; padding-top: 2px;")
        zcard.body_layout.addWidget(self.tf_summary)
        lay.addWidget(zcard)

        # Dock filter + 44-fish table
        fbar = QHBoxLayout()
        fbar.setSpacing(8)
        self.farm_dock_filter = QComboBox()
        self.farm_dock_filter.addItem("全部 11 船坞 (44 种鱼)", -1)
        self.farm_dock_filter.addItem("仅 T1 船坞 (Lake..Abyss)", -2)
        self.farm_dock_filter.addItem("仅 T2 船坞 (Cave..Galaxy)", -3)
        for d in self.data["docks"]:
            self.farm_dock_filter.addItem(f"D{d['index']+1} {self.i18n.term(d['name'])}", int(d["index"]))
        self.farm_dock_filter.currentIndexChanged.connect(self._refresh_farming_table)
        fbar.addWidget(QLabel("船坞筛选："))
        fbar.addWidget(self.farm_dock_filter)
        fbar.addStretch(1)
        self.sushi_info_lbl = QLabel("")
        self.sushi_info_lbl.setProperty("role", "muted")
        fbar.addWidget(self.sushi_info_lbl)
        lay.addLayout(fbar)

        self.farm_table = QTableWidget(0, 7)
        self.farm_table.setHorizontalHeaderLabels(["船坞", "鱼类名称", "捕获率", "每小时产出", "每寿司产出", "当前卡", "下阶卡耗时 / 寿司"])
        self.farm_table.verticalHeader().setVisible(False)
        self.farm_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.farm_table.setAlternatingRowColors(True)
        self.farm_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.farm_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        for c in (2, 3, 4, 5, 6):
            self.farm_table.horizontalHeader().setSectionResizeMode(c, QHeaderView.ResizeToContents)
        lay.addWidget(self.farm_table, 1)
        return w

    def _build_legendary_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(10, 12, 10, 10)
        lay.setSpacing(10)

        self.leg_table = QTableWidget(len(self.data["legendaries"]), 6)
        self.leg_table.setHorizontalHeaderLabels(["船坞", "传说鱼", "卡牌", "献祭进度", "卡牌满级效果 (Poly)", "船坞宝石 (已花/总)"])
        self.leg_table.verticalHeader().setVisible(False)
        self.leg_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.leg_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.leg_table.setAlternatingRowColors(True)
        self.leg_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.leg_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.leg_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.leg_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.leg_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        self.leg_table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeToContents)
        self.leg_table.currentCellChanged.connect(lambda r, *_: self._show_legendary_detail(r))
        lay.addWidget(self.leg_table, 1)

        self.leg_detail_card = SectionCard("选中传说鱼献祭详情", "点击上方任意传说鱼查看 Tribute 1 / Tribute 2 奖励与宝石/资源消耗。")
        self.leg_detail_lbl = QLabel("请选择上方任意一行传说鱼。")
        self.leg_detail_lbl.setWordWrap(True)
        self.leg_detail_lbl.setStyleSheet("color: #CBD5E1; line-height: 1.5;")
        self.leg_detail_card.body_layout.addWidget(self.leg_detail_lbl)
        lay.addWidget(self.leg_detail_card)
        return w

    def _populate_dock_combo(self, combo: QComboBox) -> None:
        cur = combo.currentData()
        combo.blockSignals(True)
        combo.clear()
        for d in self.data["docks"]:
            combo.addItem(f"D{d['index']+1} {self.i18n.term(d['name'])} (T{d['tier']})", d["name"])
        if cur:
            idx = combo.findData(cur)
            if idx >= 0:
                combo.setCurrentIndex(idx)
        combo.blockSignals(False)

    def _add_combo_row(self, card: SectionCard, label_txt: str, combo: QComboBox) -> None:
        row = QHBoxLayout()
        lbl = QLabel(label_txt)
        lbl.setMinimumWidth(110)
        lbl.setWordWrap(True)
        row.addWidget(lbl, 1)
        row.addWidget(combo)
        card.body_layout.addLayout(row)

    def _add_num(self, card: SectionCard, key: str, en_key: str, json_key: str | None, **kwargs) -> None:
        row = OverrideNumberRow(self.i18n, en_key, json_key=json_key, **kwargs)
        row.valueChanged.connect(lambda val, k=key: self._on_num_changed(k, val))
        row.resetRequested.connect(lambda k=key: self.state.clear_override(f"fish.{k}"))
        self.num_controls[key] = row
        card.body_layout.addWidget(row)

    def _add_bool(self, card: SectionCard, key: str, en_key: str, json_key: str | None, allow_reality_edit: bool = False) -> None:
        row = OverrideBoolRow(self.i18n, en_key, json_key=json_key, allow_reality_edit=allow_reality_edit)
        row.valueChanged.connect(lambda val, k=key: self._on_bool_changed(k, val))
        row.resetRequested.connect(lambda k=key: self.state.clear_override(f"fish.{k}"))
        self.bool_controls[key] = row
        card.body_layout.addWidget(row)

    def _on_num_changed(self, key: str, val: float) -> None:
        if self._updating:
            return
        _, base = build_effective_inputs(self.state, self.data)
        bval = getattr(base, key)
        typed_val = int(round(val)) if isinstance(bval, int) else float(val)
        self.state.set_override(f"fish.{key}", typed_val, bval)

    def _on_bool_changed(self, key: str, val: bool) -> None:
        if self._updating:
            return
        iap_map = {
            "iap_fish_bundle": "fish_bundle",
            "iap_poly_vp": "poly_potency_vp",
            "iap_leg_hauler": "legendary_hauler_bundle",
            "iap_halfway": "halfway_package",
        }
        if key in iap_map and not self.state.is_simulation_mode:
            self.state.set_iap(iap_map[key], bool(val))
            return
        _, base = build_effective_inputs(self.state, self.data)
        self.state.set_override(f"fish.{key}", bool(val), getattr(base, key))

    def _on_dock_changed(self) -> None:
        if self._updating:
            return
        dname = self.dock_combo.currentData()
        if not dname:
            return
        _, base = build_effective_inputs(self.state, self.data)
        self.state.set_override("fish.active_dock", dname, base.active_dock)

    def _on_upg_changed(self, idx: int, val: int) -> None:
        if self._updating:
            return
        _, base = build_effective_inputs(self.state, self.data)
        self.state.set_override(f"fish.upg_{idx}", int(val), base.upgrades[idx])

    def _on_enh_changed(self, idx: int, val: int) -> None:
        if self._updating:
            return
        _, base = build_effective_inputs(self.state, self.data)
        self.state.set_override(f"fish.enh_{idx}", int(val), base.enhances[idx])

    def _on_skill_changed(self, key: str, val: int) -> None:
        if self._updating:
            return
        attr = f"st_{key}"
        _, base = build_effective_inputs(self.state, self.data)
        self.state.set_override(f"fish.{attr}", int(val), getattr(base, attr))

    def _on_target_fish_changed(self) -> None:
        if self._updating:
            return
        fid = self.tf_combo.currentData()
        if fid is None:
            return
        _, base = build_effective_inputs(self.state, self.data)
        self.state.set_override("fish.target_fish_id", int(fid), base.target_fish_id)

    def _on_tf_amt(self, key: str, text: str) -> None:
        if self._updating:
            return
        _, base = build_effective_inputs(self.state, self.data)
        self.state.set_override(f"fish.{key}", _parse_num(text, getattr(base, key)), getattr(base, key))

    def _on_state_event(self, _event: str) -> None:
        self.refresh()

    def _on_i18n_changed(self) -> None:
        for ctrl in self.num_controls.values():
            ctrl.refresh_text()
        for ctrl in self.bool_controls.values():
            ctrl.refresh_text()
        self._populate_dock_combo(self.dock_combo)
        self.refresh()

    def refresh(self) -> None:
        self._updating = True
        eff, base = build_effective_inputs(self.state, self.data)
        self._last_result = compute_fishing(eff, self.data)
        res = self._last_result
        st = res.stats
        notation = self.state.notation

        ov_count = self.state.count_overrides("fish.")
        self.override_badge.setText(f"已模拟修改 {ov_count} 项")
        self.override_badge.setVisible(ov_count > 0)

        sim = self.state.is_simulation_mode
        for k, ctrl in self.num_controls.items():
            _, is_ov = self.state.get_effective(f"fish.{k}", getattr(base, k))
            ctrl.set_values(float(getattr(eff, k)), float(getattr(base, k)), is_ov)
            ctrl.set_mode_locked(sim)
        for k, ctrl in self.bool_controls.items():
            _, is_ov = self.state.get_effective(f"fish.{k}", getattr(base, k))
            ctrl.set_values(bool(getattr(eff, k)), is_ov)
            ctrl.set_mode_locked(sim)

        idx = self.dock_combo.findData(eff.active_dock)
        if idx >= 0:
            self.dock_combo.setCurrentIndex(idx)

        # Tab 1 KPIs
        drone_tot_pwr = st.drone_cap * st.drone_base_power * st.drone_power_mult
        self.kpi_rod.set_value(
            format_number(st.rod_power, notation=notation, decimals=2),
            f"T2 船坞倍率 ×{st.t2_dock_power:.2f}",
        )
        self.kpi_drones.set_value(
            f"{st.drone_cap} 台",
            f"总无人机战力 {format_number(drone_tot_pwr, notation=notation, decimals=2)}",
        )
        self.kpi_ticks.set_value(
            f"{format_number(st.total_ticks_hr, notation=notation, decimals=1)} /h",
            f"{st.tick_seconds:.1f}s/跳 · 连跳倍率 ×{st.tick_mult:.2f}",
        )
        self.kpi_income.set_value(
            f"×{format_number(st.fish_income_mult, notation=notation, decimals=2)}",
            f"闪光 {st.shiny_chance*100:.1f}% (×{st.shiny_mult:.1f}) · 超闪 {st.super_shiny_chance*100:.1f}%",
        )

        # Tab 1 Upgrade table
        for row in res.upgrade_rows:
            i = row.index
            rk_txt = f"#{row.rank}" if row.rank is not None else ("✓" if row.is_maxed else "-")
            rk_i = QTableWidgetItem(rk_txt)
            rk_i.setTextAlignment(Qt.AlignCenter)
            if row.rank == 1:
                rk_i.setForeground(QColor("#FBBF24"))
            elif row.rank in (2, 3):
                rk_i.setForeground(QColor("#22D3EE"))
            elif row.is_maxed:
                rk_i.setForeground(QColor("#34D399"))
            self.upg_table.setItem(i, 0, rk_i)

            n_i = QTableWidgetItem(self.i18n.term(row.name))
            n_i.setToolTip(self.i18n.tooltip(row.name, json_key=f"fishing_upgrades_array[{i}]"))
            if not row.unlocked:
                n_i.setForeground(QColor("#64748B"))
            self.upg_table.setItem(i, 1, n_i)

            self._upg_spins[i].setValue(row.current_level)
            self._upg_spins[i].setEnabled(row.unlocked and sim)

            if row.is_maxed:
                m_i = QTableWidgetItem(f"✓ {row.current_level}/{row.max_level}")
                m_i.setForeground(QColor("#34D399"))
            elif not row.unlocked:
                m_i = QTableWidgetItem(f"未解锁 (0/{row.max_level})")
                m_i.setForeground(QColor("#64748B"))
            else:
                m_i = QTableWidgetItem(f"{row.current_level}/{row.max_level}")
                m_i.setForeground(QColor("#FBBF24"))
            m_i.setTextAlignment(Qt.AlignCenter)
            self.upg_table.setItem(i, 3, m_i)

            g_txt = "已满" if row.is_maxed else (f"+{row.growth_pct:.2f}%" if row.growth_pct > 0 else "-")
            g_i = QTableWidgetItem(g_txt)
            g_i.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            if row.growth_pct > 0:
                g_i.setForeground(QColor("#34D399"))
            self.upg_table.setItem(i, 4, g_i)

            c_txt = (
                f"{format_number(row.cost_amount, notation=notation, decimals=1)} {row.cost_label} (D{row.cost_dock})"
                if row.cost_amount > 0
                else "-"
            )
            self.upg_table.setItem(i, 5, QTableWidgetItem(c_txt))

            t_i = QTableWidgetItem(row.expected_time_str)
            t_i.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.upg_table.setItem(i, 6, t_i)

        # Tab 2 KPIs & table
        tot_spent = res.enhance_gems_spent + res.gild_tribute_gems_spent + res.skill_gems_spent
        tot_all = res.enhance_gems_total + res.gild_tribute_gems_total + res.skill_gems_total
        self.kpi_gem_enh.set_value(
            format_number(res.enhance_gems_spent, notation=notation, decimals=2),
            f"总需 {format_number(res.enhance_gems_total, notation=notation, decimals=2)} ({res.enhance_gems_spent / max(1, res.enhance_gems_total) * 100:.1f}%)",
        )
        self.kpi_gem_gt.set_value(
            format_number(res.gild_tribute_gems_spent, notation=notation, decimals=2),
            f"总需 {format_number(res.gild_tribute_gems_total, notation=notation, decimals=2)} ({res.gild_tribute_gems_spent / max(1, res.gild_tribute_gems_total) * 100:.1f}%)",
        )
        self.kpi_gem_st.set_value(
            format_number(res.skill_gems_spent, notation=notation, decimals=2),
            f"总需 {format_number(res.skill_gems_total, notation=notation, decimals=2)}",
        )
        self.kpi_gem_all.set_value(
            f"{tot_spent / max(1, tot_all) * 100:.1f}%",
            f"剩余 {format_number(max(0, tot_all - tot_spent), notation=notation, decimals=2)} 宝石",
        )

        n_enh = len(res.enhance_rows)
        for row in res.enhance_rows:
            r = row.index
            self._fill_gem_row(r, "宝石强化", row, notation)
            self._enh_spins[r].setValue(row.current_level)
            self._enh_spins[r].setEnabled(row.unlocked and sim)
        for j, row in enumerate(res.skill_rows):
            r = n_enh + j
            self._fill_gem_row(r, "技能树", row, notation)
            self._skill_spins[j].setValue(row.current_level)
            self._skill_spins[j].setEnabled(row.unlocked and sim)

        # Tab 3 Zenith target calculator
        tf_idx = self.tf_combo.findData(eff.target_fish_id)
        if tf_idx >= 0:
            self.tf_combo.setCurrentIndex(tf_idx)
        self.tf_have.setText(format_number(eff.target_fish_have, notation=notation, decimals=2))
        self.tf_need.setText(format_number(eff.target_fish_need, notation=notation, decimals=2))
        self.tf_summary.setText(
            f"{res.target_fish_name}：{format_number(res.target_fish_per_hour, notation=notation, decimals=2)}/h  ·  "
            f"每份寿司 {format_number(res.target_fish_per_sushi, notation=notation, decimals=2)} 条  ·  "
            f"预计挂机 {res.target_time_str}  ·  需消耗 {res.target_sushi_needed:,} 份寿司"
        )
        self.sushi_info_lbl.setText(
            f"每份寿司有效跳动：{st.sushi_eff_ticks:.1f} 次（基础 {st.sushi_base_ticks:.0f} × 连跳 {st.tick_mult:.2f}）"
        )

        # Tab 4 Legendary table
        for leg in res.legendary_rows:
            r = leg.index
            self.leg_table.setRowHeight(r, 32)
            self.leg_table.setItem(r, 0, QTableWidgetItem(f"D{r+1} {self.i18n.term(leg.dock_name)}"))
            n_i = QTableWidgetItem(self.i18n.term(leg.name))
            n_i.setToolTip(self.i18n.tooltip(leg.name))
            self.leg_table.setItem(r, 1, n_i)

            ci = QTableWidgetItem(CARD_TIER_NAMES.get(leg.card_level, str(leg.card_level)))
            ci.setTextAlignment(Qt.AlignCenter)
            if leg.card_level >= 3:
                ci.setForeground(QColor("#C084FC"))
            elif leg.card_level >= 2:
                ci.setForeground(QColor("#FBBF24"))
            self.leg_table.setItem(r, 2, ci)

            ti = QTableWidgetItem(TRIBUTE_NAMES.get(leg.tribute_level, str(leg.tribute_level)))
            ti.setTextAlignment(Qt.AlignCenter)
            if leg.tribute_level >= 3:
                ti.setForeground(QColor("#34D399"))
            self.leg_table.setItem(r, 3, ti)

            self.leg_table.setItem(r, 4, QTableWidgetItem(leg.card_poly))

            gi = QTableWidgetItem(
                f"{format_number(leg.dock_gems_spent, notation=notation, decimals=1)} / {format_number(leg.dock_gems_total, notation=notation, decimals=1)}"
            )
            gi.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.leg_table.setItem(r, 5, gi)

        self._updating = False
        self._refresh_farming_table()
        cur_row = self.leg_table.currentRow()
        self._show_legendary_detail(cur_row if cur_row >= 0 else 0)

    def _fill_gem_row(self, r: int, kind: str, row, notation: str) -> None:
        rk_txt = f"#{row.rank}" if row.rank is not None else ("✓" if row.is_maxed else "-")
        rk_i = QTableWidgetItem(rk_txt)
        rk_i.setTextAlignment(Qt.AlignCenter)
        if row.rank == 1:
            rk_i.setForeground(QColor("#FBBF24"))
        elif row.rank in (2, 3):
            rk_i.setForeground(QColor("#22D3EE"))
        elif row.is_maxed:
            rk_i.setForeground(QColor("#34D399"))
        self.enh_table.setItem(r, 0, rk_i)

        ki = QTableWidgetItem(kind)
        ki.setTextAlignment(Qt.AlignCenter)
        ki.setForeground(QColor("#C084FC") if kind == "技能树" else QColor("#38BDF8"))
        self.enh_table.setItem(r, 1, ki)

        ni = QTableWidgetItem(self.i18n.term(row.name))
        ni.setToolTip(self.i18n.tooltip(row.name))
        if not row.unlocked:
            ni.setForeground(QColor("#64748B"))
        self.enh_table.setItem(r, 2, ni)

        if row.is_maxed:
            mi = QTableWidgetItem(f"✓ {row.current_level}/{row.max_level}")
            mi.setForeground(QColor("#34D399"))
        elif not row.unlocked:
            mi = QTableWidgetItem(f"未解锁 (0/{row.max_level})")
            mi.setForeground(QColor("#64748B"))
        else:
            mi = QTableWidgetItem(f"{row.current_level}/{row.max_level}")
            mi.setForeground(QColor("#FBBF24"))
        mi.setTextAlignment(Qt.AlignCenter)
        self.enh_table.setItem(r, 4, mi)

        g_txt = "已满" if row.is_maxed else (f"+{row.growth_pct:.2f}%" if row.growth_pct > 0 else "-")
        gi = QTableWidgetItem(g_txt)
        gi.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
        if row.growth_pct > 0:
            gi.setForeground(QColor("#34D399"))
        self.enh_table.setItem(r, 5, gi)

        if row.cost_amount > 0:
            c_txt = f"{format_number(row.cost_amount, notation=notation, decimals=1)} 💎"
            if row.expected_hours > 0:
                c_txt += f" ({row.expected_time_str})"
        else:
            c_txt = "-"
        ci = QTableWidgetItem(c_txt)
        ci.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.enh_table.setItem(r, 6, ci)

    def _refresh_farming_table(self) -> None:
        res = getattr(self, "_last_result", None)
        if res is None:
            return
        notation = self.state.notation
        flt = int(self.farm_dock_filter.currentData() if self.farm_dock_filter.currentData() is not None else -1)
        rows = []
        for f in res.fish_rows:
            if flt == -2 and f.tier != 1:
                continue
            if flt == -3 and f.tier != 2:
                continue
            if flt >= 0 and f.dock_index != flt:
                continue
            rows.append(f)

        self.farm_table.setRowCount(len(rows))
        for i, f in enumerate(rows):
            self.farm_table.setRowHeight(i, 30)
            short_dock = self.i18n.term(f.dock_name).replace("船坞", "")
            di_item = QTableWidgetItem(f"D{f.dock_index+1} {short_dock}")
            di_item.setToolTip(f"Dock {f.dock_index+1}: {self.i18n.term(f.dock_name)} ({f.dock_name})")
            self.farm_table.setItem(i, 0, di_item)
            self.farm_table.setItem(i, 1, QTableWidgetItem(f.name))

            p_i = QTableWidgetItem(f"{f.catch_pct * 100:.1f}%")
            p_i.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.farm_table.setItem(i, 2, p_i)

            h_i = QTableWidgetItem(format_number(f.fish_per_hour, notation=notation, decimals=2))
            h_i.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            h_i.setForeground(QColor("#22D3EE"))
            self.farm_table.setItem(i, 3, h_i)

            s_i = QTableWidgetItem(format_number(f.fish_per_sushi, notation=notation, decimals=2))
            s_i.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.farm_table.setItem(i, 4, s_i)

            c_i = QTableWidgetItem(CARD_TIER_NAMES.get(f.card_level, str(f.card_level)))
            c_i.setTextAlignment(Qt.AlignCenter)
            if f.card_level >= 3:
                c_i.setForeground(QColor("#C084FC"))
            self.farm_table.setItem(i, 5, c_i)

            t_txt = (
                f"{f.card_avg_time_str} ({format_number(f.sushi_for_card, notation=notation, decimals=1)} 🍣)"
                if f.sushi_for_card > 0
                else f.card_avg_time_str
            )
            ti = QTableWidgetItem(t_txt)
            ti.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.farm_table.setItem(i, 6, ti)

    def _show_legendary_detail(self, row_idx: int) -> None:
        res = getattr(self, "_last_result", None)
        if res is None or not (0 <= row_idx < len(res.legendary_rows)):
            return
        leg = res.legendary_rows[row_idx]
        t1_rew = leg.tribute_1_reward.replace("\n", " · ")
        t2_rew = leg.tribute_2_reward.replace("\n", " · ")
        t1_cost = " / ".join(c for c in leg.tribute_1_costs if c)
        t2_cost = " / ".join(c for c in leg.tribute_2_costs if c)
        self.leg_detail_lbl.setText(
            f"<b>{self.i18n.term(leg.name)}</b>（{self.i18n.term(leg.dock_name)} · 卡牌镀金 {leg.card_gild_gems:,}💎）<br>"
            f"<b>卡牌阶梯：</b>基础 {leg.card_base} → 镀金 {leg.card_gild} → 多彩 {leg.card_poly}<br>"
            f"<b>献祭 1（{leg.tribute_1_gems:,}💎）：</b>{t1_rew}  <span style='color:#94A3B8;'>[材料: {t1_cost}]</span><br>"
            f"<b>献祭 2（{leg.tribute_2_gems:,}💎）：</b>{t2_rew}  <span style='color:#94A3B8;'>[材料: {t2_cost}]</span>"
        )
