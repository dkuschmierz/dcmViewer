"""Shared visual style for the editor, comparison panes and plot windows."""

from PySide6.QtGui import QIcon, QPixmap

INK = "#182d45"
TEAL = "#007d78"
ORANGE = "#cb5624"

# Small, stroke-based symbols keep toolbar actions legible on high-DPI screens.
PATHS = {
    "Home": "M3 11l9-8 9 8M6 9v12h12V9M10 21v-7h4v7",
    "Back": "M20 12H4m7-7-7 7 7 7",
    "Forward": "M4 12h16m-7-7 7 7-7 7",
    "Pan": "M2 12h20m-3-3 3 3-3 3M5 9l-3 3 3 3M12 2v20M9 5l3-3 3 3m-6 14 3 3 3-3",
    "Zoom": "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0M15 15l6 6M7 10h6m-3-3v6",
    "Detach": "M20 13v7H4V4h7M12 12l9-9M14 3h7v7",
    "Full screen": "M4 9V4h5m6 0h5v5M4 15v5h5m6 0h5v-5",
    "open": "M3 19V5h7l2 3h8v3 M3 19l3-8h16l-3 8Z",
    "save": "M4 3h13l4 4v14H4Z M8 3v6h8V3 M8 21v-8h9v8",
    "compare": "M3 5h7v14H3Z M14 5h7v14h-7Z",
    "close": "M6 6l12 12M6 18L18 6",
    "add": "M12 5v14M5 12h14",
    "remove": "M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7",
    "search": "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0M15 15l6 6",
    "graph": "M3 3v18h18M6 15l5-6 4 3 6-8",
    "values": "M3 4h18v16H3ZM3 10h18M10 10v10M3 15h18",
    "details": "M4 6h16M4 12h16M4 18h16M8 4v4M16 10v4M10 16v4",
}


def icon(key, color="#425d75"):
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 24 24">
      <path d="{PATHS[key]}" stroke="{color}" fill="none" stroke-width="1.8"
        stroke-linecap="round" stroke-linejoin="round"/></svg>"""
    pixmap = QPixmap()
    pixmap.loadFromData(svg.encode(), "SVG")
    return QIcon(pixmap)


STYLE = """
QMainWindow, QDialog, QWidget#workspace, QStatusBar { background: #eff3f7; }
QWidget { color: #182d45; font-size: 13px; }
QMenu, QComboBox QAbstractItemView { background: white; selection-color: #075956; selection-background-color: #ccece9; }
QLabel#heading { font-size: 17px; font-weight: 600; }
QLabel#fileTitle { font-size: 14px; font-weight: 600; padding: 5px 2px; }
QLabel#muted, QStatusBar, QStatusBar QLabel { color: #526881; }
QStatusBar::item { border: none; }
QStatusBar { padding: 0 14px 4px; }
QSplitter::handle { background: transparent; }
QSplitter::handle:hover { background: #b6d7da; border-radius: 4px; }
QPushButton, QLineEdit, QComboBox, QSpinBox, QPlainTextEdit {
    background: white; border: 1px solid #cbd6e1; border-radius: 6px;
    padding: 5px 10px; min-height: 22px; selection-background-color: #007d78;
}
QPushButton { font-weight: 600; padding: 5px 14px; }
QPushButton:hover { border-color: #6ea5aa; background: #f4fbfb; }
QPushButton:pressed { background: #d7edee; }
QPushButton#primary { color: white; border-color: #007d78; background: #007d78; }
QPushButton#primary:hover { background: #006963; }
QPushButton#remove:hover { color: #ac372f; border-color: #d99790; background: #fff6f5; }
QPushButton:disabled { color: #73869b; background: #e7edf3; border-color: #d9e2eb; }
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus, QPushButton:focus {
    border-color: #008984;
}
QCheckBox { spacing: 7px; }
QTreeView, QTableView {
    background: white; alternate-background-color: #f7f9fc; border: 1px solid #d6e0e9;
    border-radius: 6px; gridline-color: #e4ebf2; outline: none;
    selection-background-color: #ccece9; selection-color: #075956;
}
QTreeView::item { height: 32px; padding: 0 4px; }
QTreeView::item:hover { background: #edf6f7; }
QTreeView::item:selected, QTableView::item:selected { background: #ccece9; color: #075956; }
QTableView::item { padding: 0 5px; }
QAbstractItemView QLineEdit { padding: 0 4px; border-radius: 2px; min-height: 0; }
QHeaderView, QTableCornerButton::section { background: #f4f7fa; border: none; }
QHeaderView::section {
    background: #f4f7fa; color: #465e75; font-weight: 600;
    border: none; border-bottom: 1px solid #d6e0e9; padding: 6px 5px;
}
QHeaderView::section:vertical { border-right: 1px solid #d6e0e9; padding: 2px 6px; }
QTabWidget::pane { background: white; border: 1px solid #d6e0e9; border-radius: 6px; }
QTabBar::tab {
    background: transparent; border-bottom: 3px solid transparent; color: #526881;
    padding: 9px 13px; font-weight: 600;
}
QTabBar::tab:hover { color: #007d78; }
QTabBar::tab:selected { border-bottom-color: #008984; color: #006c68; }
QScrollArea { border: none; background: white; }
QWidget#form, QWidget#plot, QToolBar { background: white; }
QToolBar { border: 0; padding: 2px; spacing: 2px; }
QToolBar::separator { width: 1px; background: #dbe4ec; margin: 5px; }
QToolBar QToolButton { border: none; border-radius: 5px; padding: 5px; color: #285074; }
QToolBar QToolButton:hover, QToolBar QToolButton:checked { background: #d9f1ef; color: #006c68; }
QScrollBar { background: #f5f8fa; border: none; }
QScrollBar:vertical { width: 11px; }
QScrollBar:horizontal { height: 11px; }
QScrollBar::handle { background: #bfceda; border-radius: 4px; margin: 2px; min-height: 22px; min-width: 22px; }
QScrollBar::handle:hover { background: #8299ac; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
QToolTip { color: white; background: #20394f; padding: 5px; border: none; }
"""
