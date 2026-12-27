"""Dark Obsidian Miner theme stylesheet & design tokens for PySide6."""
from __future__ import annotations

PALETTE = {
    "bg_root": "#0D1017",
    "bg_sidebar": "#111622",
    "bg_card": "#171C29",
    "bg_elevated": "#1E2536",
    "border": "#263044",
    "border_focus": "#22D3EE",
    "text_primary": "#EDF2F7",
    "text_secondary": "#94A3B8",
    "text_muted": "#64748B",
    "accent_cyan": "#22D3EE",
    "accent_amber": "#F59E0B",
    "accent_emerald": "#34D399",
    "accent_purple": "#A78BFA",
    "accent_rose": "#FB7185",
}


def build_stylesheet() -> str:
    return """
    QWidget {
        background-color: #0D1017;
        color: #EDF2F7;
        font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
        font-size: 13px;
    }

    QMainWindow {
        background-color: #0D1017;
    }

    /* Scrollbars */
    QScrollArea {
        border: none;
        background-color: transparent;
    }
    QScrollBar:vertical {
        background: #0D1017;
        width: 8px;
        margin: 0px;
    }
    QScrollBar::handle:vertical {
        background: #2A344B;
        min-height: 28px;
        border-radius: 4px;
    }
    QScrollBar::handle:vertical:hover {
        background: #3B4968;
    }
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
        height: 0px;
    }
    QScrollBar:horizontal {
        background: #0D1017;
        height: 8px;
    }
    QScrollBar::handle:horizontal {
        background: #2A344B;
        min-width: 28px;
        border-radius: 4px;
    }
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
        width: 0px;
    }

    /* Top Bar */
    QFrame#TopBar {
        background-color: #111622;
        border-bottom: 1px solid #263044;
    }

    /* Sidebar */
    QFrame#Sidebar {
        background-color: #111622;
        border-right: 1px solid #263044;
    }
    QPushButton[nav="true"] {
        background-color: transparent;
        color: #94A3B8;
        border: 1px solid transparent;
        border-radius: 8px;
        padding: 9px 12px;
        text-align: left;
        font-weight: 500;
    }
    QPushButton[nav="true"]:hover {
        background-color: #1A2133;
        color: #EDF2F7;
    }
    QPushButton[nav="true"][active="true"] {
        background-color: #1B293E;
        color: #22D3EE;
        border: 1px solid #22D3EE55;
        font-weight: 700;
    }

    /* Cards */
    QFrame[card="true"] {
        background-color: #171C29;
        border: 1px solid #263044;
        border-radius: 10px;
    }
    QFrame[card="kpi"] {
        background-color: #171C29;
        border: 1px solid #263044;
        border-radius: 10px;
    }
    QFrame[banner="warning"] {
        background-color: #2B1A1F;
        border: 1px solid #FB718588;
        border-radius: 8px;
    }
    QFrame[banner="reminder"] {
        background-color: #292012;
        border: 1px solid #F59E0B88;
        border-radius: 8px;
    }
    QFrame[banner="success"] {
        background-color: #112922;
        border: 1px solid #34D39988;
        border-radius: 8px;
    }

    /* Labels */
    QLabel {
        background-color: transparent;
    }
    QLabel[role="h1"] {
        font-size: 20px;
        font-weight: 700;
        color: #F8FAFC;
    }
    QLabel[role="h2"] {
        font-size: 15px;
        font-weight: 700;
        color: #E2E8F0;
    }
    QLabel[role="muted"] {
        color: #94A3B8;
        font-size: 12px;
    }
    QLabel[role="kpi_val"] {
        font-size: 20px;
        font-weight: 700;
        color: #22D3EE;
    }
    QLabel[role="badge_override"] {
        background-color: #F59E0B28;
        color: #FBBF24;
        border: 1px solid #F59E0B88;
        border-radius: 4px;
        padding: 1px 6px;
        font-size: 11px;
        font-weight: 600;
    }
    QLabel[role="badge_pos"] {
        background-color: #34D39922;
        color: #34D399;
        border: 1px solid #34D39966;
        border-radius: 4px;
        padding: 1px 6px;
        font-size: 11px;
        font-weight: 600;
    }
    QLabel[role="badge_neg"] {
        background-color: #FB718522;
        color: #FB7185;
        border: 1px solid #FB718566;
        border-radius: 4px;
        padding: 1px 6px;
        font-size: 11px;
        font-weight: 600;
    }
    QLabel[role="badge_manual"] {
        background-color: rgba(99, 102, 241, 45);
        color: #A5B4FC;
        border: 1px solid rgba(129, 140, 248, 130);
        border-radius: 4px;
        padding: 1px 4px;
        font-size: 10px;
        font-weight: 700;
    }
    QLabel[role="badge_max"] {
        background-color: rgba(16, 185, 129, 45);
        color: #34D399;
        border: 1px solid rgba(52, 211, 153, 140);
        border-radius: 4px;
        padding: 1px 4px;
        font-size: 10px;
        font-weight: 700;
    }
    QLabel[role="badge_unmax"] {
        background-color: rgba(245, 158, 11, 42);
        color: #FBBF24;
        border: 1px solid rgba(251, 191, 36, 140);
        border-radius: 4px;
        padding: 1px 4px;
        font-size: 10px;
        font-weight: 700;
    }

    /* Buttons */
    QPushButton {
        background-color: #1E2536;
        color: #EDF2F7;
        border: 1px solid #2D384F;
        border-radius: 7px;
        padding: 6px 13px;
        font-weight: 500;
    }
    QPushButton:hover {
        background-color: #273147;
        border-color: #3F5072;
    }
    QPushButton:pressed {
        background-color: #171E2E;
    }
    QPushButton[variant="primary"] {
        background-color: #0E7490;
        border-color: #22D3EE;
        color: #FFFFFF;
        font-weight: 600;
    }
    QPushButton[variant="primary"]:hover {
        background-color: #0891B2;
    }
    QPushButton[variant="amber"] {
        background-color: #92400E;
        border-color: #F59E0B;
        color: #FEF3C7;
        font-weight: 600;
    }
    QPushButton[variant="amber"]:hover {
        background-color: #B45309;
    }
    QPushButton[variant="danger"] {
        background-color: #4C1D24;
        border-color: #FB718588;
        color: #FDA4AF;
    }
    QPushButton[variant="danger"]:hover {
        background-color: #6B212D;
    }
    QPushButton[variant="ghost"] {
        background-color: transparent;
        border: 1px solid #263044;
        color: #94A3B8;
        padding: 4px 9px;
    }
    QPushButton[variant="ghost"]:hover {
        background-color: #1E2536;
        color: #EDF2F7;
    }
    QPushButton[mode="reality"] {
        background-color: #0F2E26;
        border: 1px solid #34D399AA;
        color: #34D399;
        font-weight: 700;
        padding: 5px 12px;
    }
    QPushButton[mode="reality"]:hover {
        background-color: #154035;
    }
    QPushButton[mode="simulation"] {
        background-color: #3B280D;
        border: 1px solid #F59E0B;
        color: #FDE68A;
        font-weight: 700;
        padding: 5px 12px;
    }
    QPushButton[mode="simulation"]:hover {
        background-color: #543812;
    }

    /* Inputs */
    QLineEdit, QPlainTextEdit, QDoubleSpinBox, QSpinBox, QComboBox {
        background-color: #111622;
        color: #EDF2F7;
        border: 1px solid #2D384F;
        border-radius: 6px;
        padding: 5px 8px;
        selection-background-color: #0891B2;
    }
    QLineEdit:focus, QPlainTextEdit:focus, QDoubleSpinBox:focus, QSpinBox:focus, QComboBox:focus {
        border-color: #22D3EE;
    }
    QDoubleSpinBox[overridden="true"], QSpinBox[overridden="true"] {
        background-color: #241D12;
        border: 1px solid #F59E0B;
        border-left: 3px solid #F59E0B;
        color: #FDE68A;
    }
    QDoubleSpinBox:disabled, QSpinBox:disabled, QLineEdit:disabled {
        background-color: #131826;
        color: #CBD5E1;
        border: 1px solid #1F293D;
    }
    QCheckBox:disabled {
        color: #CBD5E1;
    }
    QCheckBox::indicator:disabled {
        border: 1px solid #334155;
        background-color: #131826;
    }
    QCheckBox::indicator:checked:disabled {
        background-color: #164E63;
        border-color: #22D3EE88;
    }
    QComboBox::drop-down {
        border: none;
        width: 22px;
    }
    QComboBox QAbstractItemView {
        background-color: #171C29;
        color: #EDF2F7;
        border: 1px solid #3B4968;
        selection-background-color: #1E3A5F;
        outline: 0px;
    }

    /* Checkboxes */
    QCheckBox {
        background-color: transparent;
        spacing: 8px;
    }
    QCheckBox::indicator {
        width: 17px;
        height: 17px;
        border-radius: 4px;
        border: 1px solid #475569;
        background-color: #111622;
    }
    QCheckBox::indicator:hover {
        border-color: #22D3EE;
    }
    QCheckBox::indicator:checked {
        background-color: #0891B2;
        border-color: #22D3EE;
    }
    QCheckBox[overridden="true"] {
        color: #FDE68A;
    }

    /* Tabs */
    QTabWidget::pane {
        border: 1px solid #263044;
        border-radius: 8px;
        background-color: #131824;
        top: -1px;
    }
    QTabBar::tab {
        background-color: #111622;
        color: #94A3B8;
        border: 1px solid #263044;
        border-bottom: none;
        padding: 8px 18px;
        margin-right: 4px;
        border-top-left-radius: 7px;
        border-top-right-radius: 7px;
        font-weight: 600;
    }
    QTabBar::tab:selected {
        background-color: #1B293E;
        color: #22D3EE;
        border-color: #22D3EE88;
    }
    QTabBar::tab:hover:!selected {
        background-color: #192030;
        color: #EDF2F7;
    }

    /* Lists & Splitters */
    QListWidget {
        background-color: #111622;
        color: #E2E8F0;
        border: 1px solid #263044;
        border-radius: 7px;
        padding: 4px;
        outline: 0px;
    }
    QListWidget::item {
        padding: 6px 8px;
        border-radius: 5px;
    }
    QListWidget::item:hover {
        background-color: #1A2233;
    }
    QListWidget::item:selected {
        background-color: #1B293E;
        color: #22D3EE;
    }
    QSplitter::handle {
        background-color: #232C3F;
        width: 2px;
        margin: 4px 2px;
    }
    QSplitter::handle:hover {
        background-color: #22D3EE;
    }

    /* Tables */
    QTableWidget {
        background-color: #131824;
        alternate-background-color: #171D2B;
        gridline-color: #232C3F;
        border: 1px solid #263044;
        border-radius: 8px;
        selection-background-color: #1E3A5F;
        selection-color: #F8FAFC;
    }
    QHeaderView::section {
        background-color: #1A2233;
        color: #94A3B8;
        border: none;
        border-bottom: 1px solid #2D384F;
        border-right: 1px solid #232C3F;
        padding: 7px 10px;
        font-weight: 600;
        font-size: 12px;
    }
    QTableWidget::item {
        padding: 5px 8px;
    }

    /* Progress bar */
    QProgressBar {
        background-color: #111622;
        border: 1px solid #263044;
        border-radius: 6px;
        height: 14px;
        text-align: center;
        color: #F8FAFC;
        font-size: 11px;
        font-weight: 600;
    }
    QProgressBar::chunk {
        background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0891B2, stop:1 #34D399);
        border-radius: 5px;
    }

    /* Tooltips */
    QToolTip {
        background-color: #1E293B;
        color: #F8FAFC;
        border: 1px solid #22D3EE99;
        border-radius: 6px;
        padding: 6px 10px;
        font-size: 12px;
    }

    /* Menu */
    QMenu {
        background-color: #171C29;
        color: #EDF2F7;
        border: 1px solid #334155;
        border-radius: 6px;
        padding: 4px;
    }
    QMenu::item {
        padding: 6px 20px 6px 12px;
        border-radius: 4px;
    }
    QMenu::item:selected {
        background-color: #1E3A5F;
        color: #22D3EE;
    }
    """
