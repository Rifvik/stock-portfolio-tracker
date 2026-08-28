"""
Market data layer — yfinance integration.

Speed optimisations vs. original:
  - get_quotes_batch() uses yf.download() (ONE http call for all symbols)
    instead of t.info per-ticker (N http calls).
  - fast_info is used for name/currency fallback, not the heavy .info dict.
  - ForexWorker currency pairs are fetched with a single yf.download() call.
  - validate_ticker() uses fast_info only (avoids .info round-trip).
"""
import json
import logging
import math
import os
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import yfinance as yf

from app.models import Quote

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Cache helpers
# ---------------------------------------------------------------------------

def _get_cache_path() -> str:
    from app.database import get_app_data_dir
    return os.path.join(get_app_data_dir(), "quotes_cache.json")


def _load_cache() -> Dict[str, dict]:
    try:
        path = _get_cache_path()
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception as exc:
        logger.warning("Failed to load cache: %s", exc)
    return {}


def _save_cache(cache: Dict[str, dict]):
    try:
        path = _get_cache_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(cache, f, default=str)
    except Exception as exc:
        logger.warning("Failed to save cache: %s", exc)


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
            last_updated=datetime.fromisoformat(data["last_updated"]) if "last_updated" in data else datetime.now(),
            is_cached=True,
        )
    except Exception as exc:
        logger.warning("Corrupt cache entry for %s: %s", symbol, exc)
        return None


# ---------------------------------------------------------------------------
# Currency normalisation
# ---------------------------------------------------------------------------

_CURRENCY_NORMALISE: Dict[str, str] = {
    "INR": "INR", "SGD": "SGD", "USD": "USD",
    "GBP": "GBP", "HKD": "HKD", "EUR": "EUR",
    "GBp": "GBP",   # pence → GBP (price is in pence, we keep as-is and note currency)
}


def _safe_float(v) -> Optional[float]:
    """Return float if v is a valid, finite, positive number, else None."""
    try:
        f = float(v)
        if math.isnan(f) or math.isinf(f) or f <= 0:
            return None
        return f
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

