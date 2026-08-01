"""
Add / Edit position dialog.
Includes live ticker validation via a background worker.
"""
from datetime import date
from typing import Optional

from PySide6.QtCore import Qt, QDate
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFormLayout, QGroupBox, QHBoxLayout,
    QLabel, QLineEdit, QComboBox, QDoubleSpinBox, QDateEdit,
    QTextEdit, QPushButton, QVBoxLayout, QWidget, QFrame,
)

from app.models import Position
from app.api import MarketAPI
from app.worker import ValidateTickerWorker
from app.gui.styles import (
    COLOR_ACCENT, COLOR_PROFIT, COLOR_LOSS, COLOR_WARN,
    COLOR_TEXT_SECONDARY, COLOR_BG_MID, COLOR_BG_DARK,
    COLOR_BORDER, COLOR_TEXT_PRIMARY,
)

EXCHANGE_SUFFIXES = [
    ("US (NYSE / NASDAQ)", ""),
    ("India NSE (.NS)", ".NS"),
    ("India BSE (.BO)", ".BO"),
    ("Singapore SGX (.SI)", ".SI"),
    ("UK LSE (.L)", ".L"),
    ("Hong Kong (.HK)", ".HK"),
    ("Custom…", "__custom__"),
]

CURRENCY_FOR_SUFFIX = {
    "": "USD",
    ".NS": "INR",
    ".BO": "INR",
    ".SI": "SGD",
    ".L": "GBP",
    ".HK": "HKD",
}


