"""
API layer — Yahoo Finance wrapper for quotes, forex, and ticker validation.

Provides:
  - get_quote(symbol)           -> Quote
  - get_quotes_batch(symbols)   -> dict[symbol, Quote]
  - get_forex_rate(from_, to_)  -> float
  - validate_ticker(symbol)     -> (bool, name_str)

Offline cache stored at %APPDATA%\\StockPortfolioTracker\\quotes_cache.json
"""
import json
import logging
import os
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import yfinance as yf

from app.models import Quote
from app.database import get_app_data_dir

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Cache path
# ---------------------------------------------------------------------------

def _cache_path() -> str:
    return os.path.join(get_app_data_dir(), "quotes_cache.json")


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _load_cache() -> Dict[str, dict]:
    path = _cache_path()
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            pass
    return {}


def _save_cache(cache: Dict[str, dict]) -> None:
    try:
        with open(_cache_path(), "w", encoding="utf-8") as f:
            json.dump(cache, f, indent=2, default=str)
    except OSError as exc:
        logger.warning("Could not write quote cache: %s", exc)


def _quote_from_cache(symbol: str, cache: Dict[str, dict]) -> Optional[Quote]:
    data = cache.get(symbol)
    if not data:
        return None
    try:
        return Quote(
            symbol=data["symbol"],
            name=data.get("name", symbol),
            current_price=float(data["current_price"]),
            previous_close=float(data.get("previous_close", data["current_price"])),
            day_change=float(data.get("day_change", 0.0)),
            day_change_pct=float(data.get("day_change_pct", 0.0)),
            currency=data.get("currency", "USD"),
            last_updated=datetime.fromisoformat(data.get("last_updated", datetime.now().isoformat())),
            is_cached=True,
        )
    except (KeyError, ValueError, TypeError):
        return None


def _quote_to_dict(q: Quote) -> dict:
    return {
        "symbol": q.symbol,
        "name": q.name,
        "current_price": q.current_price,
        "previous_close": q.previous_close,
        "day_change": q.day_change,
        "day_change_pct": q.day_change_pct,
        "currency": q.currency,
        "last_updated": q.last_updated.isoformat(),
    }


# ---------------------------------------------------------------------------
# Currency mapping
# ---------------------------------------------------------------------------

# Map Yahoo Finance currency codes → display currency
_CURRENCY_NORMALISE = {
    "USD": "USD",
    "INR": "INR",
    "SGD": "SGD",
    "GBP": "GBP",
    "EUR": "EUR",
    "HKD": "HKD",
    "JPY": "JPY",
    # Yahoo occasionally returns lowercase
    "usd": "USD",
    "inr": "INR",
    "sgd": "SGD",
}

# Known forex pairs available on Yahoo Finance
_FOREX_PAIRS = {
    ("USD", "SGD"): "SGDUSD=X",   # inverted: SGD per USD
    ("SGD", "USD"): "SGDUSD=X",
    ("USD", "INR"): "INR=X",
    ("INR", "USD"): "INR=X",
    ("SGD", "INR"): "SGDINR=X",
    ("INR", "SGD"): "SGDINR=X",
    ("USD", "USD"): None,
    ("SGD", "SGD"): None,
    ("INR", "INR"): None,
}


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

