"""
Summary bar widget — top KPI banner showing portfolio-level metrics.
"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QLabel, QComboBox, QFrame,
)
from PySide6.QtGui import QFont

from app.models import PortfolioSummary
from app.gui.styles import get_theme, THEMES, set_current_theme, get_stylesheet

CURRENCY_SYMBOLS = {"USD": "$", "SGD": "S$", "INR": "₹"}
SUPPORTED_CURRENCIES = ["USD", "SGD", "INR"]


def _fmt_currency(value: float, currency: str, compact: bool = False) -> str:
    symbol = CURRENCY_SYMBOLS.get(currency, currency + " ")
    if compact and abs(value) >= 1_000_000:
        return f"{symbol}{value / 1_000_000:,.2f}M"
    if compact and abs(value) >= 1_000:
        return f"{symbol}{value / 1_000:,.1f}K"
    return f"{symbol}{value:,.2f}"


def _sign(value: float) -> str:
    return "+" if value >= 0 else ""


class KPICard(QFrame):
    """Single KPI card with label, value, and optional sub-value."""

    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.StyledPanel)
        t = get_theme()
        self.setStyleSheet(f"""
            KPICard {{
                background-color: {t.bg_mid};
                border: 1px solid {t.border};
                border-radius: 10px;
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(4)

        self._title_label = QLabel(title)
        self._title_label.setStyleSheet(f"""
            color: {t.text_secondary};
            font-size: 11px;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.8px;
        """)
        layout.addWidget(self._title_label)

        self._value_label = QLabel("—")
        font = QFont()
        font.setPointSize(22)
        font.setWeight(QFont.Weight.Bold)
        self._value_label.setFont(font)
        self._value_label.setStyleSheet(f"color: {t.text_primary};")
        layout.addWidget(self._value_label)

        self._sub_label = QLabel("")
        self._sub_label.setStyleSheet(f"color: {t.text_secondary}; font-size: 12px;")
        layout.addWidget(self._sub_label)

    def set_value(self, value: str, color: str = None):
        if color is None:
            color = get_theme().text_primary
        self._value_label.setText(value)
        self._value_label.setStyleSheet(f"color: {color};")

    def set_sub(self, sub: str, color: str = None):
        if color is None:
            color = get_theme().text_secondary
        self._sub_label.setText(sub)
        self._sub_label.setStyleSheet(f"color: {color}; font-size: 12px;")

    def set_title(self, title: str):
        self._title_label.setText(title)


class SummaryBar(QWidget):
    """
    Horizontal KPI banner with four cards:
        Portfolio Value | Total P&L | Daily P&L | Positions
    Also contains the currency and theme selectors.
    """

    currency_changed = Signal(str)
    theme_changed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._display_currency = "USD"
        self._build_ui()

    def _build_ui(self):
        outer = QHBoxLayout(self)
        outer.setContentsMargins(16, 12, 16, 8)
        outer.setSpacing(12)

        # KPI cards
        self._card_value = KPICard("Portfolio Value")
        self._card_pnl = KPICard("Total P&L")
        self._card_daily = KPICard("Daily P&L")
        self._card_count = KPICard("Positions")

        for card in (self._card_value, self._card_pnl, self._card_daily, self._card_count):
            outer.addWidget(card, stretch=1)

        # Controls (right side)
        right_panel = QWidget()
        right_panel.setFixedWidth(160)
        rl = QVBoxLayout(right_panel)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(8)

        t = get_theme()

        # Currency label
        lbl_ccy = QLabel("Display Currency")
        lbl_ccy.setStyleSheet(f"""
            color: {t.text_secondary};
            font-size: 11px;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.8px;
        """)
        rl.addWidget(lbl_ccy)

        self._currency_combo = QComboBox()
        self._currency_combo.addItems(SUPPORTED_CURRENCIES)
        self._currency_combo.setCurrentText("USD")
        self._currency_combo.currentTextChanged.connect(self._on_currency_changed)
        self._currency_combo.setStyleSheet(f"""
            QComboBox {{
                background-color: {t.bg_dark};
                border: 1px solid {t.accent};
                border-radius: 6px;
                padding: 4px 8px;
                color: {t.accent};
                font-weight: 700;
                font-size: 12px;
            }}
            QComboBox QAbstractItemView {{
                background: {t.bg_mid};
                selection-background-color: {t.bg_light};
                color: {t.text_primary};
            }}
        """)
        rl.addWidget(self._currency_combo)

        # Theme label
        lbl_theme = QLabel("Theme")
        lbl_theme.setStyleSheet(f"""
            color: {t.text_secondary};
            font-size: 11px;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.8px;
        """)
        rl.addWidget(lbl_theme)

        self._theme_combo = QComboBox()
        self._theme_combo.addItems(list(THEMES.keys()))
        self._theme_combo.setCurrentText("Default (Navy Emerald)")
        self._theme_combo.currentTextChanged.connect(self._on_theme_changed)
        self._theme_combo.setStyleSheet(f"""
            QComboBox {{
                background-color: {t.bg_dark};
                border: 1px solid {t.border};
                border-radius: 6px;
                padding: 4px 8px;
                color: {t.text_primary};
                font-size: 11px;
            }}
            QComboBox QAbstractItemView {{
                background: {t.bg_mid};
                selection-background-color: {t.bg_light};
                color: {t.text_primary};
            }}
        """)
        rl.addWidget(self._theme_combo)

        rl.addStretch()
        outer.addWidget(right_panel)

    def _on_theme_changed(self, theme_name: str):
        self.theme_changed.emit(theme_name)

    def _on_currency_changed(self, currency: str):
        self._display_currency = currency
        self.currency_changed.emit(currency)

    def update_summary(self, summary: PortfolioSummary):
        """Refresh all KPI cards with the latest summary data."""
        t = get_theme()
        ccy = summary.display_currency

        # Portfolio Value
        self._card_value.set_title(f"Portfolio Value ({ccy})")
        self._card_value.set_value(_fmt_currency(summary.total_value_display, ccy))
        self._card_value.set_sub(f"Cost: {_fmt_currency(summary.total_cost_display, ccy)}")

        # Total P&L
        pnl_color = t.profit if summary.total_pnl_display >= 0 else t.loss
        pnl_sign = _sign(summary.total_pnl_display)
        self._card_pnl.set_value(
            f"{pnl_sign}{_fmt_currency(summary.total_pnl_display, ccy)}",
            color=pnl_color,
        )
        self._card_pnl.set_sub(
            f"{pnl_sign}{summary.total_pnl_pct:.2f}%",
            color=pnl_color,
        )

        # Daily P&L
        daily_color = t.profit if summary.daily_pnl_display >= 0 else t.loss
        daily_sign = _sign(summary.daily_pnl_display)
        self._card_daily.set_value(
            f"{daily_sign}{_fmt_currency(summary.daily_pnl_display, ccy)}",
            color=daily_color,
        )
        self._card_daily.set_sub("Today", color=t.text_secondary)

        # Positions count
        cached_note = " ⚠ cached" if summary.has_cached_data else ""
        self._card_count.set_value(str(summary.position_count), color=t.accent)
        self._card_count.set_sub(f"Holdings{cached_note}")

    def reset(self):
        """Reset all cards to placeholder state."""
        for card in (self._card_value, self._card_pnl, self._card_daily, self._card_count):
            card.set_value("—")
            card.set_sub("")

    @property
    def current_currency(self) -> str:
        return self._currency_combo.currentText()

    def apply_theme(self):
        """Re-apply the current theme to all manually-styled widgets."""
        t = get_theme()
        for card in (self._card_value, self._card_pnl, self._card_daily, self._card_count):
            card.setStyleSheet(f"""
                KPICard {{
                    background-color: {t.bg_mid};
                    border: 1px solid {t.border};
                    border-radius: 10px;
                }}
            """)
            card._title_label.setStyleSheet(
                f"color: {t.text_secondary}; font-size: 11px; font-weight: 600; "
                f"text-transform: uppercase; letter-spacing: 0.8px;"
            )
            card._value_label.setStyleSheet(f"color: {t.text_primary};")
            card._sub_label.setStyleSheet(f"color: {t.text_secondary}; font-size: 12px;")

        self._currency_combo.setStyleSheet(f"""
            QComboBox {{
                background-color: {t.bg_dark};
                border: 1px solid {t.accent};
                border-radius: 6px;
                padding: 4px 8px;
                color: {t.accent};
                font-weight: 700;
                font-size: 12px;
            }}
            QComboBox QAbstractItemView {{
                background: {t.bg_mid};
                selection-background-color: {t.bg_light};
                color: {t.text_primary};
            }}
        """)
        self._theme_combo.setStyleSheet(f"""
            QComboBox {{
                background-color: {t.bg_dark};
                border: 1px solid {t.border};
                border-radius: 6px;
                padding: 4px 8px;
                color: {t.text_primary};
                font-size: 11px;
            }}
            QComboBox QAbstractItemView {{
                background: {t.bg_mid};
                selection-background-color: {t.bg_light};
                color: {t.text_primary};
            }}
        """)