class AddEditDialog(QDialog):
    """
    Modal dialog for adding or editing a portfolio position.
    Performs live ticker validation before allowing save.
    """

    def __init__(self, api: MarketAPI, position: Optional[Position] = None, parent=None):
        super().__init__(parent)
        self._api = api
        self._position = position  # None → Add mode
        self._validate_worker: Optional[ValidateTickerWorker] = None
        self._is_valid_ticker = False
        self._detected_name = ""

        self.setWindowTitle("Edit Position" if position else "Add Position")
        self.setMinimumWidth(480)
        self.setModal(True)
        self._build_ui()

        if position:
            self._populate_fields(position)

    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setSpacing(16)
        root.setContentsMargins(24, 24, 24, 20)

        # ── Title
        title = QLabel("Edit Position" if self._position else "Add New Position")
        title.setStyleSheet(f"""
            font-size: 18px;
            font-weight: 700;
            color: {COLOR_TEXT_PRIMARY};
        """)
        root.addWidget(title)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color: {COLOR_BORDER};")
        root.addWidget(sep)

        # ── Ticker group
        ticker_group = QGroupBox("Ticker & Exchange")
        tg_layout = QVBoxLayout(ticker_group)
        tg_layout.setSpacing(10)

        # Exchange row
        exch_row = QHBoxLayout()
        self._exchange_combo = QComboBox()
        for label, _ in EXCHANGE_SUFFIXES:
            self._exchange_combo.addItem(label)
        self._exchange_combo.currentIndexChanged.connect(self._on_exchange_changed)
        exch_row.addWidget(QLabel("Exchange:"))
        exch_row.addWidget(self._exchange_combo, stretch=1)
        tg_layout.addLayout(exch_row)

        # Custom suffix (hidden by default)
        self._custom_suffix_edit = QLineEdit()
        self._custom_suffix_edit.setPlaceholderText("Enter custom suffix, e.g. .AX")
        self._custom_suffix_edit.setVisible(False)
        tg_layout.addWidget(self._custom_suffix_edit)

        # Ticker row
        ticker_row = QHBoxLayout()
        self._ticker_edit = QLineEdit()
        self._ticker_edit.setPlaceholderText("e.g. AAPL, RELIANCE, D05")
        self._ticker_edit.textChanged.connect(self._on_ticker_changed)

        self._validate_btn = QPushButton("Validate")
        self._validate_btn.setObjectName("btn_primary")
        self._validate_btn.setFixedWidth(90)
        self._validate_btn.clicked.connect(self._start_validation)

        ticker_row.addWidget(self._ticker_edit, stretch=1)
        ticker_row.addWidget(self._validate_btn)
        tg_layout.addLayout(ticker_row)

        # Validation feedback label
        self._validation_label = QLabel("")
        self._validation_label.setStyleSheet(f"font-size: 12px;")
        tg_layout.addWidget(self._validation_label)

        root.addWidget(ticker_group)

        # ── Position details group
        pos_group = QGroupBox("Position Details")
        form = QFormLayout(pos_group)
        form.setSpacing(12)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        self._quantity_spin = QDoubleSpinBox()
        self._quantity_spin.setRange(0.000001, 9_999_999)
        self._quantity_spin.setDecimals(6)
        self._quantity_spin.setSingleStep(1)
        self._quantity_spin.setValue(1)
        form.addRow("Quantity:", self._quantity_spin)

        self._buy_price_spin = QDoubleSpinBox()
        self._buy_price_spin.setRange(0.0001, 9_999_999)
        self._buy_price_spin.setDecimals(4)
        self._buy_price_spin.setSingleStep(0.01)
        self._buy_price_spin.setValue(0)
        self._buy_price_spin.setPrefix("  ")
        form.addRow("Avg Buy Price:", self._buy_price_spin)

        self._currency_combo = QComboBox()
        self._currency_combo.addItems(["USD", "INR", "SGD", "GBP", "EUR", "HKD", "JPY"])
        form.addRow("Currency:", self._currency_combo)

        self._date_edit = QDateEdit()
        self._date_edit.setCalendarPopup(True)
        self._date_edit.setDate(QDate.currentDate())
        self._date_edit.setDisplayFormat("yyyy-MM-dd")
        form.addRow("Purchase Date:", self._date_edit)

        self._notes_edit = QTextEdit()
        self._notes_edit.setMaximumHeight(70)
        self._notes_edit.setPlaceholderText("Optional notes…")
        form.addRow("Notes:", self._notes_edit)

        root.addWidget(pos_group)

        # ── Buttons
        button_box = QDialogButtonBox()
        self._save_btn = QPushButton("Save Position")
        self._save_btn.setObjectName("btn_primary")
        self._save_btn.setEnabled(False)
        cancel_btn = QPushButton("Cancel")
        button_box.addButton(self._save_btn, QDialogButtonBox.ButtonRole.AcceptRole)
        button_box.addButton(cancel_btn, QDialogButtonBox.ButtonRole.RejectRole)
        self._save_btn.clicked.connect(self.accept)
        cancel_btn.clicked.connect(self.reject)
        root.addWidget(button_box)

        # If editing existing, pre-validate
        if self._position:
            self._is_valid_ticker = True
            self._save_btn.setEnabled(True)
            self._set_validation_ok(f"Editing: {self._position.full_symbol}")

    # ------------------------------------------------------------------
    # Populate (edit mode)
    # ------------------------------------------------------------------

    def _populate_fields(self, p: Position):
        self._ticker_edit.setText(p.ticker)

        # Match exchange suffix to combo
        suffix_labels = [s for _, s in EXCHANGE_SUFFIXES]
        if p.exchange_suffix in suffix_labels:
            idx = suffix_labels.index(p.exchange_suffix)
            self._exchange_combo.setCurrentIndex(idx)
        else:
            # Custom
            self._exchange_combo.setCurrentIndex(len(EXCHANGE_SUFFIXES) - 1)
            self._custom_suffix_edit.setText(p.exchange_suffix)
            self._custom_suffix_edit.setVisible(True)

        self._quantity_spin.setValue(p.quantity)
        self._buy_price_spin.setValue(p.avg_buy_price)

        idx = self._currency_combo.findText(p.currency)
        if idx >= 0:
            self._currency_combo.setCurrentIndex(idx)

        if p.purchase_date:
            self._date_edit.setDate(
                QDate(p.purchase_date.year, p.purchase_date.month, p.purchase_date.day)
            )

        self._notes_edit.setPlainText(p.notes)

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------

    def _get_suffix(self) -> str:
        idx = self._exchange_combo.currentIndex()
        suffix = EXCHANGE_SUFFIXES[idx][1]
        if suffix == "__custom__":
            return self._custom_suffix_edit.text().strip()
        return suffix

    def _get_full_symbol(self) -> str:
        base = self._ticker_edit.text().strip().upper()
        return base + self._get_suffix()

    def _on_exchange_changed(self, idx: int):
        _, suffix = EXCHANGE_SUFFIXES[idx]
        is_custom = suffix == "__custom__"
        self._custom_suffix_edit.setVisible(is_custom)

        # Auto-set currency
        if not is_custom:
            ccy = CURRENCY_FOR_SUFFIX.get(suffix, "USD")
            ccy_idx = self._currency_combo.findText(ccy)
            if ccy_idx >= 0:
                self._currency_combo.setCurrentIndex(ccy_idx)

        # Reset validation when exchange changes
        self._is_valid_ticker = False
        self._save_btn.setEnabled(False if not self._position else True)
        self._validation_label.setText("")

    def _on_ticker_changed(self):
        self._is_valid_ticker = False
        self._save_btn.setEnabled(False if not self._position else True)
        self._validation_label.setText("")

    def _start_validation(self):
        symbol = self._get_full_symbol()
        if not symbol:
            self._set_validation_error("Please enter a ticker symbol.")
            return

        self._validate_btn.setEnabled(False)
        self._validate_btn.setText("…")
        self._set_validation_pending(f"Validating {symbol}…")

        if self._validate_worker and self._validate_worker.isRunning():
            self._validate_worker.terminate()
            self._validate_worker.wait()

        self._validate_worker = ValidateTickerWorker(symbol, self._api, self)
        self._validate_worker.result.connect(self._on_validation_result)
        self._validate_worker.finished.connect(lambda: (
            self._validate_btn.setEnabled(True),
            self._validate_btn.setText("Validate"),
        ))
        self._validate_worker.start()

    def _on_validation_result(self, is_valid: bool, name: str):
        self._is_valid_ticker = is_valid
        if is_valid:
            self._detected_name = name
            self._set_validation_ok(f"✔ Valid — {name or self._get_full_symbol()}")
            self._save_btn.setEnabled(True)
        else:
            self._set_validation_error(
                f"✘ Could not find '{self._get_full_symbol()}'. Check ticker and exchange."
            )
            self._save_btn.setEnabled(False)

    def _set_validation_ok(self, msg: str):
        self._validation_label.setText(msg)
        self._validation_label.setStyleSheet(f"color: {COLOR_PROFIT}; font-size: 12px;")

    def _set_validation_error(self, msg: str):
        self._validation_label.setText(msg)
        self._validation_label.setStyleSheet(f"color: {COLOR_LOSS}; font-size: 12px;")

    def _set_validation_pending(self, msg: str):
        self._validation_label.setText(msg)
        self._validation_label.setStyleSheet(f"color: {COLOR_WARN}; font-size: 12px;")

    # ------------------------------------------------------------------
    # Result extraction
    # ------------------------------------------------------------------

    def get_position(self) -> Position:
        """Build and return the Position from current dialog fields."""
        qdate = self._date_edit.date()
        purchase_date = date(qdate.year(), qdate.month(), qdate.day())

        return Position(
            id=self._position.id if self._position else None,
            ticker=self._ticker_edit.text().strip().upper(),
            exchange_suffix=self._get_suffix(),
            quantity=self._quantity_spin.value(),
            avg_buy_price=self._buy_price_spin.value(),
            currency=self._currency_combo.currentText(),
            purchase_date=purchase_date,
            notes=self._notes_edit.toPlainText().strip(),
        )
