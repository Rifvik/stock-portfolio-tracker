"""
Import Portfolio Dialog — supports CSV and Excel (.xlsx/.xls) files.
Displays preview table and import status before inserting into DB.
"""
from typing import List, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFileDialog, QTableWidget, QTableWidgetItem, QHeaderView,
    QMessageBox, QFrame, QGroupBox, QDialogButtonBox,
)

from app.models import Position
from app.importer import parse_portfolio_file
from app.gui.styles import (
    COLOR_TEXT_PRIMARY, COLOR_TEXT_SECONDARY, COLOR_BORDER,
    COLOR_PROFIT, COLOR_LOSS, COLOR_ACCENT, COLOR_BG_MID,
)

COLUMNS = ["Symbol", "Exchange Suffix", "Quantity", "Avg Buy Price", "Currency", "Purchase Date", "Notes"]


class ImportDialog(QDialog):
    """Dialog to select a CSV or Excel file, preview parsed positions, and confirm import."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Import Portfolio (CSV / Excel)")
        self.setMinimumSize(720, 500)
        self.setModal(True)
        self._parsed_positions: List[Position] = []
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setSpacing(16)
        root.setContentsMargins(24, 24, 24, 20)

        # Title
        title = QLabel("Import Portfolio from CSV / Excel")
        title.setStyleSheet(f"font-size: 18px; font-weight: 700; color: {COLOR_TEXT_PRIMARY};")
        root.addWidget(title)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color: {COLOR_BORDER};")
        root.addWidget(sep)

        # File selection box
        file_box = QGroupBox("Select File")
        fb_layout = QHBoxLayout(file_box)
        fb_layout.setSpacing(12)

        self._path_label = QLabel("No file selected (.csv, .xlsx, .xls)")
        self._path_label.setStyleSheet(f"color: {COLOR_TEXT_SECONDARY}; font-style: italic;")
        fb_layout.addWidget(self._path_label, stretch=1)

        self._browse_btn = QPushButton("Browse File…")
        self._browse_btn.setObjectName("btn_primary")
        self._browse_btn.clicked.connect(self._browse_file)
        fb_layout.addWidget(self._browse_btn)

        root.addWidget(file_box)

        # Preview table
        preview_box = QGroupBox("Parsed Positions Preview")
        pb_layout = QVBoxLayout(preview_box)

        self._table = QTableWidget(0, len(COLUMNS))
        self._table.setHorizontalHeaderLabels(COLUMNS)
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._table.setAlternatingRowColors(True)
        pb_layout.addWidget(self._table)

        self._status_label = QLabel("Select a CSV or Excel file to preview entries.")
        self._status_label.setStyleSheet(f"color: {COLOR_TEXT_SECONDARY}; font-size: 12px;")
        pb_layout.addWidget(self._status_label)

        root.addWidget(preview_box, stretch=1)

        # Dialog Buttons
        button_box = QDialogButtonBox()
        self._import_btn = QPushButton("Import Positions")
        self._import_btn.setObjectName("btn_primary")
        self._import_btn.setEnabled(False)
        cancel_btn = QPushButton("Cancel")

        button_box.addButton(self._import_btn, QDialogButtonBox.ButtonRole.AcceptRole)
        button_box.addButton(cancel_btn, QDialogButtonBox.ButtonRole.RejectRole)

        self._import_btn.clicked.connect(self.accept)
        cancel_btn.clicked.connect(self.reject)
        root.addWidget(button_box)

    def _browse_file(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Portfolio File",
            "",
            "Portfolio Files (*.csv *.xlsx *.xls);;CSV Files (*.csv);;Excel Files (*.xlsx *.xls)"
        )
        if not file_path:
            return

        self._path_label.setText(file_path)
        self._path_label.setStyleSheet(f"color: {COLOR_TEXT_PRIMARY}; font-style: normal;")

        positions, errors = parse_portfolio_file(file_path)
        self._parsed_positions = positions
        self._populate_table(positions)

        if positions:
            self._import_btn.setEnabled(True)
            msg = f"✔ Ready to import {len(positions)} valid position(s)."
            if errors:
                msg += f" ({len(errors)} row(s) skipped due to errors)."
            self._status_label.setText(msg)
            self._status_label.setStyleSheet(f"color: {COLOR_PROFIT}; font-weight: 600;")
        else:
            self._import_btn.setEnabled(False)
            err_msg = errors[0] if errors else "No valid position records found."
            self._status_label.setText(f"✘ {err_msg}")
            self._status_label.setStyleSheet(f"color: {COLOR_LOSS}; font-weight: 600;")

    def _populate_table(self, positions: List[Position]):
        self._table.setRowCount(0)
        self._table.setRowCount(len(positions))

        for row, p in enumerate(positions):
            self._table.setItem(row, 0, QTableWidgetItem(p.full_symbol))
            self._table.setItem(row, 1, QTableWidgetItem(p.exchange_suffix or "US"))
            self._table.setItem(row, 2, QTableWidgetItem(f"{p.quantity:,.4g}"))
            self._table.setItem(row, 3, QTableWidgetItem(f"{p.avg_buy_price:,.2f}"))
            self._table.setItem(row, 4, QTableWidgetItem(p.currency))
            self._table.setItem(row, 5, QTableWidgetItem(p.purchase_date.isoformat() if p.purchase_date else "—"))
            self._table.setItem(row, 6, QTableWidgetItem(p.notes or "—"))

    def get_positions(self) -> List[Position]:
        return self._parsed_positions
