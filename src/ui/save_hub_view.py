"""Unified JSON Save Hub & Global Attributes Center + Profile Snapshot Manager."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from src.core.assets import AssetManager
from src.core.formatting import format_number
from src.core.i18n import I18nManager
from src.core.state import AppState, JsonParseError
from src.ui.widgets import KpiCard, SectionCard


class SaveHubView(QWidget):
    def __init__(self, state: AppState, i18n: I18nManager, assets: AssetManager, parent=None) -> None:
        super().__init__(parent)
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

        # Header
        h1 = QLabel("存档与属性中心")
        h1.setProperty("role", "h1")
        sub = QLabel("一次导入游戏导出的 EXPORTSTATS JSON，全部计算器模块共享基准数据；所有模块中的模拟改动自动保存到当前方案，互不污染真实存档。")
        sub.setProperty("role", "muted")
        sub.setWordWrap(True)
        self.lay.addWidget(h1)
        self.lay.addWidget(sub)

        # KPI Row
        self.kpi_grid = QGridLayout()
        self.kpi_grid.setSpacing(12)
        self.kpi_obelisk = KpiCard("方尖碑等级", "-", "#22D3EE", "items/obelisk.png", assets)
        self.kpi_world = KpiCard("已解锁世界", "-", "#34D399", "items/world.png", assets)
        self.kpi_speed = KpiCard("游戏速度倍率", "-", "#F59E0B", "items/pickaxe.png", assets)
        self.kpi_bh = KpiCard("黑洞等级", "-", "#A78BFA", "items/star.png", assets)
        self.kpi_grid.addWidget(self.kpi_obelisk, 0, 0)
        self.kpi_grid.addWidget(self.kpi_world, 0, 1)
        self.kpi_grid.addWidget(self.kpi_speed, 0, 2)
        self.kpi_grid.addWidget(self.kpi_bh, 0, 3)
        self.lay.addLayout(self.kpi_grid)

        # JSON Import Card
        import_card = SectionCard(
            "第一步：导入游戏 JSON 存档",
            "在游戏内打开 Stats（统计）滑到底部点击导出 JSON，或在设置输入兑换码 EXPORTSTATS 复制文本，然后直接粘贴到下方。"
        )
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        self.btn_paste_import = QPushButton("从剪贴板一键粘贴并导入")
        self.btn_paste_import.setProperty("variant", "primary")
        self.btn_paste_import.clicked.connect(self._import_from_clipboard)
        btn_row.addWidget(self.btn_paste_import)

        self.btn_apply_text = QPushButton("解析下方文本框 JSON")
        self.btn_apply_text.clicked.connect(self._import_from_textbox)
        btn_row.addWidget(self.btn_apply_text)

        self.btn_file_import = QPushButton("从本地 .json 文件导入")
        self.btn_file_import.clicked.connect(self._import_from_file)
        btn_row.addWidget(self.btn_file_import)

        self.chk_reset_ov = QCheckBox("导入时清空当前模拟覆盖")
        self.chk_reset_ov.setChecked(False)
        self.chk_reset_ov.setToolTip("默认不勾选：更新游戏存档时保留你当前的模拟调整；勾选则全部重置为最新 JSON 值。")
        btn_row.addWidget(self.chk_reset_ov)

        btn_row.addStretch(1)
        self.btn_clear_json = QPushButton("清空 JSON")
        self.btn_clear_json.setProperty("variant", "danger")
        self.btn_clear_json.clicked.connect(self._clear_json)
        btn_row.addWidget(self.btn_clear_json)
        import_card.body_layout.addLayout(btn_row)

        self.json_edit = QPlainTextEdit()
        self.json_edit.setPlaceholderText('在此粘贴完整 JSON，例如 {"version":"v2.2.64","stats":{"obelisk_level":64,...}}')
        self.json_edit.setFixedHeight(130)
        import_card.body_layout.addWidget(self.json_edit)

        self.status_lbl = QLabel("")
        self.status_lbl.setProperty("role", "muted")
        import_card.body_layout.addWidget(self.status_lbl)
        self.lay.addWidget(import_card)

        # Step 2: Global Permanent Account IAP & Reality Auto-Save Card
        iap_card = SectionCard(
            "第二步：账号永久内购包 & 真实数据永久保存开关（JSON 无法读取）",
            "官方 JSON 不导出氪金内购与部分手动项；勾选一次即可在宝石/星辰/钓鱼等全模块永久共享，重导 JSON 或退出模拟均不会清空。",
        )
        save_row = QHBoxLayout()
        save_row.setSpacing(12)
        self.chk_auto_save_reality = QCheckBox("自动永久保存真实手动项与内购（推荐开启）")
        self.chk_auto_save_reality.setChecked(self.state.auto_save_reality)
        self.chk_auto_save_reality.stateChanged.connect(
            lambda st: self.state.set_auto_save_reality(st == Qt.Checked.value)
        )
        save_row.addWidget(self.chk_auto_save_reality)
        save_row.addStretch(1)
        self.btn_save_reality = QPushButton("立即保存真实数据")
        self.btn_save_reality.setProperty("variant", "primary")
        self.btn_save_reality.clicked.connect(self._save_reality_now)
        save_row.addWidget(self.btn_save_reality)
        iap_card.body_layout.addLayout(save_row)

        iap_grid = QGridLayout()
        iap_grid.setSpacing(8)
        f_row = QHBoxLayout()
        f_lbl = QLabel("创始人等级 (Founder Tier)  [宝石计算器]")
        f_lbl.setStyleSheet("color: #E2E8F0;")
        self.founder_combo = QComboBox()
        self.founder_combo.setFixedWidth(130)
        for tname in ["F2P"] + [f"Tier {i}" for i in range(1, 14)]:
            self.founder_combo.addItem(tname, tname)
        self.founder_combo.currentIndexChanged.connect(self._on_founder_iap_changed)
        f_row.addWidget(f_lbl)
        f_row.addWidget(self.founder_combo)
        f_row.addStretch(1)
        iap_grid.addLayout(f_row, 0, 0, 1, 2)

        self.iap_checks: dict[str, QCheckBox] = {}
        iap_specs = [
            ("poly_potency_vp", "[内购] 多彩效力礼盒 (Poly Potency VP)  ·  星辰 / 钓鱼"),
            ("three_quarter_bundle", "[内购] 四分之三礼包 (Three Quarter Bundle)  ·  星辰"),
            ("fish_bundle", "[内购] 钓鱼礼包 (+10% 三倍跳动, Fish Bundle)  ·  钓鱼"),
            ("legendary_hauler_bundle", "[内购] 传说拖网礼包 (Legendary Hauler)  ·  钓鱼"),
            ("halfway_package", "[内购] 半程礼包 (+10% 钓竿战力, Halfway Package)  ·  钓鱼"),
        ]
        for idx, (ikey, label) in enumerate(iap_specs):
            chk = QCheckBox(label)
            chk.stateChanged.connect(lambda st, k=ikey: self._on_iap_chk_changed(k, st == Qt.Checked.value))
            self.iap_checks[ikey] = chk
            iap_grid.addWidget(chk, 1 + idx // 2, idx % 2)
        iap_card.body_layout.addLayout(iap_grid)

        manual_tip = QLabel(
            "💡 提示：各计算器模块中凡带有紫色【手动】标签的参数（如星辰 41 项手动清单、青蛙宝石倍率、钓鱼禁忌寿司/每小时宝石、契约本轮已完成数等），"
            "均属于 JSON 读不出来的项目；在顶栏【真实模式】下填好后会自动永久保存，不会因重导 JSON 丢失。"
        )
        manual_tip.setProperty("role", "muted")
        manual_tip.setWordWrap(True)
        iap_card.body_layout.addWidget(manual_tip)
        self.lay.addWidget(iap_card)

        # Bottom split: Profiles + Active Overrides inspector
        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(14)

        # Profile Snapshot Manager
        prof_card = SectionCard("模拟方案快照", "可创建多套方案对比不同养成路线（例如：当前真实 / 假设升级雕像）。")
        p_btns = QHBoxLayout()
        btn_new_p = QPushButton("+ 新建方案")
        btn_new_p.setProperty("variant", "primary")
        btn_new_p.clicked.connect(self._create_profile)
        btn_del_p = QPushButton("删除选中")
        btn_del_p.setProperty("variant", "danger")
        btn_del_p.clicked.connect(self._delete_profile)
        p_btns.addWidget(btn_new_p)
        p_btns.addWidget(btn_del_p)
        p_btns.addStretch(1)
        prof_card.body_layout.addLayout(p_btns)

        self.profile_list = QListWidget()
        self.profile_list.setMinimumHeight(170)
        self.profile_list.currentItemChanged.connect(self._on_profile_selected)
        prof_card.body_layout.addWidget(self.profile_list)
        bottom_row.addWidget(prof_card, 1)

        # Active Overrides Card
        ov_card = SectionCard("当前方案的模拟改动项", "所有偏离 JSON 原始值的调整项都会汇总在这里。")
        ov_btns = QHBoxLayout()
        self.btn_reset_all_ov = QPushButton("一键还原全部为 JSON 基准")
        self.btn_reset_all_ov.setProperty("variant", "amber")
        self.btn_reset_all_ov.clicked.connect(self._reset_all_overrides)
        ov_btns.addWidget(self.btn_reset_all_ov)
        ov_btns.addStretch(1)
        ov_card.body_layout.addLayout(ov_btns)

        self.ov_list = QListWidget()
        self.ov_list.setMinimumHeight(170)
        ov_card.body_layout.addWidget(self.ov_list)
        bottom_row.addWidget(ov_card, 1)

        self.lay.addLayout(bottom_row)
        self.lay.addStretch(1)
        scroll.setWidget(content)
        root.addWidget(scroll)

        self.state.subscribe(self._on_state_event)
        self.refresh()

    def _on_state_event(self, _event: str) -> None:
        self.refresh()

    def refresh(self) -> None:
        n = self.state.notation
        if self.state.has_json:
            g = self.state.get_raw_stat
            self.kpi_obelisk.set_value(
                str(int(float(g("obelisk_level", 0)))),
                f"当前楼层 F{int(float(g('current_floor', 1)))}",
            )
            self.kpi_world.set_value(
                f"世界 {int(float(g('worlds_unlocked', 1)))}",
                f"游戏版本 {self.state.game_version}",
            )
            self.kpi_speed.set_value(
                f"{format_number(float(g('game_speed_multi', 1.0)), n)}x",
                f"每屏 {int(float(g('ores_per_screen', 10)))} 矿石",
            )
            self.kpi_bh.set_value(
                f"Lv.{int(float(g('black_hole_level', 0)))}",
                f"战利品蛙上限 {int(float(g('lootfrog_capacity', 5)))}",
            )
            imp = self.state.json_base.get("imported_at", "")
            self.status_lbl.setText(
                f"已成功载入存档：版本 {self.state.game_version} · 共 {self.state.stats_count} 项属性 · 导入时间 {imp}"
            )
            self.status_lbl.setStyleSheet("color: #34D399; font-weight: 600;")
        else:
            self.kpi_obelisk.set_value("-", "尚未导入 JSON")
            self.kpi_world.set_value("-", "默认世界 1")
            self.kpi_speed.set_value("1x", "默认基准")
            self.kpi_bh.set_value("-", "未导入")
            self.status_lbl.setText("尚未导入游戏 JSON。现在也可直接进入各模块手动调整模拟，或导入 JSON 自动填充所有参数。")
            self.status_lbl.setStyleSheet("color: #94A3B8;")

        # Sync permanent IAP card controls
        self.chk_auto_save_reality.blockSignals(True)
        self.chk_auto_save_reality.setChecked(self.state.auto_save_reality)
        self.chk_auto_save_reality.blockSignals(False)

        self.founder_combo.blockSignals(True)
        ft = str(self.state.get_iap("founder_tier", "F2P"))
        fi = self.founder_combo.findData(ft)
        if fi >= 0:
            self.founder_combo.setCurrentIndex(fi)
        self.founder_combo.blockSignals(False)

        for ikey, chk in self.iap_checks.items():
            chk.blockSignals(True)
            chk.setChecked(bool(self.state.get_iap(ikey, False)))
            chk.blockSignals(False)

        # Rebuild profile list
        self.profile_list.blockSignals(True)
        self.profile_list.clear()
        for pname in self.state.list_profiles():
            cnt = len(self.state.profiles[pname].get("overrides", {}))
            item = QListWidgetItem(f"{'● ' if pname == self.state.active_profile else '○ '}{pname}  （{cnt} 项模拟改动）")
            item.setData(Qt.UserRole, pname)
            self.profile_list.addItem(item)
            if pname == self.state.active_profile:
                self.profile_list.setCurrentItem(item)
        self.profile_list.blockSignals(False)

        # Rebuild overrides list
        self.ov_list.clear()
        ov = self.state.current_overrides
        if not ov:
            self.ov_list.addItem("当前方案完全使用 JSON 基准值（无手动覆盖项）")
        else:
            for k, v in sorted(ov.items()):
                self.ov_list.addItem(f"{k}  =  {v}")

    def _do_import(self, raw_text: str) -> None:
        try:
            parsed = self.state.import_json(raw_text, reset_overrides=self.chk_reset_ov.isChecked())
            QMessageBox.information(
                self,
                "JSON 导入成功",
                f"已解析游戏版本 {parsed['version']}，共载入 {len(parsed['stats'])} 项统计属性！\n所有计算模块已自动同步。",
            )
        except JsonParseError as exc:
            QMessageBox.warning(self, "JSON 解析失败", str(exc))

    def _import_from_clipboard(self) -> None:
        text = QGuiApplication.clipboard().text()
        if not text.strip():
            QMessageBox.warning(self, "剪贴板为空", "未在剪贴板检测到内容，请先在游戏内复制 EXPORTSTATS JSON。")
            return
        self.json_edit.setPlainText(text)
        self._do_import(text)

    def _import_from_textbox(self) -> None:
        self._do_import(self.json_edit.toPlainText())

    def _import_from_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "选择导出的 JSON 文件", "", "JSON Files (*.json *.txt);;All Files (*)")
        if not path:
            return
        text = Path(path).read_text(encoding="utf-8")
        self.json_edit.setPlainText(text)
        self._do_import(text)

    def _clear_json(self) -> None:
        if not self.state.has_json:
            return
        if QMessageBox.question(self, "确认清空", "确定要清空当前已导入的游戏 JSON 吗？（手动勾选清单会被保留）") == QMessageBox.Yes:
            self.state.clear_json()
            self.json_edit.clear()

    def _create_profile(self) -> None:
        name, ok = QInputDialog.getText(self, "新建模拟方案", "请输入新方案名称（将复制当前方案的模拟项）：")
        if ok and name.strip():
            try:
                self.state.create_profile(name.strip(), clone_current=True)
            except ValueError as exc:
                QMessageBox.warning(self, "无法创建", str(exc))

    def _delete_profile(self) -> None:
        item = self.profile_list.currentItem()
        if not item:
            return
        pname = item.data(Qt.UserRole)
        try:
            self.state.delete_profile(pname)
        except ValueError as exc:
            QMessageBox.warning(self, "无法删除", str(exc))

    def _on_profile_selected(self, current: QListWidgetItem | None, _prev) -> None:
        if not current:
            return
        pname = current.data(Qt.UserRole)
        if pname:
            self.state.switch_profile(pname)

    def _on_founder_iap_changed(self) -> None:
        val = self.founder_combo.currentData()
        if val:
            self.state.set_iap("founder_tier", str(val))

    def _on_iap_chk_changed(self, key: str, checked: bool) -> None:
        self.state.set_iap(key, bool(checked))

    def _save_reality_now(self) -> None:
        self.state.save_reality_now()
        QMessageBox.information(self, "已永久保存", "当前所有真实手动数据、永久内购设置及清单进度已写入本地存档文件。")

    def _reset_all_overrides(self) -> None:
        if not self.state.current_overrides:
            return
        self.state.clear_all_overrides()
