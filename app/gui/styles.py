"""
Qt stylesheet — dynamic themes system.
"""
from dataclasses import dataclass

@dataclass
class Theme:
    name: str
    bg_dark: str
    bg_mid: str
    bg_light: str
    bg_hover: str
    border: str
    accent: str
    accent_hover: str
    accent_dim: str
    text_primary: str
    text_secondary: str
    text_muted: str
    profit: str
    profit_bg: str
    loss: str
    loss_bg: str
    neutral: str
    warn: str
    warn_bg: str
    header_bg: str

THEMES = {
    "Default (Navy Emerald)": Theme(
        name="Default (Navy Emerald)",
        bg_dark="#0D1117", bg_mid="#161B22", bg_light="#21262D", bg_hover="#2D333B", border="#30363D",
        accent="#00C896", accent_hover="#00A87E", accent_dim="#0D3A2A",
        text_primary="#E6EDF3", text_secondary="#8B949E", text_muted="#484F58",
        profit="#2EA043", profit_bg="#0D2B18", loss="#F85149", loss_bg="#2D1117",
        neutral="#8B949E", warn="#D29922", warn_bg="#2B2007", header_bg="#0D1117"
    ),
    "Bloomberg Amber": Theme(
        name="Bloomberg Amber",
        bg_dark="#121214", bg_mid="#1A1A1E", bg_light="#222227", bg_hover="#2E2E36", border="#383840",
        accent="#FF9900", accent_hover="#E68A00", accent_dim="#332400",
        text_primary="#FFFFFF", text_secondary="#A0A0A5", text_muted="#66666A",
        profit="#00FF00", profit_bg="#003300", loss="#FF0033", loss_bg="#33000A",
        neutral="#A0A0A5", warn="#FF9900", warn_bg="#332400", header_bg="#121214"
    ),
    "Nordic Slate": Theme(
        name="Nordic Slate",
        bg_dark="#1E222A", bg_mid="#282C34", bg_light="#3B4048", bg_hover="#4C566A", border="#3B4252",
        accent="#88C0D0", accent_hover="#81A1C1", accent_dim="#2E3C43",
        text_primary="#ECEFF4", text_secondary="#D8DEE9", text_muted="#4C566A",
        profit="#8FBCBB", profit_bg="#273A3C", loss="#BF616A", loss_bg="#3A2127",
        neutral="#D8DEE9", warn="#EBCB8B", warn_bg="#433621", header_bg="#1E222A"
    ),
    "Tokyo Cyber": Theme(
        name="Tokyo Cyber",
        bg_dark="#0D1117", bg_mid="#161B22", bg_light="#21262D", bg_hover="#2D333B", border="#30363D",
        accent="#A371F7", accent_hover="#D2A8FF", accent_dim="#291A40",
        text_primary="#C9D1D9", text_secondary="#8B949E", text_muted="#484F58",
        profit="#3FB950", profit_bg="#12341A", loss="#FF7B72", loss_bg="#3A1D1E",
        neutral="#8B949E", warn="#D2A8FF", warn_bg="#291A40", header_bg="#0D1117"
    ),
    "Institutional Light": Theme(
        name="Institutional Light",
        bg_dark="#F4F6F8", bg_mid="#FFFFFF", bg_light="#F9FAFB", bg_hover="#EDF2F7", border="#E2E8F0",
        accent="#2563EB", accent_hover="#1D4ED8", accent_dim="#DBEAFE",
        text_primary="#1E293B", text_secondary="#64748B", text_muted="#94A3B8",
        profit="#16A34A", profit_bg="#DCFCE7", loss="#DC2626", loss_bg="#FEE2E2",
        neutral="#64748B", warn="#D97706", warn_bg="#FEF3C7", header_bg="#F4F6F8"
    ),
    "Forest Alpha": Theme(
        name="Forest Alpha",
        bg_dark="#0A120D", bg_mid="#111D15", bg_light="#1A2A1E", bg_hover="#25382B", border="#2E4234",
        accent="#F59E0B", accent_hover="#D97706", accent_dim="#332400",
        text_primary="#F9FAFB", text_secondary="#9CA3AF", text_muted="#4B5563",
        profit="#10B981", profit_bg="#063124", loss="#EF4444", loss_bg="#421313",
        neutral="#9CA3AF", warn="#F59E0B", warn_bg="#332400", header_bg="#0A120D"
    ),
}

CURRENT_THEME = THEMES["Default (Navy Emerald)"]

