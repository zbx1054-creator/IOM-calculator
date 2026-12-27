"""Main application shell: top toolbar, plugin-driven sidebar, bilingual switcher, and stacked workspace."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QCloseEvent
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from src import __version__
from src.core.assets import AssetManager
from src.core.i18n import I18nManager
from src.core.registry import ModuleRegistry
from src.core.state import AppState
from src.ui.guide_view import GuideView
from src.ui.module_manager_view import ModuleManagerView
from src.ui.save_hub_view import SaveHubView


class MainWindow(QMainWindow):
    def __init__(self, state: AppState, i18n: I18nManager, registry: ModuleRegistry, assets: AssetManager) -> None:
        super().__init__()
        self.state = state
        self.i18n = i18n
        self.registry = registry
        self.assets = assets

        self.setWindowTitle(f"IOM Calculator — Idle Obelisk Miner 综合计算器 v{__version__}")
        self.resize(1340, 840)
        self.setMinimumSize(1060, 680)
        app_icon = self.assets.icon("items/gem.png", 32)
        if not app_icon.isNull():
            self.setWindowIcon(app_icon)

        # Load persisted i18n settings
        self.i18n.load_settings(self.state.preferences.get("i18n", {}))
        self.i18n.subscribe(self._persist_i18n)

        central = QWidget()
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        outer.addWidget(self._build_topbar())

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        self.sidebar = self._build_sidebar()
        body.addWidget(self.sidebar)

        self.stack = QStackedWidget()
        body.addWidget(self.stack, 1)
        outer.addLayout(body, 1)

        # Core built-in pages + dynamically instantiated plugin module pages
        self._pages: dict[str, QWidget] = {}
        self._nav_buttons: dict[str, QPushButton] = {}
        self._current_page_id: str = "save_hub"

        self._init_pages()
        self._rebuild_sidebar_nav()
        self.navigate("save_hub")

        self.state.subscribe(self._on_state_changed)
        self.i18n.subscribe(self._refresh_nav_labels)
        self._refresh_topbar()

    def _build_topbar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("TopBar")
        bar.setFixedHeight(54)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(16, 6, 16, 6)
        lay.setSpacing(10)

        logo = QLabel()
        pm = self.assets.pixmap("items/gem.png", 26)
        if not pm.isNull():
            logo.setPixmap(pm)
        lay.addWidget(logo)

        title = QLabel(f"IOM 综合计算器")
        title.setStyleSheet("font-size: 16px; font-weight: 800; color: #F8FAFC; letter-spacing: 0.5px;")
        lay.addWidget(title)

        ver = QLabel(f"v{__version__}")
        ver.setProperty("role", "badge_pos")
        ver.setFixedHeight(22)
        lay.addWidget(ver)

        lay.addSpacing(12)

        # JSON status pill (clickable -> Save Hub)
        self.btn_json_pill = QPushButton("未导入 JSON · 点击导入")
        self.btn_json_pill.setProperty("variant", "ghost")
        self.btn_json_pill.clicked.connect(lambda: self.navigate("save_hub"))
        lay.addWidget(self.btn_json_pill)

        # Reality vs Simulation Mode master switch
        self.btn_mode_toggle = QPushButton("真实模式")
        self.btn_mode_toggle.setCursor(Qt.PointingHandCursor)
        self.btn_mode_toggle.clicked.connect(self._on_toggle_work_mode)
        lay.addWidget(self.btn_mode_toggle)

        lay.addStretch(1)

        # Profile selector
        lay.addWidget(QLabel("方案："))
        self.profile_combo = QComboBox()
        self.profile_combo.setMinimumWidth(140)
        self.profile_combo.currentTextChanged.connect(self._on_profile_combo_changed)
        lay.addWidget(self.profile_combo)

        # Notation selector
        self.notation_combo = QComboBox()
        self.notation_combo.addItem("标准 (k/m/b)", "standard")
        self.notation_combo.addItem("科学 (1.2e6)", "scientific")
        self.notation_combo.setCurrentIndex(0 if self.state.notation == "standard" else 1)
        self.notation_combo.currentIndexChanged.connect(self._on_notation_changed)
        lay.addWidget(self.notation_combo)

        # Bilingual mode switcher
        self.lang_combo = QComboBox()
        self.lang_combo.addItem("纯中文（悬停看英文）", I18nManager.MODE_ZH_HOVER)
        self.lang_combo.addItem("中英对照（括号展开）", I18nManager.MODE_ZH_EN)
        self.lang_combo.addItem("纯英文原版", I18nManager.MODE_EN)
        mode_map = {I18nManager.MODE_ZH_HOVER: 0, I18nManager.MODE_ZH_EN: 1, I18nManager.MODE_EN: 2}
        self.lang_combo.setCurrentIndex(mode_map.get(self.i18n.mode, 0))
        self.lang_combo.currentIndexChanged.connect(self._on_lang_changed)
        lay.addWidget(self.lang_combo)

        # Category filter menu button for inline parentheses
        self.btn_cat_menu = QPushButton("原名分类 ▾")
        self.btn_cat_menu.setProperty("variant", "ghost")
        self.btn_cat_menu.setToolTip("选择在“中英对照（括号展开）”模式下，哪些游戏术语类别直接附带英文括号")
        self.cat_menu = QMenu(self)
        self._cat_actions: dict[str, QAction] = {}
        for cat_id, info in self.i18n.categories.items():
            act = QAction(f"{info['zh']} ({info['en']})", self)
            act.setCheckable(True)
            act.setChecked(self.i18n.expanded_categories.get(cat_id, True))
            act.toggled.connect(lambda checked, cid=cat_id: self.i18n.set_category_expanded(cid, checked))
            self.cat_menu.addAction(act)
            self._cat_actions[cat_id] = act
        self.btn_cat_menu.setMenu(self.cat_menu)
        lay.addWidget(self.btn_cat_menu)

        return bar

    def _build_sidebar(self) -> QFrame:
        sb = QFrame()
        sb.setObjectName("Sidebar")
        sb.setFixedWidth(228)
        lay = QVBoxLayout(sb)
        lay.setContentsMargins(10, 12, 10, 12)
        lay.setSpacing(6)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        nav_holder = QWidget()
        nav_holder.setStyleSheet("background-color: transparent;")
        self.nav_layout = QVBoxLayout(nav_holder)
        self.nav_layout.setContentsMargins(0, 0, 0, 0)
        self.nav_layout.setSpacing(4)
        scroll.setWidget(nav_holder)
        lay.addWidget(scroll, 1)

        footer = QLabel("Idle Obelisk Miner\nGitHub 持续维护中")
        footer.setProperty("role", "muted")
        footer.setAlignment(Qt.AlignCenter)
        lay.addWidget(footer)
        return sb

    def _init_pages(self) -> None:
        self._add_page("save_hub", SaveHubView(self.state, self.i18n, self.assets))
        for desc in self.registry.all_modules():
            self._add_page(desc.module_id, desc.factory(self.state, self.i18n, self.assets))

        mod_mgr = ModuleManagerView(self.registry, self.state, self.i18n, self.assets)
        mod_mgr.modulesChanged.connect(self._rebuild_sidebar_nav)
        self._add_page("module_manager", mod_mgr)
        self._add_page("guide", GuideView())

    def _add_page(self, page_id: str, widget: QWidget) -> None:
        self._pages[page_id] = widget
        self.stack.addWidget(widget)

    def _make_nav_btn(self, page_id: str, label: str, icon_path: str, tooltip: str = "") -> QPushButton:
        btn = QPushButton(f"  {label}")
        btn.setProperty("nav", "true")
        btn.setCursor(Qt.PointingHandCursor)
        ic = self.assets.icon(icon_path, 20)
        if not ic.isNull():
            btn.setIcon(ic)
        if tooltip:
            btn.setToolTip(tooltip)
        btn.clicked.connect(lambda _=False, pid=page_id: self.navigate(pid))
        self._nav_buttons[page_id] = btn
        return btn

    def _add_section_header(self, text: str) -> None:
        lbl = QLabel(text)
        lbl.setStyleSheet("color: #64748B; font-size: 11px; font-weight: 700; padding: 8px 6px 2px 6px;")
        self.nav_layout.addWidget(lbl)

    def _rebuild_sidebar_nav(self) -> None:
        while self.nav_layout.count():
            it = self.nav_layout.takeAt(0)
            w = it.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        self._nav_buttons.clear()

        self._add_section_header("数据中心")
        self.nav_layout.addWidget(
            self._make_nav_btn("save_hub", "存档与属性中心", "items/obelisk.png", "导入游戏 EXPORTSTATS JSON 与管理模拟方案")
        )

        self._add_section_header("计算器模块")
        order = self.state.preferences.get("modules_order", [])
        disabled = self.state.preferences.get("modules_disabled", [])
        for desc in self.registry.visible_modules(order, disabled):
            title = desc.title_en if self.i18n.mode == I18nManager.MODE_EN else desc.title_zh
            self.nav_layout.addWidget(
                self._make_nav_btn(desc.module_id, title, desc.icon_name, f"{desc.title_en}\n{desc.description_zh}")
            )

        self._add_section_header("系统与帮助")
        self.nav_layout.addWidget(
            self._make_nav_btn("module_manager", "模块管理器", "items/void_drone.png", "开启/隐藏或排序计算器模块")
        )
        self.nav_layout.addWidget(
            self._make_nav_btn("guide", "使用说明与帮助", "items/contract.png", "如何导出 JSON、双层模拟说明与版本日志")
        )
        self.nav_layout.addStretch(1)
        self._highlight_active_nav()

    def _refresh_nav_labels(self) -> None:
        self._rebuild_sidebar_nav()

    def _highlight_active_nav(self) -> None:
        for pid, btn in self._nav_buttons.items():
            btn.setProperty("active", "true" if pid == self._current_page_id else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def navigate(self, page_id: str) -> None:
        if page_id not in self._pages:
            return
        self._current_page_id = page_id
        self.stack.setCurrentWidget(self._pages[page_id])
        self._highlight_active_nav()

    def _on_state_changed(self, _event: str) -> None:
        self._refresh_topbar()

    def _refresh_topbar(self) -> None:
        if self.state.has_json:
            ov = self.state.count_overrides()
            ov_str = f" · {ov} 项模拟中" if ov > 0 else ""
            self.btn_json_pill.setText(f"● 已载入 {self.state.game_version} ({self.state.stats_count}项){ov_str}")
            self.btn_json_pill.setStyleSheet(
                "QPushButton { background-color: #112922; border: 1px solid #34D39988; color: #34D399; font-weight: 600; padding: 4px 10px; border-radius: 7px; }"
            )
        else:
            self.btn_json_pill.setText("○ 未导入 JSON · 点击导入")
            self.btn_json_pill.setStyleSheet(
                "QPushButton { background-color: #292012; border: 1px solid #F59E0B88; color: #FBBF24; font-weight: 600; padding: 4px 10px; border-radius: 7px; }"
            )

        # Update Reality vs Simulation mode switch pill
        if self.state.is_simulation_mode:
            ov_cnt = self.state.count_overrides()
            self.btn_mode_toggle.setText(f"🧪 模拟模式 ({ov_cnt}项) · 点此返回真实" if ov_cnt > 0 else "🧪 模拟模式 · 点此返回真实")
            self.btn_mode_toggle.setProperty("mode", "simulation")
            self.btn_mode_toggle.setToolTip("当前为【模拟模式】：所有字段均已解锁可自由假设；切回真实模式或关闭前可选择是否保存模拟结果。")
        else:
            self.btn_mode_toggle.setText("📌 真实模式 · 点此切模拟")
            self.btn_mode_toggle.setProperty("mode", "reality")
            self.btn_mode_toggle.setToolTip("当前为【真实模式】：JSON 属性锁定防误改，所有标有“手动”的非 JSON / 内购项可填并永久保存；点击可切换至模拟沙盒。")
        self.btn_mode_toggle.style().unpolish(self.btn_mode_toggle)
        self.btn_mode_toggle.style().polish(self.btn_mode_toggle)

        self.profile_combo.setEnabled(self.state.is_simulation_mode)
        self.profile_combo.setToolTip(
            "模拟方案快照（仅模拟模式生效）"
            if self.state.is_simulation_mode
            else "当前为真实模式；切换到【模拟模式】后可自由切换多套模拟方案"
        )
        self.profile_combo.blockSignals(True)
        self.profile_combo.clear()
        for pname in self.state.list_profiles():
            self.profile_combo.addItem(pname)
        idx = self.profile_combo.findText(self.state.active_profile)
        if idx >= 0:
            self.profile_combo.setCurrentIndex(idx)
        self.profile_combo.blockSignals(False)

    def _ask_leave_simulation(self, closing: bool = False) -> str:
        """Ask user whether to save or discard simulation overrides. Returns 'save' | 'discard' | 'cancel'."""
        ov_cnt = self.state.count_overrides()
        box = QMessageBox(self)
        box.setWindowTitle("关闭软件 — 是否保留模拟数据？" if closing else "切换回真实模式 — 是否保存本次模拟？")
        box.setIcon(QMessageBox.Question)
        box.setText(
            f"当前模拟方案“{self.state.active_profile}”包含 {ov_cnt} 项模拟改动。\n"
            f"请选择如何处理这些模拟数据（你的真实 JSON 与永久手动数据不会受任何影响）："
        )
        btn_save = box.addButton("保存模拟方案" + ("并退出" if closing else "并返回真实"), QMessageBox.AcceptRole)
        btn_discard = box.addButton("不保存，还原回真实数据", QMessageBox.DestructiveRole)
        btn_cancel = box.addButton("取消（继续模拟）", QMessageBox.RejectRole)
        box.setDefaultButton(btn_save)
        box.exec()
        clicked = box.clickedButton()
        if clicked == btn_save:
            return "save"
        if clicked == btn_discard:
            return "discard"
        return "cancel"

    def _on_toggle_work_mode(self) -> None:
        if not self.state.is_simulation_mode:
            self.state.enter_simulation_mode()
            return
        if self.state.has_unsaved_sim_changes:
            choice = self._ask_leave_simulation(closing=False)
            if choice == "cancel":
                return
            self.state.exit_simulation_mode(save_changes=(choice == "save"))
        else:
            self.state.exit_simulation_mode(save_changes=True)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.state.is_simulation_mode and self.state.has_unsaved_sim_changes:
            choice = self._ask_leave_simulation(closing=True)
            if choice == "cancel":
                event.ignore()
                return
            self.state.exit_simulation_mode(save_changes=(choice == "save"))
        else:
            if self.state.auto_save_reality:
                self.state.save()
        event.accept()

    def _on_profile_combo_changed(self, name: str) -> None:
        if name:
            self.state.switch_profile(name)

    def _on_notation_changed(self, _idx: int) -> None:
        val = self.notation_combo.currentData()
        if val:
            self.state.set_notation(val)

    def _on_lang_changed(self, _idx: int) -> None:
        mode = self.lang_combo.currentData()
        if mode:
            self.i18n.set_mode(mode)

    def _persist_i18n(self) -> None:
        self.state.preferences["i18n"] = self.i18n.export_settings()
        self.state.save()
