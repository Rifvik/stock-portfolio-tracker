"""
Portfolio table widget — sortable, color-coded, right-click context menu.
Monetary columns sort by values normalized to the active display currency.
"""
from typing import Callable, Dict, List, Optional

from PySide6.QtCore import Qt, Signal, QPoint
from PySide6.QtGui import QColor, QFont, QAction, QCursor
from PySide6.QtWidgets import (
    QTableWidget, QTableWidgetItem, QHeaderView, QMenu,
    QAbstractItemView, QWidget,
)

from app.models import PositionMetrics
from app.gui.styles import get_theme

CURRENCY_SYMBOLS = {"USD": "$", "SGD": "S$", "INR": "₹"}

COLUMNS = [
    ("Ticker",      "ticker",       90,  False),
    ("Name",        "name",        180,  False),
    ("Exchange",    "exchange",     80,  False),
    ("Qty",         "quantity",     70,  True),
    ("Avg Buy",     "avg_buy",     100,  True),
    ("Curr Price",  "curr_price",  100,  True),
    ("Total Value", "total_value", 110,  True),
    ("Cost",        "cost",        110,  True),
    ("P&L",         "pnl",         110,  True),
    ("P&L %",       "pnl_pct",      80,  True),
    ("Day Chg",     "day_chg",     110,  True),
    ("Day Chg %",   "day_chg_pct",  85,  True),
    ("Currency",    "currency",     75,  False),
]

COL_INDEX = {col[1]: i for i, col in enumerate(COLUMNS)}


def _fmt(value: float, currency: str, signed: bool = False) -> str:
    sym = CURRENCY_SYMBOLS.get(currency, currency + " ")
    if not signed or value >= 0:
        sign = "+" if signed else ""
        return f"{sign}{sym}{abs(value):,.2f}"
    return f"-{sym}{abs(value):,.2f}"


def _pct(value: float, signed: bool = False) -> str:
    sign = ("+" if value >= 0 else "") if signed else ""
    return f"{sign}{value:.2f}%"


class _NumericItem(QTableWidgetItem):
    """QTableWidgetItem that sorts by a numeric key (currency-normalised for monetary cols)."""

    def __init__(self, display: str, sort_key: float):
        super().__init__(display)
        self._sort_key = sort_key

    def __lt__(self, other: "_NumericItem") -> bool:
        try:
            return self._sort_key < other._sort_key
        except AttributeError:
            return super().__lt__(other)


