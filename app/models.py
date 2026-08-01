"""
Data models for the Stock Portfolio Tracker.
Pure dataclasses — no external dependencies.
"""
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Optional


@dataclass
class Position:
    """Represents a single holding in the portfolio."""
    ticker: str
    exchange_suffix: str          # e.g. "", ".NS", ".BO", ".SI"
    quantity: float
    avg_buy_price: float          # in the position's native currency
    currency: str                 # "USD", "INR", "SGD"
    purchase_date: Optional[date] = None
    notes: str = ""
    id: Optional[int] = None      # SQLite row id (None for new rows)

    @property
    def full_symbol(self) -> str:
        """Yahoo Finance symbol including market suffix."""
        return self.ticker.upper() + self.exchange_suffix

    @property
    def total_cost(self) -> float:
        return self.quantity * self.avg_buy_price


@dataclass
class Quote:
    """Live / cached price data returned from the API layer."""
    symbol: str
    name: str
    current_price: float
    previous_close: float
    day_change: float             # current_price - previous_close
    day_change_pct: float         # (day_change / previous_close) * 100
    currency: str
    last_updated: datetime = field(default_factory=datetime.now)
    is_cached: bool = False       # True when loaded from offline cache


@dataclass
class PositionMetrics:
    """Computed metrics for a position (Quote + Position combined)."""
    position: Position
    quote: Optional[Quote]

    @property
    def current_price(self) -> float:
        return self.quote.current_price if self.quote else 0.0

    @property
    def total_value(self) -> float:
        return self.position.quantity * self.current_price

    @property
    def total_cost(self) -> float:
        return self.position.total_cost

    @property
    def unrealized_pnl(self) -> float:
        return self.total_value - self.total_cost

    @property
    def unrealized_pnl_pct(self) -> float:
        if self.total_cost == 0:
            return 0.0
        return (self.unrealized_pnl / self.total_cost) * 100

    @property
    def day_change_value(self) -> float:
        if self.quote is None:
            return 0.0
        return self.position.quantity * self.quote.day_change

    @property
    def day_change_pct(self) -> float:
        return self.quote.day_change_pct if self.quote else 0.0

    @property
    def currency(self) -> str:
        return self.quote.currency if self.quote else self.position.currency


@dataclass
class PortfolioSummary:
    """Aggregate portfolio-level metrics, normalised to display_currency."""
    total_value_display: float
    total_cost_display: float
    total_pnl_display: float
    total_pnl_pct: float
    daily_pnl_display: float
    display_currency: str
    position_count: int
    last_refresh: Optional[datetime] = None
    has_cached_data: bool = False