def get_theme(name: str = None) -> Theme:
    if name and name in THEMES:
        return THEMES[name]
    return CURRENT_THEME

def set_current_theme(name: str):
    global CURRENT_THEME
    if name in THEMES:
        CURRENT_THEME = THEMES[name]

def get_stylesheet(theme_name: str = None) -> str:
    t = get_theme(theme_name)
    return f"""
/* ===== Global ===================================================== */
QWidget {{
    background-color: {t.bg_dark};
    color: {t.text_primary};
    font-family: "Segoe UI", "Inter", "Arial", sans-serif;
    font-size: 13px;
}}

QMainWindow::separator {{
    background: {t.border};
    width: 1px;
    height: 1px;
}}

/* ===== Menu Bar =================================================== */
QMenuBar {{
    background-color: {t.bg_mid};
    border-bottom: 1px solid {t.border};
    padding: 2px;
}}
QMenuBar::item {{
    padding: 4px 10px;
    background: transparent;
    border-radius: 4px;
}}
QMenuBar::item:selected {{
    background: {t.bg_hover};
}}
QMenu {{
    background-color: {t.bg_mid};
    border: 1px solid {t.border};
    padding: 4px;
}}
QMenu::item {{
    padding: 6px 24px 6px 12px;
    border-radius: 4px;
}}
QMenu::item:selected {{
    background-color: {t.bg_hover};
}}
QMenu::separator {{
    height: 1px;
    background: {t.border};
    margin: 4px 0;
}}

/* ===== Toolbar ==================================================== */
QToolBar {{
    background-color: {t.bg_mid};
    border-bottom: 1px solid {t.border};
    padding: 8px;
    spacing: 12px;
}}
QToolBar::separator {{
    background: {t.border};
    width: 1px;
    margin: 0 8px;
}}
QToolButton {{
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 6px;
    padding: 6px 12px;
    color: {t.text_primary};
}}
QToolButton:hover {{
    background-color: {t.bg_hover};
    border-color: {t.border};
}}
QToolButton:pressed {{
    background-color: {t.bg_light};
}}
QToolButton#btn_add {{
    background-color: {t.accent};
    color: {t.bg_dark};
    font-weight: 700;
    border-color: {t.accent};
}}
QToolButton#btn_add:hover {{
    background-color: {t.accent_hover};
    border-color: {t.accent_hover};
}}
QToolButton#btn_refresh {{
    border-color: {t.border};
}}

/* ===== Push Buttons =============================================== */
QPushButton {{
    background-color: {t.bg_light};
    border: 1px solid {t.border};
    border-radius: 6px;
    padding: 7px 16px;
    color: {t.text_primary};
    font-size: 13px;
}}
QPushButton:hover {{
    background-color: {t.bg_hover};
    border-color: {t.accent};
    color: {t.accent};
}}
QPushButton:pressed {{
    background-color: {t.bg_dark};
}}
QPushButton#btn_primary {{
    background-color: {t.accent};
    border-color: {t.accent};
    color: {t.bg_dark};
    font-weight: 700;
}}
QPushButton#btn_primary:hover {{
    background-color: {t.accent_hover};
    border-color: {t.accent_hover};
}}
QPushButton#btn_danger {{
    background-color: transparent;
    border-color: {t.loss};
    color: {t.loss};
}}
QPushButton#btn_danger:hover {{
    background-color: {t.loss_bg};
}}

/* ===== Table ====================================================== */
QTableWidget {{
    background-color: {t.bg_mid};
    border: 1px solid {t.border};
    border-radius: 8px;
    gridline-color: {t.border};
    selection-background-color: {t.bg_hover};
    selection-color: {t.text_primary};
    alternate-background-color: {t.bg_dark};
}}
QTableWidget::item {{
    padding: 8px 12px;
    border: none;
}}
QTableWidget::item:selected {{
    background-color: {t.bg_hover};
    color: {t.text_primary};
}}
QHeaderView::section {{
    background-color: {t.header_bg};
    color: {t.text_secondary};
    font-size: 11px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    padding: 10px 12px;
    border: none;
    border-bottom: 2px solid {t.border};
    border-right: 1px solid {t.border};
}}
QHeaderView::section:last {{
    border-right: none;
}}

/* ===== Inputs ===================================================== */
QLineEdit {{
    background-color: {t.bg_light};
    border: 1px solid {t.border};
    border-radius: 6px;
    padding: 8px 12px;
    color: {t.text_primary};
    font-size: 13px;
    selection-background-color: {t.accent_dim};
}}
QLineEdit:focus {{
    border-color: {t.accent};
    background-color: {t.bg_mid};
}}
QLineEdit:read-only {{
    color: {t.text_secondary};
    background-color: {t.bg_dark};
}}

QComboBox {{
    background-color: {t.bg_light};
    border: 1px solid {t.border};
    border-radius: 6px;
    padding: 7px 12px;
    color: {t.text_primary};
    font-size: 13px;
    min-width: 80px;
}}
QComboBox:focus {{
    border-color: {t.accent};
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
    border-top: 6px solid {t.text_secondary};
    margin-right: 6px;
}}
QComboBox QAbstractItemView {{
    background-color: {t.bg_mid};
    border: 1px solid {t.border};
    selection-background-color: {t.bg_hover};
    selection-color: {t.accent};
    padding: 4px;
    border-radius: 6px;
}}

QDateEdit {{
    background-color: {t.bg_light};
    border: 1px solid {t.border};
    border-radius: 6px;
    padding: 7px 12px;
    color: {t.text_primary};
    font-size: 13px;
}}
QDateEdit:focus {{
    border-color: {t.accent};
}}

QSpinBox, QDoubleSpinBox {{
    background-color: {t.bg_light};
    border: 1px solid {t.border};
    border-radius: 6px;
    padding: 7px 12px;
    color: {t.text_primary};
    font-size: 13px;
}}
QSpinBox:focus, QDoubleSpinBox:focus {{
    border-color: {t.accent};
}}

/* ===== Labels ===================================================== */
QLabel {{
    color: {t.text_primary};
    background: transparent;
}}
QLabel#label_section {{
    color: {t.text_secondary};
    font-size: 11px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.8px;
}}

/* ===== Status Bar ================================================= */
QStatusBar {{
    background-color: {t.bg_mid};
    border-top: 1px solid {t.border};
    color: {t.text_secondary};
    font-size: 12px;
    padding: 2px 8px;
}}
QStatusBar::item {{
    border: none;
}}

/* ===== Scrollbars ================================================= */
QScrollBar:vertical {{
    background: {t.bg_dark};
    width: 8px;
    border-radius: 4px;
    margin: 0;
}}
QScrollBar::handle:vertical {{
    background: {t.text_muted};
    border-radius: 4px;
    min-height: 24px;
}}
QScrollBar::handle:vertical:hover {{
    background: {t.text_secondary};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}
QScrollBar:horizontal {{
    background: {t.bg_dark};
    height: 8px;
    border-radius: 4px;
}}
QScrollBar::handle:horizontal {{
    background: {t.text_muted};
    border-radius: 4px;
    min-width: 24px;
}}
QScrollBar::handle:horizontal:hover {{
    background: {t.text_secondary};
}}

/* ===== Progress Bar =============================================== */
QProgressBar {{
    border: 1px solid {t.border};
    border-radius: 4px;
    background: {t.bg_dark};
    height: 6px;
    text-align: center;
    font-size: 0px;
}}
QProgressBar::chunk {{
    background-color: {t.accent};
    border-radius: 4px;
}}

/* ===== Tab Widget ================================================= */
QTabWidget::pane {{
    border: 1px solid {t.border};
    border-radius: 8px;
    background: {t.bg_mid};
}}
QTabBar::tab {{
    background: {t.bg_mid};
    border: 1px solid {t.border};
    padding: 8px 20px;
    margin-right: 2px;
    border-radius: 6px 6px 0 0;
    color: {t.text_secondary};
}}
QTabBar::tab:selected {{
    background: {t.bg_light};
    color: {t.accent};
    border-bottom-color: {t.bg_light};
}}
QTabBar::tab:hover {{
    color: {t.text_primary};
}}

/* ===== Dialog ===================================================== */
QDialog {{
    background-color: {t.bg_mid};
    border: 1px solid {t.border};
    border-radius: 10px;
}}

/* ===== Tooltip ==================================================== */
QToolTip {{
    background-color: {t.bg_mid};
    border: 1px solid {t.border};
    color: {t.text_primary};
    border-radius: 4px;
    padding: 4px 8px;
    font-size: 12px;
}}

/* ===== Splitter =================================================== */
QSplitter::handle {{
    background: {t.border};
}}

/* ===== Group Box ================================================== */
QGroupBox {{
    border: 1px solid {t.border};
    border-radius: 8px;
    margin-top: 12px;
    padding: 12px;
    color: {t.text_secondary};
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