class MarketAPI:
    """Wrapper around yfinance for batch quote fetching and forex rates."""

    def __init__(self):
        self._cache: Dict[str, dict] = _load_cache()
        self._forex_cache: Dict[str, float] = {}

    # ------------------------------------------------------------------
    # Ticker validation (fast — uses fast_info only, no .info round-trip)
    # ------------------------------------------------------------------

    def validate_ticker(self, symbol: str) -> Tuple[bool, str]:
        """
        Check if a ticker is valid.  Uses fast_info first (milliseconds),
        falls back to .info only if fast_info has no price (rare).
        """
        try:
            ticker = yf.Ticker(symbol)
            fi = ticker.fast_info
            price = _safe_float(getattr(fi, "last_price", None))
            if price:
                # Try to get name cheaply
                name = getattr(fi, "display_name", None) or symbol
                return True, name

            # Lightweight fallback — only fetch .info when fast_info has no price
            info = ticker.info
            name = info.get("longName") or info.get("shortName") or symbol
            price = _safe_float(
                info.get("currentPrice") or info.get("regularMarketPrice") or info.get("previousClose")
            )
            return (bool(price), name)
        except Exception as exc:
            logger.debug("Ticker validation failed for %s: %s", symbol, exc)
            return False, ""

    # ------------------------------------------------------------------
    # Quote fetching  ← KEY OPTIMISATION: single yf.download() call
    # ------------------------------------------------------------------

    def get_quote(self, symbol: str) -> Optional[Quote]:
        """Fetch a single quote. Falls back to cache on error."""
        result = self.get_quotes_batch([symbol])
        return result.get(symbol)

    def get_quotes_batch(self, symbols: List[str]) -> Dict[str, Quote]:
        """
        Fetch quotes for all symbols in ONE network call using yf.download().

        yf.download() returns OHLCV data for 2 days so we can derive:
          - current_price  = last Close
          - previous_close = second-to-last Close  (or Open of today)
        Then we fetch name + currency via fast_info in parallel (much faster
        than .info since fast_info is a lightweight scrape).
        """
        if not symbols:
            return {}

        results: Dict[str, Quote] = {}
        failed: List[str] = []

        try:
            # ── Step 1: ONE download call for all price data ────────────────
            # period='5d' gives us enough rows even over weekends/holidays.
            # auto_adjust=True gives clean Close prices.
            raw = yf.download(
                tickers=symbols,
                period="5d",
                interval="1d",
                group_by="ticker",
                auto_adjust=True,
                progress=False,
                threads=True,       # yfinance internal threading
            )

            # ── Step 2: fast_info for name + currency (cheap per-ticker) ───
            # Build a Tickers object once; fast_info is a lightweight property.
            tickers_obj = yf.Tickers(" ".join(symbols))

            for symbol in symbols:
                try:
                    # Extract this symbol's price frame
                    if len(symbols) == 1:
                        df = raw  # single-ticker download has no outer ticker level
                    else:
                        df = raw.get(symbol) if hasattr(raw, "get") else raw[symbol]

                    if df is None or df.empty:
                        failed.append(symbol)
                        continue

                    close_col = "Close"
                    if close_col not in df.columns:
                        failed.append(symbol)
                        continue

                    closes = df[close_col].dropna()
                    if len(closes) < 1:
                        failed.append(symbol)
                        continue

                    current_price = _safe_float(closes.iloc[-1])
                    previous_close = _safe_float(closes.iloc[-2]) if len(closes) >= 2 else current_price

                    if not current_price:
                        failed.append(symbol)
                        continue

                    if not previous_close:
                        previous_close = current_price

                    # ── Name and currency from fast_info (no full HTTP hit) ──
                    t = tickers_obj.tickers.get(symbol)
                    name = symbol
                    currency = "USD"
                    if t:
                        try:
                            fi = t.fast_info
                            currency_raw = getattr(fi, "currency", None) or "USD"
                            currency = _CURRENCY_NORMALISE.get(currency_raw, currency_raw.upper())
                            name = getattr(fi, "display_name", None) or symbol
                        except Exception:
                            pass

                    day_change = current_price - previous_close
                    day_change_pct = (day_change / previous_close * 100) if previous_close else 0.0

                    quote = Quote(
                        symbol=symbol,
                        name=name,
                        current_price=float(current_price),
                        previous_close=float(previous_close),
                        day_change=float(day_change),
                        day_change_pct=float(day_change_pct),
                        currency=currency,
                        last_updated=datetime.now(),
                        is_cached=False,
                    )
                    results[symbol] = quote
                    self._cache[symbol] = _quote_to_dict(quote)

                except Exception as exc:
                    logger.warning("Failed to parse quote for %s: %s", symbol, exc)
                    failed.append(symbol)

        except Exception as exc:
            logger.error("Batch download failed: %s", exc)
            failed = list(symbols)

        # ── Fill failures from offline cache ────────────────────────────────
        for symbol in failed:
            cached = _quote_from_cache(symbol, self._cache)
            if cached:
                results[symbol] = cached
                logger.info("Using cached quote for %s", symbol)
            else:
                logger.warning("No data available for %s", symbol)

        _save_cache(self._cache)
        return results

    # ------------------------------------------------------------------
    # Forex rates  ← OPTIMISATION: batch download for all pairs at once
    # ------------------------------------------------------------------

    def get_forex_rate(self, from_ccy: str, to_ccy: str) -> float:
        """Return the exchange rate from_ccy → to_ccy."""
        if from_ccy == to_ccy:
            return 1.0
        cache_key = f"{from_ccy}/{to_ccy}"
        if cache_key in self._forex_cache:
            return self._forex_cache[cache_key]
        # Fetch single pair on-demand (ForexWorker batches these)
        rates = self.get_forex_rates_batch([(from_ccy, to_ccy)])
        return rates.get(cache_key, 1.0)

    def get_forex_rates_batch(self, pairs: List[Tuple[str, str]]) -> Dict[str, float]:
        """
        Fetch multiple forex pairs in ONE yf.download() call.
        Returns dict mapping "FROM/TO" -> rate.
        """
        results: Dict[str, float] = {}
        to_fetch: List[Tuple[str, str, str]] = []  # (from, to, fx_symbol)

        for from_ccy, to_ccy in pairs:
            if from_ccy == to_ccy:
                results[f"{from_ccy}/{to_ccy}"] = 1.0
                continue
            cache_key = f"{from_ccy}/{to_ccy}"
            if cache_key in self._forex_cache:
                results[cache_key] = self._forex_cache[cache_key]
            else:
                to_fetch.append((from_ccy, to_ccy, f"{from_ccy}{to_ccy}=X"))

        if not to_fetch:
            return results

        fx_symbols = [fx for _, _, fx in to_fetch]

        try:
            raw = yf.download(
                tickers=fx_symbols,
                period="5d",
                interval="1d",
                group_by="ticker",
                auto_adjust=True,
                progress=False,
                threads=True,
            )

            for from_ccy, to_ccy, fx_symbol in to_fetch:
                cache_key = f"{from_ccy}/{to_ccy}"
                try:
                    if len(fx_symbols) == 1:
                        df = raw
                    else:
                        df = raw.get(fx_symbol) if hasattr(raw, "get") else raw[fx_symbol]

                    if df is not None and not df.empty and "Close" in df.columns:
                        closes = df["Close"].dropna()
                        rate = _safe_float(closes.iloc[-1]) if not closes.empty else None
                        if rate:
                            self._forex_cache[cache_key] = rate
                            results[cache_key] = rate
                            continue

                    # Fallback: try reversed pair
                    rev_symbol = f"{to_ccy}{from_ccy}=X"
                    t = yf.Ticker(rev_symbol)
                    fi = t.fast_info
                    rev_rate = _safe_float(getattr(fi, "last_price", None))
                    if rev_rate:
                        rate = 1.0 / rev_rate
                        self._forex_cache[cache_key] = rate
                        results[cache_key] = rate
                        continue

                except Exception as exc:
                    logger.warning("Forex parse failed %s: %s", fx_symbol, exc)

                # Last resort: cached value or 1.0
                fallback = _safe_float(self._cache.get(f"FX:{cache_key}"))
                results[cache_key] = fallback if fallback else 1.0

        except Exception as exc:
            logger.error("Forex batch download failed: %s", exc)
            for from_ccy, to_ccy, _ in to_fetch:
                results[f"{from_ccy}/{to_ccy}"] = 1.0

        return results

    def convert(self, amount: float, from_ccy: str, to_ccy: str) -> float:
        """Convert an amount from one currency to another."""
        if from_ccy == to_ccy or amount == 0:
            return amount
        return amount * self.get_forex_rate(from_ccy, to_ccy)
