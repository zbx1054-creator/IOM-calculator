"""PySide6 UI view for IOM Star Gain Checklist V2.0.6."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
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
from src.modules.star_gain.engine import (
    CARD_TIERS,
    CATEGORY_LABELS_ZH,
    build_effective_inputs,
    compute_star_gain,
    load_star_gain_data,
)
from src.ui.widgets import KpiCard, OverrideBoolRow, OverrideNumberRow, SectionCard


def _parse_amount(text: str, fallback: float) -> float:
    raw = (text or "").strip().replace(",", "").replace(" ", "")
    if not raw:
        return fallback
    suffixes = {
        "k": 1e3, "m": 1e6, "b": 1e9, "t": 1e12,
        "qa": 1e15, "qi": 1e18, "sx": 1e21, "sp": 1e24,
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


class StarGainView(QWidget):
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
        self.data = load_star_gain_data()
        self._updating = False

        self.num_controls: dict[str, OverrideNumberRow] = {}
        self.bool_controls: dict[str, OverrideBoolRow] = {}
        self.whatif_spins: dict[str, QSpinBox] = {}
        self.whatif_cur_lbls: dict[str, QLabel] = {}
        self.whatif_cap_lbls: dict[str, QLabel] = {}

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
        title = QLabel("星辰收益与全来源清单")
        title.setProperty("role", "h1")
        sub = QLabel("自动解析 139 项存档星辰来源并持久化 41 项手动记录；包含假设契约收益对比、黑洞/卡牌耗时与 What's Left 筛选。")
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
        reset_btn.clicked.connect(lambda: self.state.clear_overrides_by_prefix("sg."))
        hdr.addWidget(reset_btn)
        root.addLayout(hdr)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_overview_tab(), "星辰收益与假设模拟")
        self.tabs.addTab(self._build_timers_tab(), "黑洞与卡牌耗时")
        self.tabs.addTab(self._build_whats_left_tab(), "剩余提升 (What's Left)")
        self.tabs.addTab(self._build_checklist_tab(), "完整 180 项来源清单")
        splitter.addWidget(self.tabs)

        # Right simulation panel
        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_scroll.setMinimumWidth(365)
        right_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        rpanel = QWidget()
        rlay = QVBoxLayout(rpanel)
        rlay.setContentsMargins(6, 0, 8, 12)
        rlay.setSpacing(12)

        # Group 1: Farming setup & Buffs
        g1 = SectionCard("刷星场景与增益开关", "自动扣除导出时已激活的临时增益，再按下方开关重算真实收益。")
        self.star_combo = QComboBox()
        self._populate_star_combo(self.star_combo)
        self.star_combo.currentIndexChanged.connect(self._on_followed_star_changed)
        self._add_combo_row(g1, "追踪星辰 (Followed Star)", self.star_combo)

        self._add_num(g1, "target_floor", "Target Farming Floor", None, minimum=1, maximum=140, decimals=0, step=1)

        self.mode_combo = QComboBox()
        self.mode_combo.addItem("离线挂机 (Offline ×0.85)", "Offline")
        self.mode_combo.addItem("在线刷图 (Online ×1.00)", "Online")
        self.mode_combo.addItem("极致手动 (Spooning ×1.25)", "Spooning")
        self.mode_combo.currentIndexChanged.connect(self._on_mode_changed)
        self._add_combo_row(g1, "刷图模式 (Farming Mode)", self.mode_combo)

        self._add_num(g1, "floors_per_min", "Floors Per Minute", None, minimum=1, maximum=300, decimals=1, step=1)

        self.tier_combo = QComboBox()
        tier_labels = {
            "n/a": "无卡 (n/a ×1.0)",
            "Base": "基础卡 (Base ×1.5)",
            "Gild": "镀金卡 (Gild ×2.0)",
            "Poly": "多彩卡 (Poly)",
            "Infernal": "地狱卡 (Infernal)",
        }
        for t in CARD_TIERS:
            self.tier_combo.addItem(tier_labels[t], t)
        self.tier_combo.currentIndexChanged.connect(self._on_tier_changed)
        self._add_combo_row(g1, "当前星辰卡牌品阶", self.tier_combo)

        self._add_bool(g1, "ctrl_f_following", "Ctrl-F Following", None)
        self._add_bool(g1, "elixir_equipped", "Elixir Drone Fueled", "is_drone_elixir_equipped_and_fueled", allow_reality_edit=True)
        self._add_bool(g1, "starburst_equipped", "Starburst Drone Fueled", "is_drone_starburst_equipped_and_fueled", allow_reality_edit=True)
        self._add_bool(g1, "midas_equipped", "Enhanced Midas Fueled", "is_drone_midas_equipped_and_fueled", allow_reality_edit=True)
        self._add_bool(g1, "full_2x_spawn_buff", "Full 2x Star Spawn Buff", None)
        self._add_bool(g1, "full_3x_super_buff", "Full 3x Super Star Buff", None)
        self._add_bool(g1, "starfruit_active", "Starfruit Active", None)
        self._add_bool(g1, "icecream_active", "Ice Cream Active", None)
        self._add_bool(g1, "candy_active", "Cosmic Candy Active", None)
        rlay.addWidget(g1)

        # Group 2: Core Star Stats
        g2 = SectionCard("核心星辰属性模拟", "自动读取 JSON 导出值；修改任意参数即可即时模拟收益变化。")
        self._add_num(g2, "star_spawn_rate", "Star Spawn Rate", "star_spawn_rate", minimum=0, maximum=1e4, decimals=3, step=0.5)
        self._add_num(g2, "double_spawn_chance", "Double Star Spawn Chance", "star_double_spawn_chance", suffix="%", minimum=0, maximum=100, decimals=2, step=1)
        self._add_num(g2, "triple_spawn_chance", "Triple Star Spawn Chance", "star_triple_spawn_chance", suffix="%", minimum=0, maximum=100, decimals=2, step=1)
        self._add_num(g2, "super_spawn_rate", "Super Star Spawn Rate", "super_star_spawn_multi", suffix="%", minimum=0, maximum=1e4, decimals=2, step=1)
        self._add_num(g2, "super_triple_chance", "Super Star 3x Chance", "super_star_triple_chance", suffix="%", minimum=0, maximum=100, decimals=2, step=1)
        self._add_num(g2, "super_ten_chance", "Super Star 10x Chance", "super_star_10x_chance", suffix="%", minimum=0, maximum=100, decimals=2, step=1)
        self._add_num(g2, "supernova_chance", "Star Supernova Chance", "star_supernova_chance", suffix="%", minimum=0, maximum=100, decimals=2, step=1)
        self._add_num(g2, "supernova_multi", "Star Supernova Multi", "star_supernova_multi", minimum=1, maximum=1e7, decimals=2, step=10)
        self._add_num(g2, "supergiant_chance", "Star Supergiant Chance", "star_supergiant_chance", suffix="%", minimum=0, maximum=100, decimals=2, step=1)
        self._add_num(g2, "supergiant_multi", "Star Supergiant Multi", "star_supergiant_multi", minimum=1, maximum=1e7, decimals=2, step=1)
        self._add_num(g2, "super_supernova_chance", "Super Star Supernova Chance", "super_star_supernova_chance", suffix="%", minimum=0, maximum=100, decimals=2, step=0.5)
        self._add_num(g2, "super_supernova_multi", "Super Star Supernova Multi", "super_star_supernova_multi", minimum=1, maximum=1e7, decimals=2, step=5)
        self._add_num(g2, "super_supergiant_chance", "Super Star Supergiant Chance", "super_star_supergiant_chance", suffix="%", minimum=0, maximum=100, decimals=2, step=0.5)
        self._add_num(g2, "super_supergiant_multi", "Super Star Supergiant Multi", "super_star_supergiant_multi", minimum=1, maximum=1e7, decimals=2, step=1)
        self._add_num(g2, "all_star_multi", "All Star Multi", "all_star_multi", minimum=0.1, maximum=1e6, decimals=3, step=0.2)
        self._add_num(g2, "novagiant_combo_multi", "Novagiant Combo Multi", "novagiant_combo_multi", minimum=1, maximum=1e4, decimals=3, step=0.1)
        self._add_num(g2, "game_speed", "Game Speed Multi", "game_speed_multi", minimum=0.1, maximum=500, decimals=3, step=0.2)
        self._add_num(g2, "auto_catch", "Star Auto Catch Chance", "star_auto_catch_chance", suffix="%", minimum=0, maximum=200, decimals=1, step=5)
        self._add_num(g2, "radiant_chance", "Star Radiant Chance", "star_radiant_chance", suffix="%", minimum=0, maximum=100, decimals=2, step=0.5)
        self._add_num(g2, "infernal_star_multi", "Infernal Star Bonus", None, minimum=1, maximum=1e4, decimals=2, step=0.5)
        self._add_bool(g2, "iap_poly_vp", "[IAP] Poly Potency VP", None)
        self._add_bool(g2, "iap_3q_bundle", "[IAP] Three Quarter Bundle", None)
        rlay.addWidget(g2)

        rlay.addStretch(1)
        right_scroll.setWidget(rpanel)
        splitter.addWidget(right_scroll)
        splitter.setSizes([720, 390])
        root.addWidget(splitter, 1)

    def _build_overview_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(10, 12, 10, 10)
        lay.setSpacing(12)

        kpi_grid = QGridLayout()
        kpi_grid.setSpacing(10)
        self.kpi_star_hr = KpiCard("普通星辰收益 / 小时", "-", "#22D3EE", "items/star.png", self.assets)
        self.kpi_ss_hr = KpiCard("超级星辰收益 / 小时", "-", "#A855F7", "items/star.png", self.assets)
        self.kpi_speed = KpiCard("完整速度 / 层倍率", "-", "#38BDF8")
        self.kpi_elixir = KpiCard("灵药增益覆盖率 / 清单进度", "-", "#10B981")
        kpi_grid.addWidget(self.kpi_star_hr, 0, 0)
        kpi_grid.addWidget(self.kpi_ss_hr, 0, 1)
        kpi_grid.addWidget(self.kpi_speed, 1, 0)
        kpi_grid.addWidget(self.kpi_elixir, 1, 1)
        lay.addLayout(kpi_grid)

        self.ctrl_f_note = QLabel("")
        self.ctrl_f_note.setStyleSheet("color: #CBD5E1; padding: 6px 10px; background: #131824; border-radius: 6px;")
        self.ctrl_f_note.setWordWrap(True)
        lay.addWidget(self.ctrl_f_note)

        # What If? Simulator
        wi_card = SectionCard(
            "“假如洗点...” (What If?) 契约与神圣遗物收益对比",
            "如果你当前未点星辰契约，调整下方“假设等级”即可直接看到切星辰构筑后的收益涨幅。",
        )
        btn_row = QHBoxLayout()
        b_max = QPushButton("全部假设拉满")
        b_max.clicked.connect(self._whatif_max_all)
        b_rst = QPushButton("重置为当前等级")
        b_rst.setProperty("variant", "ghost")
        b_rst.clicked.connect(self._whatif_sync_current)
        btn_row.addWidget(b_max)
        btn_row.addWidget(b_rst)
        btn_row.addStretch(1)
        wi_card.body_layout.addLayout(btn_row)

        grid = QGridLayout()
        grid.setSpacing(6)
        grid.addWidget(QLabel("项目"), 0, 0)
        grid.addWidget(QLabel("当前"), 0, 1)
        grid.addWidget(QLabel("假设等级"), 0, 2)
        grid.addWidget(QLabel("上限"), 0, 3)

        wi_specs = [
            ("whatif_ss_spawn", "[W2] 超级星辰生成率 (+3%/级)", "cur_contract_ss_spawn", 5),
            ("whatif_ss_sn", "[W2] 超级星辰超新星率 (+0.15%/级)", "cur_contract_ss_sn", 10),
            ("whatif_s_sg", "[W3] 星辰超巨星率 (+0.20%/级)", "cur_contract_s_sg", 5),
            ("whatif_ss_sg", "[W3] 超级星辰超巨星率 (+0.10%/级)", "cur_contract_ss_sg", 5),
            ("whatif_all_star", "[W4] 全星辰倍率 (+0.65%/级)", "cur_contract_all_star", 5),
            ("whatif_radiant", "[W4] 全璀璨倍率 (+1%/级)", "cur_contract_radiant", 5),
            ("whatif_divine_sn_multi", "[神圣遗物] 超新星倍率 (+15%/级)", "cur_divine_sn_multi", 5),
        ]
        for r_i, (key, label, _cur_k, _base_cap) in enumerate(wi_specs, start=1):
            lbl = QLabel(label)
            cur_l = QLabel("0")
            cur_l.setAlignment(Qt.AlignCenter)
            sp = QSpinBox()
            sp.setRange(0, 100)
            sp.setFixedWidth(74)
            sp.setKeyboardTracking(False)
            sp.valueChanged.connect(lambda v, k=key: self._on_whatif_changed(k, v))
            cap_l = QLabel("0")
            cap_l.setAlignment(Qt.AlignCenter)
            grid.addWidget(lbl, r_i, 0)
            grid.addWidget(cur_l, r_i, 1)
            grid.addWidget(sp, r_i, 2)
            grid.addWidget(cap_l, r_i, 3)
            self.whatif_spins[key] = sp
            self.whatif_cur_lbls[key] = cur_l
            self.whatif_cap_lbls[key] = cap_l
        wi_card.body_layout.addLayout(grid)

        wi_res = QGridLayout()
        wi_res.setSpacing(10)
        self.kpi_wi_star = KpiCard("[What If?] 模拟星辰 / 小时", "-", "#34D399")
        self.kpi_wi_ss = KpiCard("[What If?] 模拟超级星辰 / 小时", "-", "#C084FC")
        wi_res.addWidget(self.kpi_wi_star, 0, 0)
        wi_res.addWidget(self.kpi_wi_ss, 0, 1)
        wi_card.body_layout.addLayout(wi_res)
        lay.addWidget(wi_card)
        lay.addStretch(1)
        return w

    def _build_timers_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(10, 12, 10, 10)
        lay.setSpacing(12)

        # Black Hole 2-Star Calculator
        bh_card = SectionCard("黑洞升级双星耗时计算器", "自动为所选星辰挑选最高速楼层；数量支持 k/m/b/t 或科学计数法（如 2.5b 或 1e9）。")
        g = QGridLayout()
        g.setSpacing(8)
        g.addWidget(QLabel("星辰槽位"), 0, 0)
        g.addWidget(QLabel("选择星辰"), 0, 1)
        g.addWidget(QLabel("当前已有"), 0, 2)
        g.addWidget(QLabel("目标需求"), 0, 3)
        g.addWidget(QLabel("速率 / 预计耗时"), 0, 4)

        self.bh1_combo = QComboBox()
        self._populate_star_combo(self.bh1_combo)
        self.bh1_combo.currentIndexChanged.connect(lambda: self._on_bh_changed("bh_star1", self.bh1_combo.currentData()))
        self.bh1_start = QLineEdit("0")
        self.bh1_start.setFixedWidth(95)
        self.bh1_start.editingFinished.connect(lambda: self._on_bh_amt("bh_star1_start", self.bh1_start.text()))
        self.bh1_need = QLineEdit("1m")
        self.bh1_need.setFixedWidth(95)
        self.bh1_need.editingFinished.connect(lambda: self._on_bh_amt("bh_star1_need", self.bh1_need.text()))
        self.bh1_out = QLabel("-")
        self.bh1_out.setStyleSheet("color: #22D3EE; font-weight: 600;")

        self.bh2_combo = QComboBox()
        self._populate_star_combo(self.bh2_combo)
        self.bh2_combo.currentIndexChanged.connect(lambda: self._on_bh_changed("bh_star2", self.bh2_combo.currentData()))
        self.bh2_start = QLineEdit("0")
        self.bh2_start.setFixedWidth(95)
        self.bh2_start.editingFinished.connect(lambda: self._on_bh_amt("bh_star2_start", self.bh2_start.text()))
        self.bh2_need = QLineEdit("1m")
        self.bh2_need.setFixedWidth(95)
        self.bh2_need.editingFinished.connect(lambda: self._on_bh_amt("bh_star2_need", self.bh2_need.text()))
        self.bh2_out = QLabel("-")
        self.bh2_out.setStyleSheet("color: #22D3EE; font-weight: 600;")

        g.addWidget(QLabel("星辰 #1"), 1, 0)
        g.addWidget(self.bh1_combo, 1, 1)
        g.addWidget(self.bh1_start, 1, 2)
        g.addWidget(self.bh1_need, 1, 3)
        g.addWidget(self.bh1_out, 1, 4)

        g.addWidget(QLabel("星辰 #2"), 2, 0)
        g.addWidget(self.bh2_combo, 2, 1)
        g.addWidget(self.bh2_start, 2, 2)
        g.addWidget(self.bh2_need, 2, 3)
        g.addWidget(self.bh2_out, 2, 4)
        bh_card.body_layout.addLayout(g)

        self.bh_total_lbl = QLabel("两颗星辰合计耗时：-")
        self.bh_total_lbl.setStyleSheet("font-size: 14px; font-weight: 700; color: #FBBF24; padding-top: 4px;")
        bh_card.body_layout.addWidget(self.bh_total_lbl)
        lay.addWidget(bh_card)

        # Card / Poly Shard / Infernal Calculator
        cc_card = SectionCard("卡牌 / 多彩碎片 / 地狱卡牌刷取耗时", "内置全部 23 颗星辰的官方基础概率（含 Orion..Hydra 高阶星辰）。")
        crow = QHBoxLayout()
        crow.setSpacing(10)
        self.cc_star_combo = QComboBox()
        self._populate_star_combo(self.cc_star_combo)
        self.cc_star_combo.currentIndexChanged.connect(lambda: self._on_bh_changed("card_calc_star", self.cc_star_combo.currentData()))
        self.cc_goal_combo = QComboBox()
        self.cc_goal_combo.addItem("基础卡牌 (Card)", "Card")
        self.cc_goal_combo.addItem("多彩碎片 (Poly Shard)", "Poly Shard")
        self.cc_goal_combo.addItem("地狱卡牌 (Infernal)", "Infernal")
        self.cc_goal_combo.currentIndexChanged.connect(lambda: self._on_bh_changed("card_calc_goal", self.cc_goal_combo.currentData()))
        crow.addWidget(QLabel("目标星辰："))
        crow.addWidget(self.cc_star_combo)
        crow.addWidget(QLabel("刷取目标："))
        crow.addWidget(self.cc_goal_combo)
        crow.addStretch(1)
        cc_card.body_layout.addLayout(crow)

        cc_kpis = QGridLayout()
        cc_kpis.setSpacing(10)
        self.kpi_cc_odds = KpiCard("期望需要捕获星辰数", "-", "#38BDF8")
        self.kpi_cc_time = KpiCard("预计平均刷取耗时", "-", "#10B981")
        cc_kpis.addWidget(self.kpi_cc_odds, 0, 0)
        cc_kpis.addWidget(self.kpi_cc_time, 0, 1)
        cc_card.body_layout.addLayout(cc_kpis)

        self.cc_note = QLabel("")
        self.cc_note.setProperty("role", "muted")
        cc_card.body_layout.addWidget(self.cc_note)
        lay.addWidget(cc_card)

        # Quick reference table of all 23 stars
        ref_card = SectionCard("23 颗星辰掉率与离线 Ctrl-F 需求一览")
        self.stars_ref_table = QTableWidget(len(self.data["stars"]), 5)
        self.stars_ref_table.setHorizontalHeaderLabels(["星辰", "世界", "卡牌期望", "多彩碎片期望", "Ctrl-F 满收益层"])
        self.stars_ref_table.verticalHeader().setVisible(False)
        self.stars_ref_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.stars_ref_table.setAlternatingRowColors(True)
        for c in range(5):
            self.stars_ref_table.horizontalHeader().setSectionResizeMode(c, QHeaderView.Stretch)
        ref_card.body_layout.addWidget(self.stars_ref_table, 1)
        lay.addWidget(ref_card, 1)
        return w

    def _build_whats_left_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(10, 12, 10, 10)
        lay.setSpacing(10)

        fbar = QHBoxLayout()
        fbar.setSpacing(8)
        self.wl_ob_combo = QComboBox()
        self.wl_ob_combo.addItem("方尖碑：全部 (Any)", -1)
        self.wl_ob_combo.addItem("≤ 当前方尖碑", 0)
        for ob in (25, 37, 50, 60, 70, 80):
            self.wl_ob_combo.addItem(f"≤ Obelisk {ob}", ob)
        self.wl_ob_combo.currentIndexChanged.connect(self._refresh_whats_left)

        self.wl_world_combo = QComboBox()
        self.wl_world_combo.addItem("世界：全部", 0)
        for wn in (1, 2, 3, 4):
            self.wl_world_combo.addItem(f"仅 W{wn}", wn)
        self.wl_world_combo.currentIndexChanged.connect(self._refresh_whats_left)

        self.wl_cat_combo = QComboBox()
        self.wl_cat_combo.addItem("分类：全部", "")
        for cat in sorted(CATEGORY_LABELS_ZH.keys()):
            self.wl_cat_combo.addItem(CATEGORY_LABELS_ZH[cat], cat)
        self.wl_cat_combo.currentIndexChanged.connect(self._refresh_whats_left)

        self.wl_impact_combo = QComboBox()
        self.wl_impact_combo.addItem("影响：全部", "all")
        self.wl_impact_combo.addItem("影响普通星辰", "stars")
        self.wl_impact_combo.addItem("影响超级星辰", "super")
        self.wl_impact_combo.currentIndexChanged.connect(self._refresh_whats_left)

        fbar.addWidget(self.wl_ob_combo)
        fbar.addWidget(self.wl_world_combo)
        fbar.addWidget(self.wl_cat_combo)
        fbar.addWidget(self.wl_impact_combo)
        lay.addLayout(fbar)

        self.wl_summary = QLabel("")
        self.wl_summary.setProperty("role", "muted")
        lay.addWidget(self.wl_summary)

        self.wl_table = QTableWidget(0, 6)
        self.wl_table.setHorizontalHeaderLabels(["分类", "未满级升级项", "等级/上限", "方尖碑", "世界", "影响"])
        self.wl_table.verticalHeader().setVisible(False)
        self.wl_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.wl_table.setAlternatingRowColors(True)
        self.wl_table.setSortingEnabled(True)
        self.wl_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.wl_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        for c in (2, 3, 4, 5):
            self.wl_table.horizontalHeader().setSectionResizeMode(c, QHeaderView.ResizeToContents)
        lay.addWidget(self.wl_table, 1)
        return w

    def _build_checklist_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(10, 12, 10, 10)
        lay.setSpacing(10)

        bar = QHBoxLayout()
        bar.setSpacing(8)
        self.cl_search = QLineEdit()
        self.cl_search.setPlaceholderText("搜索升级项名称或分类...")
        self.cl_search.textChanged.connect(self._refresh_checklist_table)

        self.cl_cat_combo = QComboBox()
        self.cl_cat_combo.addItem("全部分类 (180)", "")
        for cat in sorted(CATEGORY_LABELS_ZH.keys()):
            self.cl_cat_combo.addItem(CATEGORY_LABELS_ZH[cat], cat)
        self.cl_cat_combo.currentIndexChanged.connect(self._refresh_checklist_table)

        self.cl_manual_only = QCheckBox("仅看手动填报项 (41)")
        self.cl_manual_only.stateChanged.connect(self._refresh_checklist_table)

        bar.addWidget(self.cl_search, 1)
        bar.addWidget(self.cl_cat_combo)
        bar.addWidget(self.cl_manual_only)
        lay.addLayout(bar)

        self.cl_table = QTableWidget(0, 5)
        self.cl_table.setHorizontalHeaderLabels(["分类", "升级项", "来源", "当前等级", "等级/上限"])
        self.cl_table.verticalHeader().setVisible(False)
        self.cl_table.setAlternatingRowColors(True)
        self.cl_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.cl_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.cl_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.cl_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Fixed)
        self.cl_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.cl_table.setColumnWidth(3, 88)
        lay.addWidget(self.cl_table, 1)
        return w

    def _populate_star_combo(self, combo: QComboBox) -> None:
        cur = combo.currentData()
        combo.blockSignals(True)
        combo.clear()
        for s in self.data["stars"]:
            combo.addItem(f"{self.i18n.term(s['name'])} (W{s['world']})", s["name"])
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
        row.resetRequested.connect(lambda k=key: self.state.clear_override(f"sg.{k}"))
        self.num_controls[key] = row
        card.body_layout.addWidget(row)

    def _add_bool(self, card: SectionCard, key: str, en_key: str, json_key: str | None, allow_reality_edit: bool = False) -> None:
        row = OverrideBoolRow(self.i18n, en_key, json_key=json_key, allow_reality_edit=allow_reality_edit)
        row.valueChanged.connect(lambda val, k=key: self._on_bool_changed(k, val))
        row.resetRequested.connect(lambda k=key: self.state.clear_override(f"sg.{k}"))
        self.bool_controls[key] = row
        card.body_layout.addWidget(row)

    def _on_num_changed(self, key: str, val: float) -> None:
        if self._updating:
            return
        _, base = build_effective_inputs(self.state, self.data)
        bval = getattr(base, key)
        typed_val = int(round(val)) if isinstance(bval, int) else float(val)
        self.state.set_override(f"sg.{key}", typed_val, bval)

    def _on_bool_changed(self, key: str, val: bool) -> None:
        if self._updating:
            return
        iap_map = {"iap_poly_vp": "poly_potency_vp", "iap_3q_bundle": "three_quarter_bundle"}
        if key in iap_map and not self.state.is_simulation_mode:
            self.state.set_iap(iap_map[key], bool(val))
            return
        _, base = build_effective_inputs(self.state, self.data)
        self.state.set_override(f"sg.{key}", bool(val), getattr(base, key))

    def _on_followed_star_changed(self) -> None:
        if self._updating:
            return
        sname = self.star_combo.currentData()
        if not sname:
            return
        _, base = build_effective_inputs(self.state, self.data)
        self.state.set_override("sg.followed_star", sname, base.followed_star)
        # Also snap target_floor to that star's ctrl_f_floor for convenience
        st = next((s for s in self.data["stars"] if s["name"] == sname), None)
        if st:
            self.state.set_override("sg.target_floor", int(st["ctrl_f_floor"]), base.target_floor)

    def _on_mode_changed(self) -> None:
        if self._updating:
            return
        mode = self.mode_combo.currentData()
        _, base = build_effective_inputs(self.state, self.data)
        self.state.set_override("sg.farming_mode", mode, base.farming_mode)

    def _on_tier_changed(self) -> None:
        if self._updating:
            return
        tier = self.tier_combo.currentData()
        _, base = build_effective_inputs(self.state, self.data)
        self.state.set_override("sg.card_tier", tier, base.card_tier)

    def _on_whatif_changed(self, key: str, val: int) -> None:
        if self._updating:
            return
        _, base = build_effective_inputs(self.state, self.data)
        self.state.set_override(f"sg.{key}", int(val), getattr(base, key))

    def _whatif_max_all(self) -> None:
        eff, base = build_effective_inputs(self.state, self.data)
        cap_inc = eff.contract_cap_increase
        caps = {
            "whatif_ss_spawn": 5 + cap_inc,
            "whatif_ss_sn": 10 + cap_inc,
            "whatif_s_sg": 5 + cap_inc,
            "whatif_ss_sg": 5 + cap_inc,
            "whatif_all_star": 5 + cap_inc,
            "whatif_radiant": 5 + cap_inc,
            "whatif_divine_sn_multi": max(5, eff.cur_divine_sn_multi),
        }
        for k, v in caps.items():
            self.state.set_override(f"sg.{k}", v, getattr(base, k))

    def _whatif_sync_current(self) -> None:
        eff, base = build_effective_inputs(self.state, self.data)
        pairs = [
            ("whatif_ss_spawn", eff.cur_contract_ss_spawn),
            ("whatif_ss_sn", eff.cur_contract_ss_sn),
            ("whatif_s_sg", eff.cur_contract_s_sg),
            ("whatif_ss_sg", eff.cur_contract_ss_sg),
            ("whatif_all_star", eff.cur_contract_all_star),
            ("whatif_radiant", eff.cur_contract_radiant),
            ("whatif_divine_sn_multi", eff.cur_divine_sn_multi),
        ]
        for k, v in pairs:
            self.state.set_override(f"sg.{k}", v, getattr(base, k))

    def _on_bh_changed(self, key: str, val: str | None) -> None:
        if self._updating or not val:
            return
        _, base = build_effective_inputs(self.state, self.data)
        self.state.set_override(f"sg.{key}", val, getattr(base, key))

    def _on_bh_amt(self, key: str, txt: str) -> None:
        if self._updating:
            return
        _, base = build_effective_inputs(self.state, self.data)
        parsed = _parse_amount(txt, getattr(base, key))
        self.state.set_override(f"sg.{key}", parsed, getattr(base, key))

    def _on_manual_item_changed(self, item_id: str, val: int) -> None:
        if self._updating:
            return
        manual = dict(self.state.get_manual("star_gain_checklist", {}) or {})
        manual[item_id] = int(val)
        self.state.set_manual("star_gain_checklist", manual)

    def _on_state_event(self, _event: str) -> None:
        self.refresh()

    def _on_i18n_changed(self) -> None:
        for ctrl in self.num_controls.values():
            ctrl.refresh_text()
        for ctrl in self.bool_controls.values():
            ctrl.refresh_text()
        for cb in (self.star_combo, self.bh1_combo, self.bh2_combo, self.cc_star_combo):
            self._populate_star_combo(cb)
        self.refresh()

    def refresh(self) -> None:
        self._updating = True
        eff, base = build_effective_inputs(self.state, self.data)
        self._last_result = compute_star_gain(eff, self.state, self.data)
        res = self._last_result
        notation = self.state.notation

        ov_count = self.state.count_overrides("sg.")
        self.override_badge.setText(f"已模拟修改 {ov_count} 项")
        self.override_badge.setVisible(ov_count > 0)

        # Sync right panel
        sim = self.state.is_simulation_mode
        for k, ctrl in self.num_controls.items():
            _, is_ov = self.state.get_effective(f"sg.{k}", getattr(base, k))
            ctrl.set_values(float(getattr(eff, k)), float(getattr(base, k)), is_ov)
            ctrl.set_mode_locked(sim)
        for k, ctrl in self.bool_controls.items():
            _, is_ov = self.state.get_effective(f"sg.{k}", getattr(base, k))
            ctrl.set_values(bool(getattr(eff, k)), is_ov)
            ctrl.set_mode_locked(sim)

        for cb, val in (
            (self.star_combo, eff.followed_star),
            (self.mode_combo, eff.farming_mode),
            (self.tier_combo, eff.card_tier),
            (self.bh1_combo, eff.bh_star1),
            (self.bh2_combo, eff.bh_star2),
            (self.cc_star_combo, eff.card_calc_star),
            (self.cc_goal_combo, eff.card_calc_goal),
        ):
            idx = cb.findData(val)
            if idx >= 0:
                cb.setCurrentIndex(idx)

        # Tab 1 KPIs
        self.kpi_star_hr.set_value(
            f"{format_number(res.star_gain_per_hour, notation=notation, decimals=2)} /h",
            f"卡牌倍率 ×{res.card_bonus:.2f} (多彩 ×{res.poly_star_multi:.2f})",
        )
        self.kpi_ss_hr.set_value(
            f"{format_number(res.super_star_gain_per_hour, notation=notation, decimals=2)} /h",
            f"有效超级生成率 {res.effective_super_spawn_rate:.2f}%",
        )
        self.kpi_speed.set_value(
            f"×{res.full_game_speed:.2f}",
            f"目标 {eff.target_floor} 层速度系数 ×{res.target_floor_speed_mult:.2f}",
        )
        self.kpi_elixir.set_value(
            f"{res.elixir_2x_pct * 100:.1f}%",
            f"来源清单已完成 {res.completed_items}/{res.total_items} ({res.completed_items / max(1, res.total_items) * 100:.0f}%)",
        )
        self.ctrl_f_note.setText(
            f"当前追踪星辰：{self.i18n.term(eff.followed_star)} · "
            f"Ctrl-F 离线满收益最低解锁层数：Floor {res.followed_star_ctrl_f_floor} · "
            f"有效全星辰倍率 ×{res.effective_all_star_multi:.2f} · 有效生成率 {res.effective_star_spawn_rate:.2f}"
        )

        # What If? grid
        cap_inc = eff.contract_cap_increase
        wi_meta = [
            ("whatif_ss_spawn", eff.cur_contract_ss_spawn, 5 + cap_inc),
            ("whatif_ss_sn", eff.cur_contract_ss_sn, 10 + cap_inc),
            ("whatif_s_sg", eff.cur_contract_s_sg, 5 + cap_inc),
            ("whatif_ss_sg", eff.cur_contract_ss_sg, 5 + cap_inc),
            ("whatif_all_star", eff.cur_contract_all_star, 5 + cap_inc),
            ("whatif_radiant", eff.cur_contract_radiant, 5 + cap_inc),
            ("whatif_divine_sn_multi", eff.cur_divine_sn_multi, max(5, eff.cur_divine_sn_multi)),
        ]
        for k, cur_v, cap_v in wi_meta:
            self.whatif_cur_lbls[k].setText(str(cur_v))
            self.whatif_cap_lbls[k].setText(str(cap_v))
            self.whatif_spins[k].setMaximum(max(cap_v, getattr(eff, k), 30))
            self.whatif_spins[k].setValue(getattr(eff, k))

        self.kpi_wi_star.set_value(
            f"{format_number(res.whatif_star_gain_per_hour, notation=notation, decimals=2)} /h",
            "假设洗点后普通星辰",
            delta_text=f"{res.whatif_star_delta_pct:+.1f}%",
            delta_positive=res.whatif_star_delta_pct >= 0,
        )
        self.kpi_wi_ss.set_value(
            f"{format_number(res.whatif_super_star_gain_per_hour, notation=notation, decimals=2)} /h",
            "假设洗点后超级星辰",
            delta_text=f"{res.whatif_super_delta_pct:+.1f}%",
            delta_positive=res.whatif_super_delta_pct >= 0,
        )

        # Tab 2: Black Hole & Card/Shard timers
        self.bh1_start.setText(format_number(eff.bh_star1_start, notation=notation, decimals=2))
        self.bh1_need.setText(format_number(eff.bh_star1_need, notation=notation, decimals=2))
        self.bh1_out.setText(f"{format_number(res.bh1_rate_per_hour, notation=notation, decimals=2)}/h  ·  {res.bh1_time_str}")

        self.bh2_start.setText(format_number(eff.bh_star2_start, notation=notation, decimals=2))
        self.bh2_need.setText(format_number(eff.bh_star2_need, notation=notation, decimals=2))
        self.bh2_out.setText(f"{format_number(res.bh2_rate_per_hour, notation=notation, decimals=2)}/h  ·  {res.bh2_time_str}")
        self.bh_total_lbl.setText(f"两颗星辰合计预计耗时：{res.bh_total_time_str} ({res.bh_total_hours:.2f} 小时)")

        self.kpi_cc_odds.set_value(
            format_number(res.card_calc_amount_needed, notation=notation, decimals=2),
            f"{self.i18n.term(eff.card_calc_star)} · {eff.card_calc_goal}",
        )
        self.kpi_cc_time.set_value(
            res.card_calc_time_str,
            f"速率 {format_number(res.card_calc_rate_per_hour, notation=notation, decimals=2)}/h",
        )
        self.cc_note.setText(
            f"提示：{self.i18n.term(eff.card_calc_star)} 离线 Ctrl-F 满收益需至少解锁至 Floor {res.card_calc_ctrl_f_floor}。"
        )

        for idx, s in enumerate(self.data["stars"]):
            self.stars_ref_table.setItem(idx, 0, QTableWidgetItem(self.i18n.term(s["name"])))
            w_i = QTableWidgetItem(f"W{s['world']}")
            w_i.setTextAlignment(Qt.AlignCenter)
            self.stars_ref_table.setItem(idx, 1, w_i)
            c_i = QTableWidgetItem(format_number(s["card_odds"], notation=notation, decimals=1))
            c_i.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.stars_ref_table.setItem(idx, 2, c_i)
            p_i = QTableWidgetItem(format_number(s["poly_shard_odds"], notation=notation, decimals=1))
            p_i.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.stars_ref_table.setItem(idx, 3, p_i)
            f_i = QTableWidgetItem(f"F{s['ctrl_f_floor']}")
            f_i.setTextAlignment(Qt.AlignCenter)
            self.stars_ref_table.setItem(idx, 4, f_i)

        self._updating = False
        self._refresh_whats_left()
        self._refresh_checklist_table()

    def _refresh_whats_left(self) -> None:
        res = getattr(self, "_last_result", None)
        if res is None:
            return
        ob_filter = self.wl_ob_combo.currentData()
        max_ob = res.inputs.obelisk_level if ob_filter == 0 else (9999 if ob_filter == -1 else int(ob_filter))
        w_filter = int(self.wl_world_combo.currentData() or 0)
        cat_filter = self.wl_cat_combo.currentData() or ""
        imp_filter = self.wl_impact_combo.currentData() or "all"

        filtered = []
        for r in res.checklist_rows:
            if r.remaining <= 0:
                continue
            if r.req_obelisk > max_ob:
                continue
            if w_filter > 0 and r.req_world != w_filter:
                continue
            if cat_filter and r.category != cat_filter:
                continue
            if imp_filter == "stars" and not r.affects_stars:
                continue
            if imp_filter == "super" and not r.affects_super:
                continue
            filtered.append(r)

        self.wl_summary.setText(
            f"符合条件的未满级提升项：{len(filtered)} 项（全清单剩余 {res.remaining_items} / {res.total_items} 项未满级）"
        )

        self.wl_table.setSortingEnabled(False)
        self.wl_table.setRowCount(len(filtered))
        for i, r in enumerate(filtered):
            cat_full = CATEGORY_LABELS_ZH.get(r.category, r.category)
            cat_short = cat_full.split(" (")[0]
            cat_item = QTableWidgetItem(cat_short)
            cat_item.setToolTip(cat_full)
            self.wl_table.setItem(i, 0, cat_item)
            u_item = QTableWidgetItem(self.i18n.term(r.upgrade))
            tip = self.i18n.tooltip(r.upgrade, json_key=r.json_key or None)
            if r.relevant_stat:
                tip += f"\n相关属性：{self.i18n.term(r.relevant_stat)}"
            u_item.setToolTip(tip)
            self.wl_table.setItem(i, 1, u_item)

            prog_it = QTableWidgetItem(f"{r.current_level}/{r.cap}")
            prog_it.setTextAlignment(Qt.AlignCenter)
            prog_it.setForeground(QColor("#FBBF24"))
            self.wl_table.setItem(i, 2, prog_it)

            ob_it = QTableWidgetItem()
            ob_it.setData(Qt.DisplayRole, int(r.req_obelisk))
            ob_it.setTextAlignment(Qt.AlignCenter)
            self.wl_table.setItem(i, 3, ob_it)

            wi = QTableWidgetItem(f"W{r.req_world}")
            wi.setTextAlignment(Qt.AlignCenter)
            self.wl_table.setItem(i, 4, wi)

            imp_parts = []
            if r.affects_stars:
                imp_parts.append("星辰")
            if r.affects_super:
                imp_parts.append("超星")
            if not imp_parts:
                imp_parts.append("上限/前置")
            ii = QTableWidgetItem(" + ".join(imp_parts))
            ii.setTextAlignment(Qt.AlignCenter)
            self.wl_table.setItem(i, 5, ii)
        self.wl_table.setSortingEnabled(True)

    def _refresh_checklist_table(self) -> None:
        res = getattr(self, "_last_result", None)
        if res is None:
            return
        q = self.cl_search.text().strip().lower()
        cat_filter = self.cl_cat_combo.currentData() or ""
        manual_only = self.cl_manual_only.isChecked()

        rows = []
        for r in res.checklist_rows:
            if cat_filter and r.category != cat_filter:
                continue
            if manual_only and not r.is_manual:
                continue
            if q:
                hay = f"{r.category} {CATEGORY_LABELS_ZH.get(r.category, '')} {r.upgrade} {self.i18n.term(r.upgrade)} {r.relevant_stat}".lower()
                if q not in hay:
                    continue
            rows.append(r)

        self._updating = True
        self.cl_table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            self.cl_table.setRowHeight(i, 36)
            cat_full = CATEGORY_LABELS_ZH.get(r.category, r.category)
            cat_item = QTableWidgetItem(cat_full.split(" (")[0])
            cat_item.setToolTip(cat_full)
            self.cl_table.setItem(i, 0, cat_item)
            u_item = QTableWidgetItem(self.i18n.term(r.upgrade))
            tip = self.i18n.tooltip(r.upgrade, json_key=r.json_key or None)
            if r.relevant_stat:
                tip += f"\n相关属性：{self.i18n.term(r.relevant_stat)}"
            u_item.setToolTip(tip)
            self.cl_table.setItem(i, 1, u_item)

            src_item = QTableWidgetItem("手动填报" if r.is_manual else "JSON 自动")
            src_item.setTextAlignment(Qt.AlignCenter)
            src_item.setForeground(QColor("#F59E0B") if r.is_manual else QColor("#38BDF8"))
            self.cl_table.setItem(i, 2, src_item)

            if r.is_manual:
                sp = QSpinBox()
                sp.setRange(0, max(r.cap, 500))
                sp.setFixedHeight(28)
                sp.setValue(r.current_level)
                sp.setAlignment(Qt.AlignRight)
                sp.setKeyboardTracking(False)
                sp.valueChanged.connect(lambda v, iid=r.id: self._on_manual_item_changed(iid, v))
                self.cl_table.setCellWidget(i, 3, sp)
            else:
                self.cl_table.removeCellWidget(i, 3)
                ci = QTableWidgetItem(str(r.current_level))
                ci.setTextAlignment(Qt.AlignCenter)
                self.cl_table.setItem(i, 3, ci)

            st_item = QTableWidgetItem(
                f"✓ {r.current_level}/{r.cap}" if r.remaining == 0 else f"{r.current_level}/{r.cap}"
            )
            st_item.setTextAlignment(Qt.AlignCenter)
            st_item.setForeground(QColor("#34D399") if r.remaining == 0 else QColor("#FBBF24"))
            self.cl_table.setItem(i, 4, st_item)
        self._updating = False