class MarketAPI:
    """Wrapper around yfinance for batch quote fetching and forex rates."""

    def __init__(self):
        self._cache: Dict[str, dict] = _load_cache()
        self._forex_cache: Dict[str, float] = {}

    # ------------------------------------------------------------------
    # Ticker validation
    # ------------------------------------------------------------------

    def validate_ticker(self, symbol: str) -> Tuple[bool, str]:
        """
        Check if a ticker is valid by requesting its info from Yahoo Finance.
        Returns (is_valid, company_name).
        """
        try:
            ticker = yf.Ticker(symbol)
            info = ticker.info
            name = (
                info.get("longName")
                or info.get("shortName")
                or info.get("symbol")
                or ""
            )
            price = (
                info.get("currentPrice")
                or info.get("regularMarketPrice")
                or info.get("previousClose")
            )
            if price and price > 0:
                return True, name
            # Fallback: try fast_info
            fi = ticker.fast_info
            if fi and fi.last_price and fi.last_price > 0:
                return True, name or symbol
            return False, ""
        except Exception as exc:
            logger.debug("Ticker validation failed for %s: %s", symbol, exc)
            return False, ""

    # ------------------------------------------------------------------
    # Quote fetching
    # ------------------------------------------------------------------

    def get_quote(self, symbol: str) -> Optional[Quote]:
        """Fetch a single quote. Falls back to cache on error."""
        result = self.get_quotes_batch([symbol])
        return result.get(symbol)

    def get_quotes_batch(self, symbols: List[str]) -> Dict[str, Quote]:
        """
        Fetch quotes for multiple symbols in one call.
        Returns a dict {symbol: Quote}.
        Falls back to cache for any symbol that errors.
        """
        if not symbols:
            return {}

        results: Dict[str, Quote] = {}
        failed: List[str] = []

        try:
            # yfinance batch download (1d period, minimal data)
            tickers = yf.Tickers(" ".join(symbols))
            for symbol in symbols:
                try:
                    t = tickers.tickers.get(symbol)
                    if t is None:
                        failed.append(symbol)
                        continue

                    fi = t.fast_info
                    info = {}
                    try:
                        info = t.info
                    except Exception:
                        pass

                    current_price = (
                        fi.last_price
                        if fi and fi.last_price
                        else info.get("currentPrice") or info.get("regularMarketPrice")
                    )
                    previous_close = (
                        fi.previous_close
                        if fi and fi.previous_close
                        else info.get("previousClose") or current_price
                    )
                    currency_raw = (
                        fi.currency
                        if fi and fi.currency
                        else info.get("currency", "USD")
                    )
                    currency = _CURRENCY_NORMALISE.get(currency_raw, currency_raw.upper() if currency_raw else "USD")

                    # Guard: treat NaN, None, and <= 0 as missing data
                    import math
                    if not current_price or current_price <= 0 or (isinstance(current_price, float) and math.isnan(current_price)):
                        failed.append(symbol)
                        continue

                    day_change = (current_price or 0) - (previous_close or current_price)
                    day_change_pct = (
                        (day_change / previous_close) * 100 if previous_close else 0.0
                    )
                    name = (
                        info.get("longName")
                        or info.get("shortName")
                        or symbol
                    )

                    quote = Quote(
                        symbol=symbol,
                        name=name,
                        current_price=float(current_price),
                        previous_close=float(previous_close or current_price),
                        day_change=float(day_change),
                        day_change_pct=float(day_change_pct),
                        currency=currency,
                        last_updated=datetime.now(),
                        is_cached=False,
                    )
                    results[symbol] = quote
                    self._cache[symbol] = _quote_to_dict(quote)

                except Exception as exc:
                    logger.warning("Failed to fetch %s: %s", symbol, exc)
                    failed.append(symbol)

        except Exception as exc:
            logger.error("Batch fetch failed: %s", exc)
            failed = symbols

        # Fill failures from cache
        for symbol in failed:
            cached = _quote_from_cache(symbol, self._cache)
            if cached:
                results[symbol] = cached
                logger.info("Using cached quote for %s", symbol)
            else:
                logger.warning("No data available for %s", symbol)

        # Persist updated cache
        _save_cache(self._cache)
        return results

    # ------------------------------------------------------------------
    # Forex rates
    # ------------------------------------------------------------------

    def get_forex_rate(self, from_ccy: str, to_ccy: str) -> float:
        """
        Return the exchange rate from_ccy → to_ccy.
        e.g. get_forex_rate("USD", "INR") returns ~83.x
        """
        if from_ccy == to_ccy:
            return 1.0

        cache_key = f"{from_ccy}/{to_ccy}"
        if cache_key in self._forex_cache:
            return self._forex_cache[cache_key]

        # Build Yahoo Finance forex symbol
        pair = (from_ccy.upper(), to_ccy.upper())
        reversed_pair = (to_ccy.upper(), from_ccy.upper())

        try:
            # Try direct pair first: USDSGD=X means 1 USD = ? SGD
            fx_symbol = f"{from_ccy}{to_ccy}=X"
            t = yf.Ticker(fx_symbol)
            fi = t.fast_info
            rate = fi.last_price if fi and fi.last_price else None
            if rate and rate > 0:
                self._forex_cache[cache_key] = float(rate)
                return float(rate)

            # Try reversed pair
            fx_symbol_rev = f"{to_ccy}{from_ccy}=X"
            t2 = yf.Ticker(fx_symbol_rev)
            fi2 = t2.fast_info
            rate2 = fi2.last_price if fi2 and fi2.last_price else None
            if rate2 and rate2 > 0:
                result = 1.0 / float(rate2)
                self._forex_cache[cache_key] = result
                return result

        except Exception as exc:
            logger.warning("Forex fetch failed %s→%s: %s", from_ccy, to_ccy, exc)

        # Fallback: use cached forex rates if present
        fallback = self._cache.get(f"FX:{cache_key}")
        if fallback:
            return float(fallback)

        logger.error("Could not obtain forex rate %s/%s", from_ccy, to_ccy)
        return 1.0  # fail-safe: no conversion

    def convert(self, amount: float, from_ccy: str, to_ccy: str) -> float:
        """Convert an amount from one currency to another."""
        if from_ccy == to_ccy or amount == 0:
            return amount
        rate = self.get_forex_rate(from_ccy, to_ccy)
        return amount * rate
