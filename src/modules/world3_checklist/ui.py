"""World 3 Checklist PySide6 UI."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from src.core.assets import AssetManager
from src.core.i18n import I18nManager
from src.core.state import AppState
from src.modules.world3_checklist.engine import (
    compute_progress,
    evaluate_json_hint,
    has_json_check,
    load_world3_data,
    sync_json_milestones,
)


class World3ChecklistView(QWidget):
    def __init__(self, state: AppState, i18n: I18nManager, assets: AssetManager, parent=None) -> None:
        super().__init__(parent)
        self.state = state
        self.i18n = i18n
        self.assets = assets
        self.data = load_world3_data()
        self._checkbox_widgets: dict[str, tuple[QCheckBox, dict, QWidget]] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 14, 18, 14)
        root.setSpacing(12)

        # Header
        hdr = QHBoxLayout()
        tcol = QVBoxLayout()
        tcol.setSpacing(2)
        h1 = QLabel("世界 3 进度与备战清单")
        h1.setProperty("role", "h1")
        sub = QLabel("来源：Frugal Leopard's World 3 Checklist · 勾选状态自动本地保存，重新导入 JSON 不会丢失进度；悬停任意条目可查看英文原版。")
        sub.setProperty("role", "muted")
        tcol.addWidget(h1)
        tcol.addWidget(sub)
        hdr.addLayout(tcol, 1)

        self.btn_sync = QPushButton("从 JSON 自动勾选已达标项")
        self.btn_sync.setProperty("variant", "primary")
        self.btn_sync.clicked.connect(self._sync_from_json)
        hdr.addWidget(self.btn_sync)

        self.btn_clear = QPushButton("清空全部勾选")
        self.btn_clear.setProperty("variant", "danger")
        self.btn_clear.clicked.connect(self._clear_all)
        hdr.addWidget(self.btn_clear)
        root.addLayout(hdr)

        # Progress bar + Filter bar
        bar_card = QFrame()
        bar_card.setProperty("card", "true")
        bl = QVBoxLayout(bar_card)
        bl.setContentsMargins(14, 10, 14, 10)
        bl.setSpacing(8)

        p_row = QHBoxLayout()
        self.prog_lbl = QLabel("总体进度：0 / 0")
        self.prog_lbl.setStyleSheet("font-weight: 700; color: #22D3EE;")
        p_row.addWidget(self.prog_lbl)
        self.prog_bar = QProgressBar()
        p_row.addWidget(self.prog_bar, 1)
        bl.addLayout(p_row)

        f_row = QHBoxLayout()
        f_row.setSpacing(10)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("搜索中文或英文关键词（如 黑洞 / Cthulhu / 蝴蝶 / Dino）...")
        self.search_edit.textChanged.connect(self._apply_filters)
        f_row.addWidget(self.search_edit, 1)

        self.filter_combo = QComboBox()
        self.filter_combo.addItem("显示全部", "all")
        self.filter_combo.addItem("仅看未完成", "todo")
        self.filter_combo.addItem("仅看已完成", "done")
        self.filter_combo.addItem("仅看 JSON 自动项", "json_auto")
        self.filter_combo.addItem("仅看需手动项", "manual_only")
        self.filter_combo.currentIndexChanged.connect(self._apply_filters)
        f_row.addWidget(self.filter_combo)

        self.chk_hide_opt = QCheckBox("隐藏 [可选] 项")
        self.chk_hide_opt.stateChanged.connect(self._apply_filters)
        f_row.addWidget(self.chk_hide_opt)
        bl.addLayout(f_row)
        root.addWidget(bar_card)

        # Section Tabs
        self.tabs = QTabWidget()
        self.section_tab_indices: dict[str, int] = {}
        for sec in self.data["sections"]:
            page = self._build_section_page(sec)
            idx = self.tabs.addTab(page, sec["title_zh"])
            self.section_tab_indices[sec["id"]] = idx
        root.addWidget(self.tabs, 1)

        self.state.subscribe(self._on_state_event)
        self.i18n.subscribe(self._refresh_texts)
        if self.state.has_json:
            sync_json_milestones(self.data, self.state)
        self.refresh()

    def _on_state_event(self, event: str) -> None:
        if event == "json_imported" and self.state.has_json:
            sync_json_milestones(self.data, self.state)
        self.refresh()

    def _build_section_page(self, sec: dict) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(14, 12, 14, 16)
        lay.setSpacing(6)

        if sec.get("note_zh"):
            note = QLabel(f"📌 {sec['note_zh']}")
            note.setProperty("role", "muted")
            note.setWordWrap(True)
            note.setToolTip(sec.get("note_en", ""))
            lay.addWidget(note)

        for item in sec["items"]:
            if item.get("is_group"):
                grp = QLabel(item["zh"])
                grp.setStyleSheet("color: #F59E0B; font-weight: 700; margin-top: 8px; padding: 4px 6px; background-color: #1F1B14; border-radius: 5px;")
                grp.setToolTip(f"英文原版：{item['en']}")
                lay.addWidget(grp)
                continue

            row_frame = QFrame()
            row_frame.setStyleSheet("QFrame { background-color: #171C29; border: 1px solid #232C3F; border-radius: 7px; } QFrame:hover { border-color: #334155; }")
            rl = QHBoxLayout(row_frame)
            left_pad = 30 if item.get("indent") else 12
            rl.setContentsMargins(left_pad, 7, 12, 7)
            rl.setSpacing(8)

            chk = QCheckBox(item["zh"])
            chk.setToolTip(f"游戏英文原版：{item['en']}")
            chk.stateChanged.connect(lambda st, iid=item["id"]: self._on_item_toggled(iid, st != 0))
            rl.addWidget(chk, 1)

            hint_lbl = QLabel("")
            hint_lbl.setObjectName("json_hint")
            hint_lbl.setVisible(False)
            rl.addWidget(hint_lbl)

            lay.addWidget(row_frame)
            self._checkbox_widgets[item["id"]] = (chk, item, row_frame)

        lay.addStretch(1)
        scroll.setWidget(inner)
        return scroll

    def _on_item_toggled(self, item_id: str, checked: bool) -> None:
        cur = dict(self.state.get_manual("world3_checklist", {}))
        cur[item_id] = checked
        self.state.set_manual("world3_checklist", cur)

    def _sync_from_json(self) -> None:
        if not self.state.has_json:
            QMessageBox.information(self, "尚未导入 JSON", "请先到左侧“存档与属性中心”导入游戏 JSON。")
            return
        newly = sync_json_milestones(self.data, self.state)
        QMessageBox.information(
            self,
            "同步完成",
            f"已扫描全部 80 项 JSON 自动检测规则（传说鱼/献祭/雕像/钓鱼强化/技能树/神圣挑战/黑洞/方尖碑/蝴蝶），本次新自动勾选 {newly} 项已达标里程碑！",
        )

    def _clear_all(self) -> None:
        if QMessageBox.question(self, "确认清空", "确定清空世界 3 进度清单中的所有勾选记录吗？") == QMessageBox.Yes:
            self.state.set_manual("world3_checklist", {})

    def _refresh_texts(self) -> None:
        for iid, (chk, item, _frame) in self._checkbox_widgets.items():
            if self.i18n.mode == I18nManager.MODE_EN:
                chk.setText(item["en"])
                chk.setToolTip(f"中文：{item['zh']}")
            elif self.i18n.mode == I18nManager.MODE_ZH_EN:
                chk.setText(f"{item['zh']}  ({item['en']})")
                chk.setToolTip(f"游戏英文原版：{item['en']}")
            else:
                chk.setText(item["zh"])
                chk.setToolTip(f"游戏英文原版：{item['en']}")

    def _apply_filters(self) -> None:
        q = self.search_edit.text().strip().lower()
        mode = self.filter_combo.currentData()
        hide_opt = self.chk_hide_opt.isChecked()
        checked_map = self.state.get_manual("world3_checklist", {})

        for iid, (_chk, item, frame) in self._checkbox_widgets.items():
            is_done = bool(checked_map.get(iid, False))
            visible = True
            if mode == "todo" and is_done:
                visible = False
            elif mode == "done" and not is_done:
                visible = False
            elif mode == "json_auto" and not has_json_check(item):
                visible = False
            elif mode == "manual_only" and has_json_check(item):
                visible = False
            if hide_opt and item.get("optional"):
                visible = False
            if q and (q not in item["zh"].lower()) and (q not in item["en"].lower()):
                visible = False
            frame.setVisible(visible)

    def refresh(self) -> None:
        checked_map = self.state.get_manual("world3_checklist", {})
        done, total, by_sec = compute_progress(self.data, checked_map)
        pct = int(round(100.0 * done / total)) if total > 0 else 0
        self.prog_lbl.setText(f"总体进度：{done} / {total} ({pct}%)")
        self.prog_bar.setRange(0, max(total, 1))
        self.prog_bar.setValue(done)

        for sec in self.data["sections"]:
            sp = by_sec[sec["id"]]
            idx = self.section_tab_indices[sec["id"]]
            short = sec["title_zh"].split("：")[-1]
            self.tabs.setTabText(idx, f"{short} ({sp.done}/{sp.total})")

        for iid, (chk, item, frame) in self._checkbox_widgets.items():
            is_done = bool(checked_map.get(iid, False))
            chk.blockSignals(True)
            chk.setChecked(is_done)
            chk.blockSignals(False)
            chk.setStyleSheet("color: #64748B; text-decoration: line-through;" if is_done else "color: #EDF2F7;")

            hint_lbl = frame.findChild(QLabel, "json_hint")
            if hint_lbl:
                if has_json_check(item):
                    hint = evaluate_json_hint(item, self.state)
                    if hint is True:
                        hint_lbl.setText("✓ JSON 已达标")
                        hint_lbl.setProperty("role", "badge_max")
                        hint_lbl.setToolTip("当前导入的 JSON 已确认达到此里程碑要求")
                    elif hint is False:
                        hint_lbl.setText("JSON 未达标")
                        hint_lbl.setProperty("role", "badge_unmax")
                        hint_lbl.setToolTip("当前导入的 JSON 尚未达到此里程碑要求")
                    else:
                        hint_lbl.setText("JSON 自动")
                        hint_lbl.setProperty("role", "badge_pos")
                        hint_lbl.setToolTip("导入游戏 JSON 后将自动检测此项进度并勾选")
                    hint_lbl.style().unpolish(hint_lbl)
                    hint_lbl.style().polish(hint_lbl)
                    hint_lbl.setVisible(True)
                else:
                    hint_lbl.setText("手动")
                    hint_lbl.setProperty("role", "badge_manual")
                    hint_lbl.setToolTip("官方 JSON 不导出此项，勾选后将永久保存在本地")
                    hint_lbl.style().unpolish(hint_lbl)
                    hint_lbl.style().polish(hint_lbl)
                    hint_lbl.setVisible(True)

        self._refresh_texts()
        self._apply_filters()
