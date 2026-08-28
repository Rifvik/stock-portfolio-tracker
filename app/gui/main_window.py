"""
Main application window.
Orchestrates all GUI components, workers, and data flow.
"""
import csv
import logging
import os
from datetime import datetime
from typing import Dict, List, Optional

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QAction, QIcon, QKeySequence
from PySide6.QtWidgets import (
    QMainWindow, QToolBar, QStatusBar, QWidget, QVBoxLayout,
    QMessageBox, QFileDialog, QLabel, QProgressBar, QFrame,
)

from app.api import MarketAPI
from app.database import DatabaseManager
from app.models import Position, PositionMetrics, PortfolioSummary, Quote
from app.worker import QuoteWorker, ForexWorker
from app.gui.summary_bar import SummaryBar
from app.gui.portfolio_table import PortfolioTable
from app.gui.add_edit_dialog import AddEditDialog
from app.gui.import_dialog import ImportDialog
from app.gui.styles import get_theme, THEMES, set_current_theme, get_stylesheet

logger = logging.getLogger(__name__)

APP_NAME = "Global Stock Portfolio Tracker"


class MainWindow(QMainWindow):
    """Root application window."""

    def __init__(self):
        super().__init__()
        self._api = MarketAPI()
        self._db = DatabaseManager()
        self._positions: List[Position] = []
        self._quotes: Dict[str, Quote] = {}
        self._forex_rates: Dict[str, float] = {}
        self._quote_worker: Optional[QuoteWorker] = None
        self._forex_worker: Optional[ForexWorker] = None
        self._display_currency = "USD"

        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(1200, 700)
        self.resize(1400, 800)

        self._build_ui()
        self._load_positions()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self):
        # Central widget
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Summary bar
        self._summary_bar = SummaryBar()
        self._summary_bar.currency_changed.connect(self._on_currency_changed)
        self._summary_bar.theme_changed.connect(self._on_theme_changed)
        layout.addWidget(self._summary_bar)

        # Separator
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("color: #30363D;")
        layout.addWidget(sep)

        # Portfolio table
        self._table = PortfolioTable()
        self._table.edit_requested.connect(self._open_edit_dialog)
        self._table.delete_requested.connect(self._delete_position)
        layout.addWidget(self._table, stretch=1)

        # Menu bar
        self._build_menu()

        # Toolbar
        self._build_toolbar()

        # Status bar
        self._build_statusbar()

    def _build_menu(self):
        mb = self.menuBar()

        # File
        file_menu = mb.addMenu("&File")
        add_act = QAction("&Add Position…", self)
        add_act.setShortcut(QKeySequence("Ctrl+N"))
        add_act.triggered.connect(self._open_add_dialog)
        file_menu.addAction(add_act)

        import_act = QAction("&Import Portfolio… (CSV/Excel)", self)
        import_act.setShortcut(QKeySequence("Ctrl+I"))
        import_act.triggered.connect(self._import_portfolio)
        file_menu.addAction(import_act)

        file_menu.addSeparator()

        export_act = QAction("&Export to CSV…", self)
        export_act.setShortcut(QKeySequence("Ctrl+E"))
        export_act.triggered.connect(self._export_csv)
        file_menu.addAction(export_act)

        file_menu.addSeparator()

        quit_act = QAction("&Quit", self)
        quit_act.setShortcut(QKeySequence("Ctrl+Q"))
        quit_act.triggered.connect(self.close)
        file_menu.addAction(quit_act)

        # Data
        data_menu = mb.addMenu("&Data")
        refresh_act = QAction("&Refresh Quotes", self)
        refresh_act.setShortcut(QKeySequence("F5"))
        refresh_act.triggered.connect(self._start_refresh)
        data_menu.addAction(refresh_act)

        data_menu.addSeparator()
        clear_cache_act = QAction("Clear Offline Cache", self)
        clear_cache_act.triggered.connect(self._clear_cache)
        data_menu.addAction(clear_cache_act)

        # Help
        help_menu = mb.addMenu("&Help")
        about_act = QAction("&About", self)
        about_act.triggered.connect(self._show_about)
        help_menu.addAction(about_act)

    def _build_toolbar(self):
        tb = QToolBar("Main Toolbar")
        tb.setMovable(False)
        tb.setIconSize(QSize(16, 16))
        tb.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.addToolBar(tb)

        add_btn = tb.addAction("＋ Add Position")
        add_btn.triggered.connect(self._open_add_dialog)
        self.findChildren(type(add_btn))  # workaround

        # Use QToolButton for objectName styling
        from PySide6.QtWidgets import QToolButton
        for btn in tb.findChildren(QToolButton):
            if "Add" in (btn.text() or ""):
                btn.setObjectName("btn_add")
                break

        refresh_btn = tb.addAction("⟳  Refresh Quotes  [F5]")
        refresh_btn.triggered.connect(self._start_refresh)
        for btn in tb.findChildren(QToolButton):
            if "Refresh" in (btn.text() or ""):
                btn.setObjectName("btn_refresh")
                break

        tb.addSeparator()
        import_act = tb.addAction("⬆  Import (CSV/Excel)")
        import_act.triggered.connect(self._import_portfolio)
        tb.addSeparator()
        edit_act = tb.addAction("✏  Edit Selected")
        edit_act.triggered.connect(self._edit_selected)
        delete_act = tb.addAction("🗑  Delete Selected")
        delete_act.triggered.connect(self._delete_selected)
        tb.addSeparator()
        export_act = tb.addAction("⬇  Export CSV")
        export_act.triggered.connect(self._export_csv)
        export_act.triggered.connect(self._export_csv)

    def _build_statusbar(self):
        sb = QStatusBar()
        self.setStatusBar(sb)

        self._status_label = QLabel("Ready")
        self._last_refresh_label = QLabel("Never refreshed")
        self._offline_label = QLabel("")
        self._offline_label.setStyleSheet(f"color: {get_theme().warn}; font-weight: 600;")
        self._progress = QProgressBar()
        self._progress.setFixedWidth(120)
        self._progress.setVisible(False)
        self._progress.setRange(0, 100)

        sb.addWidget(self._status_label)
        sb.addPermanentWidget(self._offline_label)
        sb.addPermanentWidget(self._last_refresh_label)
        sb.addPermanentWidget(self._progress)

    # ------------------------------------------------------------------
    # Data loading
    # ------------------------------------------------------------------

    def _load_positions(self):
        self._positions = self._db.get_all_positions()
        self._rebuild_table()
        self._update_summary()
        self._status_label.setText(f"Loaded {len(self._positions)} positions")

    def _rebuild_table(self):
        metrics = [
            PositionMetrics(p, self._quotes.get(p.full_symbol))
            for p in self._positions
        ]
        self._table.populate(metrics, self._get_rate, self._display_currency)

    # ------------------------------------------------------------------
    # Summary calculation
    # ------------------------------------------------------------------

    def _compute_summary(self) -> PortfolioSummary:
        ccy = self._display_currency
        total_value = 0.0
        total_cost = 0.0
        daily_pnl = 0.0
        has_cached = False

        for p in self._positions:
            q = self._quotes.get(p.full_symbol)
            m = PositionMetrics(p, q)

            if q:
                if q.is_cached:
                    has_cached = True
                # Convert to display currency
                rate = self._get_rate(m.currency, ccy)
                total_value += m.total_value * rate
                total_cost += m.total_cost * self._get_rate(p.currency, ccy)
                daily_pnl += m.day_change_value * rate
            else:
                total_cost += m.total_cost * self._get_rate(p.currency, ccy)

        total_pnl = total_value - total_cost
        total_pnl_pct = (total_pnl / total_cost * 100) if total_cost > 0 else 0.0

        return PortfolioSummary(
            total_value_display=total_value,
            total_cost_display=total_cost,
            total_pnl_display=total_pnl,
            total_pnl_pct=total_pnl_pct,
            daily_pnl_display=daily_pnl,
            display_currency=ccy,
            position_count=len(self._positions),
            last_refresh=datetime.now() if self._quotes else None,
            has_cached_data=has_cached,
        )

    def _get_rate(self, from_ccy: str, to_ccy: str) -> float:
        if from_ccy == to_ccy:
            return 1.0
        key = f"{from_ccy}/{to_ccy}"
        if key in self._forex_rates:
            return self._forex_rates[key]
        # Attempt direct API (cached)
        return self._api.get_forex_rate(from_ccy, to_ccy)

    def _update_summary(self):
        summary = self._compute_summary()
        self._summary_bar.update_summary(summary)

        if summary.has_cached_data:
            self._offline_label.setText("⚠ Offline — showing cached data")
        else:
            self._offline_label.setText("")

    # ------------------------------------------------------------------
    # Quote refresh
    # ------------------------------------------------------------------

    def _start_refresh(self):
        if not self._positions:
            self._status_label.setText("No positions to refresh.")
            return
        if self._quote_worker and self._quote_worker.isRunning():
            self._status_label.setText("Refresh already in progress…")
            return

        self._progress.setVisible(True)
        self._progress.setValue(0)
        self._status_label.setText("Fetching quotes…")

        self._quote_worker = QuoteWorker(self._positions, self._api, self)
        self._quote_worker.quotes_ready.connect(self._on_quotes_ready)
        self._quote_worker.error.connect(self._on_refresh_error)
        self._quote_worker.progress.connect(self._on_refresh_progress)
        self._quote_worker.finished.connect(lambda: self._progress.setVisible(False))
        self._quote_worker.start()

        # Also refresh forex in parallel
        self._refresh_forex()

    def _refresh_forex(self):
        currencies = {p.currency for p in self._positions}
        pairs = [
            (from_c, to_c)
            for from_c in currencies
            for to_c in ["USD", "SGD", "INR"]
            if from_c != to_c
        ]
        if pairs:
            self._forex_worker = ForexWorker(pairs, self._api, self)
            self._forex_worker.rates_ready.connect(self._on_forex_ready)
            self._forex_worker.start()

    def _on_quotes_ready(self, quotes: dict):
        self._quotes = quotes
        now_str = datetime.now().strftime("%H:%M:%S")
        self._last_refresh_label.setText(f"Last refresh: {now_str}")
        self._rebuild_table()
        self._update_summary()
        self._status_label.setText(
            f"Refreshed {len(quotes)} quotes at {now_str}"
        )

    def _on_refresh_error(self, error_msg: str):
        self._status_label.setText(f"Refresh error: {error_msg}")
        self._progress.setVisible(False)

    def _on_refresh_progress(self, done: int, total: int):
        if total > 0:
            self._progress.setValue(int(done / total * 100))

    def _on_forex_ready(self, rates: dict):
        self._forex_rates.update(rates)
        self._update_summary()

    # ------------------------------------------------------------------
    # Position management
    # ------------------------------------------------------------------

    def _open_add_dialog(self):
        dlg = AddEditDialog(self._api, parent=self)
        if dlg.exec() == AddEditDialog.DialogCode.Accepted:
            position = dlg.get_position()
            self._db.add_position(position)
            self._positions.append(position)
            self._rebuild_table()
            self._update_summary()
            self._status_label.setText(f"Added {position.full_symbol}")

    def _import_portfolio(self):
        dlg = ImportDialog(parent=self)
        if dlg.exec() == ImportDialog.DialogCode.Accepted:
            new_positions = dlg.get_positions()
            if not new_positions:
                return
            saved = self._db.add_positions_batch(new_positions)
            self._positions.extend(saved)
            self._rebuild_table()
            self._update_summary()
            self._start_refresh()
            self._status_label.setText(f"Successfully imported {len(saved)} position(s).")

    def _open_edit_dialog(self, position_id: int):
        position = next((p for p in self._positions if p.id == position_id), None)
        if not position:
            return
        dlg = AddEditDialog(self._api, position=position, parent=self)
        if dlg.exec() == AddEditDialog.DialogCode.Accepted:
            updated = dlg.get_position()
            self._db.update_position(updated)
            # Replace in local list
            for i, p in enumerate(self._positions):
                if p.id == position_id:
                    self._positions[i] = updated
                    break
            self._rebuild_table()
            self._update_summary()
            self._status_label.setText(f"Updated {updated.full_symbol}")

    def _edit_selected(self):
        pos_id = self._table.selected_position_id()
        if pos_id:
            self._open_edit_dialog(pos_id)
        else:
            self._status_label.setText("Select a position to edit.")

    def _delete_position(self, position_id: int):
        position = next((p for p in self._positions if p.id == position_id), None)
        if not position:
            return
        reply = QMessageBox.question(
            self, "Delete Position",
            f"Delete {position.full_symbol} ({position.quantity} shares)?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._db.delete_position(position_id)
            self._positions = [p for p in self._positions if p.id != position_id]
            if position.full_symbol in self._quotes:
                del self._quotes[position.full_symbol]
            self._rebuild_table()
            self._update_summary()
            self._status_label.setText(f"Deleted {position.full_symbol}")

    def _delete_selected(self):
        pos_id = self._table.selected_position_id()
        if pos_id:
            self._delete_position(pos_id)
        else:
            self._status_label.setText("Select a position to delete.")

    # ------------------------------------------------------------------
    # Currency toggle
    # ------------------------------------------------------------------

    def _on_theme_changed(self, theme_name: str):
        from app.gui.styles import set_current_theme, get_stylesheet
        set_current_theme(theme_name)
        self.setStyleSheet(get_stylesheet())
        self._summary_bar.apply_theme()
        self._rebuild_table()
        self._update_summary()

    def _on_currency_changed(self, currency: str):
        self._display_currency = currency
        self._rebuild_table()
        self._update_summary()

    # ------------------------------------------------------------------
    # Export CSV
    # ------------------------------------------------------------------

    def _export_csv(self):
        if not self._positions:
            self._status_label.setText("No data to export.")
            return

        path, _ = QFileDialog.getSaveFileName(
            self, "Export Portfolio", "portfolio.csv", "CSV Files (*.csv)"
        )
        if not path:
            return

        try:
            with open(path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                headers = [
                    "Symbol", "Name", "Exchange", "Quantity", "Avg Buy Price",
                    "Current Price", "Total Value", "Total Cost",
                    "P&L", "P&L%", "Day Change", "Day Change%", "Currency",
                ]
                writer.writerow(headers)
                for p in self._positions:
                    q = self._quotes.get(p.full_symbol)
                    m = PositionMetrics(p, q)
                    writer.writerow([
                        p.full_symbol,
                        q.name if q else "",
                        p.exchange_suffix or "US",
                        p.quantity,
                        p.avg_buy_price,
                        m.current_price,
                        m.total_value,
                        m.total_cost,
                        m.unrealized_pnl,
                        f"{m.unrealized_pnl_pct:.2f}%",
                        m.day_change_value,
                        f"{m.day_change_pct:.2f}%",
                        m.currency,
                    ])
            self._status_label.setText(f"Exported to {path}")
        except OSError as exc:
            QMessageBox.critical(self, "Export Failed", str(exc))

    # ------------------------------------------------------------------
    # Cache management
    # ------------------------------------------------------------------

    def _clear_cache(self):
        from app.database import get_app_data_dir
        cache_path = os.path.join(get_app_data_dir(), "quotes_cache.json")
        if os.path.exists(cache_path):
            os.remove(cache_path)
            self._api._cache.clear()
        self._status_label.setText("Offline cache cleared.")

    # ------------------------------------------------------------------
    # About
    # ------------------------------------------------------------------

    def _show_about(self):
        QMessageBox.information(
            self, f"About {APP_NAME}",
            f"<b>{APP_NAME}</b><br><br>"
            "Track your global stock portfolio across US, India, and Singapore markets.<br><br>"
            "Powered by Yahoo Finance (yfinance) · Built with Python + PySide6<br><br>"
            "<small>Data is delayed as per Yahoo Finance policy.</small>",
        )

    # ------------------------------------------------------------------
    # Close
    # ------------------------------------------------------------------

    def closeEvent(self, event):
        if self._quote_worker and self._quote_worker.isRunning():
            self._quote_worker.terminate()
            self._quote_worker.wait()
        if self._forex_worker and self._forex_worker.isRunning():
            self._forex_worker.terminate()
            self._forex_worker.wait()
        self._db.close()
        event.accept()
