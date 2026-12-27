"""Reusable UI widgets: TermLabel, StatCard, OverrideNumberRow, OverrideBoolRow, SectionCard."""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDoubleSpinBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.core.assets import AssetManager
from src.core.formatting import format_delta
from src.core.i18n import I18nManager


class TermLabel(QLabel):
    """Label bound to a game term: displays Chinese (or expanded bilingual) and always shows English on hover."""

    def __init__(
        self,
        i18n: I18nManager,
        en_key: str,
        json_key: str | None = None,
        extra_zh: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._i18n = i18n
        self._en_key = en_key
        self._json_key = json_key
        self._extra_zh = extra_zh
        self.refresh_text()

    def refresh_text(self) -> None:
        self.setText(self._i18n.term(self._en_key))
        self.setToolTip(self._i18n.tooltip(self._en_key, json_key=self._json_key, extra_zh=self._extra_zh))


class SectionCard(QFrame):
    """Dark elevated container card with optional title and header actions."""

    def __init__(self, title: str = "", subtitle: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setProperty("card", "true")
        self._outer = QVBoxLayout(self)
        self._outer.setContentsMargins(16, 14, 16, 14)
        self._outer.setSpacing(10)

        self.header_layout = QHBoxLayout()
        self.header_layout.setSpacing(8)
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        self.title_label = QLabel(title)
        self.title_label.setProperty("role", "h2")
        title_col.addWidget(self.title_label)
        self.subtitle_label = QLabel(subtitle)
        self.subtitle_label.setProperty("role", "muted")
        self.subtitle_label.setWordWrap(True)
        self.subtitle_label.setVisible(bool(subtitle))
        title_col.addWidget(self.subtitle_label)
        self.header_layout.addLayout(title_col, 1)

        if title or subtitle:
            self._outer.addLayout(self.header_layout)

        self.body_layout = QVBoxLayout()
        self.body_layout.setSpacing(10)
        self._outer.addLayout(self.body_layout)


class KpiCard(QFrame):
    """Compact metric highlight card with optional pixel-art icon and diff pill."""

    def __init__(
        self,
        title: str,
        value: str = "-",
        accent: str = "#22D3EE",
        icon_path: str | None = None,
        assets: AssetManager | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setProperty("card", "kpi")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(10)

        self.icon_label = QLabel()
        self.icon_label.setFixedSize(30, 30)
        self.icon_label.setAlignment(Qt.AlignCenter)
        if icon_path and assets:
            pm = assets.pixmap(icon_path, 28)
            if not pm.isNull():
                self.icon_label.setPixmap(pm)
            else:
                self.icon_label.hide()
        else:
            self.icon_label.hide()
        lay.addWidget(self.icon_label)

        col = QVBoxLayout()
        col.setSpacing(2)
        self.title_lbl = QLabel(title)
        self.title_lbl.setProperty("role", "muted")
        col.addWidget(self.title_lbl)

        val_row = QHBoxLayout()
        val_row.setSpacing(8)
        self.val_lbl = QLabel(value)
        self.val_lbl.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {accent};")
        val_row.addWidget(self.val_lbl)

        self.delta_lbl = QLabel("")
        self.delta_lbl.setVisible(False)
        val_row.addWidget(self.delta_lbl)
        val_row.addStretch(1)
        col.addLayout(val_row)

        self.sub_lbl = QLabel("")
        self.sub_lbl.setProperty("role", "muted")
        self.sub_lbl.setVisible(False)
        col.addWidget(self.sub_lbl)
        lay.addLayout(col, 1)

    def set_value(self, value: str, subtitle: str = "", delta_text: str = "", delta_positive: bool = True) -> None:
        self.val_lbl.setText(value)
        self.sub_lbl.setText(subtitle)
        self.sub_lbl.setVisible(bool(subtitle))
        if delta_text:
            self.delta_lbl.setText(delta_text)
            self.delta_lbl.setProperty("role", "badge_pos" if delta_positive else "badge_neg")
            self.delta_lbl.style().unpolish(self.delta_lbl)
            self.delta_lbl.style().polish(self.delta_lbl)
            self.delta_lbl.setVisible(True)
        else:
            self.delta_lbl.setVisible(False)


class OverrideNumberRow(QWidget):
    """Editable numeric simulation control with JSON baseline comparison, amber highlight, and one-click reset."""

    valueChanged = Signal(float)
    resetRequested = Signal()

    def __init__(
        self,
        i18n: I18nManager,
        en_key: str,
        json_key: str | None = None,
        suffix: str = "",
        minimum: float = 0.0,
        maximum: float = 1e12,
        decimals: int = 2,
        step: float = 1.0,
        display_scale: float = 1.0,  # e.g. 100.0 to edit 0..1 ratios as 0..100%
        cap: float | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._display_scale = display_scale
        self._base_internal = 0.0
        self._json_key = json_key
        self._cap = cap
        self._updating = False

        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 2, 0, 2)
        lay.setSpacing(4)

        self.label = TermLabel(i18n, en_key, json_key=json_key)
        self.label.setMinimumWidth(75)
        self.label.setWordWrap(True)
        lay.addWidget(self.label, 1)

        self.manual_badge = QLabel("手动")
        self.manual_badge.setProperty("role", "badge_manual")
        self.manual_badge.setToolTip("JSON 无法读取此项；真实模式下填写后将永久保存，重导 JSON 不会丢失")
        self.manual_badge.setVisible(json_key is None)
        lay.addWidget(self.manual_badge)

        self.cap_badge = QLabel("")
        self.cap_badge.setVisible(False)
        lay.addWidget(self.cap_badge)

        self.spin = QDoubleSpinBox()
        self.spin.setRange(minimum * display_scale, maximum * display_scale)
        self.spin.setDecimals(decimals)
        self.spin.setSingleStep(step)
        self.spin.setSuffix(suffix)
        self.spin.setFixedWidth(82)
        self.spin.setAlignment(Qt.AlignRight)
        self.spin.setKeyboardTracking(False)
        self.spin.valueChanged.connect(self._on_spin_changed)
        lay.addWidget(self.spin)

        self.diff_lbl = QLabel("")
        self.diff_lbl.setProperty("role", "badge_override")
        self.diff_lbl.setVisible(False)
        lay.addWidget(self.diff_lbl)

        self.reset_btn = QPushButton("↺")
        self.reset_btn.setProperty("variant", "ghost")
        self.reset_btn.setToolTip("还原为 JSON 原始值")
        self.reset_btn.setFixedSize(24, 24)
        self.reset_btn.setVisible(False)
        self.reset_btn.clicked.connect(self.resetRequested.emit)
        lay.addWidget(self.reset_btn)

    def refresh_text(self) -> None:
        self.label.refresh_text()

    def set_mode_locked(self, is_simulation_mode: bool) -> None:
        """In Reality mode, JSON-backed fields stay cleanly locked; manual fields stay editable & auto-saved."""
        if self._json_key is not None:
            self.spin.setEnabled(is_simulation_mode)
            if not is_simulation_mode:
                self.spin.setToolTip("真实模式：此项由 JSON 自动读取（切换顶栏【模拟模式】可自由修改模拟）")
            else:
                self.spin.setToolTip("模拟模式：可自由改动进行假设模拟，不影响真实存档")
        else:
            self.spin.setEnabled(True)

    def set_values(self, effective_internal: float, base_internal: float, is_overridden: bool) -> None:
        self._updating = True
        self._base_internal = base_internal
        target_disp = effective_internal * self._display_scale
        if abs(self.spin.value() - target_disp) > 1e-9:
            self.spin.setValue(target_disp)
        new_ov = "true" if is_overridden else "false"
        if self.spin.property("overridden") != new_ov:
            self.spin.setProperty("overridden", new_ov)
            self.spin.style().unpolish(self.spin)
            self.spin.style().polish(self.spin)

        if self._cap is not None:
            cur_s = f"{int(round(effective_internal))}" if abs(effective_internal - round(effective_internal)) < 1e-6 else f"{effective_internal:g}"
            cap_s = f"{int(round(self._cap))}" if abs(self._cap - round(self._cap)) < 1e-6 else f"{self._cap:g}"
            if effective_internal >= self._cap - 1e-9:
                new_role = "badge_max"
                self.cap_badge.setText(f"✓ {cur_s}/{cap_s}")
                self.cap_badge.setToolTip(f"已满级 ({cur_s}/{cap_s})")
            else:
                new_role = "badge_unmax"
                self.cap_badge.setText(f"{cur_s}/{cap_s}")
                self.cap_badge.setToolTip(f"未满级 ({cur_s}/{cap_s})")
            if self.cap_badge.property("role") != new_role:
                self.cap_badge.setProperty("role", new_role)
                self.cap_badge.style().unpolish(self.cap_badge)
                self.cap_badge.style().polish(self.cap_badge)
            self.cap_badge.setVisible(True)

        if is_overridden:
            dtxt = format_delta(
                effective_internal * self._display_scale,
                base_internal * self._display_scale,
                is_percent_change=False,
            )
            self.diff_lbl.setText(dtxt)
            self.diff_lbl.setToolTip(f"模拟改动（相对真实基准：{dtxt}）")
            self.diff_lbl.setVisible(True)
            self.reset_btn.setVisible(True)
        else:
            self.diff_lbl.setVisible(False)
            self.reset_btn.setVisible(False)
        self._updating = False

    def _on_spin_changed(self, disp_val: float) -> None:
        if self._updating:
            return
        self.valueChanged.emit(disp_val / self._display_scale)


class OverrideBoolRow(QWidget):
    """Editable boolean simulation control with amber override highlight and reset button."""

    valueChanged = Signal(bool)
    resetRequested = Signal()

    def __init__(
        self,
        i18n: I18nManager,
        en_key: str,
        json_key: str | None = None,
        allow_reality_edit: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._i18n = i18n
        self._en_key = en_key
        self._json_key = json_key
        self._allow_reality_edit = allow_reality_edit
        self._updating = False

        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 2, 0, 2)
        lay.setSpacing(5)

        self.checkbox = QCheckBox()
        self.checkbox.stateChanged.connect(self._on_changed)
        lay.addWidget(self.checkbox, 1)

        self.manual_badge = QLabel("手动")
        self.manual_badge.setProperty("role", "badge_manual")
        self.manual_badge.setToolTip("JSON 无法读取此项；真实模式下勾选后将永久保存，重导 JSON 不会丢失")
        self.manual_badge.setVisible(json_key is None)
        lay.addWidget(self.manual_badge)

        self.badge = QLabel("模拟中")
        self.badge.setProperty("role", "badge_override")
        self.badge.setVisible(False)
        lay.addWidget(self.badge)

        self.reset_btn = QPushButton("↺")
        self.reset_btn.setProperty("variant", "ghost")
        self.reset_btn.setToolTip("还原为 JSON 原始值")
        self.reset_btn.setFixedSize(26, 26)
        self.reset_btn.setVisible(False)
        self.reset_btn.clicked.connect(self.resetRequested.emit)
        lay.addWidget(self.reset_btn)

        self.refresh_text()

    def refresh_text(self) -> None:
        self.checkbox.setText(self._i18n.term(self._en_key))
        self.checkbox.setToolTip(self._i18n.tooltip(self._en_key, json_key=self._json_key))

    def set_mode_locked(self, is_simulation_mode: bool) -> None:
        if self._json_key is not None and not self._allow_reality_edit:
            self.checkbox.setEnabled(is_simulation_mode)
        else:
            self.checkbox.setEnabled(True)

    def set_values(self, effective: bool, is_overridden: bool) -> None:
        self._updating = True
        if self.checkbox.isChecked() != bool(effective):
            self.checkbox.setChecked(bool(effective))
        new_ov = "true" if is_overridden else "false"
        if self.checkbox.property("overridden") != new_ov:
            self.checkbox.setProperty("overridden", new_ov)
            self.checkbox.style().unpolish(self.checkbox)
            self.checkbox.style().polish(self.checkbox)
        self.badge.setVisible(is_overridden)
        self.reset_btn.setVisible(is_overridden)
        self._updating = False

    def _on_changed(self, state: int) -> None:
        if self._updating:
            return
        self.valueChanged.emit(state == Qt.Checked.value)
