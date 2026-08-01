"""
Qt stylesheet — dark navy theme with emerald/teal accents.
"""

# ---------------------------------------------------------------------------
# Colour palette
# ---------------------------------------------------------------------------
COLOR_BG_DARK      = "#0D1117"   # deepest background
COLOR_BG_MID       = "#161B22"   # card / panel background
COLOR_BG_LIGHT     = "#21262D"   # input / table row
COLOR_BG_HOVER     = "#2D333B"   # hover state
COLOR_BORDER       = "#30363D"   # subtle border
COLOR_ACCENT       = "#00C896"   # emerald-teal accent
COLOR_ACCENT_HOVER = "#00A87E"
COLOR_ACCENT_DIM   = "#0D3A2A"   # muted accent background
COLOR_TEXT_PRIMARY = "#E6EDF3"
COLOR_TEXT_SECONDARY = "#8B949E"
COLOR_TEXT_MUTED   = "#484F58"
COLOR_PROFIT       = "#2EA043"   # green for gains
COLOR_PROFIT_BG    = "#0D2B18"
COLOR_LOSS         = "#F85149"   # red for losses
COLOR_LOSS_BG      = "#2D1117"
COLOR_NEUTRAL      = "#8B949E"
COLOR_WARN         = "#D29922"
COLOR_WARN_BG      = "#2B2007"
COLOR_HEADER_BG    = "#0D1117"


