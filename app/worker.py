"""
QThread workers for async data fetching.
Keeps the GUI responsive during network calls.
"""
import logging
from typing import List, Tuple

from PySide6.QtCore import QThread, Signal

from app.api import MarketAPI
from app.models import Position

logger = logging.getLogger(__name__)


class QuoteWorker(QThread):
    """
    Background thread that fetches live quotes for a list of positions.

    Signals:
        quotes_ready(dict)  — emitted on success; dict maps symbol -> Quote
        error(str)          — emitted when a fatal error occurs
        progress(int, int)  — (fetched_count, total_count) progress updates
    """

    quotes_ready = Signal(dict)   # dict[str, Quote]
    error = Signal(str)
    progress = Signal(int, int)

    def __init__(self, positions: List[Position], api: MarketAPI, parent=None):
        super().__init__(parent)
        self._positions = positions
        self._api = api

    def run(self):
        try:
            symbols = [p.full_symbol for p in self._positions]
            if not symbols:
                self.quotes_ready.emit({})
                return

            self.progress.emit(0, len(symbols))
            # Single batch call — all symbols in one HTTP request
            quotes = self._api.get_quotes_batch(symbols)
            self.progress.emit(len(quotes), len(symbols))
            self.quotes_ready.emit(quotes)

        except Exception as exc:
            logger.exception("QuoteWorker failed")
            self.error.emit(str(exc))


class ValidateTickerWorker(QThread):
    """
    Background thread that validates a single ticker symbol.

    Signals:
        result(bool, str)   — (is_valid, company_name)
    """

    result = Signal(bool, str)

    def __init__(self, symbol: str, api: MarketAPI, parent=None):
        super().__init__(parent)
        self._symbol = symbol
        self._api = api

    def run(self):
        try:
            is_valid, name = self._api.validate_ticker(self._symbol)
            self.result.emit(is_valid, name)
        except Exception as exc:
            logger.exception("ValidateTickerWorker failed for %s", self._symbol)
            self.result.emit(False, "")


class ForexWorker(QThread):
    """
    Background thread that fetches all required forex rates.
    Uses a single batched yf.download() call for all pairs.

    Signals:
        rates_ready(dict)   — dict mapping "FROM/TO" -> float rate
    """

    rates_ready = Signal(dict)
    error = Signal(str)

    def __init__(self, currency_pairs: List[Tuple[str, str]], api: MarketAPI, parent=None):
        super().__init__(parent)
        self._pairs = currency_pairs
        self._api = api

    def run(self):
        try:
            # Single batch call instead of sequential per-pair fetches
            rates = self._api.get_forex_rates_batch(self._pairs)
            self.rates_ready.emit(rates)
        except Exception as exc:
            logger.exception("ForexWorker failed")
            self.error.emit(str(exc))
