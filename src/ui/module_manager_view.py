"""Module Manager view: toggle visibility and reorder plugin calculator modules."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from src.core.assets import AssetManager
from src.core.i18n import I18nManager
from src.core.registry import ModuleRegistry
from src.core.state import AppState
from src.ui.widgets import SectionCard


PLANNED_MODULES = [
    ("v0.2 计划", "宝石综合计算器 2.2 (Ultimate Gem Calculator)", "包含宝石/遗物收益、可视化炸弹循环编辑器、礼物期望、神圣宝箱重随概率与 Rodys Relic DLC。"),
    ("v0.3 计划", "星辰收益清单 V2.0.6 (Star Gain Checklist)", "全来源星辰/超级星辰追踪，以及 What's Left 剩余提升收益排序预测。"),
    ("v0.3 计划", "契约与伤害计算器 2.0 (Contract / Damage Calc)", "契约期望点数与重生判断、升级所需契约统计与镐子伤害模拟。"),
    ("v0.4 计划", "钓鱼模拟 V3.3.3 (Let's Go Fishing)", "Obefish 升级覆盖模拟、船坞刷鱼与卡牌效率、传说鱼献祭与消耗计算。"),
]


class ModuleManagerView(QWidget):
    modulesChanged = Signal()

    def __init__(
        self,
        registry: ModuleRegistry,
        state: AppState,
        i18n: I18nManager,
        assets: AssetManager,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.registry = registry
        self.state = state
        self.i18n = i18n
        self.assets = assets

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        self.lay = QVBoxLayout(content)
        self.lay.setContentsMargins(22, 18, 22, 24)
        self.lay.setSpacing(16)

        h1 = QLabel("模块管理器")
        h1.setProperty("role", "h1")
        sub = QLabel("采用插件化模块注册架构。你可以随时启用/隐藏任意计算器模块，或调整它们在左侧导航栏中的显示顺序。")
        sub.setProperty("role", "muted")
        self.lay.addWidget(h1)
        self.lay.addWidget(sub)

        self.active_card = SectionCard("已安装计算模块", "勾选控制是否显示在左侧菜单；点击上下箭头调整排序。")
        self.rows_layout = QVBoxLayout()
        self.rows_layout.setSpacing(8)
        self.active_card.body_layout.addLayout(self.rows_layout)
        self.lay.addWidget(self.active_card)

        roadmap_card = SectionCard("后续版本规划模块（源表格已归整就绪）", "后续版本更新后将自动出现在上方列表，无需重做配置。")
        for ver, title, desc in PLANNED_MODULES:
            row = QFrame()
            row.setStyleSheet("background-color: #131824; border: 1px dashed #2D384F; border-radius: 8px;")
            rl = QHBoxLayout(row)
            rl.setContentsMargins(12, 10, 12, 10)
            badge = QLabel(ver)
            badge.setProperty("role", "badge_override")
            badge.setFixedWidth(72)
            rl.addWidget(badge)
            col = QVBoxLayout()
            t = QLabel(title)
            t.setStyleSheet("font-weight: 600; color: #CBD5E1;")
            d = QLabel(desc)
            d.setProperty("role", "muted")
            d.setWordWrap(True)
            col.addWidget(t)
            col.addWidget(d)
            rl.addLayout(col, 1)
            roadmap_card.body_layout.addWidget(row)
        self.lay.addWidget(roadmap_card)

        self.lay.addStretch(1)
        scroll.setWidget(content)
        root.addWidget(scroll)
        self.refresh()

    def refresh(self) -> None:
        while self.rows_layout.count():
            item = self.rows_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        order = self.state.preferences.get("modules_order", [])
        disabled = set(self.state.preferences.get("modules_disabled", []))
        mods = self.registry.all_modules(order)
        mod_ids = [m.module_id for m in mods]

        for idx, m in enumerate(mods):
            frame = QFrame()
            frame.setStyleSheet("background-color: #131824; border: 1px solid #263044; border-radius: 8px;")
            hl = QHBoxLayout(frame)
            hl.setContentsMargins(12, 10, 12, 10)
            hl.setSpacing(10)

            chk = QCheckBox()
            chk.setChecked(m.module_id not in disabled)
            chk.setEnabled(m.can_disable)
            chk.stateChanged.connect(lambda st, mid=m.module_id: self._toggle_module(mid, st != 0))
            hl.addWidget(chk)

            ic = QLabel()
            pm = self.assets.pixmap(m.icon_name, 26)
            if not pm.isNull():
                ic.setPixmap(pm)
            ic.setFixedSize(28, 28)
            hl.addWidget(ic)

            col = QVBoxLayout()
            col.setSpacing(2)
            title = QLabel(f"{m.title_zh}  ({m.title_en})   v{m.version}")
            title.setStyleSheet("font-weight: 700; color: #F8FAFC;")
            desc = QLabel(f"{m.description_zh}  ·  来源：{m.source_sheet}")
            desc.setProperty("role", "muted")
            desc.setWordWrap(True)
            col.addWidget(title)
            col.addWidget(desc)
            hl.addLayout(col, 1)

            btn_up = QPushButton("▲")
            btn_up.setProperty("variant", "ghost")
            btn_up.setFixedSize(30, 28)
            btn_up.setEnabled(idx > 0)
            btn_up.clicked.connect(lambda _=False, i=idx, ids=mod_ids: self._move(ids, i, i - 1))
            hl.addWidget(btn_up)

            btn_dn = QPushButton("▼")
            btn_dn.setProperty("variant", "ghost")
            btn_dn.setFixedSize(30, 28)
            btn_dn.setEnabled(idx < len(mods) - 1)
            btn_dn.clicked.connect(lambda _=False, i=idx, ids=mod_ids: self._move(ids, i, i + 1))
            hl.addWidget(btn_dn)

            self.rows_layout.addWidget(frame)

    def _toggle_module(self, module_id: str, enabled: bool) -> None:
        dis = set(self.state.preferences.get("modules_disabled", []))
        if enabled:
            dis.discard(module_id)
        else:
            dis.add(module_id)
        self.state.preferences["modules_disabled"] = sorted(dis)
        self.state.save()
        self.modulesChanged.emit()

    def _move(self, mod_ids: list[str], old_i: int, new_i: int) -> None:
        new_order = list(mod_ids)
        new_order[old_i], new_order[new_i] = new_order[new_i], new_order[old_i]
        self.state.preferences["modules_order"] = new_order
        self.state.save()
        self.refresh()
        self.modulesChanged.emit()