class PortfolioTable(QTableWidget):
    """
    Displays all portfolio positions with live metrics.
    Emits signals for edit/delete actions from the context menu.
    """

    edit_requested = Signal(int)    # position id
    delete_requested = Signal(int)  # position id

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._metrics: List[PositionMetrics] = []
        self._id_to_row: Dict[int, int] = {}
        self._build_table()

    # ------------------------------------------------------------------
    # Setup
    # ------------------------------------------------------------------

    def _build_table(self):
        self.setColumnCount(len(COLUMNS))
        self.setHorizontalHeaderLabels([c[0] for c in COLUMNS])
        self.setAlternatingRowColors(True)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSortingEnabled(True)
        self.verticalHeader().setVisible(False)
        self.setShowGrid(True)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)

        header = self.horizontalHeader()
        for i, (_, _, width, _) in enumerate(COLUMNS):
            self.setColumnWidth(i, width)
        header.setStretchLastSection(False)
        header.setSectionResizeMode(COL_INDEX["name"], QHeaderView.ResizeMode.Stretch)

        self.verticalHeader().setDefaultSectionSize(40)

    # ------------------------------------------------------------------
    # Data loading
    # ------------------------------------------------------------------

    def populate(
        self,
        metrics: List[PositionMetrics],
        get_rate_cb: Optional[Callable[[str, str], float]] = None,
        display_ccy: str = "USD",
    ):
        """Rebuild the table.

        get_rate_cb(from_ccy, to_ccy) -> float  is used to normalise
        monetary sort keys to display_ccy so cross-currency sorting is fair.
        """
        self._metrics = metrics
        self._id_to_row = {}

        self.setSortingEnabled(False)
        self.setRowCount(0)
        self.setRowCount(len(metrics))

        for row, m in enumerate(metrics):
            self._fill_row(row, m, get_rate_cb, display_ccy)
            if m.position.id is not None:
                self._id_to_row[m.position.id] = row

        self.setSortingEnabled(True)

    def _fill_row(
        self,
        row: int,
        m: PositionMetrics,
        get_rate_cb: Optional[Callable[[str, str], float]],
        display_ccy: str,
    ):
        p = m.position
        q = m.quote
        ccy = m.currency
        has_data = q is not None

        # Exchange-rate multipliers for sort-key normalisation
        rate = get_rate_cb(ccy, display_ccy) if get_rate_cb else 1.0
        pos_rate = get_rate_cb(p.currency, display_ccy) if get_rate_cb else 1.0

        t = get_theme()

        def cell(text: str, sort_key: float = 0.0,
                 align=Qt.AlignmentFlag.AlignRight) -> QTableWidgetItem:
            if align == Qt.AlignmentFlag.AlignRight:
                item = _NumericItem(text, sort_key)
            else:
                item = QTableWidgetItem(text)
            item.setTextAlignment(align | Qt.AlignmentFlag.AlignVCenter)
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            return item

        # ── Ticker
        ticker_item = QTableWidgetItem(p.full_symbol)
        ticker_item.setFont(QFont("Consolas", 12, QFont.Weight.Bold))
        ticker_item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        ticker_item.setFlags(ticker_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        self.setItem(row, COL_INDEX["ticker"], ticker_item)

        # ── Name
        name_item = QTableWidgetItem(q.name if q else "—")
        name_item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        name_item.setFlags(name_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        name_item.setForeground(QColor(t.text_secondary))
        self.setItem(row, COL_INDEX["name"], name_item)

        # ── Exchange
        exch_item = QTableWidgetItem(p.exchange_suffix or "US")
        exch_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter)
        exch_item.setFlags(exch_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        self.setItem(row, COL_INDEX["exchange"], exch_item)

        # ── Quantity  (currency-neutral → raw value as sort key)
        self.setItem(row, COL_INDEX["quantity"],
                     cell(f"{p.quantity:,.4g}", p.quantity))

        # ── Avg Buy  (normalised to display_ccy for sorting)
        self.setItem(row, COL_INDEX["avg_buy"],
                     cell(_fmt(p.avg_buy_price, p.currency), p.avg_buy_price * pos_rate))

        # ── Current Price  (normalised)
        self.setItem(row, COL_INDEX["curr_price"],
                     cell(_fmt(m.current_price, ccy) if has_data else "—",
                          m.current_price * rate))

        # ── Total Value  (normalised)
        self.setItem(row, COL_INDEX["total_value"],
                     cell(_fmt(m.total_value, ccy), m.total_value * rate))

        # ── Cost  (normalised using position's native currency rate)
        self.setItem(row, COL_INDEX["cost"],
                     cell(_fmt(m.total_cost, p.currency), m.total_cost * pos_rate))

        # ── P&L  (normalised)
        pnl = m.unrealized_pnl
        pnl_color = QColor(t.profit) if pnl >= 0 else QColor(t.loss)
        pnl_item = cell(_fmt(pnl, ccy, signed=True) if has_data else "—", pnl * rate)
        if has_data:
            pnl_item.setForeground(pnl_color)
        self.setItem(row, COL_INDEX["pnl"], pnl_item)

        # ── P&L %  (currency-neutral → raw pct)
        pnl_pct = m.unrealized_pnl_pct
        pnl_pct_item = cell(_pct(pnl_pct, signed=True) if has_data else "—", pnl_pct)
        if has_data:
            pnl_pct_item.setForeground(pnl_color)
        self.setItem(row, COL_INDEX["pnl_pct"], pnl_pct_item)

        # ── Day Change  (normalised)
        day_chg = m.day_change_value
        day_color = QColor(t.profit) if day_chg >= 0 else QColor(t.loss)
        day_chg_item = cell(_fmt(day_chg, ccy, signed=True) if has_data else "—", day_chg * rate)
        if has_data:
            day_chg_item.setForeground(day_color)
        self.setItem(row, COL_INDEX["day_chg"], day_chg_item)

        # ── Day Change %  (currency-neutral → raw pct)
        day_pct = m.day_change_pct
        day_pct_item = cell(_pct(day_pct, signed=True) if has_data else "—", day_pct)
        if has_data:
            day_pct_item.setForeground(day_color)
        self.setItem(row, COL_INDEX["day_chg_pct"], day_pct_item)

        # ── Currency label
        ccy_item = QTableWidgetItem(ccy)
        ccy_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter)
        ccy_item.setFlags(ccy_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        self.setItem(row, COL_INDEX["currency"], ccy_item)

        # Row background tint
        if has_data:
            bg = QColor(t.profit_bg) if pnl >= 0 else QColor(t.loss_bg)
            bg.setAlpha(60)
            for col in range(self.columnCount()):
                item = self.item(row, col)
                if item:
                    item.setBackground(bg)

        # Store position id for context menu
        ticker_item.setData(Qt.ItemDataRole.UserRole, p.id)

    # ------------------------------------------------------------------
    # Context menu
    # ------------------------------------------------------------------

    def _show_context_menu(self, pos: QPoint):
        row = self.rowAt(pos.y())
        if row < 0:
            return
        ticker_item = self.item(row, COL_INDEX["ticker"])
        if not ticker_item:
            return
        pos_id = ticker_item.data(Qt.ItemDataRole.UserRole)
        if pos_id is None:
            return

        menu = QMenu(self)
        edit_action = QAction("✏  Edit Position", self)
        delete_action = QAction("🗑  Delete Position", self)
        menu.addAction(edit_action)
        menu.addSeparator()
        menu.addAction(delete_action)

        edit_action.triggered.connect(lambda: self.edit_requested.emit(pos_id))
        delete_action.triggered.connect(lambda: self.delete_requested.emit(pos_id))

        menu.exec(QCursor.pos())

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def selected_position_id(self) -> Optional[int]:
        row = self.currentRow()
        if row < 0:
            return None
        item = self.item(row, COL_INDEX["ticker"])
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def clear_data(self):
        self.setRowCount(0)
        self._metrics = []
        self._id_to_row = {}
