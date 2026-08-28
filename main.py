"""
Application entry point.
"""
import sys
import logging
import os

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
    datefmt="%H:%M:%S",
)

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon

from app.gui.main_window import MainWindow
from app.gui.styles import get_stylesheet


def main():
    # Enable high-DPI scaling
    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")

    app = QApplication(sys.argv)
    app.setApplicationName("StockPortfolioTracker")
    app.setOrganizationName("StockPortfolioTracker")
    app.setApplicationDisplayName("Global Stock Portfolio Tracker")

    # Apply default theme stylesheet
    app.setStyleSheet(get_stylesheet())

    # Set app icon if present
    icon_path = os.path.join(os.path.dirname(__file__), "assets", "icon.ico")
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
