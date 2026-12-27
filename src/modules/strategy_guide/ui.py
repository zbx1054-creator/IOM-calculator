"""PySide6 UI view for the OB0-OB74 Progression Strategy Guide module."""
from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QFont, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from src.core.assets import AssetManager
from src.core.i18n import I18nManager
from src.core.paths import get_asset_path
from src.core.state import AppState
from src.modules.strategy_guide.engine import (
    QQ_GROUP_NAME,
    QQ_GROUP_NUMBER,
    READ_BEFORE_NOTICE,
    GuideSection,
    count_search_matches,
    ensure_external_guide_exists,
    find_section_for_obelisk,
    load_guide_markdown,
    markdown_to_themed_html,
    parse_guide_sections,
    reset_to_bundled_guide,
    save_external_guide,
)


class ClickableLabel(QLabel):
    def __init__(self, on_click, parent=None) -> None:
        super().__init__(parent)
        self._on_click = on_click
        self.setCursor(Qt.PointingHandCursor)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self._on_click:
            self._on_click()
        super().mousePressEvent(event)


class QrPopupDialog(QDialog):
    """High-resolution retouched QQ Group QR card modal for convenient phone scanning."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{QQ_GROUP_NAME} — 扫码入群")
        self.setModal(True)
        self.setStyleSheet("QDialog { background-color: #0F1420; }")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(12)

        img_lbl = QLabel()
        img_lbl.setAlignment(Qt.AlignCenter)
        qr_path = get_asset_path("images", "qq_group_qr.png")
        if qr_path.exists():
            pm = QPixmap(str(qr_path)).scaledToWidth(380, Qt.SmoothTransformation)
            img_lbl.setPixmap(pm)
        else:
            img_lbl.setText(f"QQ 群号：{QQ_GROUP_NUMBER}")
        lay.addWidget(img_lbl)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        self.copy_btn = QPushButton(f"复制群号 {QQ_GROUP_NUMBER}")
        self.copy_btn.clicked.connect(self._copy_qq)
        close_btn = QPushButton("关闭")
        close_btn.setProperty("variant", "ghost")
        close_btn.clicked.connect(self.accept)
        btn_row.addStretch(1)
        btn_row.addWidget(self.copy_btn)
        btn_row.addWidget(close_btn)
        btn_row.addStretch(1)
        lay.addLayout(btn_row)

    def _copy_qq(self) -> None:
        QApplication.clipboard().setText(QQ_GROUP_NUMBER)
        self.copy_btn.setText("✓ 已复制群号")
        QTimer.singleShot(1800, lambda: self.copy_btn.setText(f"复制群号 {QQ_GROUP_NUMBER}"))


class StrategyGuideView(QWidget):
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

        self._md_text: str = ""
        self._source_kind: str = "bundled"
        self._ext_path: Path | None = None
        self._sections: list[GuideSection] = []
        self._notice_expanded: bool = True

        self._preview_timer = QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.setInterval(180)
        self._preview_timer.timeout.connect(self._update_edit_preview)

        self._build_ui()
        self.state.subscribe(self._on_state_event)
        self._reload_from_disk()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 14, 20, 14)
        root.setSpacing(10)

        # 1. Top Pinned "Read Before Reading" + Retouched QQ Group QR Banner
        self.notice_card = QFrame()
        self.notice_card.setStyleSheet(
            "QFrame#noticeBanner { background-color: #171D2D; border: 1px solid #F59E0B66; "
            "border-left: 4px solid #F59E0B; border-radius: 10px; }"
        )
        self.notice_card.setObjectName("noticeBanner")
        nlay = QHBoxLayout(self.notice_card)
        nlay.setContentsMargins(14, 10, 14, 10)
        nlay.setSpacing(14)

        left_col = QVBoxLayout()
        left_col.setSpacing(5)

        title_row = QHBoxLayout()
        title_row.setSpacing(8)
        ntitle = QLabel("读前须知")
        ntitle.setStyleSheet("font-size: 14px; font-weight: 700; color: #FBBF24;")
        nchip = QLabel(f"玩家交流 QQ 群：{QQ_GROUP_NUMBER}")
        nchip.setStyleSheet(
            "background-color: #1E293B; color: #38BDF8; font-weight: 700; "
            "padding: 2px 8px; border-radius: 4px; font-size: 12px;"
        )
        self.toggle_notice_btn = QPushButton("收起二维码")
        self.toggle_notice_btn.setProperty("variant", "ghost")
        self.toggle_notice_btn.setFixedHeight(24)
        self.toggle_notice_btn.clicked.connect(self._toggle_notice_compact)
        title_row.addWidget(ntitle)
        title_row.addWidget(nchip)
        title_row.addStretch(1)
        title_row.addWidget(self.toggle_notice_btn)
        left_col.addLayout(title_row)

        self.notice_body_lbl = QLabel(READ_BEFORE_NOTICE)
        self.notice_body_lbl.setWordWrap(True)
        self.notice_body_lbl.setStyleSheet("color: #E2E8F0; font-size: 12.5px; line-height: 1.5;")
        left_col.addWidget(self.notice_body_lbl)

        nbtn_row = QHBoxLayout()
        nbtn_row.setSpacing(8)
        self.copy_qq_btn = QPushButton(f"一键复制群号 {QQ_GROUP_NUMBER}")
        self.copy_qq_btn.setFixedHeight(28)
        self.copy_qq_btn.clicked.connect(self._copy_qq_number)

        self.zoom_qr_btn = QPushButton("放大高清二维码扫码")
        self.zoom_qr_btn.setProperty("variant", "ghost")
        self.zoom_qr_btn.setFixedHeight(28)
        self.zoom_qr_btn.clicked.connect(self._open_qr_popup)

        self.source_badge = QLabel("内置默认攻略")
        self.source_badge.setProperty("role", "badge_pos")

        nbtn_row.addWidget(self.copy_qq_btn)
        nbtn_row.addWidget(self.zoom_qr_btn)
        nbtn_row.addWidget(self.source_badge)
        nbtn_row.addStretch(1)
        left_col.addLayout(nbtn_row)
        nlay.addLayout(left_col, 1)

        # Clickable retouched QR square preview
        self.qr_thumb = ClickableLabel(self._open_qr_popup)
        self.qr_thumb.setFixedSize(92, 92)
        self.qr_thumb.setAlignment(Qt.AlignCenter)
        self.qr_thumb.setToolTip(f"点击放大 {QQ_GROUP_NAME} 高清二维码（群号：{QQ_GROUP_NUMBER}）")
        sq_path = get_asset_path("images", "qq_group_qr_square.png")
        if sq_path.exists():
            pm = QPixmap(str(sq_path)).scaled(90, 90, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.qr_thumb.setPixmap(pm)
        nlay.addWidget(self.qr_thumb)
        root.addWidget(self.notice_card)

        # 2. Action Toolbar (Search + Obelisk Stage Jump + Easy Editing Controls)
        bar = QHBoxLayout()
        bar.setSpacing(8)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("搜索攻略关键词（如：考古 / 钓鱼 / OB64 / 礼物 / Hades）...")
        self.search_edit.textChanged.connect(self._on_search_changed)
        bar.addWidget(self.search_edit, 1)

        self.match_lbl = QLabel("")
        self.match_lbl.setProperty("role", "muted")
        self.match_lbl.setVisible(False)
        bar.addWidget(self.match_lbl)

        self.jump_ob_btn = QPushButton("定位我的阶段")
        self.jump_ob_btn.setProperty("variant", "ghost")
        self.jump_ob_btn.setVisible(False)
        self.jump_ob_btn.clicked.connect(self._jump_to_player_stage)
        bar.addWidget(self.jump_ob_btn)

        self.edit_btn = QPushButton("编辑攻略")
        self.edit_btn.clicked.connect(self._enter_edit_mode)
        bar.addWidget(self.edit_btn)

        self.open_ext_btn = QPushButton("外部打开 .md")
        self.open_ext_btn.setProperty("variant", "ghost")
        self.open_ext_btn.setToolTip("在系统默认 Markdown/文本编辑器中打开便携文件 iom_calc_data/strategy_guide.md")
        self.open_ext_btn.clicked.connect(self._open_external_file)
        bar.addWidget(self.open_ext_btn)

        self.reload_btn = QPushButton("刷新重载")
        self.reload_btn.setProperty("variant", "ghost")
        self.reload_btn.setToolTip("外部修改 .md 保存后，点击立即热重载最新内容")
        self.reload_btn.clicked.connect(self._reload_from_disk)
        bar.addWidget(self.reload_btn)

        self.export_btn = QPushButton("导出")
        self.export_btn.setProperty("variant", "ghost")
        self.export_btn.clicked.connect(self._export_markdown)
        bar.addWidget(self.export_btn)

        self.reset_btn = QPushButton("还原默认")
        self.reset_btn.setProperty("variant", "ghost")
        self.reset_btn.clicked.connect(self._confirm_reset_default)
        bar.addWidget(self.reset_btn)

        root.addLayout(bar)

        # 3. Main Stacked Area: Page 0 = Read Mode (TOC + Browser), Page 1 = Split Live Markdown Editor
        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_read_page())
        self.stack.addWidget(self._build_edit_page())
        root.addWidget(self.stack, 1)

    def _build_read_page(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)

        # Left TOC
        toc_box = QFrame()
        toc_box.setProperty("card", "true")
        toc_box.setMinimumWidth(220)
        toc_box.setMaximumWidth(285)
        tlay = QVBoxLayout(toc_box)
        tlay.setContentsMargins(10, 10, 10, 10)
        tlay.setSpacing(6)

        toc_hdr = QLabel("阶段目录大纲")
        toc_hdr.setStyleSheet("font-weight: 700; color: #94A3B8; font-size: 12px; padding-left: 2px;")
        tlay.addWidget(toc_hdr)

        self.toc_list = QListWidget()
        self.toc_list.setStyleSheet(
            "QListWidget { background: transparent; border: none; outline: none; }"
            "QListWidget::item { padding: 7px 8px; border-radius: 6px; color: #CBD5E1; margin-bottom: 2px; }"
            "QListWidget::item:hover { background-color: #1E293B; color: #F8FAFC; }"
            "QListWidget::item:selected { background-color: #164E63; color: #67E8F9; font-weight: 700; }"
        )
        self.toc_list.itemClicked.connect(self._on_toc_clicked)
        tlay.addWidget(self.toc_list, 1)
        splitter.addWidget(toc_box)

        # Right HTML reader
        self.reader = QTextBrowser()
        self.reader.setOpenExternalLinks(True)
        self.reader.setStyleSheet(
            "QTextBrowser { background-color: #131824; border: 1px solid #263044; border-radius: 10px; padding: 18px 22px; }"
        )
        splitter.addWidget(self.reader)
        splitter.setSizes([245, 860])
        lay.addWidget(splitter, 1)
        return w

    def _build_edit_page(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)

        ehdr = QHBoxLayout()
        self.edit_hint = QLabel("正在编辑攻略 Markdown（Ctrl+S 或点击“保存修改”后写入便携文件 iom_calc_data/strategy_guide.md，右侧实时预览）")
        self.edit_hint.setStyleSheet("color: #FBBF24; font-size: 12.5px; font-weight: 600;")
        save_btn = QPushButton("保存修改 (Ctrl+S)")
        save_btn.clicked.connect(self._save_edit_mode)
        cancel_btn = QPushButton("取消")
        cancel_btn.setProperty("variant", "ghost")
        cancel_btn.clicked.connect(self._cancel_edit_mode)
        ehdr.addWidget(self.edit_hint, 1)
        ehdr.addWidget(save_btn)
        ehdr.addWidget(cancel_btn)
        lay.addLayout(ehdr)

        split = QSplitter(Qt.Horizontal)
        split.setChildrenCollapsible(False)

        self.editor = QPlainTextEdit()
        self.editor.setFont(QFont("Consolas", 10))
        self.editor.setStyleSheet(
            "QPlainTextEdit { background-color: #0D111B; color: #E2E8F0; border: 1px solid #F59E0B88; "
            "border-radius: 8px; padding: 12px; selection-background-color: #164E63; }"
        )
        self.editor.textChanged.connect(lambda: self._preview_timer.start())
        split.addWidget(self.editor)

        self.edit_preview = QTextBrowser()
        self.edit_preview.setOpenExternalLinks(True)
        self.edit_preview.setStyleSheet(
            "QTextBrowser { background-color: #131824; border: 1px solid #263044; border-radius: 8px; padding: 14px 18px; }"
        )
        split.addWidget(self.edit_preview)
        split.setSizes([560, 560])
        lay.addWidget(split, 1)

        sc = QShortcut(QKeySequence("Ctrl+S"), self.editor)
        sc.activated.connect(self._save_edit_mode)
        return w

    def _toggle_notice_compact(self) -> None:
        self._notice_expanded = not self._notice_expanded
        self.qr_thumb.setVisible(self._notice_expanded)
        self.notice_body_lbl.setVisible(self._notice_expanded)
        self.toggle_notice_btn.setText("收起二维码" if self._notice_expanded else "展开须知与二维码")

    def _copy_qq_number(self) -> None:
        QApplication.clipboard().setText(QQ_GROUP_NUMBER)
        self.copy_qq_btn.setText("✓ 已复制群号")
        QTimer.singleShot(1800, lambda: self.copy_qq_btn.setText(f"一键复制群号 {QQ_GROUP_NUMBER}"))

    def _open_qr_popup(self) -> None:
        dlg = QrPopupDialog(self)
        dlg.exec()

    def _on_state_event(self, _event: str) -> None:
        self._refresh_toc_and_player_badge()

    def _reload_from_disk(self) -> None:
        self._md_text, self._source_kind, self._ext_path = load_guide_markdown()
        self._sections = parse_guide_sections(self._md_text)
        if self._source_kind == "external":
            self.source_badge.setText("已启用自定义攻略 (.md)")
            self.source_badge.setProperty("role", "badge_override")
            self.source_badge.setToolTip(f"当前正在读取外置便携文件：{self._ext_path}")
        else:
            self.source_badge.setText("内置默认攻略")
            self.source_badge.setProperty("role", "badge_pos")
            self.source_badge.setToolTip("当前显示随软件打包的默认攻略；点击“编辑攻略”或“外部打开 .md”即可随时自定义")
        self.source_badge.style().unpolish(self.source_badge)
        self.source_badge.style().polish(self.source_badge)

        self._render_reader()
        self._refresh_toc_and_player_badge()

    def _render_reader(self) -> None:
        q = self.search_edit.text().strip()
        rendered = markdown_to_themed_html(self._md_text, highlight_query=q)
        self.reader.setHtml(rendered)
        if q:
            cnt = count_search_matches(self._md_text, q)
            self.match_lbl.setText(f"命中 {cnt} 处")
            self.match_lbl.setVisible(True)
            if cnt > 0:
                self.reader.find(q)
        else:
            self.match_lbl.setVisible(False)

    def _refresh_toc_and_player_badge(self) -> None:
        ob_val = self.state.get_raw_stat("obelisk_level") if self.state.has_json else None
        ob_int = int(ob_val) if isinstance(ob_val, (int, float)) else None
        active_sec = find_section_for_obelisk(self._sections, ob_int)

        if ob_int is not None and active_sec is not None:
            self.jump_ob_btn.setText(f"定位我的阶段 (OB{ob_int})")
            self.jump_ob_btn.setToolTip(f"自动跳转至与当前存档 Obelisk {ob_int} 匹配的阶段：{active_sec.title}")
            self.jump_ob_btn.setVisible(True)
        else:
            self.jump_ob_btn.setVisible(False)

        self.toc_list.clear()
        for sec in self._sections:
            is_cur = active_sec is not None and sec.anchor == active_sec.anchor
            label = f"★ {sec.short_label}" if is_cur else sec.short_label
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, sec.anchor)
            item.setToolTip(sec.title + ("（你当前存档所在阶段）" if is_cur else ""))
            if is_cur:
                item.setForeground(QColor("#22D3EE"))
            self.toc_list.addItem(item)

    def _on_toc_clicked(self, item: QListWidgetItem) -> None:
        anchor = item.data(Qt.UserRole)
        if anchor:
            self.reader.scrollToAnchor(anchor)

    def _jump_to_player_stage(self) -> None:
        ob_val = self.state.get_raw_stat("obelisk_level") if self.state.has_json else None
        ob_int = int(ob_val) if isinstance(ob_val, (int, float)) else None
        sec = find_section_for_obelisk(self._sections, ob_int)
        if not sec:
            return
        self.stack.setCurrentIndex(0)
        self.reader.scrollToAnchor(sec.anchor)
        for i in range(self.toc_list.count()):
            it = self.toc_list.item(i)
            if it.data(Qt.UserRole) == sec.anchor:
                self.toc_list.setCurrentRow(i)
                break

    def _on_search_changed(self, _text: str) -> None:
        if self.stack.currentIndex() == 0:
            self._render_reader()

    def _enter_edit_mode(self) -> None:
        self.editor.setPlainText(self._md_text)
        self._update_edit_preview()
        self.stack.setCurrentIndex(1)
        self.edit_btn.setEnabled(False)

    def _update_edit_preview(self) -> None:
        self.edit_preview.setHtml(markdown_to_themed_html(self.editor.toPlainText()))

    def _save_edit_mode(self) -> None:
        new_text = self.editor.toPlainText()
        if not new_text.strip():
            QMessageBox.warning(self, "内容为空", "攻略内容不能为空。")
            return
        save_external_guide(new_text)
        self.stack.setCurrentIndex(0)
        self.edit_btn.setEnabled(True)
        self._reload_from_disk()

    def _cancel_edit_mode(self) -> None:
        self.stack.setCurrentIndex(0)
        self.edit_btn.setEnabled(True)

    def _open_external_file(self) -> None:
        path = ensure_external_guide_exists()
        try:
            os.startfile(str(path))
        except OSError as exc:
            QMessageBox.information(self, "外置攻略文件路径", f"请手动打开以下文件编辑，改完后点“刷新重载”：\n{path}\n\n({exc})")

    def _export_markdown(self) -> None:
        target, _ = QFileDialog.getSaveFileName(
            self,
            "导出攻略 Markdown 文件",
            "idle_obelisk_miner_ob0_74.md",
            "Markdown 文件 (*.md);;所有文件 (*.*)",
        )
        if not target:
            return
        Path(target).write_text(self._md_text, encoding="utf-8")
        QMessageBox.information(self, "导出成功", f"已导出至：\n{target}")

    def _confirm_reset_default(self) -> None:
        if self._source_kind != "external":
            QMessageBox.information(self, "已是默认版本", "当前正在显示内置默认攻略，无需还原。")
            return
        ans = QMessageBox.question(
            self,
            "还原内置默认攻略",
            "确定要丢弃本地自定义修改并还原为软件内置的默认攻略吗？\n（如需保留当前改动，请先点击“导出”备份）",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if ans == QMessageBox.Yes:
            reset_to_bundled_guide()
            self.stack.setCurrentIndex(0)
            self.edit_btn.setEnabled(True)
            self._reload_from_disk()