MAIN_STYLESHEET = f"""
/* ===== Global ===================================================== */
QWidget {{
    background-color: {COLOR_BG_DARK};
    color: {COLOR_TEXT_PRIMARY};
    font-family: "Segoe UI", "Inter", "Arial", sans-serif;
    font-size: 13px;
}}

QMainWindow::separator {{
    background: {COLOR_BORDER};
    width: 1px;
    height: 1px;
}}

/* ===== Menu Bar =================================================== */
QMenuBar {{
    background-color: {COLOR_BG_MID};
    border-bottom: 1px solid {COLOR_BORDER};
    padding: 2px;
}}
QMenuBar::item {{
    background: transparent;
    padding: 4px 12px;
    border-radius: 4px;
}}
QMenuBar::item:selected {{
    background-color: {COLOR_BG_HOVER};
}}
QMenu {{
    background-color: {COLOR_BG_MID};
    border: 1px solid {COLOR_BORDER};
    border-radius: 6px;
    padding: 4px;
}}
QMenu::item {{
    padding: 6px 20px 6px 12px;
    border-radius: 4px;
}}
QMenu::item:selected {{
    background-color: {COLOR_BG_HOVER};
    color: {COLOR_ACCENT};
}}
QMenu::separator {{
    height: 1px;
    background: {COLOR_BORDER};
    margin: 4px 8px;
}}

/* ===== Toolbar ==================================================== */
QToolBar {{
    background-color: {COLOR_BG_MID};
    border-bottom: 1px solid {COLOR_BORDER};
    spacing: 4px;
    padding: 4px 8px;
}}
QToolButton {{
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 6px;
    padding: 6px 14px;
    color: {COLOR_TEXT_PRIMARY};
    font-size: 13px;
}}
QToolButton:hover {{
    background-color: {COLOR_BG_HOVER};
    border-color: {COLOR_BORDER};
}}
QToolButton:pressed {{
    background-color: {COLOR_BG_LIGHT};
}}
QToolButton#btn_add {{
    background-color: {COLOR_ACCENT};
    color: {COLOR_BG_DARK};
    font-weight: 700;
    border-color: {COLOR_ACCENT};
}}
QToolButton#btn_add:hover {{
    background-color: {COLOR_ACCENT_HOVER};
    border-color: {COLOR_ACCENT_HOVER};
}}
QToolButton#btn_refresh {{
    border-color: {COLOR_BORDER};
}}

/* ===== Push Buttons =============================================== */
QPushButton {{
    background-color: {COLOR_BG_LIGHT};
    border: 1px solid {COLOR_BORDER};
    border-radius: 6px;
    padding: 7px 16px;
    color: {COLOR_TEXT_PRIMARY};
    font-size: 13px;
}}
QPushButton:hover {{
    background-color: {COLOR_BG_HOVER};
    border-color: {COLOR_ACCENT};
    color: {COLOR_ACCENT};
}}
QPushButton:pressed {{
    background-color: {COLOR_BG_DARK};
}}
QPushButton#btn_primary {{
    background-color: {COLOR_ACCENT};
    border-color: {COLOR_ACCENT};
    color: {COLOR_BG_DARK};
    font-weight: 700;
}}
QPushButton#btn_primary:hover {{
    background-color: {COLOR_ACCENT_HOVER};
    border-color: {COLOR_ACCENT_HOVER};
}}
QPushButton#btn_danger {{
    background-color: transparent;
    border-color: {COLOR_LOSS};
    color: {COLOR_LOSS};
}}
QPushButton#btn_danger:hover {{
    background-color: {COLOR_LOSS_BG};
}}

/* ===== Table ====================================================== */
QTableWidget {{
    background-color: {COLOR_BG_MID};
    border: 1px solid {COLOR_BORDER};
    border-radius: 8px;
    gridline-color: {COLOR_BORDER};
    selection-background-color: {COLOR_BG_HOVER};
    selection-color: {COLOR_TEXT_PRIMARY};
    alternate-background-color: {COLOR_BG_DARK};
}}
QTableWidget::item {{
    padding: 8px 12px;
    border: none;
}}
QTableWidget::item:selected {{
    background-color: {COLOR_BG_HOVER};
    color: {COLOR_TEXT_PRIMARY};
}}
QHeaderView::section {{
    background-color: {COLOR_HEADER_BG};
    color: {COLOR_TEXT_SECONDARY};
    font-size: 11px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    padding: 10px 12px;
    border: none;
    border-bottom: 2px solid {COLOR_BORDER};
    border-right: 1px solid {COLOR_BORDER};
}}
QHeaderView::section:last {{
    border-right: none;
}}

/* ===== Inputs ===================================================== */
QLineEdit {{
    background-color: {COLOR_BG_LIGHT};
    border: 1px solid {COLOR_BORDER};
    border-radius: 6px;
    padding: 8px 12px;
    color: {COLOR_TEXT_PRIMARY};
    font-size: 13px;
    selection-background-color: {COLOR_ACCENT_DIM};
}}
QLineEdit:focus {{
    border-color: {COLOR_ACCENT};
    background-color: {COLOR_BG_MID};
}}
QLineEdit:read-only {{
    color: {COLOR_TEXT_SECONDARY};
    background-color: {COLOR_BG_DARK};
}}

QComboBox {{
    background-color: {COLOR_BG_LIGHT};
    border: 1px solid {COLOR_BORDER};
    border-radius: 6px;
    padding: 7px 12px;
    color: {COLOR_TEXT_PRIMARY};
    font-size: 13px;
    min-width: 80px;
}}
QComboBox:focus {{
    border-color: {COLOR_ACCENT};
}}
QComboBox::drop-down {{
    border: none;
    width: 20px;
}}
QComboBox::down-arrow {{
    image: none;
    width: 0;
    height: 0;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 6px solid {COLOR_TEXT_SECONDARY};
    margin-right: 6px;
}}
QComboBox QAbstractItemView {{
    background-color: {COLOR_BG_MID};
    border: 1px solid {COLOR_BORDER};
    selection-background-color: {COLOR_BG_HOVER};
    selection-color: {COLOR_ACCENT};
    padding: 4px;
    border-radius: 6px;
}}

QDateEdit {{
    background-color: {COLOR_BG_LIGHT};
    border: 1px solid {COLOR_BORDER};
    border-radius: 6px;
    padding: 7px 12px;
    color: {COLOR_TEXT_PRIMARY};
    font-size: 13px;
}}
QDateEdit:focus {{
    border-color: {COLOR_ACCENT};
}}

QSpinBox, QDoubleSpinBox {{
    background-color: {COLOR_BG_LIGHT};
    border: 1px solid {COLOR_BORDER};
    border-radius: 6px;
    padding: 7px 12px;
    color: {COLOR_TEXT_PRIMARY};
    font-size: 13px;
}}
QSpinBox:focus, QDoubleSpinBox:focus {{
    border-color: {COLOR_ACCENT};
}}

/* ===== Labels ===================================================== */
QLabel {{
    color: {COLOR_TEXT_PRIMARY};
    background: transparent;
}}
QLabel#label_section {{
    color: {COLOR_TEXT_SECONDARY};
    font-size: 11px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.8px;
}}

/* ===== Status Bar ================================================= */
QStatusBar {{
    background-color: {COLOR_BG_MID};
    border-top: 1px solid {COLOR_BORDER};
    color: {COLOR_TEXT_SECONDARY};
    font-size: 12px;
    padding: 2px 8px;
}}
QStatusBar::item {{
    border: none;
}}

/* ===== Scrollbars ================================================= */
QScrollBar:vertical {{
    background: {COLOR_BG_DARK};
    width: 8px;
    border-radius: 4px;
    margin: 0;
}}
QScrollBar::handle:vertical {{
    background: {COLOR_TEXT_MUTED};
    border-radius: 4px;
    min-height: 24px;
}}
QScrollBar::handle:vertical:hover {{
    background: {COLOR_TEXT_SECONDARY};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}
QScrollBar:horizontal {{
    background: {COLOR_BG_DARK};
    height: 8px;
    border-radius: 4px;
}}
QScrollBar::handle:horizontal {{
    background: {COLOR_TEXT_MUTED};
    border-radius: 4px;
    min-width: 24px;
}}
QScrollBar::handle:horizontal:hover {{
    background: {COLOR_TEXT_SECONDARY};
}}

/* ===== Progress Bar =============================================== */
QProgressBar {{
    border: 1px solid {COLOR_BORDER};
    border-radius: 4px;
    background: {COLOR_BG_DARK};
    height: 6px;
    text-align: center;
    font-size: 0px;
}}
QProgressBar::chunk {{
    background-color: {COLOR_ACCENT};
    border-radius: 4px;
}}

/* ===== Tab Widget ================================================= */
QTabWidget::pane {{
    border: 1px solid {COLOR_BORDER};
    border-radius: 8px;
    background: {COLOR_BG_MID};
}}
QTabBar::tab {{
    background: {COLOR_BG_MID};
    border: 1px solid {COLOR_BORDER};
    padding: 8px 20px;
    margin-right: 2px;
    border-radius: 6px 6px 0 0;
    color: {COLOR_TEXT_SECONDARY};
}}
QTabBar::tab:selected {{
    background: {COLOR_BG_LIGHT};
    color: {COLOR_ACCENT};
    border-bottom-color: {COLOR_BG_LIGHT};
}}
QTabBar::tab:hover {{
    color: {COLOR_TEXT_PRIMARY};
}}

/* ===== Dialog ===================================================== */
QDialog {{
    background-color: {COLOR_BG_MID};
    border: 1px solid {COLOR_BORDER};
    border-radius: 10px;
}}

/* ===== Tooltip ==================================================== */
QToolTip {{
    background-color: {COLOR_BG_MID};
    border: 1px solid {COLOR_BORDER};
    color: {COLOR_TEXT_PRIMARY};
    border-radius: 4px;
    padding: 4px 8px;
    font-size: 12px;
}}

/* ===== Splitter =================================================== */
QSplitter::handle {{
    background: {COLOR_BORDER};
}}

/* ===== Group Box ================================================== */
QGroupBox {{
    border: 1px solid {COLOR_BORDER};
    border-radius: 8px;
    margin-top: 12px;
    padding: 12px;
    color: {COLOR_TEXT_SECONDARY};
    font-size: 11px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
}}
"""

# Colour constants re-exported for use in Python code
__all__ = [
    "MAIN_STYLESHEET",
    "COLOR_PROFIT", "COLOR_PROFIT_BG",
    "COLOR_LOSS", "COLOR_LOSS_BG",
    "COLOR_NEUTRAL",
    "COLOR_ACCENT",
    "COLOR_TEXT_PRIMARY", "COLOR_TEXT_SECONDARY",
    "COLOR_BG_MID", "COLOR_BG_LIGHT", "COLOR_BG_DARK",
    "COLOR_BORDER", "COLOR_WARN", "COLOR_WARN_BG",
]
